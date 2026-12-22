# Decisions

Why things are the way they are, compressed. Superseded choices are dropped; git history has the full log. Add new entries at the top of their section as `- **Decision** (date): why. Rejected: what and why.`

## Plan and models

- **Whole project first, retrieval improved later by measurement** (2026-12-20): the assignment is graded on a working end-to-end system. Phase 3 keeps a retrieval change only if the benchmark shows it helps.
- **Extra sources in phase 4** (2026-12-21): the assignment is complete after the evaluation (phase 2). The design is re-specified when phase 4 starts; starting point below.
- **Gemma 4 + Qwen3-Embedding 0.6B, OpenAI-compatible API everywhere** (2026-12-20): open models, no paid APIs. Develop on `gemma4:31b` (Ollama Cloud) and Cloudflare embeddings; the same embedding model runs on local Ollama, so one Chroma collection serves both. Final evaluation on both 31B and `gemma4:e4b`. Rejected: `gpt-oss` (fails structured output, see `EXPERIMENTS.md`), Hugging Face, OpenRouter, Groq.

## Ingest

- **Structural chunking, own splitter** (2026-12-19/20): an article within the limit stays whole; larger ones split at bekezdés, pont, alpont and are packed to the limit, repeating title and lead-in. Keeps exact citable references. Rejected: fixed windows, one chunk per article, Docling (loses bekezdés/pont labels).
- **Embed short title + divisions + text, measured with Qwen3's tokenizer** (2026-12-21): context for ~30 tokens; the tokenizer matches the embedder. Batches of 25 to Cloudflare. Rejected: the 475-token full title, XLM-RoBERTa's tokenizer.
- **LLM ingest graph** (2026-12-21): a LangGraph pipeline sends each article to the LLM, which writes questions and toolbox entries. Phoenix traces each run; a run refuses to start without Phoenix (OTLP over HTTP).
- **Questions per article by size** (2026-12-21): 2 per started 500 tokens, 2–10, half formal, half everyday. Answers capped by `max_tokens`, chains retried.
- **Tool kinds are code, entries are data** (2026-12-21): the LLM fills a fixed schema (e.g. `fine_calculator` tiers with per-size rules and source paragraphs); code checks every number against the cited paragraph, and the backend loads only `reviewed` entries. Structured output, not an agent; a failed validation goes back to `analyse` with the error, and a retry asks only for the entries. Rejected: LLM-written tool code, hand-coded fine rules.
- **Resources via LangGraph runtime context** (2026-12-21), in ingest and the RAG subgraph: tests pass in-memory Chroma and fake embedders without patching.

## Configuration and layout

- **Two configs: ingest and serving** (2026-12-21): an ingest change needs a new run; a serving change applies on the next question (re-read per request). The serving config names only the run, and the backend takes the run's embedding model.
- **Every text an LLM reads is in the configs** (2026-12-21): prompts, tool/argument/field descriptions, labels. Schema classes keep types in code; `shared.schema_texts.described` adds the descriptions. A wording change is an experiment, not a code change.
- **Docker Compose, Chroma, bind mounts under `data/`, JSONL archives in git, pinned images** (2026-12-20): services run and replace independently; data is inspectable and survives `down`. `toolbox/` is bind-mounted so a kind change needs no rebuild. Ollama is not in Compose.
- **Code under `src/<service>/` as flat packages, tests under `tests/` mirroring it** (2026-12-21): tests and `src/shared/` are mounted, so each build context stays its own folder.

## Serving workflow

- **Fixed graph with LLM routing** (2026-12-20): each node testable and measurable; a tool-using agent did worse in the literature. Rejected: free ReAct loop.
- **Fine calculator as the non-retrieval tool** (2026-12-20): Articles 99/101 are a closed formula LLMs often get wrong (higher vs. lower cap by company size). Company size and turnover are optional, so a missing input is named instead of guessed.
- **One tool round per sub-question; citations by regex on the answer** (2026-12-21): predictable and testable; the answer stays plain markdown. A bounded loop may return in phase 3 if the benchmark shows one round misses. Tools live in `src/backend/tools/`, keeping `shared` free of LangChain.
- **RAG subgraph** (2026-12-21): token cap counted with the run's tokenizer, filled in rank order skipping hits that do not fit; grouped by article, chunks in act order; text from the run's `chunks.jsonl`. `search_ai_act` returns formatted text for the LLM plus a structured artifact.
- **History per websocket connection, read only by `analyse` and `answer`** (2026-12-21): for follow-ups. Questions and final answers only; limits 15 messages / 4,000 chars. Research still uses only the new question. MCP `ask` is stateless.
- **LLM writes the reply to off-topic messages** (2026-12-21): a fixed text read as rigid for greetings and thanks; the `refuse` prompt forbids answering or stating anything about the regulation.

## Interfaces

- **`/health` is a plain 200; JSON websocket protocol** (2026-12-21): typed messages (`node`, `sources`, `token`, `retry`, `answer`/`error`) on one connection per chat. Answer tokens stream; a draft the check rejects is cleared with `retry`.
- **MCP server inside the backend process, stateless streamable HTTP on port 8001** (2026-12-21): serves the research node's own tools from the current config (low-level `Server`, `mcp` 2.x), plus `ask`, which returns steps with timings.
- **Frontend reads each chat's websocket in its own thread** (2026-12-21): Streamlit reruns on every click would otherwise cut answers. One question at a time per chat. Known gap: connections stay open until restart. No frontend unit tests.
- **One Phoenix session per websocket connection, per ingest run, and `mcp` for all MCP calls** (2026-12-21).

## Evaluation

- **Functional evaluation on a labelled mini set of 21 Hungarian questions, scored by a gemma4 judge** (2026-12-22): the 14 Hungarian questions the load test answered, reused, plus 7 new ones (`qa-e`) for the missing types: out of scope, everyday wording, prohibited practices, several articles with a deadline, an exact reference, a rule changed in 2026, and a fine for a large company and an SME in one question (two calculator calls). One over the assignment's 10–20, kept so that every demo question of `SPEC.md` is in the set. Each has a hand-written label of what a correct answer must contain, taken from the consolidated text, because some web reference answers are out of date. The nodes are measured against the labels and the answers judged in `research/functional-eval.ipynb`; `eval load --dataset` runs only the new questions. Rejected: judging all 118 load-test answers, which are mostly English web questions with partly outdated references. Known limit: the judge is the same model that answered (self-preference bias), so every verdict is also checked by hand.
- **Load test: all collected questions at once through MCP `ask`, timed in the backend** (2026-12-22): 115 web questions (`qa-a`–`qa-c`) plus 3 fine questions (`qa-d`), with reference answers saved for later judging. The thread pool is raised to 50 (`RUNS_AT_ONCE`); `latency.md` separates queue wait from graph time. A LangChain callback handler (`backend/timings.py`) records each node's LLM and tool time, so the eval needs only MCP.

## Phase 4 starting point: sources as extensions of retrieved articles

From 2026-12-21, to be re-specified. Only the consolidated act is searched; each retrieved article gets at most one change and one recital, outside the token cap:
- **Change:** the 2026/1744 Article 1 change point naming that article (exact lookup, no LLM), instructions only without the quoted wording (the consolidated text has it), with the 2026/1744 recital that names the article.
- **Recital:** the nearest 2024/1689 recital by embedding, linked at ingest and stored in the archive.
- Citations name the act, so "1. cikk" of the amending act is not read as Article 1. Extensions never feed the calculator.
- Rejected: a "what changed?" tool (may not be called), a searchable recitals collection (competes with articles), LLM-written recital links.
