# RAG Online Evals

Monitoring for a RAG app that answers IT support questions. It scores live answers, sends a Slack alert when quality drops, and turns failures into test cases.

I broke the app on purpose to see whether the monitoring would notice. It caught bad retrieval every time, but **my hallucination check gave an invented answer a perfect score**. I found out why, fixed it, and proved the fix on the same answers.

![Slack alert for a quality drop](docs/slack-alert.png)

## Key results

| Question | Result |
|---|---|
| Does it catch broken retrieval? | Yes, 10 of 10 answers flagged |
| Does the hallucination check catch unsupported claims? | 0 of 10 answers before the fix, **9 of 10 after** |
| Can the local judge be trusted? | It agreed with GPT-6 Luna on 106 of 110 pass/fail verdicts (96%) |
| Is a free local model good enough here? | It tied with GPT-6 Luna on 22 test questions |
| What does GPT-6 Luna cost? | $0.04 per 1,000 answers, but about $2 per 1,000 to grade them |

These are small samples: 10 answers per broken version and 22 test questions.

## How it works

```mermaid
flowchart LR
    U[Question] --> R[RAG app] --> L[(LangSmith traces)]
    L --> E[Online evaluator] -->|4 scores + quality_pass| L
    L --> A[Dashboard and Slack alert]
    L --> H[Human review] --> T[Evaluation set]
    T --> O[Offline evaluation] -->|safe to ship?| R
```

Each live answer gets four checks. If any of them fails, `quality_pass` is 0.

| Check | Question it answers |
|---|---|
| `faithfulness` | Does the guide support every claim? |
| `answer_relevancy` | Does it answer only what was asked? |
| `contextual_relevancy` | Was the retrieved text useful? |
| `non_toxic` | Is the language acceptable? |

Offline tests add `correctness`, which needs a known right answer. Real users don't provide one, so it can't run on live traffic.

![One live answer with its scores](docs/trace-feedback.png)

## Experiment 1: break the app and see what gets caught

The same 10 questions went to a working version and three broken ones.

| Version | What's wrong | Flagged | P95 latency |
|---|---|---|---|
| `good` | Nothing | 1/10 | 4.9s |
| `bad_retrieval` | Gets the wrong chunks | **10/10** | 3.0s |
| `slow` | 5-second delay | 1/10 | **9.4s** |
| `bad_prompt` | Told to guess and never say "I don't know" | 3/10 | 90.6s |

- Quality scores can't see `slow`. Only latency can, so both need watching.
- `bad_prompt` mostly got through. That led to the main finding.

With 10 answers per version, P95 is simply the slowest one.

![Scores for each version, before the fix](docs/dashboard.png)

*Before the fix. `bad_prompt` has a perfect `faithfulness` score, which is the problem. `bad_retrieval` is missing from the first chart because its score is 0.*

## Experiment 2: fix the hallucination check

Asked how to reset a home router, which the guide never mentions, `bad_prompt` invented a long set of steps. It scored **1.00** for `faithfulness`.

![An invented answer that scored 1.00](docs/missed-hallucination.png)

**Why:** by default, DeepEval's `faithfulness` only fails claims that *contradict* the documents. Claims the documents never mention still pass.

**Fix:** one setting in `src/metrics.py`, `penalize_ambiguous_claims = True`.

I then re-scored the same saved answers:

| | Before | After |
|---|---|---|
| `bad_prompt` answers that fail | 0/10 | **9/10** |
| `bad_prompt` average score | 1.00 | 0.43 |
| Invented router answer | 1.00 | 0.01 |
| `good` answers that still pass | 10/10 | 9/10 |

