# Specification

The source of truth for what we are building: the user and their problem, the expected behaviour, the architecture, what is out of scope, and the criteria for success.

It describes the target, not the progress. It changes only when we agree to change the goal. Phase 1 (see `ROADMAP.md`) was agreed on 2026-12-20, apart from the items under "Open questions". Phases 2–4 are summarised at the end and are specified when they start.

## The user and the problem

- **User:** compliance and legal staff at Hungarian organisations that build, sell or use AI systems.
- **Need:** precise answers about the AI Act in Hungarian, cited down to the point, that they can check against the text. Questions are often about obligations, deadlines, definitions and fines.
- **Why it is hard:** the regulation is long (113 articles, 13 annexes) and was amended in 2026. Answers often depend on several articles, and the questions use everyday wording that does not match the regulation's language.
- **Why agentic RAG:**
  - Retrieval grounds the answer in the current text, and the user can check it.
  - The agent decides whether a question is in scope.
  - It splits questions that touch several articles into sub-questions.
  - It uses a calculator for fines instead of letting the LLM do the arithmetic.
  - It checks its own citations before answering.

## Design principles

- **Simple code:** minimal, clean code. Readability matters more than speed.
- **Existing tools:** use LangChain, LangGraph, FastAPI, Chroma, the MCP SDK, Streamlit and Phoenix instead of custom code.
- **One concern per file**, in folders that leave room for more, such as `tools/` and `graph/nodes/`.
- **Docker Compose runs everything.** Every service we write has its own Dockerfile.
- **No model server in the stack:** the models are cloud providers or a local Ollama that the user runs on the host.

## Source

- Only the consolidated AI Act of 2026-07-27, which already includes the 2026 amendments.
- It is informational, not legally authentic. The UI says so, and that the bot does not give legal advice.

## Behaviour

- Questions and answers are in Hungarian.
- Each question is answered on its own. The chat history is shown but not used as context.
- Every claim in an answer cites its source, for example "5. cikk (1) bekezdés a) pont". The bot cites only text it retrieved.
- If the retrieved text does not answer the question, the bot says so instead of guessing.
- A question outside the AI Act gets a short refusal that says what the bot covers.
- **Fines:**
  - The bot states the maximum fine and shows how it was worked out.
  - It always adds that the actual amount is set case by case.
  - If the turnover or the company size is missing, it asks for it instead of assuming it.

## Services

| Service | Port | Runs | Built by us |
|---|---|---|---|
| `chroma` | 8010 | always | no (official image) |
| `phoenix` | 6006 | always | no (official image) |
| `backend` | 8000 | always | yes |
| `mcp` | 8001 | always | yes (same image as `backend`, different command) |
| `frontend` | 8501 | always | yes |
| `ingest` | none | on demand: `docker compose run --rm ingest <run>`, after `chroma` and `phoenix` are up (it stops with an error if Phoenix is down) | yes |
| `eval` | none | on demand (phase 2) | yes |

### Configuration: experiment files

- `.env` holds only the secrets (API keys).
- **Everything else is in experiment files, of two kinds**, because they change at different speeds and cost:

| | Ingest config | Serving config |
|---|---|---|
| File | `experiments/ingest/<run>.yaml`; its name is the run's name | `experiments/serving/<name>.yaml`; the active one is named in `experiments/active.txt` |
| Holds | the act (CELEX number and language); optionally, the articles to keep (a minimal dataset for fast development; all articles if left out); the chunk token limit (512); the embedding model (base URL, model, tokenizer); the LLM for the article analysis (base URL, model, temperature) and its prompt; how many questions per article | the run to serve; the LLM (base URL, model, temperature); the retrieval settings: top-k (8) and the token cap (3,000); the citation retries (1) and the most sub-questions (4); one prompt per LLM node |
| Changing it means | a new run: chunking, embedding, questions and toolbox are built again | nothing: the backend re-reads it on every request, so it takes effect on the next question, without a restart |
| Read by | `ingest` | `backend` and `mcp` |

