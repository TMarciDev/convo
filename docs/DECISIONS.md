# Decisions

A short log of choices that would be expensive to reverse or that someone might question later. Add new entries at the top. If a decision is replaced, mark the old one as superseded.

Entry format:

```markdown
## YYYY-MM-DD: Decision
- Why: the reason, with a link to the experiment if there is one
- Rejected: the alternatives and why they lost
```

## 2026-12-21: Questions per article by size, the prompt in the ingest config, and the tool kinds as a hook
- Why:
  - **2 questions per started 500 tokens, between 2 and 10,** half formal and half everyday, measured with the embedding tokenizer. A long article covers more topics, so it gets more questions, but the cap keeps Articles 3 and 5 from dominating the retrieval test. All four numbers are in the ingest config.
  - **The prompt lives in the ingest config,** so `ingest.yaml` in the archive records exactly what produced the questions.
  - **`analyse` already takes the tool kinds:** `Resources.kinds` maps a kind's name to its Pydantic schema, and the structured output gets one list of entries per kind. 1.13 passes none, so 1.14 only adds the `fine_calculator` kind and `validate`.
  - **Capped and retried:** `gemma4:31b` once looped on Article 99 until it reached 16,384 tokens. Each answer is now capped (`max_tokens`), and the article's chain is retried (`attempts`).
- Rejected:
  - A fixed number of questions per article, because short and long articles would get the same coverage.
  - The prompt in a separate file, because the archive would also need to copy it.

## 2026-12-21: Ingest nodes get their resources from the runtime context, and a run needs Phoenix up
- Why:
  - **Runtime context:** `main.py` builds the Chroma client, the embedder and the token counter, and passes them to the graph as LangGraph's runtime context (`Resources`). Tests pass an in-memory Chroma and a fake embedder in the same way, with no patching.
  - **No run without a trace:** `ingest` checks Phoenix's `/healthz` first and stops with an error if Phoenix is down, instead of waiting for it or running untraced. Phoenix is not in `ingest`'s `depends_on`, because `docker compose run` sometimes recreated it, and a starting Phoenix dropped the run's first spans.
  - **OTLP over HTTP** (`http://phoenix:6006/v1/traces`), because exports to Phoenix's gRPC port (4317) from another container were refused.
- Rejected:
  - Closing over the resources in a graph factory, or building them inside the nodes and patching them in tests.
  - A healthcheck that makes `ingest` wait for Phoenix: the stack is started first anyway, so a clear error is enough.

## 2026-12-21: An LLM ingest graph with a toolbox, and separate ingest and serving configs
- Why:
  - **Automated over hand-written:** the architecture should use LangGraph and LangChain to do the work. The ingest pipeline is a LangGraph graph that sends each article to an LLM, which writes its questions and the tool entries it supports. Phoenix shows each run as one trace.
  - **Tool kinds are code, entries are data:** an LLM cannot safely write tool code, but it can fill a fixed schema. The `fine_calculator` kind holds the arithmetic, and the LLM extracts the caps, percentages and size rules from Articles 99 and 101. New topics add new kinds.
  - **Reviewed before use:** code checks that every extracted number appears in the cited paragraph, the calculator's tests check the known cases, and the backend loads only entries a person has marked `reviewed`.
  - **Questions per article:** the LLM sees the whole article, and the number of questions grows with its size. Retrieval is measured at article level, which matches `assemble`'s grouping by article.
  - **Two configs:** a change to ingest (chunking, embedding, question generation) needs a new run, but a change to serving (LLM, prompts, retrieval) takes effect on the next question. The serving config names only the run, and the backend takes the run's embedding model, so the query and the collection always use the same model.
- Rejected:
  - Hand-coding the fine rules, because it does not scale to more tools or to amended law.
  - Letting the LLM compute fines when answering, because LLMs confuse the higher and lower amounts (see the 2026-12-20 entry on the fine calculator).
  - Questions per chunk, because they need one LLM call per chunk and tie the questions to one chunking.
  - One experiment file for everything.
- Supersedes: the one-file part of "Experiment files instead of run config files" below.

## 2026-12-21: Embed the chunk's path, measured with the embedding model's tokenizer
- Why:
  - **Path + text:** the short title and the divisions (fejezet, szakasz) give a chunk context that its own words lack. The short title ("(EU) 2024/1689 rendelet (…)") keeps that cost to about 30 tokens.
  - **Qwen3-Embedding's tokenizer** measures the limit, because it is the model that embeds the chunks (see `EXPERIMENTS.md`, 2026-12-21).
  - **Batches of 25** to Cloudflare: it sometimes rejects a larger batch as "input too big", and accepts the same batch on the next try. A failed run removes its collection, so it can simply be run again.
- Rejected: the full title, because it is 475 tokens and larger than most chunks. XLM-RoBERTa's tokenizer, because it does not match the embedding model.

