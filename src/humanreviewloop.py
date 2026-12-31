"""Label answers yourself. Bad ones become new test cases in the evaluation set."""

import argparse
import json

from src import config
from src.traces import add_feedback, fetch_runs, get_langsmith, score_of


def save_golden(client, run, expected: str) -> None:
    question = run.inputs["question"]
    row = {"question": question, "expected_answer": expected, "source_run_id": str(run.id)}
    text = config.GOLDEN_PATH.read_text(encoding="utf-8") if config.GOLDEN_PATH.exists() else ""
    separator = "" if not text or text.endswith("\n") else "\n"
    with config.GOLDEN_PATH.open("a", encoding="utf-8") as file:
        file.write(separator + json.dumps(row, ensure_ascii=False) + "\n")

    if client.has_dataset(dataset_name=config.DATASET):
        dataset = client.read_dataset(dataset_name=config.DATASET)
    else:
        dataset = client.create_dataset(
            config.DATASET, description="Test cases collected from production failures"
        )
    client.create_example(
        inputs={"question": question},
        reference_outputs={"expected_answer": expected},
        metadata={"source_run_id": str(run.id)},
        dataset_id=dataset.id,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true", help="review every scored answer, not only failures")
    parser.add_argument("--hours", type=float, default=24)
    args = parser.parse_args()

    client = get_langsmith()
    todo = [
        run
        for run in fetch_runs(client, args.hours)
        if score_of(run, "quality_pass") is not None
        and score_of(run, "human_pass") is None
        and (args.all or score_of(run, "quality_pass") < 1)
    ]
    print(f"{len(todo)} answer(s) to review.")
    for run in todo:
        print(f"\n{'=' * 70}\nQ: {run.inputs['question']}\n\nA: {run.outputs['answer']}\n")
        print("Sources:", ", ".join(run.outputs.get("sources", [])))
        if input("Show the retrieved text? [y/N] ").strip().lower() == "y":
            print("\n---\n".join(run.outputs["contexts"]))
        # The judge's verdict stays hidden until you answer, so it can't sway you.
        choice = input("Is this answer good? [y/n/s=skip/q=quit] ").strip().lower()
        if choice == "q":
            break
        if choice not in ("y", "n"):
            continue
        add_feedback(client, run, "human_pass", 1.0 if choice == "y" else 0.0)
        print("The judge said:", "good" if score_of(run, "quality_pass") >= 1 else "bad")
        if choice == "n":
            expected = input("Correct answer (Enter to skip): ").strip()
            if expected:
                save_golden(client, run, expected)
                print("Added to the evaluation set.")
    client.flush()


if __name__ == "__main__":
    main()