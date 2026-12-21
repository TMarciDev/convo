# Decisions

A short log of choices that would be expensive to reverse or that someone might question later. Add new entries at the top. If a decision is replaced, mark the old one as superseded.

Entry format:

```markdown
## YYYY-MM-DD: Decision
- Why: the reason, with a link to the experiment if there is one
- Rejected: the alternatives and why they lost
```

## 2026-12-21: The LLM writes the reply to a message not about the AI Act
- Why: a fixed text answered "szia", "köszi" and "miben tudsz segíteni" with the same refusal, which read as rigid. The `refuse` node now calls the LLM with its own prompt and the history; the prompt forbids answering off-topic questions or stating anything about the regulation, and its reply streams like an answer.
- Rejected: `analyse` also classifying the kind of message (greeting, thanks, help, off-topic) with a template per kind: no extra LLM call, but still canned.

## 2026-12-21: The extra sources move to phase 4
- Why:
  - **The assignment comes first:** it is complete after the evaluation (now phase 2), and the sources are not part of it.
  - **The sources come last, after smarter retrieval (phase 3).** Their design is taken out of `SPEC.md` and specified again when phase 4 starts; the entry below is a starting point.
- Rejected: keeping the sources before the evaluation (the entry below).
- Supersedes: "More sources before the evaluation, as extensions of the retrieved articles" (2026-12-21).

## 2026-12-21: More sources before the evaluation, as extensions of the retrieved articles
- Superseded by "The extra sources move to phase 4" (2026-12-21). Its phase numbers are those of the time: phase 2 was the sources and phase 3 the evaluation.
- Why:
  - **A complete answer needs them:** the consolidated text shows the rules, but not what 2026/1744 changed or why a rule exists (the recitals).
  - **Extensions, not sources of their own:** only the consolidated AI Act is searched, and each retrieved article gets at most one change and one recital, looked up by its article number. The workflow stays as it is, and the context cannot be flooded.
  - **Change instructions by lookup:** each change point in Article 1 of 2026/1744 names the article or annex it changes, so the link is exact and needs no search or LLM. Only Article 2 has two points, merged into one change.
  - **Only the instructions, without the quoted new wording:** the consolidated text already contains that wording (it marks the changed blocks with ▼M1). The 43 points are about 26k tokens in full, one of them about 5.5k, more than the 3,000-token cap. Without the quoted text, they are about 5,500 characters in all.
  - **The change carries its reason:** 24 of the 47 recitals of 2026/1744 name the article they explain ("az (EU) 2024/1689 rendelet 4. cikke"), so they belong to the change. Had a named recital taken the recital slot, every changed article would show why it changed and never why it exists.
  - **The recital is the nearest one of 2024/1689, linked at ingest:** its recitals almost never name its own articles (they cite other acts), so they cannot be looked up by number. The nearest by embedding uses vectors ingest already computes, needs no LLM, and the links are in the archive where they can be checked. Long recitals are split at sentences and the link points to the nearest part.
  - **One recital per article, not per chunk:** fewer extensions. A long article such as Article 5 gets only one reason.
  - **Extensions outside the token cap:** at most one of each per article, so the extra text is bounded, and an extension never pushes out a rule.
  - **Extensions never feed the calculator or the questions:** a change to the fines (2026/1744 point 38 changed Article 99) is already in the consolidated text the toolbox is extracted from.
  - **Citations name the act** ("(EU) 2026/1744 rendelet 1. cikk 5. pont"), so the check does not take the amending act's "1. cikk" for Article 1 of the AI Act.
  - **The corrected recital 115 is written in the ingest config,** because it is a single change, not worth a parser for corrigenda.
  - **Before the evaluation,** so the benchmark measures the system as it will be shipped.
- Rejected:
  - A "what changed?" tool that the agent calls (`RESEARCH.md`), and a short note plus a tool, because the agent may not call it when the question does not mention a change.
  - The full change points, because they repeat the consolidated text and can exceed the cap. The old wording from the original act's articles, and only the ▼M1 marks, were also considered.
  - A recitals collection searched with the query, because it makes the recitals a second source that competes with the articles.
  - Recital links written by the ingest LLM, because they cost LLM calls and need review.
  - A separate run for the sources, because the serving config would then name two runs.
  - A switch to compare answers with and without the sources.
- Supersedes: the place of the sources in phase 3, after the benchmark, in "Build the whole project first, improve retrieval later by measurement" (2026-12-20) and the roadmap.

