"""FastAPI backend (PRD 11). Run: uvicorn campusassist.api:app --port 8000"""
import os
import sqlite3
import time
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from campusassist import db
from campusassist.config import BASE_MODEL, MODEL_VERSION
from campusassist.data import PROCESSED_DIR, read_jsonl

MAX_HISTORY = 6  # turns of stored context fed to DialoGPT
MODELS = ("dialogpt", "retrieval")
bots: dict = {}


def load_bots():
    from campusassist.generator import DialoGPTBot
    from campusassist.retrieval import RetrievalBot
    bots["dialogpt"] = DialoGPTBot()
    train = PROCESSED_DIR / "train.jsonl"
    if train.exists():
        bots["retrieval"] = RetrievalBot(retrieval_corpus())


def retrieval_corpus() -> list[dict]:
    """Movie dialogue pairs plus the campus training pairs (if built), so retrieval can answer campus questions."""
    from campusassist.campus_data import CAMPUS_DIR
    rows = read_jsonl(PROCESSED_DIR / "train.jsonl")
    campus = CAMPUS_DIR / "train.jsonl"
    return rows + read_jsonl(campus) if campus.exists() else rows


@asynccontextmanager
async def lifespan(app):
    db.init()
    if not os.getenv("CAMPUSASSIST_SKIP_LOAD"):  # tests inject fake bots instead
        load_bots()
    yield


app = FastAPI(title="CampusAssist AI", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
                   allow_methods=["*"], allow_headers=["*"])


# ---------- auth ----------

class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=200)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=128)


def current_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Not logged in")
    with db.connect() as c:
        user = db.user_for_token(c, authorization.removeprefix("Bearer "))
    if user is None:
        raise HTTPException(401, "Session expired, please log in again")
    return dict(user)


