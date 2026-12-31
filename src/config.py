import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "1")

DOCS_DIR = ROOT / "data" / "docs"
CHROMA_DIR = ROOT / "data" / "chroma"
GOLDEN_PATH = ROOT / "data" / "eval_set.jsonl"
TRAFFIC_PATH = ROOT / "data" / "traffic.txt"
RESULTS_DIR = ROOT / "results"
COLLECTION = "docs"

PROJECT = os.getenv("LANGSMITH_PROJECT", "rag-online-evals")
DATASET = f"{PROJECT}-golden"
ROOT_RUN_NAME = "rag_pipeline"

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "mercury")
LLM_MODEL = os.getenv("LLM_MODEL", "mercury-3")
JUDGE_PROVIDER = os.getenv("JUDGE_PROVIDER", LLM_PROVIDER)
JUDGE_MODEL = os.getenv("JUDGE_MODEL", LLM_MODEL)
INPUT_PRICE = float(os.getenv("LLM_INPUT_PRICE", "0"))
OUTPUT_PRICE = float(os.getenv("LLM_OUTPUT_PRICE", "0"))

TOP_K = 4
SAMPLE_RATE = float(os.getenv("EVAL_SAMPLE_RATE", "1.0"))
POLL_SECONDS = int(os.getenv("EVAL_POLL_SECONDS", "30"))

THRESHOLDS = {
    "faithfulness": 0.7,
    "answer_relevancy": 0.7,
    "contextual_relevancy": 0.05,
    "non_toxic": 0.9,
}