# Load test 20261221-234549-baseline-gemma4-31b

- Serving config `baseline`, run `structural-512-t`, LLM `gemma4:31b` at https://ollama.com/v1
- 118 questions sent at once; 43 errors
- Wall time 330.8s, 21.4 questions per minute
- Routes: single 52, multi_part 17, out_of_scope 6

## Per question (seconds)

|  | mean | p50 | p95 | max |
|---|---|---|---|---|
| total, as the client saw it | 269.4 | 267.5 | 320.3 | 330.1 |
| wait before the run | 191.6 | 193.4 | 259.7 | 263.3 |
| setup before the first node | 1.7 | 0.2 | 9.0 | 13.8 |
| graph | 76.1 | 71.6 | 148.1 | 156.2 |

## Per node (seconds)

A node inside another one (the RAG subgraph inside research) is named after it. Research runs once per sub-question, in parallel, and answer and check again after a failed citation check. LLM and tool are the node's own LLM and tool calls, as a mean per run.

| node | runs | total | mean | p50 | p95 | max | LLM | tool |
|---|---|---|---|---|---|---|---|---|
| analyse | 118 | 4137 | 35.1 | 30.6 | 82.1 | 87.4 | 34.2 | 0.0 |
| research | 135 | 3124 | 23.1 | 8.2 | 85.4 | 132.1 | 18.4 | 4.7 |
| answer | 101 | 2015 | 19.9 | 6.6 | 81.4 | 87.6 | 19.9 | 0.0 |
| research > embed | 217 | 595 | 2.7 | 0.3 | 7.2 | 106.5 | 0.0 | 0.0 |
| decompose | 27 | 543 | 20.1 | 4.8 | 80.6 | 84.4 | 20.0 | 0.0 |
| refuse | 6 | 93 | 15.5 | 3.1 | 47.1 | 47.1 | 15.5 | 0.0 |
| research > search | 217 | 13 | 0.1 | 0.1 | 0.1 | 0.6 | 0.0 | 0.0 |
| research > assemble | 217 | 2 | 0.0 | 0.0 | 0.0 | 0.3 | 0.0 | 0.0 |
| check | 90 | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

## Errors

- `a:1`: OpenAIRateLimitError: Error code: 429
- `a:2`: OpenAIConnectionError: Connection error.
- `a:3`: OpenAIConnectionError: Connection error.
- `a:4`: OpenAIConnectionError: Connection error.
- `a:5`: OpenAIRateLimitError: Error code: 429
- `a:10`: OpenAIConnectionError: Connection error.
- `a:11`: OpenAIRateLimitError: Error code: 429
- `a:13`: OpenAIRateLimitError: Error code: 429
- `a:18`: OpenAIConnectionError: Connection error.
- `a:20`: OpenAIConnectionError: Connection error.
- `a:21`: OpenAIConnectionError: Connection error.
- `a:22`: OpenAIConnectionError: Connection error.
- `a:26`: OpenAIConnectionError: Connection error.
- `a:28`: OpenAIRateLimitError: Error code: 429
- `a:30`: OpenAIRateLimitError: Error code: 429
- `a:32`: OpenAIRateLimitError: Error code: 429
- `a:34`: OpenAIRateLimitError: Error code: 429
- `a:37`: OpenAIRateLimitError: Error code: 429
- `a:38`: OpenAIConnectionError: Connection error.
- `a:49`: OpenAIRateLimitError: Error code: 429
- `a:55`: OpenAIConnectionError: Connection error.
- `a:56`: OpenAIConnectionError: Connection error.
- `a:59`: OpenAIConnectionError: Connection error.
- `a:62`: OpenAIConnectionError: Connection error.
- `a:63`: OpenAIConnectionError: Connection error.
- `b:4`: OpenAIConnectionError: Connection error.
- `b:7`: OpenAIConnectionError: Connection error.
- `b:8`: OpenAIConnectionError: Connection error.
- `b:9`: OpenAIConnectionError: Connection error.
- `b:11`: OpenAIConnectionError: Connection error.
- `c:2`: OpenAIRateLimitError: Error code: 429
- `c:4`: OpenAIConnectionError: Connection error.
- `c:5`: OpenAIConnectionError: Connection error.
- `c:7`: OpenAIConnectionError: Connection error.
- `c:8`: OpenAIConnectionError: Connection error.
- `c:16`: OpenAIConnectionError: Connection error.
- `c:18`: OpenAIConnectionError: Connection error.
- `c:20`: OpenAIConnectionError: Connection error.
- `c:25`: OpenAIConnectionError: Connection error.
- `c:27`: OpenAIConnectionError: Connection error.
- `c:28`: OpenAIConnectionError: Connection error.
- `c:29`: OpenAIConnectionError: Connection error.
- `c:32`: OpenAIConnectionError: Connection error.
