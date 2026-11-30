"""Compare fine-tuned DialoGPT vs retrieval on held-out college questions (PRD 4.5 / 10.6).

Run: python -m campusassist.evaluate
Writes data/eval/results.json (exact-answer accuracy, BLEU, latency) and data/eval/human_ratings.csv,
a sheet for raters to fill the relevance_1to5 columns. Re-run with --score-human to average them.
"""
import argparse
import csv
import json
import time

from nltk.translate.bleu_score import SmoothingFunction, corpus_bleu

from campusassist.campus_data import CAMPUS_DIR, read_jsonl
from campusassist.config import DATA_DIR

EVAL_DIR = DATA_DIR / "eval"
SHEET = EVAL_DIR / "human_ratings.csv"


def bleu(references: list[str], hypotheses: list[str]) -> float:
    refs = [[r.lower().split()] for r in references]
    hyps = [h.lower().split() for h in hypotheses]
    return corpus_bleu(refs, hyps, smoothing_function=SmoothingFunction().method1)


def score_human():
    with open(SHEET) as f:
        rows = list(csv.DictReader(f))
    for model in ("dialogpt", "retrieval"):
        vals = [int(r[f"{model}_relevance_1to5"]) for r in rows if r[f"{model}_relevance_1to5"].strip()]
        print(f"{model}: mean relevance {sum(vals)/len(vals):.2f} over {len(vals)} ratings" if vals
              else f"{model}: no ratings yet")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--human-sample", type=int, default=50)
    p.add_argument("--score-human", action="store_true")
    p.add_argument("--model", default=None, help="DialoGPT checkpoint to evaluate (default: the served one)")
    args = p.parse_args()
    if args.score_human:
        return score_human()

    from campusassist.api import retrieval_corpus
    from campusassist.generator import DialoGPTBot
    from campusassist.retrieval import RetrievalBot

    test = read_jsonl(CAMPUS_DIR / "test.jsonl")  # phrasings never seen in training
    refs = [r["response"] for r in test]
    gen = DialoGPTBot(args.model)
    ret = RetrievalBot(retrieval_corpus())

    t0 = time.time()
    gen_out = [gen.respond([r["context"]], do_sample=False) for r in test]  # greedy for reproducible scores
    gen_ms = (time.time() - t0) / len(test) * 1000
    t0 = time.time()
    ret_out = [ret.respond(r["context"])[0] for r in test]
    ret_ms = (time.time() - t0) / len(test) * 1000

    results = {"n_test": len(test), "dialogpt_model": gen.path}
    for name, out, ms in [("dialogpt", gen_out, gen_ms), ("retrieval", ret_out, ret_ms)]:
        results[name] = {"exact_answer_accuracy": sum(o.strip() == ref for o, ref in zip(out, refs)) / len(test),
                         "bleu": bleu(refs, out), "avg_latency_ms": ms}
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    (EVAL_DIR / "results.json").write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))
    for r, g, t in zip(test, gen_out, ret_out):
        mark = lambda o: "OK " if o.strip() == r["response"] else "BAD"
        print(f"\nQ: {r['context']}\n  GEN {mark(g)} {g[:100]!r}\n  RET {mark(t)} {t[:100]!r}")

    with open(SHEET, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["context", "reference", "dialogpt", "dialogpt_relevance_1to5",
                    "retrieval", "retrieval_relevance_1to5"])
        for r, g, t in list(zip(test, gen_out, ret_out))[:args.human_sample]:
            w.writerow([r["context"], r["response"], g, "", t, ""])
    print(f"Human rating sheet: {SHEET}")


if __name__ == "__main__":
    main()