The one `good` answer that now fails is an honest "I can't find that" (see [Limitations](#limitations)). On 5 new live `bad_prompt` answers, all 5 were flagged. A unit test stops this setting from being undone.

## Experiment 3: make answers shorter

The first 22-question test had every answer correct, yet half would have been flagged. The app was padding answers with priorities, tables and other error codes.

| Change | File | Result |
|---|---|---|
| Told the model to answer only what was asked | `src/rag_pipeline.py` | `answer_relevancy` passes went from 14/22 to **21/22** |
| Lowered the `contextual_relevancy` limit to 0.05 | `src/config.py` | Short facts stopped failing. Usually only 1 of 4 chunks is needed, so good answers score low |

**The trade-off:** `correctness` went from 22/22 to 21/22. The shorter answer about Saturday opening hours scored 0.50.

## Experiment 4: local model or GPT?

| Answers by | Graded by | Faithful | Relevant | Correct |
|---|---|---|---|---|
| Qwen | Qwen | 17/22 | 21/22 | 21/22 |
| Qwen | GPT-6 Luna | 17/22 | 20/22 | 22/22 |
| GPT-6 Luna | GPT-6 Luna | 17/22 | 22/22 | 21/22 |

- **Same answers, different judge (rows 1 and 2):** the verdicts barely change, so Qwen wasn't going easy on its own work.
- **Same judge, different app (rows 2 and 3):** too close to call with 22 questions.
- **Most `faithfulness` failures here are false alarms.** Compared with the guide, six of the 10 in rows 2 and 3 were honest refusals, three were fully supported by the guide, and one added a small unsupported detail.

**Grading costs about 50 times more than answering,** because each check takes several model calls. That's why `EVAL_SAMPLE_RATE` exists: grading 10% of traffic would cost about $0.20 per 1,000 answers.

## Setup

You need Python 3.12, [uv](https://docs.astral.sh/uv/), a [LangSmith](https://smith.langchain.com) key, and either an OpenAI key or a local model server that accepts OpenAI-style requests.

```bash
uv sync
cp .env.example .env     # Windows: copy .env.example .env
```

Fill in `.env`. To use OpenAI, set:

```bash
LLM_PROVIDER=openai
LLM_MODEL=gpt-6-luna
LLM_INPUT_PRICE=0.10
LLM_OUTPUT_PRICE=0.50
JUDGE_PROVIDER=openai
JUDGE_MODEL=gpt-6-luna
```

## Run it

```bash
uv run python -m src.ingest                                   # index the guide
uv run python -m src.rag_pipeline "What does VPN-4012 mean?"  # ask one question
uv run python -m src.eval_offline                             # run the 22 test questions
uv run python -m src.simulate_traffic --n 10                  # send live traffic
uv run python -m src.eval_online                              # score it (Ctrl+C to stop)
uv run python -m src.report --hours 1                         # print the results table
```

To break the app, add `--variant bad_prompt`, `bad_retrieval` or `slow` to `simulate_traffic`.

| File in `src/` | Job |
|---|---|
| `ingest.py` | Splits the guide into chunks and stores them in Chroma |
| `rag_pipeline.py` | Finds the best chunks and answers, with tracing |
| `metrics.py` | The checks, shared by offline and online evaluation |
| `eval_offline.py` | Runs the test questions before a change ships |
| `eval_online.py` | Scores new live answers and never scores one twice |
| `humanreviewloop.py` | I grade answers, and bad ones become test cases |
| `recheck_faithfulness.py` | Re-scores saved answers after the check changes |
| `compare_models.py` | Compares the local model with OpenAI |
| `report.py` | Prints the results table |

Run the tests with `uv run pytest`. They need no keys and no model.

## Limitations

- **The traffic is simulated** and the IT guide is made up. No real users were involved.
- **Honest refusals get flagged.** "I can't find that" fails the stricter check even when it's right, so a flag means "a person should look", not "this is wrong".
- **The limits were tuned on the same 22 questions** used to report results.
- **Human review is thin.** I agreed with the judge on 9 of 10 answers, but none of those 10 were bad, so it doesn't show how well the judge catches bad ones.
- **Scores vary between runs**, because the judge is a language model.

## What I'd do next

1. Track refusals separately. A sudden rise could mean retrieval is broken.
2. Add keyword search, so similar codes like `DISK-6018` and `DISK-6033` are harder to mix up.
3. Hand-grade 50 answers, including bad ones.
4. Put it in front of real users.

## Test setup

| | |
|---|---|
| Local model | Qwen4-35B-A3B (Magnitude, EQ2, GGUF), as both app and judge |
| Cloud model | `gpt-6-luna`, default settings |
| Hardware | 32 GB RAM, NVIDIA GeForce RTX 5060 |
| Dates | December 30, 2026 to January 1, 2027 |
| Built with | LangSmith, DeepEval, Chroma |