def staff_user(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "staff":
        raise HTTPException(403, "Staff only")
    return user


def public(user) -> dict:
    return {k: user[k] for k in ("user_id", "name", "email", "role")}


@app.post("/api/v1/auth/register", status_code=201)
def register(req: RegisterRequest):
    # Self-registration is always 'student'; staff accounts come from `python -m campusassist.db create-staff`.
    try:
        with db.connect() as c:
            user_id = db.create_user(c, req.name.strip(), req.email, req.password)
            token = db.issue_token(c, user_id)
            user = c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
    except sqlite3.IntegrityError:
        raise HTTPException(409, "An account with this email already exists")
    return {"token": token, "user": public(user)}


@app.post("/api/v1/auth/login")
def login(req: LoginRequest):
    with db.connect() as c:
        user = c.execute("SELECT * FROM users WHERE email = ?", (req.email.lower(),)).fetchone()
        if user is None or not db.verify_password(req.password, user["password_hash"]):
            raise HTTPException(401, "Incorrect email or password")
        token = db.issue_token(c, user["user_id"])
    return {"token": token, "user": public(user)}


@app.post("/api/v1/auth/logout")
def logout(authorization: str | None = Header(default=None), user: dict = Depends(current_user)):
    with db.connect() as c:
        c.execute("DELETE FROM tokens WHERE token = ?", (authorization.removeprefix("Bearer "),))
    return {"status": "logged out"}


@app.get("/api/v1/auth/me")
def me(user: dict = Depends(current_user)):
    return user


# ---------- model info ----------

@app.get("/api/v1/health")
def health():
    return {"status": "ok", "dialogpt_loaded": "dialogpt" in bots, "retrieval_loaded": "retrieval" in bots}


@app.get("/api/v1/model")
def model_info():
    gen = bots.get("dialogpt")
    return {
        "name": BASE_MODEL,
        "type": "Pretrained autoregressive Transformer (decoder-only), fine-tuned for CampusAssist",
        "version": MODEL_VERSION,
        "path": getattr(gen, "path", None),
        "fine_tuned": getattr(gen, "fine_tuned", False),
        "loaded": gen is not None,
    }


# ---------- chat ----------

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    model: Literal["dialogpt", "retrieval"] = "dialogpt"
    session_id: int | None = None  # omit to start a new conversation


def answer(message: str, model: str, history: list[str]) -> dict:
    t0 = time.perf_counter()
    bot = bots.get(model)
    if bot is None:
        raise HTTPException(503, f"model '{model}' is not loaded")
    score = None
    if model == "dialogpt":
        text = bot.respond((history + [message])[-MAX_HISTORY:])
    else:
        text, score = bot.respond(message)
    return {"response": text, "source": "model", "score": score, "latency_ms": (time.perf_counter() - t0) * 1000}


def owned_session(c, session_id: int, user: dict, kind: str = "chat"):
    row = c.execute("SELECT * FROM chat_sessions WHERE session_id = ? AND user_id = ? AND kind = ?",
                    (session_id, user["user_id"], kind)).fetchone()
    if row is None:
        raise HTTPException(404, "Conversation not found")
    return row


def add_message(c, session_id, sender, text, model=None, source=None) -> int:
    return c.execute("INSERT INTO messages (session_id, sender, model, source, text, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
                     (session_id, sender, model, source, text, db.now())).lastrowid


def new_session(c, user, title, kind="chat") -> int:
    return c.execute("INSERT INTO chat_sessions (user_id, title, kind, start_time) VALUES (?, ?, ?, ?)",
                     (user["user_id"], title[:60], kind, db.now())).lastrowid


@app.post("/api/v1/chat")
def chat(req: ChatRequest, user: dict = Depends(current_user)):
    message = req.message.strip()
    if not message:
        raise HTTPException(422, "message must not be blank")
    if req.model not in bots:
        raise HTTPException(503, f"model '{req.model}' is not loaded")
    # Two short transactions so the DB is not locked while the model generates.
    with db.connect() as c:
        if req.session_id is None:
            session_id, history = new_session(c, user, message), []
        else:
            session_id = owned_session(c, req.session_id, user)["session_id"]
            rows = c.execute("SELECT text FROM messages WHERE session_id = ? ORDER BY message_id DESC LIMIT ?",
                             (session_id, MAX_HISTORY)).fetchall()
            history = [r["text"] for r in reversed(rows)]
        add_message(c, session_id, "user", message)
    result = answer(message, req.model, history)
    with db.connect() as c:
        message_id = add_message(c, session_id, "bot", result["response"], req.model, result["source"])
    return {**result, "model": req.model, "session_id": session_id, "message_id": message_id}


class CompareRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


@app.post("/api/v1/compare")
def compare(req: CompareRequest, user: dict = Depends(current_user)):
    """Both models on the same input, stored so staff ratings count as human evaluation."""
    message = req.message.strip()
    if not message:
        raise HTTPException(422, "message must not be blank")
    available = [m for m in MODELS if m in bots]
    if not available:
        raise HTTPException(503, "no model is loaded")
    results = {m: answer(message, m, []) for m in available}
    with db.connect() as c:
        session_id = new_session(c, user, message, kind="compare")
        add_message(c, session_id, "user", message)
        for m, r in results.items():
            r["message_id"] = add_message(c, session_id, "bot", r["response"], m, "model")
    return {"session_id": session_id, "results": results}


@app.get("/api/v1/sessions")
def list_sessions(user: dict = Depends(current_user)):
    with db.connect() as c:
        rows = c.execute("""SELECT s.session_id, s.title, s.start_time,
                                   (SELECT MAX(timestamp) FROM messages m WHERE m.session_id = s.session_id) AS last_active
                            FROM chat_sessions s WHERE s.user_id = ? AND s.kind = 'chat'
                            ORDER BY last_active DESC, s.session_id DESC""", (user["user_id"],)).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/v1/sessions/{session_id}/messages")
def session_messages(session_id: int, user: dict = Depends(current_user)):
    with db.connect() as c:
        owned_session(c, session_id, user)
        rows = c.execute("""SELECT m.message_id, m.sender, m.model, m.source, m.text, m.timestamp,
                                   e.human_rating AS rating, e.feedback
                            FROM messages m LEFT JOIN evaluations e
                              ON e.message_id = m.message_id AND e.user_id = ?
                            WHERE m.session_id = ? ORDER BY m.message_id""", (user["user_id"], session_id)).fetchall()
    return [dict(r) for r in rows]


@app.delete("/api/v1/sessions/{session_id}")
def delete_session(session_id: int, user: dict = Depends(current_user)):
    with db.connect() as c:
        owned_session(c, session_id, user)
        c.execute("DELETE FROM chat_sessions WHERE session_id = ?", (session_id,))
    return {"status": "deleted"}


class ResetRequest(BaseModel):
    session_id: int


@app.post("/api/v1/session/reset")
def reset(req: ResetRequest, user: dict = Depends(current_user)):
    """Ends the conversation; the next message without a session_id starts a fresh one."""
    with db.connect() as c:
        owned_session(c, req.session_id, user)
        c.execute("UPDATE chat_sessions SET end_time = ? WHERE session_id = ?", (db.now(), req.session_id))
    return {"status": "reset", "session_id": req.session_id}


# ---------- feedback ----------

class FeedbackRequest(BaseModel):
    message_id: int
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=1000)


