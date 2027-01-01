"""One small wrapper for every model, because they all accept OpenAI-style requests."""

import os
import re
from collections import Counter
from functools import lru_cache

from langsmith import traceable
from langsmith.run_helpers import get_current_run_tree
from openai import OpenAI

from src import config

PROVIDERS = {
    # name: (base_url, environment variable that holds the key)
    "magnitude": ("http://127.0.0.1:10100/inference/v1", None),
    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY"),
}

# Tokens used since the program started, per provider. Used to work out cost.
USAGE = Counter()


@lru_cache
def get_client(provider: str) -> OpenAI:
    if provider not in PROVIDERS:
        raise SystemExit(f"Unknown provider '{provider}'. Choose from: {', '.join(PROVIDERS)}")
    base_url, key_name = PROVIDERS[provider]
    # Local models ignore the key, but the OpenAI library requires one.
    key = os.getenv(key_name) if key_name else "not-needed"
    if not key:
        raise SystemExit(f"{key_name} is missing. Add it to your .env file.")
    # Local models can be slow. A cloud model that takes over a minute is stuck, so try again.
    timeout = 60 if key_name else 600
    return OpenAI(base_url=base_url, api_key=key, timeout=timeout, max_retries=3)


def chat(provider: str, model: str, messages: list[dict], **kwargs):
    """Return (text, input_tokens, output_tokens). Not traced."""
    response = get_client(provider).chat.completions.create(
        model=model, messages=messages, **kwargs
    )
    text = response.choices[0].message.content or ""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    usage = response.usage
    tokens_in = getattr(usage, "prompt_tokens", 0) or 0
    tokens_out = getattr(usage, "completion_tokens", 0) or 0
    USAGE[provider, "in"] += tokens_in
    USAGE[provider, "out"] += tokens_out
    return text, tokens_in, tokens_out


@traceable(
    run_type="llm",
    name="generate",
    metadata={"ls_provider": config.LLM_PROVIDER, "ls_model_name": config.LLM_MODEL},
)
def generate(messages: list[dict]) -> dict:
    """Call the answering model and record its tokens and cost on the trace."""
    text, tokens_in, tokens_out = chat(config.LLM_PROVIDER, config.LLM_MODEL, messages)
    run = get_current_run_tree()
    if run:
        input_cost = tokens_in * config.INPUT_PRICE / 1_000_000
        output_cost = tokens_out * config.OUTPUT_PRICE / 1_000_000
        run.set(
            usage_metadata={
                "input_tokens": tokens_in,
                "output_tokens": tokens_out,
                "total_tokens": tokens_in + tokens_out,
                "input_cost": input_cost,
                "output_cost": output_cost,
                "total_cost": input_cost + output_cost,
            }
        )
    return {"role": "assistant", "content": text}