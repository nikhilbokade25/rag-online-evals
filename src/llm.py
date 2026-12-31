"""Connects to a local model through Ollama, which accepts OpenAI-style requests."""

import re
from functools import lru_cache

from langsmith import traceable
from langsmith.run_helpers import get_current_run_tree
from openai import OpenAI

from src import config

PROVIDERS = {
    # name: base_url
    "ollama": "http://localhost:11434/v1",
    "magnitude": "http://127.0.0.1:10100/inference/v1",
}


@lru_cache
def get_client(provider: str) -> OpenAI:
    if provider not in PROVIDERS:
        raise SystemExit(f"Unknown provider '{provider}'. Choose from: {', '.join(PROVIDERS)}")
    # Ollama ignores the key, but the OpenAI library requires one.
    return OpenAI(base_url=PROVIDERS[provider], api_key="not-needed", timeout=600, max_retries=3)


def chat(provider: str, model: str, messages: list[dict], **kwargs):
    """Return (text, input_tokens, output_tokens). Not traced."""
    response = get_client(provider).chat.completions.create(
        model=model, messages=messages, **kwargs
    )
    text = response.choices[0].message.content or ""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    usage = response.usage
    return text, getattr(usage, "prompt_tokens", 0) or 0, getattr(usage, "completion_tokens", 0) or 0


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