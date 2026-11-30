import os
import tempfile

os.environ["CAMPUSASSIST_SKIP_LOAD"] = "1"
os.environ["CAMPUSASSIST_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")

from fastapi.testclient import TestClient

from campusassist import api, db
from campusassist.data import clean, keep, line_ids, split
from campusassist.evaluate import bleu
from campusassist.retrieval import RetrievalBot

PAIRS = [
    {"context": "Where is the library?", "response": "It's next to the main hall."},
    {"context": "How are you today?", "response": "I'm fine, thanks."},
    {"context": "When does the semester start?", "response": "In August."},
]


def test_clean_and_filter():
    assert clean("  Hello <u>there</u> ,  friend !") == "Hello there, friend!"
    assert keep("hi") and not keep("") and not keep("w " * 41)
    assert line_ids("['L194', 'L195', 'L196']\n") == ["L194", "L195", "L196"]


def test_split_is_disjoint_and_complete():
    pairs = [(str(i), str(i)) for i in range(100)]
    train, val, test = split(pairs)
    assert (len(train), len(val), len(test)) == (90, 5, 5)
    assert set(train) | set(val) | set(test) == set(pairs)


def test_retrieval_finds_most_similar():
    bot = RetrievalBot(PAIRS)
    response, score = bot.respond("where's the library")
    assert response == "It's next to the main hall." and score > 0


def test_bleu_bounds():
    assert bleu(["the cat sat on the mat"], ["the cat sat on the mat"]) > 0.9
    assert bleu(["the cat sat"], ["dogs run fast"]) < 0.1


def test_password_hashing():
    h = db.hash_password("correct horse")
    assert db.verify_password("correct horse", h) and not db.verify_password("wrong", h)
    assert h != db.hash_password("correct horse")  # salted


class FakeGen:
    path, fine_tuned = "fake", True

    def __init__(self):
        self.seen = []

    def respond(self, history):
        self.seen.append(list(history))
        return f"echo {history[-1]}"


def client():
    db.init()
    api.bots.clear()
    api.bots["dialogpt"] = FakeGen()
    api.bots["retrieval"] = RetrievalBot(PAIRS)
    return TestClient(api.app)


_n = 0


def signup(c, name="Asha"):
    global _n
    _n += 1
    r = c.post("/api/v1/auth/register", json={"name": name, "email": f"user{_n}@example.edu", "password": "password123"})
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]


def test_auth_flow():
    c = client()
    assert c.post("/api/v1/chat", json={"message": "hi"}).status_code == 401
    h, user = signup(c)
    assert user["role"] == "student"  # self-registration can never create staff
    assert c.get("/api/v1/auth/me", headers=h).json()["email"] == user["email"]
    assert c.post("/api/v1/auth/register", json={"name": "X", "email": user["email"].upper(),
                                                  "password": "password123"}).status_code == 409
    assert c.post("/api/v1/auth/register", json={"name": "X", "email": "a@b.co", "password": "short"}).status_code == 422
    assert c.post("/api/v1/auth/login", json={"email": user["email"], "password": "nope"}).status_code == 401
    r = c.post("/api/v1/auth/login", json={"email": user["email"], "password": "password123"})
    assert r.status_code == 200
    c.post("/api/v1/auth/logout", headers=h)
    assert c.get("/api/v1/auth/me", headers=h).status_code == 401


def test_chat_is_stored_with_context():
    c = client()
    h, _ = signup(c)
    r = c.post("/api/v1/chat", json={"message": "Hello", "model": "dialogpt"}, headers=h).json()
    sid = r["session_id"]
    assert r["response"] == "echo Hello" and r["message_id"]
    c.post("/api/v1/chat", json={"message": "Again", "session_id": sid}, headers=h)
    assert api.bots["dialogpt"].seen[-1] == ["Hello", "echo Hello", "Again"]  # context comes from the DB

    sessions = c.get("/api/v1/sessions", headers=h).json()
    assert [s["title"] for s in sessions] == ["Hello"]
    msgs = c.get(f"/api/v1/sessions/{sid}/messages", headers=h).json()
    assert [m["text"] for m in msgs] == ["Hello", "echo Hello", "Again", "echo Again"]

    r = c.post("/api/v1/chat", json={"message": "when does semester start", "model": "retrieval"}, headers=h).json()
    assert r["response"] == "In August." and r["session_id"] != sid

    assert c.post("/api/v1/session/reset", json={"session_id": sid}, headers=h).status_code == 200
    assert c.delete(f"/api/v1/sessions/{sid}", headers=h).status_code == 200
    assert c.get(f"/api/v1/sessions/{sid}/messages", headers=h).status_code == 404


