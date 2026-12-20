# Decisions

A short log of choices that would be expensive to reverse or that someone might question later. Add new entries at the top. If a decision is replaced, mark the old one as superseded.

Entry format:

```markdown
## YYYY-MM-DD: Decision
- Why: the reason, with a link to the experiment if there is one
- Rejected: the alternatives and why they lost
```

## 2026-12-20: Docker Compose services, Chroma, and run config files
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
