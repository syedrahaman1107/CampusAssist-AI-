"""Fine-tune microsoft/DialoGPT-small with a causal LM objective (PRD 4.2 / 4.3 / 10.3).

Run: python -m campusassist.train --epochs 1 --max-train 50000
"""
import argparse
import json
import math
import time
from pathlib import Path

import torch
from torch.utils.data import DataLoader
from transformers import AutoModelForCausalLM, AutoTokenizer, get_linear_schedule_with_warmup

from campusassist.config import BASE_MODEL, MAX_CONTEXT_TOKENS, MODEL_DIR
from campusassist.campus_data import CAMPUS_DIR
from campusassist.data import PROCESSED_DIR, read_jsonl


def encode(tokenizer, context: str, response: str, max_len: int = MAX_CONTEXT_TOKENS):
    """context<eos>response<eos>; loss only on the response tokens."""
    ctx = tokenizer.encode(context + tokenizer.eos_token)
    rsp = tokenizer.encode(response + tokenizer.eos_token)
    ids = (ctx + rsp)[-max_len:]
    labels = ([-100] * len(ctx) + rsp)[-max_len:]
    return ids, labels


def collate(batch, pad_id):
    width = max(len(ids) for ids, _ in batch)
    input_ids, labels, mask = [], [], []
    for ids, lab in batch:
        pad = width - len(ids)
        input_ids.append(ids + [pad_id] * pad)
        labels.append(lab + [-100] * pad)
        mask.append([1] * len(ids) + [0] * pad)
    return {k: torch.tensor(v) for k, v in
            {"input_ids": input_ids, "labels": labels, "attention_mask": mask}.items()}


def loader(tokenizer, rows, batch_size, shuffle):
    data = [encode(tokenizer, r["context"], r["response"]) for r in rows]
    return DataLoader(data, batch_size=batch_size, shuffle=shuffle,
                      collate_fn=lambda b: collate(b, tokenizer.eos_token_id))


@torch.no_grad()
def evaluate_loss(model, dl, device):
    model.eval()
    total, n = 0.0, 0
    for batch in dl:
        batch = {k: v.to(device) for k, v in batch.items()}
        total += model(**batch).loss.item()
        n += 1
    model.train()
    return total / max(n, 1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--epochs", type=int, default=1)
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--lr", type=float, default=5e-5)
    p.add_argument("--max-train", type=int, default=50000, help="cap training pairs (0 = all)")
    p.add_argument("--max-val", type=int, default=2000)
    p.add_argument("--eval-every", type=int, default=1000)
    p.add_argument("--init", default=BASE_MODEL, help="model to start from (e.g. the movie-tuned checkpoint)")
    p.add_argument("--out", default=str(MODEL_DIR))
    p.add_argument("--campus-repeat", type=int, default=0,
                   help="add data/campus/train.jsonl this many times; checkpoints are then chosen on campus val loss")
    args = p.parse_args()
    out = Path(args.out)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(args.init)
    model = AutoModelForCausalLM.from_pretrained(args.init, dtype=torch.float32).to(device)  # fp32 master weights; autocast does fp16 math

    train_rows = read_jsonl(PROCESSED_DIR / "train.jsonl")
    if args.max_train:
        train_rows = train_rows[:args.max_train]
    val_dls = {"movie": loader(tokenizer, read_jsonl(PROCESSED_DIR / "val.jsonl")[:args.max_val], args.batch_size, False)}
    if args.campus_repeat:
        train_rows = train_rows + read_jsonl(CAMPUS_DIR / "train.jsonl") * args.campus_repeat
        val_dls["campus"] = loader(tokenizer, read_jsonl(CAMPUS_DIR / "val.jsonl"), args.batch_size, False)
    select_on = "campus" if args.campus_repeat else "movie"
    train_dl = loader(tokenizer, train_rows, args.batch_size, True)

    optim = torch.optim.AdamW(model.parameters(), lr=args.lr)
    steps = len(train_dl) * args.epochs
    sched = get_linear_schedule_with_warmup(optim, int(0.05 * steps), steps)
    scaler = torch.amp.GradScaler(enabled=device == "cuda")
    log, best, step = [], math.inf, 0
    out.mkdir(parents=True, exist_ok=True)

    model.train()
    for epoch in range(args.epochs):
        t0 = time.time()
        for batch in train_dl:
            batch = {k: v.to(device) for k, v in batch.items()}
            with torch.autocast(device, enabled=device == "cuda"):
                loss = model(**batch).loss
            scaler.scale(loss).backward()
            scaler.unscale_(optim)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optim)
            scaler.update()
            optim.zero_grad()
            sched.step()
            step += 1
            if step % 100 == 0:
                print(f"epoch {epoch} step {step}/{steps} loss {loss.item():.4f} ({time.time()-t0:.0f}s)")
            if step % args.eval_every == 0 or step == steps:
                vals = {name: evaluate_loss(model, dl, device) for name, dl in val_dls.items()}
                log.append({"step": step, "train_loss": loss.item(), **{f"{n}_val_loss": v for n, v in vals.items()}})
                print("  " + "  ".join(f"{n}_val_loss {v:.4f} (ppl {math.exp(v):.1f})" for n, v in vals.items()))
                if vals[select_on] < best:  # checkpoint only on improvement
                    best = vals[select_on]
                    model.save_pretrained(out)
                    tokenizer.save_pretrained(out)
                    print(f"  saved checkpoint -> {out}")
                (out / "training_log.json").write_text(json.dumps(log, indent=2))


if __name__ == "__main__":
    main()