- **The serving config names only the run.** The backend takes the collections (`chunks-<run>`, `questions-<run>`), the toolbox and the embedding model from that run, so the query is always embedded with the collection's model.
- **Usually there is one file of each kind**, changed as the project evolves, and git history keeps its versions. When two ideas compete, both files sit side by side, so they can be compared and mixed.
- **Mounted, not built in:** `experiments/` is mounted into the containers, so editing a file needs no rebuild.

Every change to an experiment, and its numbers before and after, is recorded in `docs/EXPERIMENTS.md`.

**The tokenizer must match the embedding model.** The ingest pipeline measures the token limit locally with the tokenizer named in the ingest config, because the embedding APIs do not return token counts. Each model family splits text differently (Qwen3 needs about 1.7 times as many tokens as XLM-RoBERTa for the same Hungarian text), so a mismatched tokenizer makes the limit only approximate. When the embedding model changes, set `tokenizer` to the Hugging Face repository of the same model, for example:

| Embedding model | `tokenizer` |
|---|---|
| `@cf/qwen/qwen3-embedding-0.6b` (Cloudflare), `qwen3-embedding:0.6b` (Ollama) | `Qwen/Qwen3-Embedding-0.6B` |
| Qwen3-Embedding 4B or 8B | `Qwen/Qwen3-Embedding-4B` or `-8B` (the same tokenizer) |
| BGE-M3 | `BAAI/bge-m3` |

The tokenizer is downloaded once into `data/cache/`. Its speed does not depend on the model's size.

### Data: the ingest pipeline (LangGraph)

A command-line service, `docker compose run --rm ingest <run>`, that reads `experiments/ingest/<run>.yaml`. A run is one LangGraph graph. Its LLM calls are LangChain chains (prompt, model, structured output).

```
fetch ──▶ parse ──Send, one per article──▶ analyse ──▶ validate ──┐
                         └───────────────▶ chunk ─────────────────┤
                                                                  ▼
                                                     embed ──▶ archive ──▶ END
```

| Node | Does | Kind |
|---|---|---|
| `fetch` | Finds the act in `data/sources/`, or downloads it by its CELEX number. If the download fails, the run stops with an error. | Deterministic |
| `parse` | Splits the act into articles, with their titles and divisions. | Deterministic |
| `analyse` | Runs once per article, in parallel. The LLM returns, as structured output: questions about the article, half in the regulation's wording and half in everyday wording, 2 per started 500 tokens of the article (measured with the embedding tokenizer), at least 2 and at most 10; and the tool entries the article supports, if any (see "Toolbox"). Its output is capped, and an article is retried up to 3 times, because the model sometimes loops. | LLM, structured output |
| `validate` | Checks every tool entry against the article text: each number it extracted must appear in the paragraph it cites. A mismatch stops the run. | Deterministic |
| `chunk` | Runs once per article. Chunks it with the structural splitter, which decides whether it needs splitting. A chunk is never cut inside a legal unit, so never mid-word. | Deterministic |
| `embed` | Embeds the chunks into `chunks-<run>` and the questions into `questions-<run>`. | Embedding model |
| `archive` | Writes the run archive. | Deterministic |

**Phoenix is the hub:** each run is one trace, with a span per node and per article, including every LLM call's input, output, tokens and time. The graph can also be drawn as a Mermaid diagram for the README.

Each run is archived in git, and that archive is the source of truth. Chroma only serves it.

```
data/runs/<run>/           # e.g. structural-512
  ingest.yaml              # copy of the ingest config used, so the run can be reproduced
  act.json                 # celex, full title, short title
  chunks.jsonl             # id (<celex>:<article>:<n>), path (act, act_title, divisions), article, article_title, refs, text
  questions.jsonl          # id (<celex>:<article>:q<n>), article, kind (formal | everyday), question
  toolbox.yaml             # the tool entries, each with its kind, data, sources and a `reviewed` flag
  NOTES.md                 # written by hand: how it differs from the previous run, and its results
```

