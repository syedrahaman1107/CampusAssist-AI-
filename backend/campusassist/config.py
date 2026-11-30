import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("CAMPUSASSIST_DATA_DIR", ROOT / "data"))
BASE_MODEL = "microsoft/DialoGPT-small"
MODEL_DIR = Path(os.getenv("CAMPUSASSIST_MODEL_DIR", ROOT / "models" / "dialogpt-campusassist"))
MODEL_VERSION = os.getenv("CAMPUSASSIST_MODEL_VERSION", "1.0.0")

# PRD 10.5 generation settings
GENERATION = dict(
    max_new_tokens=256,  # official answers can be long step-by-step procedures
    do_sample=False,  # greedy: a helpdesk should give the learned answer, not a random variation of it
    # >1.0 also penalizes <eos> (it is in the prompt), so the model never stops and rambles to max_new_tokens.
    # no_repeat_ngram_size blocks repeated phrases without that side effect.
    repetition_penalty=1.0,
    no_repeat_ngram_size=3,
)
MAX_CONTEXT_TOKENS = 256  # chat history kept as the prompt
MAX_TRAIN_TOKENS = 384    # question + answer during training
