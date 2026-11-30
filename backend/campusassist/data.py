"""Cornell Movie-Dialogs Corpus: download, parse, clean, pair, split (PRD 4.1 / 10.1).

Run: python -m campusassist.data
Writes data/processed/{train,val,test}.jsonl with {"context": str, "response": str} rows.
"""
import io
import json
import random
import re
import urllib.request
import zipfile
from pathlib import Path

from campusassist.config import DATA_DIR

CORPUS_URL = "https://www.cs.cornell.edu/~cristian/data/cornell_movie_dialogs_corpus.zip"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
SEP = " +++$+++ "


def download(dest: Path = RAW_DIR) -> Path:
    corpus = dest / "cornell movie-dialogs corpus"
    if (corpus / "movie_lines.txt").exists():
        return corpus
    dest.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {CORPUS_URL} ...")
    with urllib.request.urlopen(CORPUS_URL) as r:
        zipfile.ZipFile(io.BytesIO(r.read())).extractall(dest)
    return corpus


def clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text)          # stray html tags in the corpus
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([?.!,'])", r"\1", text)
    return text


def parse(corpus: Path) -> list[tuple[str, str]]:
    """Return (input, response) pairs from consecutive lines of each conversation."""
    lines = {}
    with open(corpus / "movie_lines.txt", encoding="iso-8859-1") as f:
        for row in f:
            parts = row.rstrip("\n").split(SEP)
            if len(parts) == 5:
                lines[parts[0]] = clean(parts[4])
    pairs = []
    with open(corpus / "movie_conversations.txt", encoding="iso-8859-1") as f:
        for row in f:
            ids = line_ids(row.split(SEP)[-1])
            for a, b in zip(ids, ids[1:]):
                q, r = lines.get(a, ""), lines.get(b, "")
                if keep(q) and keep(r):
                    pairs.append((q, r))
    return pairs


def line_ids(s: str) -> list[str]:
    return re.findall(r"L\d+", s)


def keep(text: str, max_words: int = 40) -> bool:
    return 0 < len(text.split()) <= max_words


def split(pairs, val=0.05, test=0.05, seed=42):
    pairs = list(pairs)
    random.Random(seed).shuffle(pairs)
    n_val, n_test = int(len(pairs) * val), int(len(pairs) * test)
    return pairs[n_val + n_test:], pairs[:n_val], pairs[n_val:n_val + n_test]


def write_jsonl(path: Path, pairs):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        for q, r in pairs:
            f.write(json.dumps({"context": q, "response": r}) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    with open(path) as f:
        return [json.loads(line) for line in f]


def main():
    pairs = parse(download())
    train, val, test = split(pairs)
    for name, rows in [("train", train), ("val", val), ("test", test)]:
        write_jsonl(PROCESSED_DIR / f"{name}.jsonl", rows)
        print(f"{name}: {len(rows)} pairs")


if __name__ == "__main__":
    main()
