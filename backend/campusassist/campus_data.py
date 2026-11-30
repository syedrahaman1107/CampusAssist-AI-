"""Turn campus_faq.json into a campus dialogue dataset for fine-tuning and evaluation.

Run: python -m campusassist.campus_data
For each FAQ entry the last phrasing is held out for test and the second-to-last for validation,
so evaluation measures answers to wordings the model never saw. Training phrasings are augmented
with casual variants ("hi, ...", "can you tell me ...", lowercase, no punctuation).
Writes data/campus/{train,val,test}.jsonl with {"context", "response"} rows.
"""
import json
import random

from campusassist.config import DATA_DIR, FAQ_PATH
from campusassist.data import write_jsonl

CAMPUS_DIR = DATA_DIR / "campus"
PREFIXES = ["hi, ", "hello, ", "can you tell me ", "please tell me ", "i want to know ", "excuse me, "]


def variants(question: str, rng: random.Random) -> list[str]:
    bare = question.rstrip("?.! ")
    low = bare[0].lower() + bare[1:]
    out = {question, low, low + "?"}
    for prefix in rng.sample(PREFIXES, 2):
        out.add(prefix + low + "?")
    return sorted(out)


def build(faq: list[dict], seed: int = 42):
    rng = random.Random(seed)
    train, val, test = [], [], []
    for entry in faq:
        qs, answer = entry["questions"], entry["answer"]
        if len(qs) < 4:
            raise ValueError(f"FAQ entry needs at least 4 phrasings to hold out val/test: {qs[0]!r}")
        for q in qs[:-2]:
            train += [(v, answer) for v in variants(q, rng)]
        val.append((qs[-2], answer))
        test.append((qs[-1], answer))
    return train, val, test


def main():
    with open(FAQ_PATH) as f:
        faq = json.load(f)
    train, val, test = build(faq)
    for name, rows in [("train", train), ("val", val), ("test", test)]:
        write_jsonl(CAMPUS_DIR / f"{name}.jsonl", rows)
        print(f"campus {name}: {len(rows)} pairs")


if __name__ == "__main__":
    main()
