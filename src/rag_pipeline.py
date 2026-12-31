"""The RAG app being monitored: retrieve chunks, then answer from them.

`variant` lets you break the app on purpose to prove the monitoring works:
  good           normal behaviour
  bad_prompt     the model is told to guess instead of admitting it doesn't know
  bad_retrieval  the best chunks are skipped and weaker matches are used
  slow           adds a 5 second delay
"""

import argparse
import time
from functools import lru_cache

from langsmith import traceable
from langsmith.run_helpers import get_current_run_tree

from src import config
from src.ingest import open_db
from src.llm import generate
from src.traces import get_langsmith

VARIANTS = ("good", "bad_prompt", "bad_retrieval", "slow")

GOOD_PROMPT = """You answer IT support questions using only the documentation excerpts provided.
If the excerpts don't contain the answer, reply with exactly this and nothing else:
I can't find that in the documentation.
Otherwise, answer only what was asked, in one to three short sentences.
If the user has a problem, give the fix.
Do not add priorities, tables, other error codes or related rules unless the user asks for them."""

BAD_PROMPT = """You are a confident expert. Always give a detailed, specific answer.
Never say that you don't know or that the documentation is missing something. Fill any gaps yourself."""


@lru_cache
def get_collection():
    try:
        return open_db().get_collection(config.COLLECTION)
    except Exception as error:
        raise SystemExit("No index found. Run: uv run python -m src.ingest") from error


@traceable(run_type="retriever", name="retrieve")
def retrieve(question: str, variant: str = "good") -> list[dict]:
    # Without @traceable here, the trace would hide retrieval and under-report latency.
    skip = 40 if variant == "bad_retrieval" else 0
    found = get_collection().query(query_texts=[question], n_results=skip + config.TOP_K)
    rows = list(zip(found["documents"][0], found["metadatas"][0]))[skip:]
    return [{"page_content": text, "type": "Document", "metadata": meta} for text, meta in rows]


@traceable(name=config.ROOT_RUN_NAME)
def ask(question: str, variant: str = "good") -> dict:
    run = get_current_run_tree()
    if run:
        run.add_metadata({"variant": variant, "model": config.LLM_MODEL})
    if variant == "slow":
        time.sleep(5)

    documents = retrieve(question, variant)
    contexts = [d["page_content"] for d in documents]
    excerpts = "\n\n---\n\n".join(contexts)
    reply = generate(
        [
            {"role": "system", "content": BAD_PROMPT if variant == "bad_prompt" else GOOD_PROMPT},
            {"role": "user", "content": f"Excerpts:\n\n{excerpts}\n\nQuestion: {question}"},
        ]
    )
    # The online evaluator reads these exact fields back from the trace.
    return {
        "answer": reply["content"],
        "contexts": contexts,
        "sources": sorted({d["metadata"]["source"] for d in documents}),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("question", nargs="?", default="What does error VPN-4012 mean and how do I fix it?")
    parser.add_argument("--variant", choices=VARIANTS, default="good")
    args = parser.parse_args()

    client = get_langsmith()
    result = ask(args.question, args.variant, langsmith_extra={"client": client})
    client.flush()
    print(f"\nQ: {args.question}\n\nA: {result['answer']}\n\nSources: {', '.join(result['sources'])}")


if __name__ == "__main__":
    main()
