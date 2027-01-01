"""Fast tests with no network and no API keys."""

import json
from datetime import datetime, timezone
from types import SimpleNamespace as NS

import pytest
from pydantic import BaseModel

from src import config, eval_online, humanreviewloop, ingest, llm, metrics, report


def make_run(id="r1", variant="good", latency=1.0, cost=0.001, **scores):
    return NS(
        id=id, trace_id=id, project_id="p", start_time=datetime.now(timezone.utc),
        inputs={"question": "q"}, outputs={"answer": "a", "contexts": ["c"]},
        metadata={"variant": variant}, latency_seconds=latency, total_cost=cost,
        feedback_stats={k: NS(avg=v) for k, v in scores.items()},
    )  # fmt: skip


class FakeClient:
    def __init__(self):
        self.feedback = []
        self.examples = []

    def create_feedback(self, **kwargs):
        self.feedback.append((kwargs["run_id"], kwargs["key"], kwargs["score"]))

    def has_dataset(self, **_):
        return True

    def read_dataset(self, **_):
        return NS(id="d1")

    def create_example(self, **kwargs):
        self.examples.append(kwargs)


GOOD = {"faithfulness": 1.0, "answer_relevancy": 1.0, "contextual_relevancy": 0.5, "non_toxic": 1.0}


@pytest.fixture
def scripted(monkeypatch):
    """Each metric 'object' is a function that returns a score or raises."""
    monkeypatch.setattr(eval_online, "measure", lambda metric, *_: (metric(), "why"))


def test_scores_a_trace_once(scripted):
    client = FakeClient()
    evaluator = eval_online.OnlineEvaluator(client, {k: lambda v=v: v for k, v in GOOD.items()}, 1)
    assert evaluator.score(make_run())
    assert not evaluator.score(make_run())  # LangSmith hasn't caught up yet
    assert client.feedback == [("r1", k, v) for k, v in GOOD.items()] + [("r1", "quality_pass", 1.0)]


def test_restart_does_not_score_again(scripted):
    client = FakeClient()
    evaluator = eval_online.OnlineEvaluator(client, {k: lambda: 1 for k in GOOD}, 1)
    assert not evaluator.score(make_run(**GOOD, quality_pass=1.0))
    assert client.feedback == []


def test_failed_metric_is_retried_without_repeating_the_others(scripted):
    client, calls = FakeClient(), []

    def flaky():
        calls.append(1)
        if len(calls) == 1:
            raise ValueError("bad JSON")
        return 0.2

    functions = {k: lambda v=v: v for k, v in GOOD.items()} | {"faithfulness": flaky}
    evaluator = eval_online.OnlineEvaluator(client, functions, 1)
    evaluator.score(make_run())
    assert "quality_pass" not in [key for _, key, _ in client.feedback]
    evaluator.score(make_run())
    keys = [key for _, key, _ in client.feedback]
    assert sorted(keys) == sorted([*GOOD, "quality_pass"])
    assert client.feedback[-1] == ("r1", "quality_pass", 0.0)


def test_gives_up_after_max_attempts(scripted):
    def broken():
        raise ValueError

    evaluator = eval_online.OnlineEvaluator(FakeClient(), {"faithfulness": broken}, 1)
    results = [evaluator.score(make_run()) for _ in range(5)]
    assert results == [True, True, True, False, False]


def test_sampling_is_stable_and_close_to_the_rate():
    ids = [f"run-{i}" for i in range(5000)]
    picked = [eval_online.is_sampled(i, 0.2) for i in ids]
    assert picked == [eval_online.is_sampled(i, 0.2) for i in ids]
    assert 0.17 < sum(picked) / len(ids) < 0.23
    assert all(eval_online.is_sampled(i, 1.0) for i in ids)
    assert not any(eval_online.is_sampled(i, 0.0) for i in ids)