## 2026-12-21: One Phoenix session per conversation, per ingest run, and for MCP
- Why:
  - **Phoenix groups traces by `session.id`,** which the LangChain instrumentor takes from `session_id` in the run's metadata, so each graph call only passes it in its config.
  - **A websocket connection is one session,** with a new UUID per connection: a reconnect is a new conversation in the backend (no history), so it is a new session too.
  - **The connection's `WS /ws` trace is kept,** with each question's run inside it, so a chat is one trace in one session. That trace is complete only when the chat's connection closes.
  - **An ingest build's session is its run name,** so a rebuild of the same run joins it.
  - **Every MCP `ask` call is in the session `mcp`:** `ask` has no history, and the phase 2 load test is then one session.
- Rejected: the frontend's chat id as the session, which would need a protocol change and outlive a reconnect. One trace per question, without the connection's trace.

## 2026-12-21: The frontend reads each chat's websocket in a thread of its own
- Why:
  - **A thread per chat reads the connection** into the chat's messages, and the open chat's pending answer is redrawn by an `st.fragment` every 0.3 s. Streamlit stops the script on every click, so a script that read the socket itself would lose the rest of an answer when the user switches chats, and the backend would still add it to the conversation.
  - **One question at a time per chat:** the input is disabled until the answer or an error arrives, because the backend's messages carry no question id and two runs on one connection would mix.
  - **A lost connection ends the pending answer with an error,** and the next question opens a new one, which the backend treats as a new conversation.
  - **The disclaimer sits under the pinned input via `st.bottom`,** the pinned area at the bottom of the page, so it stays in view with the input.
  - **No unit tests for the frontend:** it only displays what the backend sends; the check is the demo questions in the real UI.
- Rejected: reading the socket in the script run and draining the leftovers before the next question, because the cut-off answer would be missing from the screen but present in the backend's history. An input that scrolls with the messages.
- Known gap: the chats' connections and threads stay open until the frontend restarts, as Streamlit tells the script nothing when a browser session ends.

## 2026-12-21: The conversation history is kept per websocket connection, and read by analyse and answer
- Why:
  - **Follow-up questions:** a user asks "és ha kkv?" after a fine question. Without the history, `analyse` refuses it and `answer` does not know what it refers to. Replaces "each question is answered on its own" in `SPEC.md`.
  - **The server keeps it, per connection:** a chat already keeps one connection, so the client sends only the question. The history is what the user saw: the questions and the final answers (with the refusal or the citation warning), not the steps or the drafts. A failed run adds nothing.
  - **Two limits, whichever comes first** (`history.max_messages`: 15, `history.max_chars`: 4,000 in the serving config): the count keeps many short turns from piling up, the characters keep long answers from filling the prompt. Whole messages, newest first; the message that crosses the character limit is cut to what is left, so a long last answer is not lost entirely.
  - **Only `analyse` and `answer`:** routing needs it to see that a follow-up is in scope, and the answer to know what is asked. Research and citations still come from the new question alone, so the bot cites only text it retrieved for this question.
  - **MCP `ask` has no history:** it is stateless, for testing and the load test.
- Rejected: the client sending the history with every question, because the connection already is the chat. Rewriting the question into a standalone one in `analyse`, for now: it may be needed if follow-ups retrieve badly, which the 1.14 demo will show.

## 2026-12-21: Every text an LLM reads is in the experiment files
- Why: prompts were already there, but tool descriptions, argument descriptions, structured-output field descriptions, result labels and the calculator's note were in the code. Now each is in the config of the service whose LLM reads it: the serving config (`schemas`, `tools`, `templates`) or the ingest config (`analysis.schema`). A wording change is an experiment, not a code change, and MCP shows the tools exactly as the graph has them.
- How: the schema classes keep their types in the code, with no descriptions. `shared.schema_texts.described` returns a subclass whose `model_json_schema()` carries the config's descriptions by model and field name; LangChain and the OpenAI client both build the request from that method, and the result still validates as the class. A field the config names but the model lacks is an error.
- Not moved: the citation regex in `check.py`, which parses Hungarian text rather than prompting, and the article heading in the chunk text, which is data.
- Rejected: a second set of texts for MCP, because it would drift from what the graph uses. Passing JSON-schema dicts to `with_structured_output`, because the results would be dicts and the test fakes would change.

