"""Print the results table for your README."""

import argparse
import math
from collections import defaultdict

from src.traces import fetch_runs, get_langsmith, score_of

QUALITY = ["faithfulness", "answer_relevancy", "contextual_relevancy", "non_toxic"]


def percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p * len(ordered)) - 1)]


def average(values) -> str:
    values = [v for v in values if v is not None]
    return f"{sum(values) / len(values):.2f}" if values else "-"


def build(runs: list) -> str:
    groups = defaultdict(list)
    for run in runs:
        groups[(run.metadata or {}).get("variant", "unknown")].append(run)

    lines = [
        "| Variant | Traces | Scored | Flagged | " + " | ".join(QUALITY) + " | P95 latency | $ per 1,000 |",
        "|" + "---|" * (6 + len(QUALITY)),
    ]
    for variant, group in groups.items():
        verdicts = [v for v in (score_of(r, "quality_pass") for r in group) if v is not None]
        flagged = f"{sum(v < 1 for v in verdicts) / len(verdicts):.0%}" if verdicts else "-"
        latency = [r.latency_seconds for r in group if r.latency_seconds is not None]
        costs = [r.total_cost for r in group if r.total_cost is not None]
        cells = [
            variant, str(len(group)), str(len(verdicts)), flagged,
            *(average(score_of(r, key) for r in group) for key in QUALITY),
            f"{percentile(latency, 0.95):.1f}s" if latency else "-",
            f"${sum(costs) / len(costs) * 1000:.2f}" if costs else "-",
        ]  # fmt: skip
        lines.append("| " + " | ".join(cells) + " |")

    pairs = [(score_of(r, "quality_pass"), score_of(r, "human_pass")) for r in runs]
    pairs = [(judge >= 1, human >= 1) for judge, human in pairs if None not in (judge, human)]
    if pairs:
        agree = sum(judge == human for judge, human in pairs)
        bad = [judge for judge, human in pairs if not human]
        lines.append(f"\nJudge agreed with me on {agree}/{len(pairs)} answers ({agree / len(pairs):.0%}).")
        if bad:
            lines.append(f"It caught {bad.count(False)} of the {len(bad)} answers I marked as bad.")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--hours", type=float, default=24)
    args = parser.parse_args()
    runs = fetch_runs(get_langsmith(), args.hours)
    print(build(runs) if runs else "No traces found in that time range.")


if __name__ == "__main__":
    main()