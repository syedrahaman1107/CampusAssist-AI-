# Model Card: CampusAssist DialoGPT-small (fine-tuned)

**Base model:** microsoft/DialoGPT-small (117M parameters). It is a decoder-only autoregressive Transformer, used as-is; this project fine-tunes its weights and does not add a separate encoder, decoder or attention mechanism.

**Training data:** only real college data, with no movie or other general-chat dialogue. The source is the [UET Administrative Chatbot dataset](https://www.kaggle.com/datasets/ashirmaqbool1611/uet-administrative-chatbot) on Kaggle (`Quries_in_English.xlsx`): 786 student questions with 562 distinct official answers from the University of Engineering and Technology (UET), Lahore. The answers cover DMC/transcripts, degrees, fees and challans, results, CGPA and grades, attendance, summer semester, hostels, transport, admissions and seats, and department contacts.

**Splits:** questions are grouped by answer. When an answer was asked in two or more ways, the last phrasing is held out for testing (142 questions); with three or more, the second-to-last is held out for validation (30). Every other phrasing is used for training, with casual variants added ("hi, ...", "can you tell me ...", lowercase). The training set has 3,037 pairs.

**Objective:** causal language modelling. Each example is formatted as `question<eos>answer<eos>`, and the loss is computed only on the answer tokens. Each example is capped at 384 tokens; the 3 longest answers lose their ends.

**Training setup:** started from pretrained DialoGPT-small and trained for 10 epochs (15,190 steps, batch size 2) on an RTX 3050 4 GB, which took about 26 minutes. It used AdamW (learning rate 5e-5), 5% linear warmup then linear decay, gradient clipping at 1.0, and fp16 autocast. Every 1,000 steps the model answers the 30 validation questions greedily, and the checkpoint that gets the most of them exactly right is kept; validation loss breaks ties. Selecting by loss alone kept an epoch-2 model that scored only 15.5%, because loss rises while the model is still learning more exact answers.

**Generation settings:** greedy decoding (`do_sample=False`), so a question always gets the learned answer rather than a random variation; `max_new_tokens=256`, `repetition_penalty=1.0`, `no_repeat_ngram_size=3`. A penalty above 1.0 also penalizes `<eos>`, so replies never ended. Only the latest question is sent to the model, because the training data is single-turn. These are set in `backend/campusassist/config.py`.

**Baseline:** TF-IDF (1–2 grams) with cosine similarity over the training questions; it returns the answer paired with the closest question.

## Evaluation

These numbers come from `python -m campusassist.evaluate` (`backend/data/eval/results.json`). The test set is the 142 held-out questions, phrased in ways neither model saw in training. DialoGPT replies were generated greedily.

| Model | Exact-answer accuracy | BLEU | Avg latency |
|---|---|---|---|
| Fine-tuned DialoGPT-small (most accurate checkpoint, step 7,000 of 15,190) | 24.6% | 0.32 | 101 ms (GPU) |
| Same model, checkpoint chosen by lowest validation loss (epoch 2) | 15.5% | 0.20 | 114 ms |
| Retrieval baseline (TF-IDF) | 55.6% | 0.57 | 0.6 ms |

Validation accuracy reached 30% (9 of 30) at step 7,000 and stayed there, so that checkpoint is served. On phrasings it was trained on, it answers 57% exactly. It often gives an answer from the right topic but not the exact one (for example, "How to get DMC?" got "From LMS"). Retrieval does better here because most test questions share key words, such as "DMC", "degree" or "hostel", with a training question. Human relevance ratings (1–5) are still to be collected with `python -m campusassist.evaluate --score-human`.

## Limitations

- **The answers belong to UET Lahore.** They are real, but another college's rules, fees and contacts differ. The 2019–2021 facts, such as office holders, fees and seat counts, may also be out of date. To serve another college, train on its own data.
- The model only knows these 562 answers. It cannot make small talk, and a question outside these topics still gets the closest answer it learned, which is usually wrong.
- No output filtering is applied, and the model must not be used as an authoritative source of policy without checking with the university.
- BLEU rewards word overlap. Read it together with exact-answer accuracy and the human relevance ratings.
