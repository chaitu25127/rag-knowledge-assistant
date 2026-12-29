"""Retrieval benchmark: vector vs bm25 vs hybrid vs hybrid+rerank.

Runs 37 labeled questions from eval/gold_set.json against a fresh Chroma
index of the Northwind handbook and reports:

- labeled retrieval metrics (recall@k, MRR, rank-aware precision)
- Ragas metrics judged by a local Ollama model (qwen2.5:3b) by default, or
  Groq gpt-oss-120b when RAGAS_JUDGE_BACKEND=groq:
  context_precision, context_recall, faithfulness, answer_relevancy

Reports are written to reports/retrieval_benchmark.json and .md. The run is
also sent to LangSmith (via traceable) and Langfuse (via a span + scores).
"""

import json
import math
import os
import shutil
import sys
import time
import warnings
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

warnings.filterwarnings("ignore")

import backend.config  # noqa: E402  (must load before langchain imports)
from backend.config import CHAT_MODEL, CHUNK_OVERLAP, CHUNK_SIZE, RETRIEVE_CANDIDATES  # noqa: E402
from backend.llm import RotatingChatGroq, build_chat_groq  # noqa: E402
from backend.observability import flush_traces, get_langfuse_client  # noqa: E402
from backend.services.chunking import chunk_documents  # noqa: E402
from backend.services.embeddings import get_embeddings  # noqa: E402
from backend.services.loaders import load_document  # noqa: E402
from backend.services.retrieval import RetrieverBundle  # noqa: E402
from backend.services.store import build_vector_store  # noqa: E402
from langchain_core.messages import HumanMessage, SystemMessage  # noqa: E402
from langsmith import traceable  # noqa: E402
from ragas import EvaluationDataset, RunConfig, evaluate  # noqa: E402
from ragas import dataset_schema as ragas_dataset_schema  # noqa: E402
from ragas.embeddings import LangchainEmbeddingsWrapper  # noqa: E402
from ragas.llms import LangchainLLMWrapper  # noqa: E402
from ragas.metrics import ContextPrecision, ContextRecall, Faithfulness, ResponseRelevancy  # noqa: E402

_original_parse_run_traces = ragas_dataset_schema.parse_run_traces


def _safe_parse_run_traces(traces, parent_run_id=None):
    """Keep Ragas from crashing when its internal tracer has no trace tree.

    Ragas 0.4.4 builds its own traces for the result object, which this
    benchmark does not use. Some runs (for example long ones under the
    LangSmith/Langfuse wrappers) finish scoring with no root trace recorded,
    and Ragas raises IndexError while building the result. The metric scores
    are already computed at that point, so returning an empty trace list is
    safe.
    """
    try:
        return _original_parse_run_traces(traces, parent_run_id)
    except (IndexError, ValueError):
        return []


ragas_dataset_schema.parse_run_traces = _safe_parse_run_traces

ROOT = Path(__file__).resolve().parent.parent
GOLD_PATH = ROOT / "eval" / "gold_set.json"
EVAL_DOC = ROOT / "data" / "uploads" / "northwind.txt"
EVAL_CHROMA_ROOT = ROOT / "data" / "eval_chroma"
REPORTS_DIR = ROOT / "reports"

MODES = ["vector", "bm25", "hybrid", "hybrid_rerank"]
TOP_K = 5
METRIC_NAMES = ["context_precision", "context_recall", "faithfulness", "answer_relevancy"]

# Free Groq quota cannot cover ~1,200 Ragas judge calls, so by default the
# benchmark uses a local Ollama model (no quota). Set RAGAS_JUDGE_BACKEND=groq
# to use the Groq model instead.
JUDGE_BACKEND = os.getenv("RAGAS_JUDGE_BACKEND", "ollama").lower()
OLLAMA_MODEL = os.getenv("RAGAS_OLLAMA_MODEL", "qwen2.5:3b")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
RAGAS_MAX_WORKERS = int(os.getenv("RAGAS_MAX_WORKERS", "2"))


def clean_number(value):
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number):
        return None
    return round(number, 4)


