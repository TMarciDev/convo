# Roadmap

The ordered list of tasks that takes us from the current state to the spec. Each task should fit in one session and have a check that clearly passes or fails.

Later tasks can stay rough until the earlier ones have answered their open questions. Finished tasks are ticked, and git history holds the details.

Tasks are numbered `<phase>.<task>`, for example 1.3, so that they can be referred to by number. A number never changes once given. A task added later takes the next free number in its phase, even if it is listed earlier, and a split task becomes a and b, for example 1.7a and 1.7b.

Task format:

```markdown
- [ ] **1.1 Task name**
  - Goal: the result, in one sentence
  - Check: the command to run and what passing looks like
```

## The big picture

Four phases. The assignment in `task_overview.md` is complete at the end of phase 2. Phases 3 and 4 improve it, and only by measurement (see `DECISIONS.md`, 2026-12-20).

1. **Minimal agentic RAG chatbot.** Services run by Docker Compose (see `SPEC.md`).
   - One source: the consolidated AI Act, which already has the 2026 amendments merged in.
   - An on-demand chunker: structural chunks (512), two generated questions per chunk, one Chroma collection per run and an archive in git.
   - A FastAPI backend with the LangGraph main workflow and the RAG subgraph, plus an MCP server on its own port.
   - A Streamlit frontend and Phoenix tracing.
2. **Evaluation and stress testing**, as an on-demand `eval` service.
   - Retrieval: the generated questions, labelled with the chunk they came from, some of them checked by hand. Measures context relevance: recall at 1, 5 and 10, MRR, context tokens.
   - Answers: 10–20 harder questions (several articles, everyday wording, upper limits, out of scope), scored by an LLM judge.
   - Load: 50–200 queries, latency per node, the main bottleneck and 1–2 optimizations.
   - The README sections the assignment asks for.
3. **More sources.** The recitals of the original act and the amending act 2026/1744, each in its own index or tool, so the bot can explain why a rule exists and what changed. Possibly as subagents that the main workflow calls. See `RESEARCH.md`, "Each source has one role".
4. **Smarter retrieval.** The retrieval tests A–F and the optional components from `RESEARCH.md` (query rewriting, exact-reference lookup, point-level index, BM25, reranking), each kept only if the phase 2 benchmark shows it helps.

## Phase 1: minimal chatbot

- [x] **1.1 Measure article sizes and build the chunking logic**
  - Goal: know how many articles need splitting, and have a tested splitter the app can reuse
  - Check: `python -m unittest discover tests` passes with no skipped tests
- [x] **1.2 Write the spec for phase 1**
  - Goal: `SPEC.md` describes the user, the services, the workflow nodes, the tools and the success criteria, agreed in an interview
  - Check: the spec's "Open questions" section is empty
- [ ] **1.3 Project skeleton**
  - Goal: `compose.yaml` with `chroma` and `phoenix`; the `chunker` service, with `src/chunking.py`, `src/download-eurlex.py` and their tests moved into it; `.env.example` reduced to secrets; a README with the run commands; the commands in `CLAUDE.md` updated
  - Check: `docker compose up chroma phoenix` starts both, and the chunker's tests pass in its container
- [ ] **1.4 Chunker: chunks into Chroma**
  - Goal: `docker compose run --rm chunker` downloads an act by its CELEX number, chunks it, embeds it into a new named collection and writes the run archive
  - Check: the `structural-512` collection has the same number of chunks as `chunks.jsonl`, and the top hit for "tiltott MI-gyakorlatok" is in Article 5. A second act builds too.
- [ ] **1.5 Chunker: question generation**
  - Goal: a LangChain chain writes one formal and one everyday question per chunk into `questions.jsonl`
  - Check: every chunk has two questions, each pointing to an existing chunk, and the run appears in Phoenix
- [ ] **1.6 Fine calculator tool**
  - Goal: `calculate_max_fine` as specified, with no LLM
  - Check: unit tests pass for every tier and company size, for the point where the two caps cross, and for a missing turnover
- [ ] **1.7 RAG subgraph and search tool**
  - Goal: the `embed` → `search` → `assemble` subgraph over the active collection, used through `search_ai_act`
  - Check: unit tests with a fake embedder pass for the grouping, the removal of contained hits and the token cap
- [ ] **1.8 Main workflow**
  - Goal: the six-node graph with conditional routing, parallel research and the citation check, one node per file
  - Check: unit tests with a fake LLM pass for every route: refuse, single, multi-part, and a failed citation followed by a retry
- [ ] **1.9 Backend service**
  - Goal: FastAPI with `/health` and the streaming `/ws`, runs in a thread pool, the run config re-read on every request, and Phoenix tracing
  - Check: `/health` opens in a browser; a test client gets one message per node, then the answer; two questions run at the same time; a changed model in `config/backend.yaml` takes effect without a restart
- [ ] **1.10 MCP server**
  - Goal: `search_ai_act`, `calculate_max_fine` and `ask` on their own port
  - Check: an MCP client lists the three tools and calls each one
- [ ] **1.11 Streamlit frontend**
  - Goal: dark theme, new chat, chat list, markdown answers, the disclaimer and the step expander
  - Check: with the real models, the five demo questions in `SPEC.md` get correct, cited answers

## Phase 2: evaluation and stress testing

Rough until phase 1 is done. These requirements are fixed already:
- **Load test:** run all 50–200 queries on the cloud model, and a smaller sample on local `gemma4:e4b`, because a full local run on the laptop CPU could take hours. Report both, with latency per node.
- **Bottleneck:** name the main bottleneck from the per-node latencies, and propose 1–2 concrete optimizations, ideally with one of them measured.

## Phase 3: more sources

Rough until phase 2 is done.

## Phase 4: smarter retrieval

Rough until phase 2 is done.
