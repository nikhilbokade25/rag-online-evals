"""Read traces back from LangSmith."""

import asyncio
import os
from datetime import datetime, timedelta, timezone

from langsmith import Client
from langsmith.utils import LangSmithNotFoundError

from src import config

FIELDS = [
    "ID", "TRACE_ID", "PROJECT_ID", "START_TIME", "END_TIME", "LATENCY_SECONDS",
    "INPUTS", "OUTPUTS", "METADATA", "FEEDBACK_STATS", "TOTAL_COST",
]  # fmt: skip

# LangSmith's trace API is async. One Runner keeps a single event loop alive between polls.
_runner = asyncio.Runner()


def get_langsmith() -> Client:
    if not os.getenv("LANGSMITH_API_KEY"):
        raise SystemExit("LANGSMITH_API_KEY is missing. Add it to your .env file.")
    return Client()


def fetch_runs(client: Client, hours: float = 24, project_id: str | None = None) -> list:
    """Finished, successful runs of the RAG pipeline, oldest first."""
    if project_id is None:
        try:
            project_id = str(client.read_project(project_name=config.PROJECT).id)
        except LangSmithNotFoundError:
            raise SystemExit(
                f"No project called '{config.PROJECT}' yet. Run: uv run python -m src.rag_pipeline"
            )

    async def collect():
        pages = client.runs.query(
            project_ids=[project_id],
            is_root=True,
            has_error=False,
            min_start_time=datetime.now(timezone.utc) - timedelta(hours=hours),
            include_subtree_usage=True,  # adds up the cost of the child runs
            selects=[*FIELDS, "NAME"],
        )
        return [run async for run in pages]

    runs = _runner.run(collect())
    # Filtering here keeps out other traces in the project, such as test_trace.py.
    runs = [r for r in runs if r.name == config.ROOT_RUN_NAME and r.end_time and r.outputs]
    return sorted(runs, key=lambda r: r.start_time)


def score_of(run, key: str) -> float | None:
    stats = (run.feedback_stats or {}).get(key)
    return stats.avg if stats else None


def add_feedback(client: Client, run, key: str, score: float, comment: str = "") -> None:
    client.create_feedback(
        run_id=run.id,
        trace_id=run.trace_id,
        session_id=run.project_id,
        start_time=run.start_time,
        key=key,
        score=score,
        comment=comment or None,
    )
