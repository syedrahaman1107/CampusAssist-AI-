# Model Card: CampusAssist DialoGPT-small (fine-tuned)

**Base model:** microsoft/DialoGPT-small (117M parameters). It is a decoder-only autoregressive Transformer, used as-is; this project fine-tunes its weights and does not add a separate encoder, decoder or attention mechanism.
**Training data:** Cornell Movie-Dialogs Corpus. Each example is a pair of consecutive lines from one conversation, and each line is at most 40 words. The split is 90/5/5 (seed 42).
**Objective:** causal language modelling. Each example is formatted as `context<eos>response<eos>`, and the loss is computed only on the response tokens.
**Training setup:** AdamW (learning rate 5e-5), 5% linear warmup followed by linear decay, gradient clipping at 1.0, fp16 autocast on GPU. A checkpoint is saved whenever validation loss reaches a new best.
**Generation settings:** `max_new_tokens=60`, `temperature=0.7`, `top_k=50`, `top_p=0.92`, `repetition_penalty=1.0`, `no_repeat_ngram_size=3` (a penalty above 1.0 also penalized <eos>, so replies never ended). These are set in `backend/campusassist/config.py`.
**Baseline:** TF-IDF (1–2 grams) with cosine similarity over the inputs in the training split; it returns the response paired with the closest input.

## Evaluation

The numbers come from `python -m campusassist.evaluate`; copy them in from `backend/data/eval/results.json`.

| Model | BLEU | Avg latency | Human relevance (1–5) |
|---|---|---|---|
| Fine-tuned DialoGPT-small | 0.0010 | 32 ms (GPU, greedy) | _tbd_ |
| Retrieval baseline | 0.0221 | 26 ms | _tbd_ |

Run: 1 epoch on 50,000 training pairs (6,250 steps, batch 8, about 20 min on an RTX 3050 4 GB). Validation loss fell from 3.42 to 3.29 (perplexity from 30.7 to 26.9). BLEU was measured on 500 held-out test pairs.
Retrieval scores higher on BLEU because it returns real movie lines whose wording overlaps the references; that does not mean its replies are more relevant. The human ratings decide that.

## Campus fine-tuning

The served model (`models/dialogpt-campusassist`) continues training from the movie-tuned model (kept in `models/dialogpt-movies`). It trained for 2 epochs on 10,000 movie pairs plus the campus dataset repeated 10 times. The campus dataset is 845 pairs generated from the 40-topic `campus_faq.json`. The checkpoint was chosen by campus validation loss, which fell to 0.03. Movie validation loss rose slightly, from 3.29 to 3.38, so the model can still make small talk.

Test set: 40 campus phrasings never seen in training, one per campus topic. Replies were generated greedily.

| Model | Exact-answer accuracy | BLEU |
|---|---|---|
| DialoGPT, movie-only (before) | 0% | 0.00002 |
| **DialoGPT, campus fine-tuned** | **72.5%** | **0.80** |
| Retrieval (movie + campus pairs, TF-IDF) | 32.5% | 0.35 |

Most DialoGPT errors gave the answer for a related topic. For example, "mess charges" got the fee-payment answer and "help desk" got the computer-lab answer. A few were the right answer with a small typo ("8: 00 PM"). Retrieval fails mainly when a short query shares more words with a movie line than with a campus question.

**The campus answers are made-up placeholders** (timings, fees, room numbers, phone numbers). They no longer carry an "[EXAMPLE]" tag, so they read like real facts. The model has memorised them. Put real data into `campus_faq.json` and retrain before anyone relies on the answers.

## Limitations

- The training data is movie dialogue, not real campus helpdesk logs. Replies are conversational and can be factually wrong about any real campus, so the model must not be used as an authoritative source of policy.
- Movie scripts contain profanity and bias, and the model can reproduce both. No output filtering is applied.
- BLEU is a weak measure of open-domain dialogue quality. Read it together with the human relevance ratings.

The app has no separate FAQ lookup: every reply comes from the selected model. `campus_faq.json` is used only to build the campus training data.
