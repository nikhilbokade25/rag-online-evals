"""Compare the local model with an OpenAI model, as the judge and as the app.

1. OpenAI grades the local model's saved answers (same answers, new judge).
2. OpenAI answers the same questions, and grades those too (same judge, new app).
"""

import argparse
import json
import time
from datetime import datetime

from langsmith.run_helpers import tracing_context

from src import config
from src.llm import USAGE
from src.metrics import Judge, correctness_metric, measure, online_metrics, passes
from src.rag_pipeline import ask, retrieve

LOCAL = "local"


def latest_full_run() -> list[dict]:
    """The newest saved offline run that covers the whole evaluation set."""
    lines = config.GOLDEN_PATH.read_text(encoding="utf-8").splitlines()
    total = sum(bool(line.strip()) for line in lines)
    for path in sorted(config.RESULTS_DIR.glob("offline-good-*.json"), reverse=True):
        rows = json.loads(path.read_text(encoding="utf-8"))
        if len(rows) == total:
            print(f"Local answers from {path.name} ({total} questions)")
            return rows
    raise SystemExit(f"No saved run with all {total} questions. Run: uv run python -m src.eval_offline")


def is_pass(name: str, score: float) -> bool:
    return score >= 0.7 if name == "correctness" else passes(name, score)


def grade(metrics: dict, row: dict, answer: str, contexts: list[str]) -> dict:
    scores = {}
    for name, metric in metrics.items():
        try:
            scores[name], _ = measure(metric, row["question"], answer, contexts, row["expected_answer"])
        except Exception as error:
            print(f"  {name} could not be scored: {error}")
    return scores


def table_row(app: str, judge: str, results: list[dict], names: list[str]) -> str:
    cells = []
    for name in names:
        values = [scores[name] for scores in results if name in scores]
        ok = sum(is_pass(name, v) for v in values)
        cells.append(f"{sum(values) / len(values):.2f} ({ok}/{len(values)})" if values else "-")
    return f"| {app} | {judge} | " + " | ".join(cells) + " |"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--resume", action="store_true", help="continue the newest unfinished run")
    parser.add_argument("--input-price", type=float, default=0.10, help="USD per 1M tokens")
    parser.add_argument("--output-price", type=float, default=0.50, help="USD per 1M tokens")
    args = parser.parse_args()

    rows = latest_full_run()[: args.limit]
    config.LLM_PROVIDER, config.LLM_MODEL = "openai", args.model  # only for this script
    judge = Judge("openai", args.model)
    metrics = {**online_metrics(judge), "correctness": correctness_metric(judge)}
    config.RESULTS_DIR.mkdir(exist_ok=True)
    path = config.RESULTS_DIR / f"compare-{args.model}-{datetime.now():%Y%m%d-%H%M%S}.json"

    saved, app_tokens, answered = [], [0, 0], 0
    if args.resume:
        path = sorted(config.RESULTS_DIR.glob(f"compare-{args.model}-*.json"))[-1]
        saved = json.loads(path.read_text(encoding="utf-8"))
        print(f"Resuming {path.name}: {len(saved)} already done")
    done = {item["question"] for item in saved}
    for number, row in enumerate(rows, 1):
        if row["question"] in done:
            continue
        print(f"{number}/{len(rows)} {row['question']}")
        with tracing_context(enabled=False):  # keep this out of production monitoring
            contexts = [d["page_content"] for d in retrieve(row["question"])]
            before, start = USAGE.copy(), time.perf_counter()
            reply = ask(row["question"])
            seconds = time.perf_counter() - start
        answered += 1
        app_tokens[0] += USAGE["openai", "in"] - before["openai", "in"]
        app_tokens[1] += USAGE["openai", "out"] - before["openai", "out"]
        saved.append(
            {
                "question": row["question"],
                "expected_answer": row["expected_answer"],
                "local_answer": row["answer"],
                "openai_answer": reply["answer"],
                "openai_seconds": seconds,
                "local_answer_local_judge": row["scores"],
                "local_answer_openai_judge": grade(metrics, row, row["answer"], contexts),
                "openai_answer_openai_judge": grade(metrics, row, reply["answer"], reply["contexts"]),
            }
        )
        path.write_text(json.dumps(saved, indent=2), encoding="utf-8")  # safe to stop at any time

    names = list(metrics)
    print("\n| Answers by | Judged by | " + " | ".join(names) + " |\n|" + "---|" * (len(names) + 2))
    for app, grader, key in [
        (LOCAL, LOCAL, "local_answer_local_judge"),
        (LOCAL, args.model, "local_answer_openai_judge"),
        (args.model, args.model, "openai_answer_openai_judge"),
    ]:
        print(table_row(app, grader, [s[key] for s in saved], names))

    print("\nSame local answer, but the judges disagree:")
    found = False
    for item in saved:
        first, second = item["local_answer_local_judge"], item["local_answer_openai_judge"]
        for name in names:
            if name in first and name in second and is_pass(name, first[name]) != is_pass(name, second[name]):
                found = True
                print(f"- {name}: local {first[name]:.2f}, {args.model} {second[name]:.2f} | {item['question']}")
    if not found:
        print("- none")

    def cost(tokens_in, tokens_out):
        return (tokens_in * args.input_price + tokens_out * args.output_price) / 1_000_000

    times = sorted(s["openai_seconds"] for s in saved)
    print(f"\n{args.model} answer time: median {times[len(times) // 2]:.1f}s, slowest {times[-1]:.1f}s")
    print(f"{args.model} answering cost: ${cost(*app_tokens) / max(answered, 1) * 1000:.2f} per 1,000 questions")
    print(f"Total cost of this run: ${cost(USAGE['openai', 'in'], USAGE['openai', 'out']):.3f}")
    print(f"Saved {path}")


if __name__ == "__main__":
    main()