def load_gold_set():
    with GOLD_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def build_eval_index():
    # A fresh folder per run avoids Windows file locks on the old Chroma
    # files and guarantees the benchmark always starts from a clean index.
    EVAL_CHROMA_ROOT.mkdir(parents=True, exist_ok=True)
    run_dir = EVAL_CHROMA_ROOT / datetime.now().strftime("run_%Y%m%d_%H%M%S_%f")

    docs = load_document(str(EVAL_DOC))
    chunks = chunk_documents(docs)
    for index, chunk in enumerate(chunks):
        chunk.metadata.update(
            {"doc_id": "eval-northwind", "filename": "northwind.txt", "chunk": index}
        )

    vector_store = build_vector_store(chunks, persist_directory=str(run_dir))
    return vector_store, chunks


def check_gold_labels(questions, chunks):
    for item in questions:
        gold = item["gold_chunk"]
        if gold < 0 or gold >= len(chunks):
            raise ValueError(f"bad gold chunk for question {item['id']}")
        fact = item["gold_fact"].lower()
        if fact not in chunks[gold].page_content.lower():
            raise ValueError(
                f"gold fact {item['gold_fact']!r} not in chunk {gold} for question {item['id']}"
            )


def retrieve_rows(bundle, questions, mode):
    rows = []
    for item in questions:
        scored = bundle.search(item["question"], mode=mode, top_k=TOP_K)
        docs = [doc for doc, _ in scored]
        contexts = [doc.page_content.strip() for doc in docs]
        chunk_ids = [doc.metadata.get("chunk") for doc in docs]

        rank = None
        for position, chunk_id in enumerate(chunk_ids, 1):
            if chunk_id == item["gold_chunk"]:
                rank = position
                break

        hit = rank is not None
        rows.append(
            {
                "id": item["id"],
                "question": item["question"],
                "reference": item["reference"],
                "gold_chunk": item["gold_chunk"],
                "chunk_ids": chunk_ids,
                "contexts": contexts,
                "rank": rank,
                "hit": hit,
                "recall_at_k": 1.0 if hit else 0.0,
                "precision_at_k": (1.0 / len(contexts)) if (hit and contexts) else 0.0,
                "mrr": (1.0 / rank) if hit else 0.0,
                "rank_precision": (1.0 / rank) if hit else 0.0,
            }
        )
    return rows


def mean_of(rows, key):
    if not rows:
        return None
    return round(sum(row[key] for row in rows) / len(rows), 4)


ANSWER_LLM = None
JUDGE_LLM = None


def get_answer_llm():
    global ANSWER_LLM
    if ANSWER_LLM is None:
        if JUDGE_BACKEND == "ollama":
            from langchain_ollama import ChatOllama

            ANSWER_LLM = ChatOllama(
                model=OLLAMA_MODEL,
                base_url=OLLAMA_BASE_URL,
                temperature=0,
                num_ctx=8192,
                num_predict=256,
            )
        else:
            ANSWER_LLM = RotatingChatGroq(
                build_chat_groq(
                    temperature=0,
                    reasoning_effort="low",
                    max_tokens=300,
                )
            )
    return ANSWER_LLM


def get_judge_llm():
    """Ragas judge: local Ollama by default, Groq when configured."""
    global JUDGE_LLM
    if JUDGE_LLM is None:
        if JUDGE_BACKEND == "ollama":
            from langchain_ollama import ChatOllama

            chat = ChatOllama(
                model=OLLAMA_MODEL,
                base_url=OLLAMA_BASE_URL,
                temperature=0,
                num_ctx=8192,
                num_predict=512,
                format="json",
            )
            JUDGE_LLM = LangchainLLMWrapper(chat)
        else:
            JUDGE_LLM = LangchainLLMWrapper(
                RotatingChatGroq(build_chat_groq(temperature=0))
            )
    return JUDGE_LLM


def judge_model_label():
    if JUDGE_BACKEND == "ollama":
        return f"ollama:{OLLAMA_MODEL}"
    return CHAT_MODEL


