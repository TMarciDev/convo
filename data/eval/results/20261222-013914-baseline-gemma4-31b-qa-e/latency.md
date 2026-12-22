# Load test 20261222-013914-baseline-gemma4-31b-qa-e

- Serving config `baseline`, run `structural-512-t`, LLM `gemma4:31b` at https://ollama.com/v1
- 7 questions sent at once; 0 errors
- Wall time 10.7s, 39.3 questions per minute
- Routes: single 3, multi_part 3, out_of_scope 1

## Per question (seconds)

|  | mean | p50 | p95 | max |
|---|---|---|---|---|
| total, as the client saw it | 6.8 | 6.8 | 10.6 | 10.6 |
| wait before the run | 0.6 | 0.6 | 0.7 | 0.7 |
| setup before the first node | 0.2 | 0.2 | 0.2 | 0.2 |
| graph | 6.1 | 6.1 | 9.9 | 9.9 |

## Per node (seconds)

A node inside another one (the RAG subgraph inside research) is named after it. Research runs once per sub-question, in parallel, and answer and check again after a failed citation check. LLM and tool are the node's own LLM and tool calls, as a mean per run.

| node | runs | total | mean | p50 | p95 | max | LLM | tool |
|---|---|---|---|---|---|---|---|---|
| answer | 7 | 20 | 2.9 | 2.5 | 4.9 | 4.9 | 2.9 | 0.0 |
| research | 9 | 15 | 1.7 | 1.5 | 3.0 | 3.0 | 1.2 | 0.4 |
| analyse | 7 | 6 | 0.9 | 1.0 | 1.3 | 1.3 | 0.8 | 0.0 |
| decompose | 3 | 4 | 1.2 | 1.3 | 1.4 | 1.4 | 1.1 | 0.0 |
| research > embed | 13 | 3 | 0.2 | 0.2 | 0.4 | 0.4 | 0.0 | 0.0 |
| refuse | 1 | 1 | 1.1 | 1.1 | 1.1 | 1.1 | 1.0 | 0.0 |
| research > search | 13 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| check | 7 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| research > assemble | 13 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
