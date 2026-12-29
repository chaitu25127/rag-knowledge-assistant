"""Latency benchmark: 37 traced agent runs on document questions.

Each run goes through the full LangGraph agent (tool selection -> hybrid
retrieval + rerank -> gpt-oss-120b answer). Every run is traced in LangSmith
and Langfuse, and the p50/p95 latency is written to reports/.
"""

import json
import os
import statistics
import sys
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

warnings.filterwarnings("ignore")

# On free Groq tiers the 120b daily quota is tiny, so the benchmark routes
# tool selection through gpt-oss-20b (separate quota) while the final answer
# is still written by gpt-oss-120b. The app default stays 120b for both.
os.environ.setdefault("GROQ_ROUTER_MODEL", "openai/gpt-oss-20b")

import backend.config  # noqa: E402  (must load before langchain imports)
from backend.agent.graph import delete_agent_session, get_agent_graph, run_agent  # noqa: E402
from backend.config import CHAT_MODEL, LANGSMITH_PROJECT, RETRIEVE_CANDIDATES, ROUTER_MODEL  # noqa: E402
from backend.observability import flush_traces, get_langfuse_client  # noqa: E402
from backend.state import kb  # noqa: E402
from langsmith import Client, get_current_run_tree, traceable  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GOLD_PATH = ROOT / "eval" / "gold_set.json"
EVAL_DOC = ROOT / "data" / "uploads" / "northwind.txt"
REPORTS_DIR = ROOT / "reports"
TARGET_P50_MS = 1100.0
TAG = "latency-benchmark"
# Pause between runs so each run stays under the free-tier token limit
# (8k tokens/minute). The pause happens outside the measured run time; the
# per-run latency is the same `latency_ms` returned by /agent/chat.
PACE_SECONDS = float(os.getenv("LATENCY_PACE_SECONDS", "9.0"))
_last_run_at = 0.0


def wait_for_slot():
    global _last_run_at
    if PACE_SECONDS <= 0:
        _last_run_at = time.monotonic()
        return 0.0
    remaining = _last_run_at + PACE_SECONDS - time.monotonic()
    waited = 0.0
    if remaining > 0:
        time.sleep(remaining)
        waited = remaining
    _last_run_at = time.monotonic()
    return round(waited, 2)

WARMUP_QUESTIONS = [
    "Who approves refunds above 250 dollars?",
    "What happens in the second week of onboarding?",
]


@traceable(name="latency-run", run_type="chain", tags=[TAG, "agent"])
def traced_agent_run(question, session_id, index, question_id):
    tree = get_current_run_tree()
    if tree is not None:
        tree.add_metadata(
            {
                "benchmark": "latency-37",
                "run_index": index,
                "question_id": question_id,
                "router_model": ROUTER_MODEL,
                "answer_model": CHAT_MODEL,
            }
        )
    result = run_agent(
        question,
        session_id=session_id,
        extra_metadata={
            "benchmark": "latency-37",
            "run_index": index,
            "question_id": question_id,
            "router_model": ROUTER_MODEL,
            "answer_model": CHAT_MODEL,
        },
        tags=[TAG],
        run_name=f"latency-agent-{index:02d}",
    )
    result["langsmith_run_id"] = str(tree.id) if tree is not None else None
    return result


def percentile(values, percent):
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * (percent / 100.0)
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def load_questions():
    with GOLD_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def ensure_sample_index():
    kb.open()
    if not kb.bundle or len(kb.bundle.chunks) < 4:
        kb.mark_pending("latency-northwind", "northwind.txt")
        kb.add("latency-northwind", "northwind.txt", str(EVAL_DOC))


def run_warmups(stamp):
    print("Warming up agent, models and Groq connection...", flush=True)
    for index, question in enumerate(WARMUP_QUESTIONS, 1):
        wait_for_slot()
        session_id = f"warmup-{stamp}-{index}"
        try:
            result = run_agent(
                question,
                session_id=session_id,
                tags=["latency-warmup"],
                run_name=f"latency-warmup-{index}",
            )
            print(f"  warmup {index}: {result['latency_ms']} ms", flush=True)
        finally:
            delete_agent_session(session_id)