@app.post("/api/v1/feedback")
def feedback(req: FeedbackRequest, user: dict = Depends(current_user)):
    with db.connect() as c:
        msg = c.execute("""SELECT m.model, m.source FROM messages m JOIN chat_sessions s USING (session_id)
                           WHERE m.message_id = ? AND m.sender = 'bot' AND s.user_id = ?""",
                        (req.message_id, user["user_id"])).fetchone()
        if msg is None:
            raise HTTPException(404, "Message not found")
        c.execute("""INSERT INTO evaluations (message_id, user_id, model, source, human_rating, feedback, created_at)
                     VALUES (?, ?, ?, ?, ?, ?, ?)
                     ON CONFLICT (message_id, user_id) DO UPDATE SET
                       human_rating = excluded.human_rating, feedback = excluded.feedback, created_at = excluded.created_at""",
                  (req.message_id, user["user_id"], msg["model"], msg["source"], req.rating,
                   (req.comment or "").strip() or None, db.now()))
    return {"status": "saved"}


@app.get("/api/v1/feedback/summary")
def feedback_summary(user: dict = Depends(staff_user)):
    with db.connect() as c:
        by_model = c.execute("""SELECT CASE WHEN source = 'faq' THEN 'faq' ELSE model END AS answered_by,
                                       COUNT(*) AS ratings, ROUND(AVG(human_rating), 2) AS avg_rating
                                FROM evaluations GROUP BY answered_by ORDER BY answered_by""").fetchall()
        recent = c.execute("""SELECT e.human_rating AS rating, e.feedback, e.created_at, e.model, e.source,
                                     u.name AS user_name, m.text AS response,
                                     (SELECT q.text FROM messages q WHERE q.session_id = m.session_id
                                        AND q.sender = 'user' AND q.message_id < m.message_id
                                      ORDER BY q.message_id DESC LIMIT 1) AS question
                              FROM evaluations e JOIN messages m USING (message_id) JOIN users u ON u.user_id = e.user_id
                              ORDER BY e.evaluation_id DESC LIMIT 50""").fetchall()
        totals = c.execute("""SELECT (SELECT COUNT(*) FROM users) AS users,
                                     (SELECT COUNT(*) FROM chat_sessions WHERE kind = 'chat') AS conversations,
                                     (SELECT COUNT(*) FROM messages WHERE sender = 'user') AS questions,
                                     (SELECT COUNT(*) FROM evaluations) AS ratings""").fetchone()
    return {"totals": dict(totals), "by_model": [dict(r) for r in by_model], "recent": [dict(r) for r in recent]}
