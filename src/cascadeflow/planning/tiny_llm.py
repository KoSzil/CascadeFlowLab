from __future__ import annotations

import re
from collections import Counter

from cascadeflow.domain.types import PlannerDecision, PlannerOption
from cascadeflow.planning.planner import UtilityPlanner


class TinySampledLLMPlanner:
    """Small constrained LLM controller.

    Numerical code constructs safe experiment options. The LLM samples only an
    option code and therefore cannot invent an arbitrary geometry, solver command,
    or out-of-range CFD parameter.
    """

    def __init__(
        self,
        model_name: str = "HuggingFaceTB/SmolLM2-135M-Instruct",
        *,
        samples: int = 3,
        temperature: float = 0.35,
        top_p: float = 0.9,
        max_new_tokens: int = 12,
        require_model: bool = False,
    ):
        self.model_name = model_name
        self.samples = max(1, int(samples))
        self.temperature = float(temperature)
        self.top_p = float(top_p)
        self.max_new_tokens = int(max_new_tokens)
        self.require_model = bool(require_model)
        self._tokenizer = None
        self._model = None
        self.fallback = UtilityPlanner()

    def _load(self):
        if self._model is not None:
            return
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self._tokenizer = AutoTokenizer.from_pretrained(self.model_name)
        self._model = AutoModelForCausalLM.from_pretrained(self.model_name)
        self._model.eval()

    def healthcheck(self) -> str:
        self._load()
        return self.model_name

    @staticmethod
    def _extract_choice(text: str, allowed: set[str]) -> str | None:
        up = text.upper()
        match = re.search(r"OPTION\s*=\s*(STOP|[A-Z])", up)
        if match and match.group(1) in allowed:
            return match.group(1)
        for token in sorted(allowed, key=len, reverse=True):
            if re.search(rf"\b{re.escape(token)}\b", up):
                return token
        return None

    def _prompt(self, options: list[PlannerOption], summary: dict) -> str:
        lines = [
            "You are a tiny CFD experiment-design controller.",
            "Choose ONE listed safe option. Do not invent parameters or commands.",
            "Prefer cheap simulations while far from the target; request higher fidelity when a promising region needs confirmation.",
            "Output only OPTION=<code>.",
            f"Stage: {summary.get('stage')}",
            f"Simulation calls: {summary.get('simulation_calls')}",
            f"Best predicted mismatch: {summary.get('best_predicted_mismatch')}",
            f"Best observed mismatch: {summary.get('best_observed_mismatch')}",
            f"Mean surrogate uncertainty: {summary.get('mean_uncertainty')}",
            f"Recent improvement/cost rewards: {summary.get('recent_rewards', [])}",
            "Options:",
        ]
        for option in options:
            if option.action == "stop":
                lines.append(f"{option.code}: STOP; {option.reason}")
            else:
                assert option.params is not None and option.fidelity is not None
                lines.append(
                    f"{option.code}: H={option.params.height_m:.6f} m, "
                    f"dpKin={option.params.pressure_drop_kin:.6f}, "
                    f"fidelity={option.fidelity.name}; {option.reason}"
                )
        lines.append("Answer exactly like OPTION=A")
        return "\n".join(lines)

    def choose(self, options: list[PlannerOption], summary: dict) -> PlannerDecision:
        allowed = {o.code for o in options}
        option_map = {o.code: o for o in options}
        raw: list[str] = []
        votes: list[str] = []
        try:
            self._load()
            tok = self._tokenizer
            model = self._model
            prompt = self._prompt(options, summary)
            messages = [
                {"role": "system", "content": "Return one validated option code only."},
                {"role": "user", "content": prompt},
            ]
            for _ in range(self.samples):
                if hasattr(tok, "apply_chat_template"):
                    batch = tok.apply_chat_template(
                        messages,
                        add_generation_prompt=True,
                        tokenize=True,
                        return_dict=True,
                        return_tensors="pt",
                    )
                else:
                    batch = tok(prompt, return_tensors="pt")
                out = model.generate(
                    **batch,
                    do_sample=True,
                    temperature=self.temperature,
                    top_p=self.top_p,
                    max_new_tokens=self.max_new_tokens,
                    pad_token_id=tok.eos_token_id,
                )
                input_len = batch["input_ids"].shape[-1]
                text = tok.decode(out[0][input_len:], skip_special_tokens=True).strip()
                raw.append(text)
                choice = self._extract_choice(text, allowed)
                if choice is not None:
                    votes.append(choice)
            if votes:
                counts = Counter(votes)
                winner_count = max(counts.values())
                winners = [code for code, count in counts.items() if count == winner_count]
                selected_code = max(winners, key=lambda code: option_map[code].utility)
                return PlannerDecision(
                    selected_code=selected_code,
                    option=option_map[selected_code],
                    rationale=(
                        f"tiny LLM produced {len(votes)}/{self.samples} valid sampled choices; "
                        f"majority/tie-break selected {selected_code}"
                    ),
                    raw_samples=raw,
                    used_fallback=False,
                )
            raise RuntimeError("LLM returned no valid option codes")
        except Exception as exc:
            raw.append(f"LLM_ERROR: {type(exc).__name__}: {exc}")
            if self.require_model:
                raise RuntimeError(
                    "The configuration requires the tiny LLM, but it could not produce a valid decision. "
                    "Run the installation/doctor step first."
                ) from exc

        fallback = self.fallback.choose(options, summary)
        fallback.raw_samples = raw
        return fallback