## 2026-12-21: The MCP server runs in the backend process, over stateless HTTP
- Why:
  - **No separate `mcp` service:** the MCP server serves the same graph and tools as the backend, so the backend's lifespan starts it as a second uvicorn server on port 8001. One container, one Phoenix project (`backend`), one config read per request.
  - **Streamable HTTP with JSON responses and no sessions** (`json_response=True`, `stateless_http=True`): the MCP SDK's standard HTTP transport. Each tool call is one request and one JSON reply, which is enough for testing and the phase 2 load test. Tokens are not streamed.
  - **It serves the research node's own tools,** built from the current serving config on every request, with their descriptions and input schemas as the LLM sees them, so MCP behaves as the system does and has no texts of its own. A call returns the text the LLM gets, and the artifact (articles and chunks, or the calculation) as structured content. It uses the SDK's low-level `Server`, whose tool list can change with the config.
  - **`ask` returns the steps with their time since the start,** so the phase 2 load test through MCP gets the latency per node without reading Phoenix.
  - **`mcp` 2.x,** with the low-level `Server` (not `MCPServer`, the former `FastMCP`, whose tools are fixed Python functions).
- Rejected: a separate `mcp` service from the same image, because it adds a container for no gain. The MCP app mounted under `/mcp` on port 8000, because the spec gives it its own port. The SSE transport, which is deprecated.

