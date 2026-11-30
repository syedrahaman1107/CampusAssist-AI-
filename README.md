# CampusAssist AI

An intelligent conversational campus helpdesk: a fine-tuned **microsoft/DialoGPT-small** chatbot plus a **retrieval-based baseline**, served by **FastAPI** with a **React + Tailwind** chat UI.

```
backend/
  campusassist/
    config.py      paths, base model, generation settings (max tokens, temperature, top-k/p, repetition penalty)
    data.py        Cornell Movie-Dialogs: download → parse → clean → pair → train/val/test split
    train.py       DialoGPT fine-tuning: causal LM loss, AdamW, warmup+linear LR, grad clipping, AMP, val loss, checkpoints
    generator.py   fine-tuned model inference (tokenize context → generate → decode)
    retrieval.py   TF-IDF + cosine similarity baseline
    evaluate.py    BLEU + latency on held-out test split, human-relevance (1–5) rating sheet
    db.py          SQLite: users, login tokens, chat sessions, messages, feedback (PRD §16 schema)
    campus_faq.json campus questions and answers, the source of the campus training data
    api.py         FastAPI: auth, chat (stored), comparison, chat history, feedback, staff summary
  tests/           PyTest unit + API integration tests
frontend/          React (Vite) + Tailwind + Axios: login/sign-up, chat with history sidebar,
                   1–5 feedback on every reply, model comparison, staff feedback dashboard
docker-compose.yml
MODEL_CARD.md
```

## 1. Backend setup

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Data preparation

```bash
python -m campusassist.data
```

Downloads the corpus into `data/raw/` and writes `data/processed/{train,val,test}.jsonl` (90/5/5 split, seed 42).

## 3. Fine-tune DialoGPT-small

```bash
python -m campusassist.train --epochs 1 --max-train 50000 --batch-size 8
```

The best checkpoint (lowest validation loss) and the tokenizer are saved to `models/dialogpt-campusassist/`. Losses are logged to `training_log.json` in the same folder. Use `--max-train 0` to train on the full split. On a 4 GB GPU, keep the batch size at 8 or lower.

## 3b. Campus fine-tuning

This step teaches the model your college's answers. It builds a campus dataset from `campus_faq.json`, then continues training the movie-tuned model on campus pairs mixed with some movie dialogue, so the model can still make small talk.

```bash
python -m campusassist.campus_data      # campus_faq.json → data/campus/{train,val,test}.jsonl
cp -r models/dialogpt-campusassist models/dialogpt-movies   # first time only: keep the movie-only model
python -m campusassist.train --init models/dialogpt-movies --max-train 10000 --max-val 500 \
       --campus-repeat 10 --epochs 2 --eval-every 500
python -m campusassist.evaluate --campus   # accuracy on campus phrasings never seen in training
```

For each entry, the last phrasing is held out for testing and the second-to-last for validation. The test score therefore measures how well the model handles wordings it never saw. The best checkpoint is chosen by campus validation loss. The Retrieval baseline also searches the campus training pairs.

**After editing `campus_faq.json` with your college's real information, re-run these steps and restart the backend.** The model only knows what was in the file when it was trained.

## 4. Evaluate

```bash
python -m campusassist.evaluate --n 500
```

This writes `data/eval/results.json` (BLEU and average latency for both models) and `data/eval/human_ratings.csv`. Fill in the `*_relevance_1to5` columns of the CSV, then run:

```bash
python -m campusassist.evaluate --score-human
```

## 5. Run the app

```bash
uvicorn campusassist.api:app --port 8000     # in backend/
```

```bash
cd frontend && npm install && npm run dev     # http://localhost:5173
```

Open the app, choose **Create an account**, and start chatting. Sign-up always creates a **student** account. To create a **staff** account, which can also open the Feedback dashboard, run this in `backend/`. It asks for the password:

```bash
python -m campusassist.db create-staff "Helpdesk Staff" staff@yourcollege.edu
```

All data (users, chats, feedback) is stored in `backend/data/campusassist.db`. Set `CAMPUSASSIST_DB` to use a different file.

If no fine-tuned checkpoint exists yet, the API serves the pretrained DialoGPT-small and `/api/v1/model` reports `"fine_tuned": false`. The retrieval model loads only once `data/processed/train.jsonl` exists.

### Docker

Run steps 2 and 3 first. The containers mount `backend/data` and `backend/models`.

```bash
docker compose up --build                     # http://localhost:8080
```

## Campus knowledge file

[backend/campusassist/campus_faq.json](backend/campusassist/campus_faq.json) is the source of the campus training data, and is not used at chat time. Each entry lists several ways students ask one question, plus the answer:

```json
{ "questions": ["main phrasing", "other ways students ask it", "..."], "answer": "the answer" }
```

Each entry needs at least 4 phrasings, because the last two are held out for validation and testing. 6–7 phrasings work best.

**The shipped answers are made-up placeholders**, and they are not marked as such. Replace them with your college's real details, then re-run the campus fine-tuning steps (section 3b) and restart the backend.

## Features

- **Authentication.** Sign up and log in with an email and password. Passwords are stored as salted scrypt hashes. Logging in returns a token that is valid for 7 days, and logging out revokes it. There are two roles: student and staff.
- **Chat storage.** Every conversation is saved. The sidebar lists past chats, and you can reopen or delete them. DialoGPT uses the last 6 stored messages of the conversation as context.
- **Feedback.** Every bot reply can be rated 1–5 stars, with an optional comment. Ratings on the Model comparison page are the PRD's human relevance evaluation. Staff see averages per model and recent comments on the **Feedback dashboard**.
- **UI.** Login and sign-up page, chat history sidebar, suggested questions, typing indicator, and a mobile layout with a slide-out menu.

## API

Every endpoint except `health`, `model`, `auth/register` and `auth/login` needs the header `Authorization: Bearer <token>`.

| Method | Path | Body / notes |
|---|---|---|
| GET | `/api/v1/health` | backend status and which models are loaded |
| GET | `/api/v1/model` | model name, architecture, version, fine-tuned/loaded status |
| POST | `/api/v1/auth/register` | `{"name", "email", "password"}` (password: 8+ characters) → `{"token", "user"}` |
| POST | `/api/v1/auth/login` | `{"email", "password"}` → `{"token", "user"}` |
| POST | `/api/v1/auth/logout` | revokes the current token |
| GET | `/api/v1/auth/me` | the logged-in user |
| POST | `/api/v1/chat` | `{"message": "Hello", "model": "dialogpt" \| "retrieval", "session_id": optional}` → `{"response", "model", "source", "latency_ms", "score", "session_id", "message_id"}`. Omit `session_id` to start a new conversation. |
| POST | `/api/v1/compare` | `{"message"}` → both models' replies, stored so they can be rated |
| GET | `/api/v1/sessions` | your saved conversations |
| GET | `/api/v1/sessions/{id}/messages` | the messages in one conversation, with your rating of each |
| DELETE | `/api/v1/sessions/{id}` | delete a conversation |
| POST | `/api/v1/session/reset` | `{"session_id"}` marks the conversation as ended |
| POST | `/api/v1/feedback` | `{"message_id", "rating": 1-5, "comment": optional}`; rating again updates it |
| GET | `/api/v1/feedback/summary` | staff only: totals, average rating per source, the 50 most recent ratings |

## Tests

```bash
cd backend && pytest
```
