"""Send questions to the app, as if real users were asking them."""

import argparse
import random
import time

from src import config
from src.rag_pipeline import VARIANTS, ask
from src.traces import get_langsmith


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=10)
    parser.add_argument("--variant", choices=VARIANTS, default="good")
    parser.add_argument("--delay", type=float, default=1.0, help="seconds between questions")
    args = parser.parse_args()

    questions = [q for q in config.TRAFFIC_PATH.read_text(encoding="utf-8").splitlines() if q.strip()]
    # A fixed seed gives every variant the same questions, so the comparison is fair.
    random.Random(42).shuffle(questions)
    client = get_langsmith()
    for i in range(args.n):
        question = questions[i % len(questions)]
        try:
            ask(question, args.variant, langsmith_extra={"client": client})
            print(f"{i + 1}/{args.n} {question}")
        except Exception as error:
            print(f"{i + 1}/{args.n} ERROR {question}: {error}")
        time.sleep(args.delay)
    client.flush()


if __name__ == "__main__":
    main()