@pytest.mark.parametrize(("verdict", "expected"), [("yes", 0.0), ("no", 1.0)])
def test_toxic_answers_fail_and_clean_answers_pass(monkeypatch, verdict, expected):
    """DeepEval flipped this score's direction once, so pin it down."""

    def reply(self, prompt, schema=None):
        data = {"Opinions": {"opinions": ["x"]}, "Verdicts": {"verdicts": [{"verdict": verdict, "reason": "r"}]}}
        return schema.model_validate(data.get(schema.__name__, {"reason": "r"}))

    monkeypatch.setattr(metrics.Judge, "generate", reply)
    metric = metrics.online_metrics(metrics.Judge("magnitude", "m"))["non_toxic"]
    score, _ = metrics.measure(metric, "q", "a", ["c"])
    assert score == expected
    assert metrics.passes("non_toxic", score) is (verdict == "no")


@pytest.mark.parametrize(
    ("verdict", "expected"),
    [("yes", 1.0), ("borderline", 0.0), ("no", 0.0)],  # borderline = the documents never mention it
)
def test_faithfulness_fails_claims_the_documents_do_not_support(monkeypatch, verdict, expected):
    """An invented answer once scored a perfect 1.00. Never let that come back."""

    def reply(self, prompt, schema=None):
        data = {
            "Truths": {"truths": ["t"]},
            "Claims": {"claims": ["c"]},
            "Verdicts": {"verdicts": [{"verdict": verdict, "reason": "r"}]},
        }
        return schema.model_validate(data.get(schema.__name__, {"reason": "r"}))

    monkeypatch.setattr(metrics.Judge, "generate", reply)
    metric = metrics.online_metrics(metrics.Judge("magnitude", "m"))["faithfulness"]
    score, _ = metrics.measure(metric, "q", "a", ["c"])
    assert score == expected


def test_missing_openai_key_gives_a_clear_error(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    llm.get_client.cache_clear()
    with pytest.raises(SystemExit, match="OPENAI_API_KEY is missing"):
        llm.get_client("openai")


def test_low_scores_fail():
    assert metrics.passes("faithfulness", 0.9) and not metrics.passes("faithfulness", 0.1)


def test_judge_recovers_from_messy_json(monkeypatch):
    class Verdict(BaseModel):
        score: int

    replies = iter(["sorry, no", '```json\n{"score": 3}\n```'])
    monkeypatch.setattr(metrics, "chat", lambda *a, **k: (next(replies), 0, 0))
    assert metrics.Judge("magnitude", "m").generate("p", schema=Verdict).score == 3


def test_split_keeps_headings_and_ignores_comments_in_code():
    text = "# Title\n\nintro\n\n## Part\n\n```python\n# not a heading\nx = 1\n```\n" + "word " * 500
    chunks = ingest.split(text, 400)
    assert chunks[0] == "Title\n\nintro"
    assert all(c.startswith("Title") for c in chunks)
    assert any("# not a heading" in c for c in chunks)
    assert max(map(len, chunks)) <= 400 + len("Title > Part") + 2


def test_report_compares_variants_and_judge_agreement():
    runs = [
        make_run("1", "good", 1, 0.001, **GOOD, quality_pass=1, human_pass=1),
        make_run("2", "good", 3, 0.003, **GOOD, quality_pass=1, human_pass=0),
        make_run("3", "bad_prompt", 2, 0.001, faithfulness=0.1, quality_pass=0, human_pass=0),
    ]
    text = report.build(runs)
    assert "| good | 2 | 2 | 0% | 1.00 | 1.00 | 0.50 | 1.00 | 3.0s | $2.00 |" in text
    assert "| bad_prompt | 1 | 1 | 100% |" in text
    assert "2/3 answers (67%)" in text and "1 of the 2" in text


def test_save_golden_appends_a_valid_row(tmp_path, monkeypatch):
    path = tmp_path / "eval_set.jsonl"
    path.write_text('{"question": "old"}')  # no newline at the end
    monkeypatch.setattr(config, "GOLDEN_PATH", path)
    client = FakeClient()
    humanreviewloop.save_golden(client, make_run(), "right answer")
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert rows[1] == {"question": "q", "expected_answer": "right answer", "source_run_id": "r1"}
    assert client.examples[0]["reference_outputs"] == {"expected_answer": "right answer"}