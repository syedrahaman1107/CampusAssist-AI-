"""Real college dataset: UET Lahore administrative Q&A from Kaggle, for fine-tuning and evaluation.

Source: https://www.kaggle.com/datasets/ashirmaqbool1611/uet-administrative-chatbot
(Quries_in_English.xlsx: ~800 student questions with official answers about degrees, DMC/transcripts,
fees, results, attendance, hostels, migration, etc.)

Run: python -m campusassist.campus_data
Questions are grouped by answer. For answers asked in several ways, the last phrasing is held out
for test (and, with 3+ phrasings, the second-to-last for validation), so evaluation measures answers
to wordings the model never saw. Training phrasings are augmented with casual variants.
Writes data/campus/{train,val,test}.jsonl with {"context", "response"} rows.
"""
import io
import json
import random
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from campusassist.config import DATA_DIR

DATASET_URL = "https://www.kaggle.com/api/v1/datasets/download/ashirmaqbool1611/uet-administrative-chatbot"
RAW_DIR = DATA_DIR / "raw" / "uet"
XLSX = RAW_DIR / "Quries_in_English.xlsx"
CAMPUS_DIR = DATA_DIR / "campus"
PREFIXES = ["hi, ", "hello, ", "can you tell me ", "please tell me ", "i want to know ", "excuse me, "]
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def download() -> Path:
    if not XLSX.exists():
        print(f"Downloading {DATASET_URL} ...")
        with urllib.request.urlopen(DATASET_URL) as r:
            zipfile.ZipFile(io.BytesIO(r.read())).extractall(RAW_DIR)
    return XLSX


def tidy(text: str) -> str:
    """Collapse spaces inside lines, keep line breaks (numbered steps read better)."""
    return "\n".join(" ".join(line.split()) for line in text.splitlines() if line.strip())


def read_xlsx(path: Path) -> list[tuple[str, str]]:
    """(question, answer) rows from the first sheet; stdlib only, the file is plain zipped XML."""
    z = zipfile.ZipFile(path)
    strings = [''.join(si.itertext()) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(NS + "si")]
    rows = []
    for row in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(NS + "row"):
        cells = []
        for c in row.findall(NS + "c"):
            v = c.find(NS + "v")
            cells.append("" if v is None else strings[int(v.text)] if c.get("t") == "s" else v.text)
        if len(cells) >= 2 and cells[0].strip() and cells[1].strip():
            rows.append((tidy(cells[0]), tidy(cells[1])))
    return rows[1:] if rows and rows[0] == ("Questions", "Answers") else rows


def group(rows: list[tuple[str, str]]) -> list[dict]:
    """One entry per distinct answer with all the ways students asked for it."""
    by_answer: dict[str, list[str]] = {}
    for q, a in rows:
        qs = by_answer.setdefault(a, [])
        if q not in qs:
            qs.append(q)
    return [{"questions": qs, "answer": a} for a, qs in by_answer.items()]


def variants(question: str, rng: random.Random) -> list[str]:
    bare = question.rstrip("?.! ")
    low = bare[0].lower() + bare[1:]
    out = {question, low, low + "?"}
    for prefix in rng.sample(PREFIXES, 2):
        out.add(prefix + low + "?")
    return sorted(out)


def build(entries: list[dict], seed: int = 42):
    rng = random.Random(seed)
    train, val, test = [], [], []
    for entry in entries:
        qs, answer = list(entry["questions"]), entry["answer"]
        if len(qs) >= 2:
            test.append((qs.pop(), answer))
        if len(qs) >= 2:
            val.append((qs.pop(), answer))
        for q in qs:
            train += [(v, answer) for v in variants(q, rng)]
    return train, val, test


def write_jsonl(path: Path, pairs):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        for q, r in pairs:
            f.write(json.dumps({"context": q, "response": r}) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    with open(path) as f:
        return [json.loads(line) for line in f]


def main():
    entries = group(read_xlsx(download()))
    print(f"{len(entries)} distinct answers from {sum(len(e['questions']) for e in entries)} questions")
    train, val, test = build(entries)
    for name, rows in [("train", train), ("val", val), ("test", test)]:
        write_jsonl(CAMPUS_DIR / f"{name}.jsonl", rows)
        print(f"campus {name}: {len(rows)} pairs")


if __name__ == "__main__":
    main()
