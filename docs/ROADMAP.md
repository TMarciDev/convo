# Roadmap

The ordered list of tasks that takes us from the current state to the spec. Each task should fit in one session and have a check that clearly passes or fails.

A later task gets its check when the task before it is done. Finished tasks are ticked and kept to one line; git history holds the details.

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
   - Load: the questions of `data/eval/` (118 in the first run), all at once, with the latency per node, the main bottleneck and 1–2 optimizations.
   - Retrieval: the generated questions, labelled with the article they came from. Measures context relevance: recall at 1, 5 and 10, MRR, context tokens.
   - Answers: a mini set of 21 Hungarian questions, the nodes measured against labels and the answers scored by a gemma4 judge.
   - The README sections the assignment asks for.
3. **Smarter retrieval.** The retrieval tests A–F and the optional components from `RESEARCH.md` (query rewriting, exact-reference lookup, point-level index, BM25, reranking), each kept only if the phase 2 benchmark shows it helps. Also the exact-reference lookup and suggested questions from a questions collection.
4. **More sources**, so the bot can explain what changed and why a rule exists: the amending act (EU) 2026/1744 (its change points and recitals) and the recitals of the original act (EU) 2024/1689. The starting design is in `DECISIONS.md` (2026-12-21).

## Phase 1: minimal chatbot

- [x] **1.1 Article sizes and the structural splitter**: how many articles need splitting, and a tested splitter
- [x] **1.2 Spec for phase 1**: `SPEC.md` agreed in an interview
- [x] **1.3 Project skeleton**: Compose with pinned `chroma` and `phoenix`, state in `data/`, secrets in `.env`
- [x] **1.4 The AI Act into Chroma**: chunks with their path embedded into `chunks-<run>`, and the run archive
- [x] **1.5 Ingest graph and split configs**: `ingest` as a traced LangGraph graph; separate ingest and serving configs
- [x] **1.6 Other EUR-Lex layouts**: the parser also reads the GDPR and DSA layouts
- [x] **1.7 Article analysis and questions**: questions per article by size, and the minimal dataset mode
- [x] **1.8 Toolbox and the fine calculator**: the `fine_calculator` kind, `validate` with retries, reviewed `toolbox.yaml`
- [x] **1.9 RAG subgraph and search tool**: `embed` → `search` → `assemble`, used through `search_ai_act`
- [x] **1.10 Main workflow**: six nodes, conditional routing, parallel research, citation check
- [x] **1.11 Backend service**: `/health`, streaming `/ws`, config re-read per question, Phoenix tracing
- [x] **1.12 MCP server**: `search_ai_act`, `calculate_max_fine` and `ask` on port 8001
- [x] **1.13 Conversation history**: per connection, within the `history` limits, in `analyse` and `answer`
- [x] **1.14 Streamlit frontend**
  - Goal: chats, streamed markdown answers, disclaimer and step expander
  - Check: with the real models and the current `baseline` prompts, the four demo questions in `SPEC.md` get correct, cited answers, recorded in `EXPERIMENTS.md`

## Phase 2: evaluation and stress testing

The questions are in `data/eval/qa-*.jsonl`: a–c are 115 questions with reference answers collected from the web, asked as they are (mostly English), d holds 3 fine questions with a known tier, and e holds 7 Hungarian questions of the functional evaluation (2.2).

- [x] **2.1 Load test with per-node timings**
  - Goal: the backend records each node run (also each parallel research and each RAG subgraph node) with its start, its seconds and its LLM and tool seconds, in the `answer` and `error` messages and so in MCP `ask`; the on-demand `eval` service sends every question of `data/eval/qa-*.jsonl` at the same time through MCP `ask` and writes `data/eval/results/<time>-<serving>-<model>/` with `answers.jsonl` (each question, its reference answer and the whole graph output, for the LLM judge), `run.json` and `latency.md` (per question: wait, setup and graph time; per node: mean, p50, p95, max, LLM and tool time)
  - Check: the backend tests pass and Pyright reports 0 errors; `docker compose run --rm --build eval load` on the cloud model writes 118 answers and a `latency.md` that names the slowest node; `docker compose run --rm eval load --sample 10` on local `gemma4:e4b` writes one too
- [ ] **2.2 Functional evaluation**
  - Goal: a mini set of 21 Hungarian questions (the 14 answered Hungarian questions of the 2.1 run and 7 new ones in `qa-e.jsonl`), labelled in `data/eval/functional/labels.jsonl` with their category, the expected route, articles and fine; `research/functional-eval.ipynb` measures the nodes (scope, fine, retrieved articles, citation check) and has a gemma4 judge (`experiments/eval/judge.yaml`) score each answer as correct, partly correct, wrong or correctly declined
  - Check: the eval tests pass and Pyright reports 0 errors; `docker compose run --rm --build eval load --dataset qa-e` answers the 7 new questions; the notebook runs end to end with all 21 verdicts in `data/eval/functional/judge.jsonl`, and the README table is filled
- [ ] **2.3 Context relevance**
  - Goal: the generated questions of the served run's `questions.jsonl`, each labelled with its article and without the few with non-Latin characters (see `EXPERIMENTS.md`, 2026-12-21), sent through MCP `search_ai_act`: recall at 1, 5 and 10, MRR and context tokens, at article level
  - Check: set when 2.2 is done
- [x] **2.4 Bottleneck and optimizations**
  - Goal: the main bottleneck named from the per-node latencies of 2.1, and 1–2 concrete optimizations, ideally with one of them measured
  - Check: set when 2.3 is done
- [ ] **2.5 README**
  - Goal: the README sections the assignment asks for: the problem and objectives, the architecture and design decisions, the functional evaluation results, the performance test results, and installation and run instructions
  - Check: set when 2.4 is done

## Phase 3: smarter retrieval

Tasks are written when phase 2 is done.

## Phase 4: more sources

Tasks are written when phase 3 is done.