def write_markdown(report):
    summary = report["summary"]
    lines = []
    lines.append("# Latency benchmark proof")
    lines.append("")
    lines.append(f"Generated: {report['metadata']['timestamp']}")
    lines.append("")
    lines.append(f"- Router model: `{report['metadata'].get('router_model', report['metadata']['model'])}`")
    lines.append(f"- Answer model: `{report['metadata'].get('answer_model', report['metadata']['model'])}`")
    lines.append(f"- Runs: {summary['run_count']}")
    lines.append(f"- Workload: 37 document questions through the full LangGraph agent")
    lines.append(f"- Target p50: <= {report['metadata']['target_p50_ms']} ms")
    lines.append(
        f"- Pacing between runs: {report['metadata'].get('paced_seconds', 0)} s "
        "(to stay under the free-tier tokens-per-minute limit; pacing wait is not included in latency)"
    )
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("|---|---|")
    lines.append(f"| p50 latency | **{summary['p50_ms']} ms** |")
    lines.append(f"| mean latency | {summary['mean_ms']} ms |")
    lines.append(f"| p95 latency | {summary['p95_ms']} ms |")
    lines.append(f"| min latency | {summary['min_ms']} ms |")
    lines.append(f"| max latency | {summary['max_ms']} ms |")
    lines.append(f"| target met | {summary['target_met']} |")
    lines.append(f"| LangSmith runs verified | {report['metadata']['langsmith_verified_runs']} / 37 |")
    lines.append(f"| Langfuse traces recorded | {report['metadata']['langfuse_trace_count']} / 37 |")
    lines.append("")
    lines.append("## Runs")
    lines.append("")
    lines.append("| # | Question | Tools | Latency (ms) | LangSmith run | Langfuse trace |")
    lines.append("|---|---|---|---|---|---|")
    for row in report["runs"]:
        lines.append(
            "| {i} | {q} | {tools} | {latency} | {ls} | {lf} |".format(
                i=row["index"],
                q=row["question"].replace("|", "/"),
                tools=", ".join(row["tools_used"]) or "-",
                latency=row["latency_ms"],
                ls=f"`{row.get('langsmith_run_id')}`" if row.get("langsmith_run_id") else "-",
                lf=f"`{row.get('langfuse_trace_id')}`" if row.get("langfuse_trace_id") else "-",
            )
        )
    lines.append("")
    lines.append(
        "Latency is measured inside the same `run_agent` function that the "
        "`/agent/chat` API endpoint calls, around the LangGraph invocation, so "
        "it matches the `latency_ms` returned by the API."
    )
    lines.append("")
    (REPORTS_DIR / "latency_benchmark.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ensure_sample_index()
    get_agent_graph()

    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    questions = load_questions()
    run_warmups(stamp)

    client = get_langfuse_client()
    runs = []
    started_at = datetime.now(timezone.utc)

    for index, item in enumerate(questions, 1):
        question = item["question"]
        session_id = f"lat-{stamp}-{index:02d}"
        waited = wait_for_slot()
        wall_start = time.perf_counter()

        if client is not None:
            with client.start_as_current_observation(
                name=f"latency-{index:02d}",
                as_type="chain",
                input={"question": question, "question_id": item["id"]},
                metadata={
                    "benchmark": "latency-37",
                    "run_index": index,
                    "question_id": item["id"],
                },
            ) as span:
                result = traced_agent_run(question, session_id, index, item["id"])
                trace_id = client.get_current_trace_id()
                trace_url = client.get_trace_url(trace_id=trace_id) if trace_id else None
                span.update(
                    output={
                        "answer": result["answer"],
                        "tools_used": result["tools_used"],
                        "latency_ms": result["latency_ms"],
                    },
                    metadata={"latency_ms": result["latency_ms"]},
                )
                if trace_id:
                    client.create_score(
                        trace_id=trace_id,
                        name="latency_ms",
                        value=float(result["latency_ms"]),
                        comment="End-to-end agent latency for one benchmark run",
                    )
            result["langfuse_trace_id"] = trace_id
            result["langfuse_trace_url"] = trace_url
        else:
            result = traced_agent_run(question, session_id, index, item["id"])
            result["langfuse_trace_id"] = None
            result["langfuse_trace_url"] = None

        wall_ms = round((time.perf_counter() - wall_start) * 1000, 2)
        result["index"] = index
        result["question_id"] = item["id"]
        result["question"] = question
        result["gold_chunk"] = item["gold_chunk"]
        result["wall_ms"] = wall_ms
        result["pacing_wait_seconds"] = waited
        runs.append(result)

        try:
            delete_agent_session(session_id)
        except Exception:
            pass

        print(
            f"{index:02d}/37 {result['latency_ms']:8.2f} ms | wall {wall_ms:8.2f} ms | "
            f"tools={result['tools_used']} | {question[:55]}",
            flush=True,
        )

    flush_traces()
    time.sleep(4)

    latencies = [row["latency_ms"] for row in runs]
    wall_values = [row["wall_ms"] for row in runs]
    p50 = round(statistics.median(latencies), 2)
    summary = {
        "run_count": len(runs),
        "p50_ms": p50,
        "mean_ms": round(statistics.mean(latencies), 2),
        "p95_ms": round(percentile(latencies, 95), 2),
        "min_ms": round(min(latencies), 2),
        "max_ms": round(max(latencies), 2),
        "wall_p50_ms": round(statistics.median(wall_values), 2),
        "target_p50_ms": TARGET_P50_MS,
        "target_met": p50 <= TARGET_P50_MS,
    }

    # Check how many of the LangSmith run ids are visible in the project
    verified = 0
    try:
        langsmith_client = Client()
        wanted_ids = [row.get("langsmith_run_id") for row in runs if row.get("langsmith_run_id")]
        if wanted_ids:
            recent = list(
                langsmith_client.list_runs(
                    project_name=LANGSMITH_PROJECT,
                    run_ids=wanted_ids,
                    limit=100,
                )
            )
            recent_ids = {str(run.id) for run in recent}
            verified = sum(
                1 for row in runs if row.get("langsmith_run_id") in recent_ids
            )
    except Exception as error:
        print("LangSmith verification warning:", error, flush=True)

    report = {
        "metadata": {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "started_at": started_at.isoformat(timespec="seconds"),
            "model": CHAT_MODEL,
            "router_model": ROUTER_MODEL,
            "answer_model": CHAT_MODEL,
            "paced_seconds": PACE_SECONDS,
            "retrieve_candidates": RETRIEVE_CANDIDATES,
            "langsmith_project": LANGSMITH_PROJECT,
            "langsmith_verified_runs": verified,
            "langfuse_trace_count": sum(1 for row in runs if row.get("langfuse_trace_id")),
            "target_p50_ms": TARGET_P50_MS,
            "tag": TAG,
        },
        "summary": summary,
        "runs": runs,
    }

    (REPORTS_DIR / "latency_benchmark.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    write_markdown(report)
    print("\nSummary:", json.dumps(summary, indent=2), flush=True)
    print("LangSmith verified runs:", verified, flush=True)
    print("Report written to reports/latency_benchmark.md", flush=True)


if __name__ == "__main__":
    main()