## 2026-12-20: Experiment files instead of run config files, state in bind mounts (one file for everything superseded, see 2026-12-21)
- Why:
  - **One experiment file** (`experiments/<name>.yaml`) holds every setting except secrets, for both the chunker and the backend. The active one is named in `experiments/active.txt`. Normally there is one, and git history keeps its versions. When two ideas compete, both files sit side by side, so a coding agent can compare and mix them.
  - **Collections by role and kind** (`chunks-<variant>`, `questions-<variant>`): the experiment file switches them with one line, and every change is recorded with its numbers in `EXPERIMENTS.md`.
  - **Bind mounts under `data/`** for the sources, Chroma and Phoenix: the data can be inspected and survives `docker compose down`.
  - **Pinned images:** Chroma 1.5.9 and Phoenix 23.2.0, so runs are reproducible.
- Rejected:
  - Separate `backend.yaml` and `chunker.yaml`, because one experiment is one set of choices.
  - Named Docker volumes, because they are harder to inspect.
- Supersedes: the "run config files" part of the entry below.

## 2026-12-20: Keep our own structural splitter, not Docling
- Why: our splitter cuts only between legal units (bekezdés, pont, alpont), so it never cuts mid-word, and each chunk keeps the exact reference an answer cites.
- Rejected: Docling's HybridChunker. It does not read plain text, and on EUR-Lex HTML it sees generic paragraphs and loses the bekezdés and pont labels.

## 2026-12-20: Docker Compose services, Chroma, and run config files (run config files superseded, see above)
- Why:
  - **Services:** each part (chunker, backend, MCP, frontend, eval) can be run and replaced on its own. The chunker and eval run on demand.
  - **Chroma, one collection per experiment:** collections can be switched by editing one config line, and different versions of the data never mix.
  - **JSONL archives in git:** they reproduce every run without running a database.
  - **Run config files:** everything except the secrets is in YAML, and it is re-read on every request, so models and prompts can be switched between test runs without a restart.
  - **Phoenix:** it traces LangChain and LangGraph with a few lines of setup.
- Rejected:
  - A numpy index file, because Chroma is just as simple to run in Compose and leaves room for more collections.
  - Postgres for the generated questions, because it is too heavy for this project.
  - Starting Ollama in Compose, because the models come from cloud providers or a host Ollama that the user runs.

## 2026-12-20: Fixed graph with LLM routing, and a fine calculator as the non-retrieval tool
- Why:
  - **Fixed graph:** each node can be tested and measured on its own. The law-in-force paper (`RESEARCH.md`) found that a tool-using agent did worse than a fixed pipeline (recall at 1 of 15% against 23%).
  - **Fine calculator:** the fine rules in Articles 99 and 101 are a closed formula. LLMs often read an upper limit the wrong way round, and the higher-or-lower rule changes with company size.
- Rejected:
  - A free ReAct loop, because it is less predictable and harder to evaluate.
  - An applicability-date tool and a definition lookup as the non-retrieval tool, because both are closer to retrieval.

## 2026-12-20: Build the whole project first, improve retrieval later by measurement
- Why: the assignment is graded on a working end-to-end system. The project first ships with the existing structural chunking (512) and dense search only. Retrieval improvements from `RESEARCH.md` come after that, and each one is kept only if the benchmark (tests A–F) shows it helps.
- Rejected: tuning retrieval before the rest exists, because there would be nothing to measure it in yet.

## 2026-12-20: Develop on the cloud, with models that also run on local Ollama

| | Cloud (development) | Local Ollama |
|---|---|---|
| LLM | `gemma4:31b` on Ollama Cloud | `gemma4:e4b` |
| Embeddings | `@cf/qwen/qwen3-embedding-0.6b` on Cloudflare | `qwen3-embedding:0.6b` |

- Why: the assignment requires an open-source model that runs locally and forbids paid APIs. The laptop (16 GB RAM, no GPU) cannot run the large LLM. Ollama Cloud does not serve embeddings (tested), and Cloudflare hosts Qwen3-Embedding 0.6B with a free daily quota. The same model runs on local Ollama, so one Chroma collection works with both setups. The OpenAI-compatible API is used everywhere, so switching only changes `.env`.
- Rejected: `gpt-oss`, because it scores lower and does not fit the laptop. Hugging Face, because it has no free credits. OpenRouter and Groq are set aside and may be reconsidered at the end.
- Limits: changing the embedding model means embedding all documents again. Results from the 31B do not carry over to the E4B, so the final evaluation runs on both.
- Open: Cloudflare is untested, Ollama Cloud may not stay free, and the Hungarian quality of both models is unmeasured.

## 2026-12-19: Chunk articles along their legal structure
- Why: an article within the token limit stays whole. A larger one is split into bekezdés, pont, then alpont, and neighbouring parts are packed up to the limit. Each chunk repeats the article title and lead-in, because a point means nothing without them.
- Rejected: fixed-size windows, because they lose the exact reference an answer has to cite. One chunk per article, because half of them exceed 512 tokens.
- Open: the limit (512 or 1024) needs a retrieval test.
