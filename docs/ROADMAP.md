# Roadmap

The ordered list of tasks that takes us from the current state to the spec. Each task should fit in one session and have a check that clearly passes or fails.

Later tasks can stay rough until the earlier ones have answered their open questions. Finished tasks are ticked, and git history holds the details.

Tasks are numbered `<phase>.<task>`, for example 1.3, so that they can be referred to by number. The numbers follow the listed order. When a task is added, split or dropped, the tasks after it are renumbered, and every reference to them in the docs and configs is updated.

Task format:

```markdown
- [ ] **1.1 Task name**
  - Goal: the result, in one sentence
  - Check: the command to run and what passing looks like
```

## The big picture

Four phases. The assignment in `task_overview.md` is complete at the end of phase 2. Phase 3 improves it, and only by measurement (see `DECISIONS.md`, 2026-12-20). Phase 4 adds sources (see `DECISIONS.md`, "The extra sources move to phase 4").

1. **Minimal agentic RAG chatbot.** Services run by Docker Compose (see `SPEC.md`).
   - One source: the consolidated AI Act, which already has the 2026 amendments merged in.
   - An on-demand ingest pipeline (LangGraph): structural chunks (512), questions and toolbox entries generated per article by an LLM, Chroma collections per run and an archive in git.
   - A FastAPI backend with the LangGraph main workflow and the RAG subgraph, plus an MCP server on its own port in the same process.
   - A Streamlit frontend and Phoenix tracing.
2. **Evaluation and stress testing**, as an on-demand `eval` service.
   - Retrieval: the generated questions, labelled with the article they came from, some of them checked by hand. Measures context relevance: recall at 1, 5 and 10, MRR, context tokens.
   - Answers: 10–20 harder questions (several articles, everyday wording, upper limits, out of scope), scored by an LLM judge.
   - Load: 50–200 queries, latency per node, the main bottleneck and 1–2 optimizations.
   - The README sections the assignment asks for.
3. **Smarter retrieval.** The retrieval tests A–F and the optional components from `RESEARCH.md` (query rewriting, exact-reference lookup, point-level index, BM25, reranking), each kept only if the phase 2 benchmark shows it helps. Also suggested questions from a questions collection.
4. **More sources**, so the bot can explain what changed and why a rule exists: the amending act (EU) 2026/1744 (its change points and recitals) and the recitals of the original act (EU) 2024/1689. A first design is in `DECISIONS.md` (2026-12-21).

## Phase 1: minimal chatbot

- [x] **1.1 Measure article sizes and build the chunking logic**
  - Goal: know how many articles need splitting, and have a tested splitter the app can reuse
  - Check: `python -m unittest discover tests` passes with no skipped tests
- [x] **1.2 Write the spec for phase 1**
  - Goal: `SPEC.md` describes the user, the services, the workflow nodes, the tools and the success criteria, agreed in an interview
  - Check: the spec's "Open questions" section is empty
- [x] **1.3 Project skeleton**
  - Goal: `compose.yaml` with `chroma` and `phoenix`, pinned and stored in bind mounts under `data/`; the `chunker` service, with `src/chunking.py`, `src/download-eurlex.py` and their tests moved into it, and `data/` and `experiments/` mounted; `.env.example` reduced to secrets; the research code pointed at the chunker; a README with the run commands; the commands in `CLAUDE.md` updated
  - Check: `docker compose up chroma phoenix` starts both, and the chunker's tests pass in its container with none skipped
- [x] **1.4 Chunker: the AI Act into Chroma**
  - Goal: `docker compose run --rm chunker` reads the active experiment file (or the one named with `--experiment`), finds the act in `data/sources/` or downloads it (and stops with an error if it cannot), chunks it with each chunk's path (act, divisions, article, refs), embeds the path and text into `chunks-<run>` and writes the run archive
  - Check: `chunks-structural-512` has the same number of chunks as `chunks.jsonl`, every chunk has its act and divisions, and the top hit for "tiltott MI-gyakorlatok" is in Article 5
- [x] **1.5 Ingest graph and split configs**
  - Goal: the `chunker` service becomes `ingest`, a LangGraph graph (`fetch` → `parse` → per-article `chunk` → `embed` → `archive`) traced in Phoenix; the experiment file splits into `experiments/ingest/<run>.yaml` and `experiments/serving/<name>.yaml`; `docker compose run --rm ingest <run>` builds a run
  - Check: the tests pass in the container and Pyright reports 0 errors; a rebuilt AI Act run has the same chunks as `structural-512`; its trace in Phoenix shows a span per node and per article
