"""Fine-tune microsoft/DialoGPT-small on the real college dataset with a causal LM objective (PRD 4.2 / 4.3 / 10.3).

Run: python -m campusassist.campus_data && python -m campusassist.train --epochs 10 --batch-size 2
"""
import argparse
import json
import math
import time
from pathlib import Path

import torch
from torch.utils.data import DataLoader
from transformers import AutoModelForCausalLM, AutoTokenizer, get_linear_schedule_with_warmup

from campusassist.campus_data import CAMPUS_DIR, read_jsonl
from campusassist.config import BASE_MODEL, GENERATION, MAX_TRAIN_TOKENS, MODEL_DIR


def encode(tokenizer, context: str, response: str, max_len: int = MAX_TRAIN_TOKENS):
    """context<eos>response<eos>; loss only on the response tokens. Very long answers are cut at the end."""
    ctx = tokenizer.encode(context + tokenizer.eos_token)
    rsp = tokenizer.encode(response + tokenizer.eos_token)[:max_len - len(ctx)]
    return ctx + rsp, [-100] * len(ctx) + rsp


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


@torch.no_grad()
def answer_accuracy(model, tokenizer, rows, device):
    """Share of questions whose greedy reply is exactly the reference answer (what the app serves)."""
    model.eval()
    right = 0
    for r in rows:
        ids = torch.tensor([tokenizer.encode(r["context"] + tokenizer.eos_token)], device=device)
        out = model.generate(ids, attention_mask=torch.ones_like(ids), pad_token_id=tokenizer.eos_token_id, **GENERATION)
        right += tokenizer.decode(out[0, ids.shape[1]:], skip_special_tokens=True).strip() == r["response"]
    model.train()
    return right / len(rows)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--epochs", type=int, default=10)
    p.add_argument("--batch-size", type=int, default=2)  # long answers need small batches on a 4 GB GPU
    p.add_argument("--lr", type=float, default=5e-5)
    p.add_argument("--eval-every", type=int, default=200)
    p.add_argument("--init", default=BASE_MODEL, help="model to start from")
    p.add_argument("--out", default=str(MODEL_DIR))
    args = p.parse_args()
    out = Path(args.out)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(args.init)
    model = AutoModelForCausalLM.from_pretrained(args.init, dtype=torch.float32).to(device)  # fp32 master weights; autocast does fp16 math

    train_dl = loader(tokenizer, read_jsonl(CAMPUS_DIR / "train.jsonl"), args.batch_size, True)
    val_rows = read_jsonl(CAMPUS_DIR / "val.jsonl")
    val_dl = loader(tokenizer, val_rows, args.batch_size, False)

    optim = torch.optim.AdamW(model.parameters(), lr=args.lr)
    steps = len(train_dl) * args.epochs
    sched = get_linear_schedule_with_warmup(optim, int(0.05 * steps), steps)
    scaler = torch.amp.GradScaler(enabled=device == "cuda")
    log, best, step = [], (-1.0, 0.0), 0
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
                val = evaluate_loss(model, val_dl, device)
                acc = answer_accuracy(model, tokenizer, val_rows, device)
                log.append({"step": step, "train_loss": loss.item(), "val_loss": val, "val_accuracy": acc})
                print(f"  val_loss {val:.4f} (ppl {math.exp(val):.1f})  val_accuracy {acc:.1%}")
                # Keep the checkpoint that answers most unseen questions exactly; val loss breaks ties.
                if (acc, -val) > best:
                    best = (acc, -val)
                    model.save_pretrained(out)
                    tokenizer.save_pretrained(out)
                    print(f"  saved checkpoint -> {out}")
                (out / "training_log.json").write_text(json.dumps(log, indent=2))


if __name__ == "__main__":
    main()
