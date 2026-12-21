## Run

Needs Docker with Compose. Run from the repository root.

1. Copy `.env.example` to `.env` and fill in the API keys.
2. Start Chroma (http://localhost:8010) and Phoenix (http://localhost:6006): `docker compose up -d chroma phoenix`
3. Build a run from `experiments/ingest/<run>.yaml`: `docker compose run --rm --build ingest structural-512-mini`
   It downloads the act if it is not in `data/sources/`, chunks and embeds it, has the LLM write questions per article, refuses to overwrite an existing run, and logs one trace to the Phoenix project `ingest`. `structural-512-mini` keeps only Articles 1–5, 99 and 101, for fast development (`chunking.articles` in the config).
4. Test: `docker compose run --rm --build --entrypoint python ingest -m unittest discover -s tests -t .`

All stored data is under `data/`: acts in `sources/`, run archives in `runs/`, Chroma in `chroma/`, Phoenix traces in `phoenix/`.

## Legal sources

All texts are in Hungarian. Checked on 2026-12-19.

| Source | Use |
|---|---|
| **[AI Act, consolidated 2026-07-27](https://eur-lex.europa.eu/legal-content/HU/TXT/?uri=CELEX:02024R1689-20260727)** (CELEX `02024R1689-20260727`, [direct HTML](https://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0014.02/DOC_1)) | Current articles and annexes, with the 2026 amendments merged in. No recitals; informational, not legally authentic. |
| **[AI Act, original (EU) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/oj/hun)** | Only for its 180 recitals; its articles are outdated. |
| **[Digital Omnibus on AI, (EU) 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/hun)** | Its own recitals: what changed and why. |
| [Act LXXV of 2025](https://njt.jog.gov.hu/eli/TV/2025/75) (optional) | Hungarian implementation, including the national authorities. |

The [2025-10-09 corrigendum](https://publications.europa.eu/resource/celex/32024R1689R%2801%29) is already in the consolidated version. It also fixes recital 115, so apply that fix to the recitals taken from the original.