def generate_answer(question, contexts):
    """Write an answer from the retrieved contexts using the same LLM."""
    context_text = "\n\n".join(contexts) if contexts else "(no context)"
    messages = [
        SystemMessage(
            content=(
                "Answer the question using only the context below. "
                "If the answer is not in the context, say you don't know. "
                "Keep the answer short.\n\nContext:\n" + context_text
            )
        ),
        HumanMessage(content=question),
    ]
    response = get_answer_llm().invoke(messages)
    text = response.content if isinstance(response.content, str) else str(response.content)
    return text.strip() or "I don't know."


def add_answers(rows):
    with ThreadPoolExecutor(max_workers=max(1, RAGAS_MAX_WORKERS)) as pool:
        futures = [
            pool.submit(generate_answer, row["question"], row["contexts"]) for row in rows
        ]
        for row, future in zip(rows, futures):
            try:
                row["answer"] = future.result()
            except Exception as error:
                row["answer"] = f"I don't know. (generation failed: {error})"
    return rows


def run_ragas(rows, judge_llm, judge_embeddings):
    dataset_rows = []
    for row in rows:
        dataset_rows.append(
            {
                "user_input": row["question"],
                "retrieved_contexts": row["contexts"],
                "response": row["answer"],
                "reference": row["reference"],
            }
        )

    dataset = EvaluationDataset.from_list(dataset_rows)
    metrics = [
        ContextPrecision(),
        ContextRecall(),
        Faithfulness(),
        ResponseRelevancy(strictness=1),
    ]
    result = evaluate(
        dataset,
        metrics=metrics,
        llm=judge_llm,
        embeddings=judge_embeddings,
        show_progress=True,
        raise_exceptions=False,
        run_config=RunConfig(
            timeout=300,
            max_retries=4,
            max_workers=RAGAS_MAX_WORKERS,
        ),
    )
    frame = result.to_pandas()

    summary = {}
    for name in METRIC_NAMES:
        if name not in frame.columns:
            summary[name] = None
            summary[name + "_judged"] = 0
            continue
        values = [clean_number(value) for value in frame[name].tolist()]
        values = [value for value in values if value is not None]
        summary[name] = round(sum(values) / len(values), 4) if values else None
        summary[name + "_judged"] = len(values)

    per_question = []
    for index, row in enumerate(rows):
        entry = {"id": row["id"], "question": row["question"], "answer": row["answer"]}
        if index < len(frame):
            frame_row = frame.iloc[index]
            for name in METRIC_NAMES:
                entry[name] = clean_number(frame_row.get(name))
        per_question.append(entry)

    return summary, per_question


