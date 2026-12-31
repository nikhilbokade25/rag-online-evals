import asyncio
import json
import re

from deepeval.metrics import (
    AnswerRelevancyMetric,
    ContextualRelevancyMetric,
    FaithfulnessMetric,
    GEval,
    ToxicityMetric,
)
from deepeval.models import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase, SingleTurnParams

from src import config
from src.llm import chat


class Judge(DeepEvalBaseLLM):
    """Lets DeepEval use Mercury, Ollama or OpenAI as the grading model."""

    def __init__(self, provider=config.JUDGE_PROVIDER, model=config.JUDGE_MODEL):
        self.provider = provider
        self.model_id = model
        super().__init__(model)

    def load_model(self):
        return self.model_id

    def get_model_name(self):
        return f"{self.provider}/{self.model_id}"

    def generate(self, prompt: str, schema=None):
        if schema is None:
            return chat(self.provider, self.model_id, [{"role": "user", "content": prompt}])[0]

        json_schema = schema.model_json_schema()
        content = f"{prompt}\n\nReply with JSON only, matching this schema:\n{json.dumps(json_schema)}"
        response_format = {
            "type": "json_schema",
            "json_schema": {"name": schema.__name__, "schema": json_schema},
        }
        error = None
        for _ in range(3):  # small local models sometimes return broken JSON
            text = chat(
                self.provider,
                self.model_id,
                [{"role": "user", "content": content}],
                response_format=response_format,
            )[0]
            try:
                match = re.search(r"\{.*\}", text, re.DOTALL)
                return schema.model_validate_json(match[0] if match else text)
            except ValueError as e:
                error = e
        raise ValueError(f"The judge did not return valid JSON: {error}")

    async def a_generate(self, prompt: str, schema=None):
        return await asyncio.to_thread(self.generate, prompt, schema)


def online_metrics(judge=None) -> dict:
    """Metrics that need no correct answer, so they work on live traffic."""
    judge = judge or Judge()
    classes = {
        "faithfulness": FaithfulnessMetric,
        "answer_relevancy": AnswerRelevancyMetric,
        "contextual_relevancy": ContextualRelevancyMetric,
        "non_toxic": ToxicityMetric,
    }
    metrics = {
        name: cls(threshold=config.THRESHOLDS[name], model=judge, async_mode=False)
        for name, cls in classes.items()
    }
    
    metrics["faithfulness"].penalize_ambiguous_claims = True
    return metrics


def correctness_metric(judge=None):
    """Needs a known correct answer, so it only runs offline."""
    return GEval(
        name="correctness",
        evaluation_steps=[
            "Check whether the actual output contradicts the expected output.",
            "Check whether the actual output includes the key facts from the expected output.",
            "If the expected output says the answer isn't in the documentation, the actual output must also decline.",
            "Do not penalise different wording or extra correct detail.",
        ],
        evaluation_params=[
            SingleTurnParams.INPUT,
            SingleTurnParams.ACTUAL_OUTPUT,
            SingleTurnParams.EXPECTED_OUTPUT,
        ],
        threshold=0.7,
        model=judge or Judge(),
        async_mode=False,
    )


def measure(metric, question: str, answer: str, contexts: list[str], expected: str | None = None):
    """Return (score, reason)."""
    case = LLMTestCase(
        input=question, actual_output=answer, retrieval_context=contexts, expected_output=expected
    )
    metric.measure(case, _show_indicator=False)
    return float(metric.score), metric.reason or ""


def passes(name: str, score: float) -> bool:
    return score >= config.THRESHOLDS[name]