def test_users_cannot_see_each_others_chats():
    c = client()
    h1, _ = signup(c)
    h2, _ = signup(c)
    r = c.post("/api/v1/chat", json={"message": "private"}, headers=h1).json()
    assert c.get(f"/api/v1/sessions/{r['session_id']}/messages", headers=h2).status_code == 404
    assert c.post("/api/v1/chat", json={"message": "x", "session_id": r["session_id"]}, headers=h2).status_code == 404
    assert c.post("/api/v1/feedback", json={"message_id": r["message_id"], "rating": 1}, headers=h2).status_code == 404
    assert c.get("/api/v1/sessions", headers=h2).json() == []


def test_chat_validation():
    c = client()
    h, _ = signup(c)
    assert c.post("/api/v1/chat", json={"message": ""}, headers=h).status_code == 422
    assert c.post("/api/v1/chat", json={"message": "   "}, headers=h).status_code == 422
    assert c.post("/api/v1/chat", json={"message": "hi", "model": "gpt5"}, headers=h).status_code == 422
    del api.bots["retrieval"]
    assert c.post("/api/v1/chat", json={"message": "hi", "model": "retrieval"}, headers=h).status_code == 503


def test_campus_dataset_holds_out_phrasings():
    from campusassist.campus_data import build
    faq = [{"questions": ["a one?", "a two", "a three", "a four"], "answer": "A"}]
    train, val, test = build(faq)
    assert val == [("a three", "A")] and test == [("a four", "A")]
    assert all(q not in ("a three", "a four") for q, _ in train) and ("a one?", "A") in train


def test_feedback_and_staff_summary():
    c = client()
    h, _ = signup(c, "Student")
    r = c.post("/api/v1/chat", json={"message": "Hello"}, headers=h).json()
    assert c.post("/api/v1/feedback", json={"message_id": r["message_id"], "rating": 6}, headers=h).status_code == 422
    assert c.post("/api/v1/feedback", json={"message_id": r["message_id"], "rating": 2}, headers=h).status_code == 200
    c.post("/api/v1/feedback", json={"message_id": r["message_id"], "rating": 4, "comment": "ok"}, headers=h)  # update
    msgs = c.get(f"/api/v1/sessions/{r['session_id']}/messages", headers=h).json()
    assert (msgs[1]["rating"], msgs[1]["feedback"]) == (4, "ok")

    cmp = c.post("/api/v1/compare", json={"message": "How are you today?"}, headers=h).json()
    assert set(cmp["results"]) == {"dialogpt", "retrieval"}
    c.post("/api/v1/feedback", json={"message_id": cmp["results"]["retrieval"]["message_id"], "rating": 5}, headers=h)
    assert all(s["title"] != "How are you today?" for s in c.get("/api/v1/sessions", headers=h).json())  # hidden

    assert c.get("/api/v1/feedback/summary", headers=h).status_code == 403
    with db.connect() as conn:
        staff_id = db.create_user(conn, "Staff", "staff@example.edu", "password123", role="staff")
        token = db.issue_token(conn, staff_id)
    s = c.get("/api/v1/feedback/summary", headers={"Authorization": f"Bearer {token}"}).json()
    by = {row["answered_by"]: row for row in s["by_model"]}
    assert by["dialogpt"]["avg_rating"] == 4 and by["retrieval"]["avg_rating"] == 5
    assert s["recent"][0]["question"] == "How are you today?"