def write_markdown(report):
    lines = []
    lines.append("# Retrieval benchmark proof")
    lines.append("")
    lines.append(f"Generated: {report['metadata']['timestamp']}")
    lines.append("")
    lines.append(
        f"- Document: `northwind.txt` ({report['metadata']['chunk_count']} chunks, "
        f"chunk size {CHUNK_SIZE}, overlap {CHUNK_OVERLAP})"
    )
    lines.append(f"- Questions: {report['metadata']['question_count']}")
    lines.append(f"- Top-k contexts: {report['metadata']['top_k']}")
    lines.append(f"- Judge LLM: `{report['metadata']['judge_model']}` ({report['metadata'].get('judge_backend', '')})")
    lines.append(f"- Answer LLM: `{report['metadata']['answer_model']}`")
    lines.append(f"- Production chat model: `{report['metadata'].get('groq_model', CHAT_MODEL)}`")
    lines.append(f"- Ragas version: {report['metadata']['ragas_version']}")
    if report["metadata"].get("langsmith_run_id"):
        lines.append(f"- LangSmith run id: `{report['metadata']['langsmith_run_id']}`")
    if report["metadata"].get("langfuse_trace_id"):
        lines.append(f"- Langfuse trace id: `{report['metadata']['langfuse_trace_id']}`")
    lines.append("")
    lines.append("## Metrics by retrieval configuration")
    lines.append("")
    lines.append(
        "| Config | Ragas context precision | Ragas context recall | Faithfulness | Answer relevancy | Recall@k | MRR | Rank precision |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")

    for mode in MODES:
        item = report["configs"][mode]
        lines.append(
            "| {mode} | {cp} | {cr} | {fa} | {ar} | {rec} | {mrr} | {rp} |".format(
                mode=mode,
                cp=item["ragas"].get("context_precision"),
                cr=item["ragas"].get("context_recall"),
                fa=item["ragas"].get("faithfulness"),
                ar=item["ragas"].get("answer_relevancy"),
                rec=item["labeled"].get("recall_at_k"),
                mrr=item["labeled"].get("mrr"),
                rp=item["labeled"].get("rank_precision"),
            )
        )

    lines.append("")
    lines.append("## Proof summary")
    lines.append("")
    baseline = report["configs"]["vector"]
    final = report["configs"]["hybrid_rerank"]
    lines.append(
        f"- Vector-only baseline Ragas context precision: **{baseline['ragas'].get('context_precision')}**"
    )
    lines.append(
        f"- Hybrid + rerank Ragas context precision: **{final['ragas'].get('context_precision')}**"
    )
    lines.append(
        f"- Vector-only baseline Ragas context recall: **{baseline['ragas'].get('context_recall')}**"
    )
    lines.append(
        f"- Hybrid + rerank Ragas context recall: **{final['ragas'].get('context_recall')}**"
    )
    lines.append(
        f"- Vector-only baseline labeled recall@k: **{baseline['labeled'].get('recall_at_k')}**"
    )
    lines.append(
        f"- Hybrid + rerank labeled recall@k: **{final['labeled'].get('recall_at_k')}**"
    )
    lines.append("")
    lines.append(
        "Labeled metrics use the hand-labeled gold chunk for each question. "
        "Rank precision is 1/rank of the gold chunk and recall@k checks whether "
        "that chunk is in the top k. Ragas context precision and recall use the "
        "judge LLM's own verdicts, so they can also score extra chunks as "
        "relevant or miss a claim; per-question values are in the JSON report."
    )
    lines.append("")

    (REPORTS_DIR / "retrieval_benchmark.md").write_text("\n".join(lines), encoding="utf-8")


