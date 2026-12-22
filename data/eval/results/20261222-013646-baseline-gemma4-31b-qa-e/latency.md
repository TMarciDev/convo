# Load test 20261222-013646-baseline-gemma4-31b-qa-e

- Serving config `baseline`, run `structural-512-t`, LLM `gemma4:31b` at https://ollama.com/v1
- 6 questions sent at once; 0 errors
- Wall time 11.6s, 30.9 questions per minute
- Routes: single 3, multi_part 2, out_of_scope 1

## Per question (seconds)

|  | mean | p50 | p95 | max |
|---|---|---|---|---|
| total, as the client saw it | 7.9 | 8.6 | 11.5 | 11.5 |
| wait before the run | 1.4 | 1.4 | 1.5 | 1.5 |
| setup before the first node | 0.3 | 0.3 | 0.3 | 0.3 |
| graph | 6.3 | 6.9 | 9.9 | 9.9 |

## Per node (seconds)

A node inside another one (the RAG subgraph inside research) is named after it. Research runs once per sub-question, in parallel, and answer and check again after a failed citation check. LLM and tool are the node's own LLM and tool calls, as a mean per run.

| node | runs | total | mean | p50 | p95 | max | LLM | tool |
|---|---|---|---|---|---|---|---|---|
| answer | 6 | 18 | 3.0 | 3.3 | 4.1 | 4.1 | 3.0 | 0.0 |
| research | 7 | 12 | 1.8 | 1.7 | 2.5 | 2.5 | 0.9 | 0.8 |
| analyse | 6 | 6 | 0.9 | 0.8 | 1.2 | 1.2 | 0.8 | 0.0 |
| research > embed | 11 | 3 | 0.3 | 0.3 | 0.5 | 0.5 | 0.0 | 0.0 |
| decompose | 2 | 3 | 1.4 | 1.2 | 1.7 | 1.7 | 1.4 | 0.0 |
| research > search | 11 | 1 | 0.1 | 0.1 | 0.3 | 0.3 | 0.0 | 0.0 |
| refuse | 1 | 1 | 1.0 | 1.0 | 1.0 | 1.0 | 0.9 | 0.0 |
| research > assemble | 11 | 0 | 0.0 | 0.0 | 0.2 | 0.2 | 0.0 | 0.0 |
| check | 6 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
