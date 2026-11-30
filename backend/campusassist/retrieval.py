"""Retrieval baseline (PRD 4.4 / 10.4): TF-IDF over stored inputs, cosine similarity, return paired response."""
import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel


def preprocess(text: str) -> str:
    return re.sub(r"[^a-z0-9' ]+", " ", text.lower()).strip()


class RetrievalBot:
    def __init__(self, pairs: list[dict]):
        self.responses = [p["response"] for p in pairs]
        self.vectorizer = TfidfVectorizer(preprocessor=preprocess, ngram_range=(1, 2), sublinear_tf=True)
        self.matrix = self.vectorizer.fit_transform([p["context"] for p in pairs])

    def respond(self, message: str) -> tuple[str, float]:
        """Return (response, similarity score) for the most similar stored input."""
        scores = linear_kernel(self.vectorizer.transform([message]), self.matrix).ravel()
        best = int(scores.argmax())
        return self.responses[best], float(scores[best])