@traceable(name="ragas-retrieval-benchmark", run_type="chain", tags=["benchmark", "retrieval", "ragas"])
def run_benchmark(resume=False):
    started = time.time()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    questions = load_gold_set()

    report_path = REPORTS_DIR / "retrieval_benchmark.json"
    previous = None
    if resume and report_path.exists():
        previous = json.loads(report_path.read_text(encoding="utf-8"))
        print(
            "Resuming from existing report; finished modes: "
            + ", ".join(previous.get("configs", {}).keys()),
            flush=True,
        )

    print("Building evaluation index...", flush=True)
    vector_store, chunks = build_eval_index()
    check_gold_labels(questions, chunks)
    print(f"Chunks: {len(chunks)}, questions: {len(questions)}", flush=True)

    bundle = RetrieverBundle(vector_store, chunks, candidates=RETRIEVE_CANDIDATES)

    judge_llm = get_judge_llm()
    judge_embeddings = LangchainEmbeddingsWrapper(get_embeddings())

    report = {
        "metadata": {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "chunk_count": len(chunks),
            "question_count": len(questions),
            "top_k": TOP_K,
            "candidate_k": RETRIEVE_CANDIDATES,
            "chunk_size": CHUNK_SIZE,
            "chunk_overlap": CHUNK_OVERLAP,
            "judge_backend": JUDGE_BACKEND,
            "judge_model": judge_model_label(),
            "answer_model": judge_model_label(),
            "groq_model": CHAT_MODEL,
            "ragas_max_workers": RAGAS_MAX_WORKERS,
            "ragas_version": _package_version("ragas"),
            "langsmith_run_id": _current_langsmith_run_id(),
            "langfuse_trace_id": _current_langfuse_trace_id(),
        },
        "configs": {},
    }

    previous_configs = (previous or {}).get("configs", {})
    for mode in MODES:
        existing = previous_configs.get(mode)
        if (
            existing
            and existing.get("labeled", {}).get("question_count") == len(questions)
            and all(name in existing.get("ragas", {}) for name in METRIC_NAMES)
        ):
            print(f"\n=== Mode: {mode} (kept from previous report) ===", flush=True)
            report["configs"][mode] = existing
            continue

        print(f"\n=== Mode: {mode} ===", flush=True)
        mode_started = time.time()
        rows = retrieve_rows(bundle, questions, mode)

        labeled = {
            "recall_at_k": mean_of(rows, "recall_at_k"),
            "precision_at_k": mean_of(rows, "precision_at_k"),
            "mrr": mean_of(rows, "mrr"),
            "rank_precision": mean_of(rows, "rank_precision"),
            "hit_count": sum(1 for row in rows if row["hit"]),
            "question_count": len(rows),
        }
        print("labeled:", labeled, flush=True)

        print("generating answers...", flush=True)
        add_answers(rows)

        print("running Ragas...", flush=True)
        ragas_summary, per_question = run_ragas(rows, judge_llm, judge_embeddings)
        print("ragas:", ragas_summary, flush=True)

        stored_rows = []
        for row in rows:
            stored_rows.append(
                {
                    "id": row["id"],
                    "question": row["question"],
                    "reference": row["reference"],
                    "answer": row["answer"],
                    "gold_chunk": row["gold_chunk"],
                    "chunk_ids": row["chunk_ids"],
                    "rank": row["rank"],
                    "recall_at_k": row["recall_at_k"],
                    "precision_at_k": row["precision_at_k"],
                    "mrr": row["mrr"],
                    "rank_precision": row["rank_precision"],
                }
            )

        report["configs"][mode] = {
            "labeled": labeled,
            "ragas": ragas_summary,
            "ragas_per_question": per_question,
            "retrieval_rows": stored_rows,
            "elapsed_seconds": round(time.time() - mode_started, 2),
        }

        # write partial report after each mode so progress is visible
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    report["metadata"]["elapsed_seconds"] = round(time.time() - started, 2)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    write_markdown(report)
    print("\nDone. Report written to reports/retrieval_benchmark.md", flush=True)
    return {
        "vector_context_precision": report["configs"]["vector"]["ragas"].get("context_precision"),
        "hybrid_rerank_context_precision": report["configs"]["hybrid_rerank"]["ragas"].get("context_precision"),
        "vector_context_recall": report["configs"]["vector"]["ragas"].get("context_recall"),
        "hybrid_rerank_context_recall": report["configs"]["hybrid_rerank"]["ragas"].get("context_recall"),
    }


def _package_version(name):
    import importlib.metadata

    try:
        return importlib.metadata.version(name)
    except Exception:
        return "unknown"


def _current_langsmith_run_id():
    try:
        from langsmith import get_current_run_tree

        tree = get_current_run_tree()
        return str(tree.id) if tree else None
    except Exception:
        return None


def _current_langfuse_trace_id():
    try:
        client = get_langfuse_client()
        if client is None:
            return None
        return client.get_current_trace_id()
    except Exception:
        return None


def main():
    resume = "--resume" in sys.argv
    client = get_langfuse_client()
    if client is None:
        summary = run_benchmark(resume=resume)
    else:
        with client.start_as_current_observation(
            name="ragas-retrieval-benchmark",
            as_type="span",
            input={"modes": MODES, "top_k": TOP_K, "resume": resume},
        ) as span:
            summary = run_benchmark(resume=resume)
            span.update(output=summary)
            trace_id = client.get_current_trace_id()
            if trace_id:
                for name, value in summary.items():
                    if value is not None:
                        client.create_score(
                            name=name,
                            value=float(value),
                            trace_id=trace_id,
                            comment="Ragas retrieval benchmark summary",
                        )
            flush_traces()
    print("Summary:", summary, flush=True)


if __name__ == "__main__":
    main()