## 2026-12-21: A plain /health, and a JSON websocket protocol
- Why:
  - **`/health` returns only 200 OK:** it answers whether the backend can be reached at all. A check of Chroma and the models would need calls to them on every probe, and a failing model shows up as an error message on the next question anyway.
  - **Typed JSON messages over one connection** (`node`, `sources`, `token`, `retry`, then `answer` or `error`): the frontend tells the steps from the answer by `type`, the answer carries the whole graph output for the step expander, and a chat keeps one connection for all its questions.
  - **The answer streams token by token** (LangGraph's `messages` stream, only from the `answer` node), so the user reads it while it is written. A draft the citation check rejects is cleared with `retry` and the rewrite streams in, rather than waiting for the check or leaving a rejected draft on screen.
  - **The sources come in their own message** before the answer, merged per article across sub-questions, so the user sees what the answer is based on as it streams.
  - **The tests patch `backend.stream.resources`** (fake LLM and search) and point the config paths at a temporary folder, so they also show that the serving config is read again per question. The concurrency test waits on a barrier in the fake LLM, so it fails if a run blocks the event loop.
- Rejected: a `/health` that calls Chroma and the models; one question per connection; holding the answer back until the check passes, because then nothing streams.

## 2026-12-21: Code under src/, tests under tests/, flat packages
- Why:
  - **One place for running code:** each service is one folder under `src/` and is itself the package (`backend`, `ingest`), with its Dockerfile beside the code, so there is no `ingest/ingest/` or `backend/app/`. Imports are rooted at `src/`. Code shared by the services is in `src/shared/`.
  - **One place for tests:** `tests/` mirrors `src/` (`tests/backend/`, `tests/ingest/`, `tests/shared/`) instead of a test folder in every service.
  - **Tests and `src/shared/` are mounted,** as `data/` and `experiments/` already are, so each image's build context stays its own folder.
- Rejected:
  - Copying the tests into the images, because the build context would have to be the repository root, with a `.dockerignore` to keep `data/` out.
  - Keeping the nested `app/` and `ingest/` packages, because the doubled names make the tree hard to read.

## 2026-12-21: Main workflow: one tool round, citations found by regex, tools built in the backend
- Why:
  - **One tool round per sub-question:** one LLM call, predictable and easy to test. Several searches still fit in one round.
  - **Citations by regex on the answer text:** deterministic, and the answer stays plain markdown. The pattern also reads lists ("99. és a 101. cikk"). Calculator sources count as retrieved.
  - **The company size is optional in `calculate_max_fine`,** like the turnover: without it the tool names the missing input, so the answer asks for it instead of the LLM guessing.
  - **Tools built in the backend,** one file per tool next to `search_ai_act.py` (`src/backend/tools/calculate_max_fine.py`): the shared package, also used by ingest, stays free of LangChain tools. The reviewed tier ids are the tool's only choices. The shared package is called `toolbox_schema/`, so that it is not confused with the tools or with a run's `toolbox.yaml`.
- Rejected:
  - A bounded tool loop in `research`, because it costs more LLM calls and is harder to test. It can come back in phase 3 if the benchmark shows that one round misses.
  - A structured answer with a list of citations, because the list can differ from what the text says.
  - Leaving a missing company size to the prompt alone, because it depends on the LLM following it.
  - A `tool()` method on each kind, because it ties the shared package to LangChain.
  - A registry from kind to tool builder, because there is only one kind.

## 2026-12-21: The RAG subgraph: capped in rank order, its text from the archive, and the tool returns text and an artifact
- Why:
  - **The token cap counts with the run's tokenizer,** the one that measured the chunk limit, so the cap and the chunks use the same unit.
  - **The cap skips a hit that does not fit and tries the next,** in rank order, so a short lower-ranked chunk can still get in.
  - **Hits are grouped by article,** best article first. Within an article the chunks keep the act's order, so the text reads as in the act.
  - **The chunk text comes from the run's `chunks.jsonl`,** looked up by id: Chroma holds the embedded text (title and divisions in front), and the archive is the source of truth.
  - **`search_ai_act` returns content and an artifact:** the LLM gets formatted text with the article, the place in the act, the score and each chunk's refs; the structured articles travel alongside for the UI's step expander and the citation check.
  - **The nodes get their resources from the runtime context,** as in ingest, so the tests pass an in-memory Chroma and a keyword-counting fake embedder.
  - **The `backend` service is on demand until 1.11,** because it has only its tests so far.
- Rejected:
  - A character-based token estimate, because it is only approximate for Hungarian.
  - Stopping at the first hit that does not fit, because it would leave room unused.
  - Returning only structured data, because the LLM reads formatted text more reliably than serialised JSON.

## 2026-12-21: Fine tiers with size rules, corrections ask only for the entries, and the toolbox is mounted
- Why:
  - **One `fine_calculator` entry per article, a list of tiers,** each with its own rule per company size and the paragraphs that set that rule (99(6), 99(6a)). The SME rules are not in each tier's paragraph, so the tier records where they come from, and the reviewer can check them.
  - **A correction asks only for the entries:** the questions are already good, and asking again for everything would change them on every retry. The correction has its own prompt in the ingest config, with the entries that failed and the error.
  - **`toolbox/` is bind-mounted, not built into the images:** a tool kind is part of the knowledge flow, like the runs, so a changed kind takes effect without a rebuild, and the backend uses the code that is there now.
  - **The AI Act check runs on a minimal dataset** (`structural-512-mini-t`, Articles 1–5, 99 and 101): enough to show that the fine articles give entries and the others do not, at 7 LLM calls.
- Rejected:
  - One entry per tier, because the reviewer would check the size rules of one article in several places.
  - A root build context that copies `toolbox/` into the image, because every change to a kind would need a rebuild.

## 2026-12-21: Toolbox entries stay structured output, and a failed validation is retried with the error
- Why:
  - **Kinds stay code:** an LLM that creates tool kinds would write untested arithmetic that the backend runs (see "Tool kinds are code, entries are data" above).
  - **No agent in `analyse`:** structured output already gives the schema to the model as a tool. An agent loop would add LLM calls per article, make runs less predictable and fake-LLM tests harder, and ask more of the local `gemma4:e4b`. Most articles have no entries.
  - **Self-correction without an agent:** a mismatch found by `validate` goes back to `analyse` with the error, so the LLM corrects its own entries, as it would after a failed tool call, while the graph stays fixed and testable. Only a mismatch that survives the retries stops the run.
- Rejected:
  - "Tools that make tools": the LLM creating kinds, or extracting entries by calling tools in an agent loop.
  - Stopping the run at the first mismatch, because one bad extraction would throw away a whole run.

## 2026-12-21: Questions per article by size, the prompt in the ingest config, and the tool kinds as a hook
- Why:
  - **2 questions per started 500 tokens, between 2 and 10,** half formal and half everyday, measured with the embedding tokenizer. A long article covers more topics, so it gets more questions, but the cap keeps Articles 3 and 5 from dominating the retrieval test. All four numbers are in the ingest config.
  - **The prompt lives in the ingest config,** so `ingest.yaml` in the archive records exactly what produced the questions.
  - **`analyse` already takes the tool kinds:** `Resources.kinds` maps a kind's name to its Pydantic schema, and the structured output gets one list of entries per kind. 1.7 passes none, so 1.8 only adds the `fine_calculator` kind and `validate`.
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
