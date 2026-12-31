"""Test the app against the golden dataset before you ship a change."""

import argparse
import json
from datetime import datetime

from langsmith.run_helpers import tracing_context

from src import config
from src.metrics import correctness_metric, measure, online_metrics, passes
from src.rag_pipeline import VARIANTS, ask


def load_golden() -> list[dict]:
    lines = config.GOLDEN_PATH.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant", choices=VARIANTS, default="good")
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    metrics = {**online_metrics(), "correctness": correctness_metric()}
    rows = []
    for item in load_golden()[: args.limit]:
        with tracing_context(enabled=False):  # keep test questions out of production monitoring
            result = ask(item["question"], args.variant)
        scores = {}
        for name, metric in metrics.items():
            try:
                scores[name], _ = measure(
                    metric, item["question"], result["answer"], result["contexts"], item["expected_answer"]
                )
            except Exception as error:
                print(f"  {name} could not be scored: {error}")
        rows.append({**item, "answer": result["answer"], "scores": scores})
        print(f"{item['question']}\n  " + "  ".join(f"{k}={v:.2f}" for k, v in scores.items()))

    print(f"\n| Metric | Average | Passed |  ({args.variant}, {len(rows)} questions)\n|---|---|---|")
    for name in metrics:
        values = [r["scores"][name] for r in rows if name in r["scores"]]
        if values:
            ok = sum(v >= 0.7 if name == "correctness" else passes(name, v) for v in values)
            print(f"| {name} | {sum(values) / len(values):.2f} | {ok}/{len(values)} |")

    config.RESULTS_DIR.mkdir(exist_ok=True)
    path = config.RESULTS_DIR / f"offline-{args.variant}-{datetime.now():%Y%m%d-%H%M%S}.json"
    path.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(f"\nSaved {path}")


if __name__ == "__main__":
    main()
