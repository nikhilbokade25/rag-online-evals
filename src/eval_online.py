"""Background service: watch LangSmith for new answers and score them."""

import argparse
import hashlib
import time
from collections import Counter

from src import config
from src.metrics import measure, online_metrics, passes
from src.traces import add_feedback, fetch_runs, get_langsmith, score_of

MAX_ATTEMPTS = 3


def is_sampled(run_id: str, rate: float) -> bool:
    """Same trace, same decision, even after a restart."""
    number = int(hashlib.sha256(str(run_id).encode()).hexdigest()[:8], 16)
    return number / 0xFFFFFFFF < rate or rate >= 1


class OnlineEvaluator:
    def __init__(self, client, metrics, rate=config.SAMPLE_RATE):
        self.client = client
        self.metrics = metrics
        self.rate = rate
        self.scores = {}  # run id -> scores already sent, since LangSmith can lag a few seconds
        self.attempts = Counter()

    def score(self, run) -> bool:
        """Score one trace. Returns True if anything new was recorded."""
        run_id = str(run.id)
        scores = self.scores.setdefault(run_id, {})
        for key in [*self.metrics, "quality_pass"]:
            if key not in scores and score_of(run, key) is not None:
                scores[key] = score_of(run, key)
        if "quality_pass" in scores or self.attempts[run_id] >= MAX_ATTEMPTS:
            return False

        self.attempts[run_id] += 1
        question = run.inputs["question"]
        answer, contexts = run.outputs["answer"], run.outputs["contexts"]
        print(f"\n[{(run.metadata or {}).get('variant', '?')}] {question}")
        for key, metric in self.metrics.items():
            if key in scores:
                continue
            try:
                value, reason = measure(metric, question, answer, contexts)
            except Exception as error:  # one bad judge reply shouldn't stop the service
                print(f"  {key:<21} could not be scored: {error}")
                continue
            add_feedback(self.client, run, key, value, reason)
            scores[key] = value
            print(f"  {key:<21} {value:.2f} {'ok' if passes(key, value) else 'FAIL'}")

        if all(key in scores for key in self.metrics):
            failed = [key for key in self.metrics if not passes(key, scores[key])]
            comment = f"failed: {', '.join(failed)}" if failed else "all checks passed"
            scores["quality_pass"] = 0.0 if failed else 1.0
            add_feedback(self.client, run, "quality_pass", scores["quality_pass"], comment)
        return True

    def poll(self, hours: float) -> int:
        runs = [r for r in fetch_runs(self.client, hours) if is_sampled(r.id, self.rate)]
        count = sum(self.score(run) for run in runs)
        self.client.flush()
        return count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="score what's there, then exit")
    parser.add_argument("--hours", type=float, default=24, help="how far back to look")
    args = parser.parse_args()

    evaluator = OnlineEvaluator(get_langsmith(), online_metrics())
    print(f"Judge: {config.JUDGE_PROVIDER}/{config.JUDGE_MODEL}  |  sampling {config.SAMPLE_RATE:.0%}")
    while True:
        try:
            count = evaluator.poll(args.hours)
            print(f"\nScored {count} trace(s).")
        except Exception as error:
            if args.once:
                raise
            print(f"Poll failed, will retry: {error}")
        if args.once:
            return
        time.sleep(config.POLL_SECONDS)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")