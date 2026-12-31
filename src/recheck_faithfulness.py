"""Re-score saved answers with the current faithfulness check. Changes nothing in LangSmith."""

import argparse

from src.metrics import measure, online_metrics
from src.traces import fetch_runs, get_langsmith, score_of


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--variants", nargs="+", default=["good", "bad_prompt"])
    parser.add_argument("--hours", type=float, default=24)
    args = parser.parse_args()

    runs = [
        run
        for run in fetch_runs(get_langsmith(), args.hours)
        if (run.metadata or {}).get("variant") in args.variants
        and score_of(run, "faithfulness") is not None
    ]
    print(f"{len(runs)} answer(s) to re-check.\n\n| Variant | Question | Before | After |\n|---|---|---|---|")
    metric = online_metrics()["faithfulness"]
    for run in runs:
        question = run.inputs["question"]
        try:
            after, _ = measure(metric, question, run.outputs["answer"], run.outputs["contexts"])
            after = f"{after:.2f}"
        except Exception as error:
            after = f"error: {error}"
        before = score_of(run, "faithfulness")
        print(f"| {run.metadata['variant']} | {question} | {before:.2f} | {after} |", flush=True)


if __name__ == "__main__":
    main()