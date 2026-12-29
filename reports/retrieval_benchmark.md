# Retrieval benchmark proof

Generated: 2026-12-29T16:44:48+00:00

- Document: `northwind.txt` (4 chunks, chunk size 250, overlap 50)
- Questions: 37
- Top-k contexts: 5
- Judge LLM: `ollama:qwen2.5:3b` (ollama)
- Answer LLM: `ollama:qwen2.5:3b`
- Production chat model: `openai/gpt-oss-120b`
- Ragas version: 0.4.4
- LangSmith run id: `01a2c2b0-7ef3-7472-90ba-d5e2e6693c46`
- Langfuse trace id: `086e859f5447384038a84fca6611f77a`

## Metrics by retrieval configuration

| Config | Ragas context precision | Ragas context recall | Faithfulness | Answer relevancy | Recall@k | MRR | Rank precision |
|---|---|---|---|---|---|---|---|
| vector | 0.8806 | 0.9358 | 0.9189 | 0.3962 | 1.0 | 0.8829 | 0.8829 |
| bm25 | 0.9482 | 0.9363 | 0.9189 | 0.409 | 1.0 | 0.982 | 0.982 |
| hybrid | 0.9459 | 0.9358 | 0.9054 | 0.4028 | 1.0 | 0.9797 | 0.9797 |
| hybrid_rerank | 0.9775 | 0.9595 | 0.8649 | 0.4174 | 1.0 | 1.0 | 1.0 |

## Proof summary

- Vector-only baseline Ragas context precision: **0.8806**
- Hybrid + rerank Ragas context precision: **0.9775**
- Vector-only baseline Ragas context recall: **0.9358**
- Hybrid + rerank Ragas context recall: **0.9595**
- Vector-only baseline labeled recall@k: **1.0**
- Hybrid + rerank labeled recall@k: **1.0**

Labeled metrics use the hand-labeled gold chunk for each question. Rank precision is 1/rank of the gold chunk and recall@k checks whether that chunk is in the top k. Ragas context precision and recall use the judge LLM's own verdicts, so they can also score extra chunks as relevant or miss a claim; per-question values are in the JSON report.
