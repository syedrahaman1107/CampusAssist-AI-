# CampusAssist AI

An intelligent conversational campus helpdesk: a fine-tuned **microsoft/DialoGPT-small** chatbot plus a **retrieval-based baseline**, served by **FastAPI** with a **React + Tailwind** chat UI.

```
backend/
  campusassist/
    config.py      paths, base model, generation settings (greedy decoding, max tokens, repetition)
    campus_data.py real college dataset (Kaggle, UET Lahore Q&A): download → group → train/val/test split
    train.py       DialoGPT fine-tuning: causal LM loss, AdamW, warmup+linear LR, grad clipping, AMP, val loss, checkpoints
    generator.py   fine-tuned model inference (tokenize context → generate → decode)
    retrieval.py   TF-IDF + cosine similarity baseline
    evaluate.py    exact-answer accuracy, BLEU + latency on held-out questions, human-relevance (1–5) sheet
    db.py          SQLite: users, login tokens, chat sessions, messages, feedback (PRD §16 schema)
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
python -m campusassist.campus_data
```

Downloads the [UET Administrative Chatbot dataset](https://www.kaggle.com/datasets/ashirmaqbool1611/uet-administrative-chatbot) from Kaggle into `data/raw/uet/`. It holds about 800 real student questions with official answers from the University of Engineering and Technology (UET), Lahore: DMC/transcripts, degrees, fees, results, attendance, migration, hostels and more. The script groups the questions by answer (562 distinct answers) and writes `data/campus/{train,val,test}.jsonl`.

When an answer was asked in two or more ways, the last phrasing is held out for testing (142 questions); with three or more, the second-to-last is held out for validation (30). The test score therefore measures questions worded in a way the model never saw. Training phrasings are augmented with casual variants ("hi, ...", "can you tell me ...", lowercase).

No movie or other general-chat data is used.

## 3. Fine-tune DialoGPT-small

```bash
python -m campusassist.train --epochs 15
```

Starts from the pretrained `microsoft/DialoGPT-small` and trains only on the college data. The best checkpoint (lowest validation loss) and the tokenizer are saved to `models/dialogpt-campusassist/`, with losses in `training_log.json`. On a 4 GB GPU, keep the batch size at 8 or lower.

## 4. Evaluate

```bash
python -m campusassist.evaluate
```

This writes `data/eval/results.json` (exact-answer accuracy, BLEU and average latency for both models on the held-out questions) and `data/eval/human_ratings.csv`. Fill in the `*_relevance_1to5` columns of the CSV, then run:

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

If no fine-tuned checkpoint exists yet, the API serves the pretrained DialoGPT-small and `/api/v1/model` reports `"fine_tuned": false`. The retrieval model loads only once `data/campus/train.jsonl` exists.

### Docker

Run steps 2 and 3 first. The containers mount `backend/data` and `backend/models`.

```bash
docker compose up --build                     # http://localhost:8080
```

## Using your own college's data

The answers are UET Lahore's, so they are real but specific to that university. To serve another college, build `data/campus/{train,val,test}.jsonl` from its questions and answers (`campus_data.build` takes a list of `{"questions": [...], "answer": "..."}`), retrain (section 3) and restart the backend.

## Features

- **Authentication.** Sign up and log in with an email and password. Passwords are stored as salted scrypt hashes. Logging in returns a token that is valid for 7 days, and logging out revokes it. There are two roles: student and staff.
- **Chat storage.** Every conversation is saved. The sidebar lists past chats, and you can reopen or delete them. DialoGPT answers each question on its own, because the college data is single-turn Q&A.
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