- [x] **1.6 Ingest: other EUR-Lex layouts**
  - Goal: the parser also reads the older and other layouts of consolidated acts: points in tables (`dlist-term`, `dlist-definition`, as in the GDPR 02016R0679-20160504) and nested `div.list` (as in the DSA 02022R2065-20221027)
  - Check: unit tests pass for both layouts with no text lost, and `docker compose run --rm ingest gdpr-test` builds a run
- [x] **1.7 Ingest: article analysis and questions**
  - Goal: the `analyse` node, a LangChain chain with structured output, writes questions per article (formal and everyday, as many as the article's size calls for) into `questions.jsonl` and `questions-<run>`, and returns the tool entries it finds; a minimal dataset mode for fast development: an optional `articles` list in the ingest config keeps only those articles (for example 1–5, 99 and 101: the beginning and the fine articles the toolbox is built from), and all later steps, the collections included, see only them
  - Check: with a fake LLM the graph tests pass; a minimal run (`structural-512-mini`) has chunks and questions only for the listed articles; on the full AI Act every article has its questions, `questions-<run>` has as many entries as `questions.jsonl`, and the LLM calls appear in the Phoenix trace
- [x] **1.8 Toolbox and the fine calculator**
  - Goal: the shared `toolbox/` package with the `fine_calculator` kind (schema and function), the `validate` node with a retry edge (a mismatch goes back to `analyse` with the error, up to the configured number of retries, and only then stops the run), and `toolbox.yaml` in the archive with a `reviewed` flag per entry
  - Check: with a fake LLM, graph tests pass for an entry that is corrected on retry and for one that still fails after the last retry; on the AI Act the entries come from Articles 99 and 101 and pass validation; after review, unit tests pass for every tier and company size, for the point where the two caps cross, and for a missing turnover
- [x] **1.9 RAG subgraph and search tool**
  - Goal: the `embed` → `search` → `assemble` subgraph over the served run's `chunks-<run>`, used through `search_ai_act`, with queries embedded by the run's embedding model
  - Check: unit tests with a fake embedder pass for the grouping, the removal of contained hits and the token cap
- [x] **1.10 Main workflow**
  - Goal: the six-node graph with conditional routing, parallel research and the citation check, one node per file; `research` uses `search_ai_act` and one tool per kind built from the reviewed toolbox entries
  - Check: unit tests with a fake LLM pass for every route: refuse, single, multi-part, and a failed citation followed by a retry
- [x] **1.11 Backend service**
  - Goal: FastAPI with `/health` and the streaming `/ws`, runs in a thread pool, the active serving config re-read on every request, and Phoenix tracing
  - Check: `/health` opens in a browser; a test client gets one message per node, then the answer; two questions run at the same time; a changed model in the active serving config takes effect without a restart
- [x] **1.12 MCP server**
  - Goal: `search_ai_act`, `calculate_max_fine` and `ask` on their own port, served by the backend process
  - Check: an MCP client lists the three tools and calls each one
- [x] **1.13 Conversation history**
  - Goal: each `/ws` connection keeps its visible messages, and each question gets the newest of them, at most `history.max_messages` (15) and `history.max_chars` (4,000), in the `analyse` and `answer` prompts
  - Check: unit tests pass for the trimming, for both prompts getting the history, for a second question on one connection getting the first turn, and for a new connection starting empty
- [x] **1.14 Streamlit frontend**
  - Goal: dark theme, new chat, chat list (one websocket connection per chat, kept in the session), markdown answers, the disclaimer and the step expander
  - Check: with the real models, the five demo questions in `SPEC.md` get correct, cited answers

## Phase 2: evaluation and stress testing

Rough until phase 1 is done. These requirements are fixed already:
- **Load test:** run all 50–200 queries on the cloud model, and a smaller sample on local `gemma4:e4b`, because a full local run on the laptop CPU could take hours. Report both, with latency per node.
- **Bottleneck:** name the main bottleneck from the per-node latencies, and propose 1–2 concrete optimizations, ideally with one of them measured.

## Phase 3: smarter retrieval

Rough until phase 2 is done. This requirement is fixed already:
- **Exact-reference lookup:** a question that names an article, paragraph or point ("5. cikk (1) bekezdés a) pont") gets that text, because the search does not find it by its number. Then the exact-reference demo question of phase 1 passes (see `EXPERIMENTS.md`, 2026-12-21).

## Phase 4: more sources

Rough until phase 3 is done.