- **Each chunk carries its path:** the act (CELEX number and short title), its divisions (fejezet, szakasz), the article number and title, and the refs inside it.
- **What gets embedded:** the short title, the divisions and the chunk text. The token limit applies to the chunk text alone, measured with the embedding model's tokenizer.
- **Questions are per article,** labelled with the article they came from. Phase 2 measures retrieval at article level with them, and uses them as load test queries.
- **Collections are named `<kind>-<variant>`**, for example `chunks-structural-512` and `questions-structural-512`. Later sources follow the same pattern, such as `chunks-amendment-2026-1744`. They may move to another database after phase 2.
- **The same data never appears twice in one collection.**
- **No overwriting:** the pipeline refuses to overwrite an existing run or collection, so each experiment needs a new run name.
- **A collection records its embedding model,** and the backend embeds queries with it.

### Toolbox

The architecture has room for tools on several topics. A **tool kind** is code: a Pydantic schema for its data and a deterministic function that uses the data. A **toolbox entry** is data: what the LLM extracted from one article for one kind.

- The `analyse` node shows the LLM the kinds and their schemas, and the LLM decides which, if any, an article supports.
- The entries go into the run's `toolbox.yaml`. Each entry has `reviewed: false` until a person checks it against the text and sets it to `true`.
- **The backend loads only reviewed entries.** It builds one LangChain tool per kind, from all the reviewed entries of that kind.
- The kinds live in a shared `toolbox/` package, used by both `ingest` and `backend`.
- **Phase 1 has one kind,** `fine_calculator`. Later kinds could be, for example, an applicability-date lookup (Article 113) or a definition lookup (Article 3).

### Storage

All state is in bind mounts under `data/`, so it can be inspected and survives `docker compose down`:

| Folder | Holds | In git |
|---|---|---|
| `data/sources/` | downloaded acts | no |
| `data/runs/` | run archives | yes |
| `data/chroma/` | the Chroma database | no |
| `data/phoenix/` | Phoenix traces | no |

### Backend (FastAPI)

- `GET /health`: shows in a browser that the service, Chroma and the models are reachable.
- `WS /ws`:
  - The client sends a question.
  - The server streams one message per finished graph node (the node name and its output), then the final answer as markdown.
- **Concurrency:** the LangGraph run is synchronous and is moved off the event loop with Starlette's `run_in_threadpool` (and `iterate_in_threadpool` for the stream), so several runs can go at once.
- **Tracing:** Phoenix collects traces through OpenInference's LangChain instrumentation (`phoenix.otel.register(auto_instrument=True)`). This takes a few lines at startup, in both the backend and the ingest pipeline.

### MCP server

A separate file in the backend code, served on its own port with the official MCP Python SDK. It is used for testing, and it exposes:
- `search_ai_act`
- `calculate_max_fine`
- `ask`: runs the whole graph and returns the answer with its steps.

### Main workflow (LangGraph)

The graph's shape is fixed. The LLM decides the branches and the tool calls. A free ReAct loop was rejected (see `DECISIONS.md`). Each node is in its own file.

```
analyse ──out of scope──▶ refuse ──▶ END
   │ multi-part
   ├────────────────────▶ decompose ──┐
   │ single                           ▼
   └──────────────────────────▶ research (one per sub-question, in parallel)
                                      ▼
                                   answer ◀──citation failed, retry──┐
                                      ▼                              │
                                   check ────────────────────────────┘
                                      ▼
                                     END
```

| Node | Does | Kind |
|---|---|---|
| `analyse` | Decides whether the question is about the AI Act and whether it has several parts. | LLM, structured output |
| `refuse` | Writes the out-of-scope reply. | Template |
| `decompose` | Splits the question into sub-questions that can be answered independently. | LLM, structured output |
| `research` | Runs once per sub-question, in parallel (LangGraph `Send`). It chooses and calls the tools and stores their results in the state. | LLM with tools |
| `answer` | Writes the answer from the stored results, with citations. | LLM |
| `check` | Checks that every cited article appears in the retrieved text. On failure it returns to `answer` with the problem, up to the configured number of retries, then the answer goes out with a warning. | Deterministic |

