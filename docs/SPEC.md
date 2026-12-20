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
| `chunker` | none | on demand: `docker compose run --rm chunker`, after `chroma` is up | yes |
| `eval` | none | on demand (phase 2) | yes |

### Configuration

- `.env` holds only the secrets (API keys).
- **Run config files:** everything else is in `config/backend.yaml` and `config/chunker.yaml`. They are mounted into the containers, so editing them needs no rebuild.
- **The backend re-reads its file on every request.** A model, prompt or collection can therefore be switched between runs without a restart.

`config/backend.yaml` holds:
- the LLM: base URL, model and temperature;
- the embedding model: base URL and model;
- the active Chroma collection;
- the retrieval settings: top-k (8) and the token cap (3,000);
- the number of citation retries (1) and the most sub-questions (4);
- one prompt per LLM node.

### Data: the chunker

A command-line service, built with LangChain. A run is one chain:

1. Download the act, given its CELEX number.
2. Parse and chunk it, using the existing structural splitter from `src/chunking.py`.
3. For each chunk, generate two questions: one in the regulation's wording and one in everyday wording.
4. Embed the chunks into a new Chroma collection, which takes the run's name.
5. Write the archive.

Each run is archived in git, and that archive is the source of truth. Chroma only serves it.

```
data/runs/<run-name>/      # same name as the Chroma collection, e.g. structural-512
  chunker.yaml             # copy of the settings used, so the run can be reproduced
  chunks.jsonl             # id, article, refs, text
  questions.jsonl          # id, chunk_id, article, refs, kind (formal | everyday), question
  NOTES.md                 # written by hand: how it differs from the previous run, and its results
```

- **One collection per experiment.** The same data never appears twice in one collection.
- **No overwriting:** the chunker refuses to overwrite an existing run or collection, so each experiment needs a new name.
- **The backend's run config names the active collection.**
- **The collection records its embedding model.** The backend refuses a collection whose model differs from the configured one.
- **The generated questions serve phase 2.** They are used for the context relevance test and as load test queries.

### Backend (FastAPI)

- `GET /health`: shows in a browser that the service, Chroma and the models are reachable.
- `WS /ws`:
  - The client sends a question.
  - The server streams one message per finished graph node (the node name and its output), then the final answer as markdown.
- **Concurrency:** the LangGraph run is synchronous and is moved off the event loop with Starlette's `run_in_threadpool` (and `iterate_in_threadpool` for the stream), so several runs can go at once.
- **Tracing:** Phoenix collects traces through OpenInference's LangChain instrumentation (`phoenix.otel.register(auto_instrument=True)`). This takes a few lines at startup, in both the backend and the chunker.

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

One file per tool in `tools/`.

| Tool | Input | Output |
|---|---|---|
| `search_ai_act` | A query in Hungarian | The retrieved articles and chunks, with references and scores. It runs the RAG subgraph. |
| `calculate_max_fine` | The breach tier, the worldwide annual turnover in EUR (optional) and the company size | The maximum fine, the rule applied and the articles. If the turnover is missing, it returns the missing input instead of a number. |

`calculate_max_fine` is not retrieval. Its rules are written in code, and each rule cites its article:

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
2. `search`: queries the active Chroma collection for the top-k chunks.
3. `assemble`:
   - Groups hits by article, keeping the best score per article.
   - Drops a hit whose text is already inside a higher-ranked one.
   - Caps the result at the configured number of tokens.

### Models

As in `DECISIONS.md` (2026-12-20): the LLM is Gemma 4 and the embedding model is Qwen3-Embedding 0.6B. All models are reached through the OpenAI-compatible API, with the LangChain OpenAI classes. The run config chooses cloud or local Ollama. Tests use LangChain's fake chat model and a fake embedder, so they need no network.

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
config/
  backend.yaml
  chunker.yaml
backend/
  Dockerfile
  requirements.txt
  app/
    main.py                   # FastAPI: /health, /ws
    mcp_server.py             # MCP server, own port
    config.py                 # reads backend.yaml
    models.py                 # LLM and embedder from the config
    graph/
      state.py
      workflow.py             # wires the main graph
      nodes/                  # analyse.py, refuse.py, decompose.py, research.py, answer.py, check.py
    rag/
      state.py
      workflow.py             # wires the RAG subgraph
      nodes/                  # embed.py, search.py, assemble.py
    tools/                    # search_ai_act.py, calculate_max_fine.py
  tests/
frontend/
  Dockerfile
  requirements.txt
  app.py
  .streamlit/config.toml
chunker/
  Dockerfile
  requirements.txt
  chunker/
    main.py                   # the command: builds one run
    download.py               # from src/download-eurlex.py
    chunking.py               # from src/chunking.py
    questions.py              # the question-generation chain
    store.py                  # writes the Chroma collection and the archive
  tests/
data/
  sources/                    # downloaded acts
  runs/                       # one folder per chunking run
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

1. The unit tests of `backend` and `chunker` pass in their containers. They cover:
   - the fine calculator, for every tier and company size and where the two caps cross;
   - every route of the main graph, using a fake LLM;
   - the RAG subgraph, using a fake embedder;
   - the chunking.
2. `docker compose run --rm chunker` builds a run: a Chroma collection, plus an archive with two questions per chunk, each pointing to an existing chunk. It also works for a consolidated EUR-Lex act other than the AI Act, given only its CELEX number.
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
5. Changing the LLM model in `config/backend.yaml` takes effect on the next question, without a restart.

## Open questions

None for phase 1.

## Later phases

- **Phase 2:** an on-demand `eval` service:
  - context relevance on the generated questions (recall at 1, 5 and 10, MRR, context tokens);
  - 10–20 harder questions scored by an LLM judge, including fine questions with a known correct tier;
  - a load test of 50–200 queries through MCP, reporting latency per node: all of them on the cloud model and a smaller sample on local `gemma4:e4b`;
  - the main bottleneck, and 1–2 concrete optimizations;
  - the full README.
- **Phase 3:**
  - the recitals and the amending act as separate sources or subagents;
  - suggested questions from a questions collection.
- **Phase 4:** retrieval improvements from `RESEARCH.md`, each kept only if the phase 2 benchmark shows it helps.
