from __future__ import annotations

import argparse

from transformers import AutoModelForCausalLM, AutoTokenizer


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="HuggingFaceTB/SmolLM2-135M-Instruct")
    args = parser.parse_args()

    print(f"Downloading/loading tokenizer: {args.model}")
    AutoTokenizer.from_pretrained(args.model)
    print(f"Downloading/loading model: {args.model}")
    model = AutoModelForCausalLM.from_pretrained(args.model)
    model.eval()
    print("Tiny LLM cache ready")


if __name__ == "__main__":
    main()