The state holds the question, the route, the sub-questions, the tool calls with their results per sub-question, the draft answer and the check result.

### Tools

| Tool | Input | Output | From |
|---|---|---|---|
| `search_ai_act` | A query in Hungarian | The retrieved articles and chunks, with references and scores. It runs the RAG subgraph. | `backend/app/tools/` |
| `calculate_max_fine` | The breach tier, the worldwide annual turnover in EUR (optional) and the company size | The maximum fine, the rule applied and the articles. If the turnover is missing, it returns the missing input instead of a number. | the toolbox, kind `fine_calculator` |

`calculate_max_fine` is not retrieval, and no LLM does its arithmetic. The LLM picks the inputs from the question, and the kind's function computes the result from the reviewed entries. Each tier in an entry holds a fixed cap, a percentage of turnover, the rule per company size (the higher or the lower of the two amounts) and its source paragraph.

What the reviewed entries must say, as the AI Act states it (the calculator's tests check these cases):

| Tier | Fixed cap | % of turnover | Source |
|---|---|---|---|
| Prohibited practice | €35M | 7% | 99. cikk (3) |
| Operator obligations | €15M | 3% | 99. cikk (4) |
| Incorrect information to authorities | €7.5M | 1% | 99. cikk (5) |
| Provider of a general-purpose AI model | €15M | 3% | 101. cikk (1) |

- **Large company:** the cap is the higher of the two amounts.
- **SME or start-up, 99(6):** the lower of the two, in tiers (3)–(5).
- **Small mid-cap, 99(6a):** the lower of the two, in tiers (4) and (5) only.
- **SME or small mid-cap under Article 101:** the higher of the two amounts, with a note that the Article 99 relief does not cover Article 101.
- **Article 100** (fines on EU institutions) is out of scope.

### RAG subgraph

A separate LangGraph subgraph, called through `search_ai_act`:

1. `embed`: embeds the query.
2. `search`: queries the served run's `chunks-<run>` collection for the top-k chunks.
3. `assemble`:
   - Groups hits by article, keeping the best score per article.
   - Drops a hit whose text is already inside a higher-ranked one.
   - Caps the result at the configured number of tokens.

### Models

As in `DECISIONS.md` (2026-12-20): the LLM is Gemma 4 and the embedding model is Qwen3-Embedding 0.6B. All models are reached through the OpenAI-compatible API, with the LangChain OpenAI classes. The experiment files choose cloud or local Ollama. Tests use LangChain's fake chat model and a fake embedder, so they need no network.

### Frontend (Streamlit)

- Its own service, which talks to the backend over the websocket.
- **Layout:**
  - A dark theme by default (`.streamlit/config.toml`).
  - A sidebar with a "New chat" button and the list of chats, one of which is open. The chats live in the browser session only.
  - A chat that renders the answers as markdown, with links and lists.
  - The disclaimer under the input box.
- **Under each answer, an expander shows:**
  - the route the agent took;
  - the sub-questions;
  - each tool call with its input and output;
  - the retrieved chunks with their scores and references;
  - the check result.

### Code layout

```
compose.yaml
.env.example                  # secrets only
experiments/
  active.txt                  # the name of the active serving config
  ingest/structural-512.yaml  # one ingest config per run
  serving/baseline.yaml       # one serving config; more only when ideas compete
toolbox/                      # shared by ingest and backend
  kinds/                      # fine_calculator.py: schema and function, one file per kind
  load.py                     # reads toolbox.yaml, keeps the reviewed entries
backend/
  Dockerfile
  requirements.txt
  app/
    main.py                   # FastAPI: /health, /ws
    mcp_server.py             # MCP server, own port
    config.py                 # reads the active serving config and its run
    models.py                 # LLM and embedder from the config
    graph/
      state.py
      workflow.py             # wires the main graph
      nodes/                  # analyse.py, refuse.py, decompose.py, research.py, answer.py, check.py
    rag/
      state.py
      workflow.py             # wires the RAG subgraph
      nodes/                  # embed.py, search.py, assemble.py
    tools/                    # search_ai_act.py, toolbox.py (one tool per kind, from the reviewed entries)
  tests/
frontend/
  Dockerfile
  requirements.txt
  app.py
  .streamlit/config.toml
ingest/
  Dockerfile
  requirements.txt
  ingest/
    main.py                   # the command: builds one run
    config.py                 # reads experiments/ingest/<run>.yaml
    download.py               # finds or downloads an act by CELEX number
    chunking.py               # the structural splitter
    store.py                  # writes the Chroma collections and the archive
    graph/
      state.py
      workflow.py             # wires the ingest graph
      nodes/                  # fetch.py, parse.py, analyse.py, validate.py, chunk.py, embed.py, archive.py
  tests/
data/                         # bind-mounted, see "Storage"
  sources/
  runs/
  chroma/
  phoenix/
research/                     # one-off analyses, using the ingest code
```

The README holds only the commands to run the app for now.

## Out of scope for phase 1

- **Other sources:** the recitals, the amending act 2026/1744 and Hungarian national law.
- **Suggested questions:** suggesting follow-up questions from a questions collection (planned for later).
- **Conversation:** follow-up questions that rely on earlier turns.
- **Fines:** estimating the actual fine, and Article 100.
- **Retrieval improvements:** BM25, reranking, query rewriting and the exact-reference lookup.
- **Production features:** authentication, multiple users and production hardening.

## Success criteria for phase 1

1. The unit tests of `backend` and `ingest` pass in their containers. They cover:
   - the fine calculator, for every tier and company size and where the two caps cross;
   - every route of the main graph, using a fake LLM;
   - the RAG subgraph, using a fake embedder;
   - the ingest graph, using a fake LLM and a fake embedder;
   - the chunking.
2. `docker compose run --rm ingest <run>` builds a run: the chunks and questions collections, plus an archive in which every article has questions and the toolbox has `fine_calculator` entries for Articles 99 and 101 that pass validation. The run shows up as one trace in Phoenix. It also works for a consolidated EUR-Lex act other than the AI Act, given only its CELEX number.
3. `docker compose up`, and then:
   - `http://localhost:8000/health` reports healthy;
   - an MCP client lists the three tools and calls each one;
   - a run shows up as a trace in Phoenix.
4. With the real models, these demo questions get a correct, cited answer in the frontend, and the UI shows the steps:
   - Exact reference: "Mit mond az 5. cikk (1) bekezdés a) pontja?"
   - Everyday wording: "Használhatok arcfelismerést a munkahelyi beléptetéshez?"
   - Several articles: "Milyen kötelezettségei vannak egy nagy kockázatú MI-rendszer alkalmazójának, és mikortól?"
   - Fine: "Mekkora a maximális bírság egy 2 milliárd eurós árbevételű cégnek tiltott gyakorlatért, és mennyi, ha kkv?"
   - Out of scope: "Mennyi a társasági adó Magyarországon?"
5. Changing the LLM model in the active serving config takes effect on the next question, without a restart.

## Open questions

None at the moment.

## Later phases

- **Phase 2:** an on-demand `eval` service:
  - context relevance on the generated questions, at article level (recall at 1, 5 and 10, MRR, context tokens);
  - 10–20 harder questions scored by an LLM judge, including fine questions with a known correct tier;
  - a load test of 50–200 queries through MCP, reporting latency per node: all of them on the cloud model and a smaller sample on local `gemma4:e4b`;
  - the main bottleneck, and 1–2 concrete optimizations;
  - the full README.
- **Phase 3:**
  - the recitals and the amending act as separate sources or subagents;
  - suggested questions from a questions collection.
- **Phase 4:** retrieval improvements from `RESEARCH.md`, each kept only if the phase 2 benchmark shows it helps.
