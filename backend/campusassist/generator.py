"""Fine-tuned DialoGPT inference (PRD 10.2 / 14 LLD): tokenize context -> generate -> decode."""
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from campusassist.config import BASE_MODEL, GENERATION, MAX_CONTEXT_TOKENS, MODEL_DIR


class DialoGPTBot:
    def __init__(self, path=None):
        # Falls back to the pretrained base model if no fine-tuned checkpoint exists yet.
        self.path = str(path or (MODEL_DIR if (MODEL_DIR / "config.json").exists() else BASE_MODEL))
        self.fine_tuned = self.path != BASE_MODEL
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.tokenizer = AutoTokenizer.from_pretrained(self.path)
        self.model = AutoModelForCausalLM.from_pretrained(self.path, dtype=torch.float32).to(self.device).eval()

    @torch.no_grad()
    def respond(self, history: list[str], **overrides) -> str:
        """history: alternating user/bot turns, ending with the latest user message."""
        eos = self.tokenizer.eos_token
        ids = self.tokenizer.encode(eos.join(history) + eos)[-MAX_CONTEXT_TOKENS:]
        input_ids = torch.tensor([ids], device=self.device)
        out = self.model.generate(
            input_ids,
            attention_mask=torch.ones_like(input_ids),
            pad_token_id=self.tokenizer.eos_token_id,
            **{**GENERATION, **overrides},
        )
        text = self.tokenizer.decode(out[0, input_ids.shape[1]:], skip_special_tokens=True).strip()
        return text or "Sorry, I didn't catch that. Could you rephrase?"
