# Research: retrieval over the AI Act

What the literature says about building RAG over legislation, and the design we take from it. It supports the retrieval decisions in `DECISIONS.md`. The experiments that test it go in `EXPERIMENTS.md`.

Researched on 2026-12-20. Papers marked **(read)** were checked against the full text in `docs/papers/`. The others were checked only from their abstract or search snippets.

## The recommended design

In short:
- A legal provision is the unit of retrieval.
- The consolidated text is the only source of rules.
- Exact references are looked up, not searched.
- Everything else, keyword search included, is added only after the retrieval test shows it helps.

### Indexing

1. **Each source has one role.**

   | File | Role |
   |---|---|
   | `02024R1689-20260727_HU.html` (consolidated) | The only index of rules. Tag each chunk with the consolidation date. |
   | `32024R1689_HU.html` (original) | Recitals only, in a separate index marked as non-binding. Its articles are not indexed. |
   | `32026R1744_HU.html` (amending act) | Answers "what changed?" through a tool, not through the rules index. |

   - The consolidated text contains no recitals: it only refers to the Official Journal version for them. The original and amending acts do contain them.
   - Keeping recitals out of the rules index avoids a failure StrucChunk found on the GDPR: recitals that cite an article outranked the article itself.
2. **Chunks follow the legal structure** (already in `src/chunking.py`).
   - The embedded text starts with a breadcrumb (chapter > section > article number and title), then the lead-in, then the unit.
   - The breadcrumb goes into the embedded text, not only into metadata.
3. **Small units are searched, whole articles are returned.** Index at point level, or at the smallest unit the splitter produces, and give the LLM the article that contains each hit.
   - This is a candidate in the chunking test, not yet a decision.
   - It matters most for long list-like articles such as Article 3. In a flat index, one specific item in a long list gets lost (Lima, Article 5 of the Brazilian Constitution).
4. **Definitions are a lookup table.** Article 3 is one long list of defined terms. Store it as term → definition so the agent can look a term up directly.

### Retrieval

5. **A query-analysis node decides the route.**
   - An exact reference ("5. cikk (1) a)") goes straight to the text, with no search. This also covers most of what BM25 is good at.
   - Everyday wording is rewritten into the language of the regulation.
   - A multi-part question is split, and each part is retrieved separately.
6. **Dense embeddings as the baseline. BM25 only if the test shows it helps.** The evidence points both ways:
   - On the GDPR, an EU regulation, embeddings alone beat hybrid search.
   - On French statutes, fusion helped models used without fine-tuning.

   Test BM25 with and without Hungarian stemming, and the fusion of both with RRF.
7. **Hits are grouped into articles** before generation.
   - Drop a hit whose text is already inside a higher-ranked hit (Lima).
   - Cap the context tokens.
8. **The answer cites down to the point**, for example "5. cikk (1) bekezdés a) pont".

### Added only if a test shows they help

- An LLM node that checks the candidate articles and keeps only those that support the answer (Retrieve–Revise–Refine).
- Following a cross-reference when the answer depends on it. Never automatically.
- A cross-encoder reranker. It is likely to be the slowest step on CPU, and results with it are mixed.
- A context sentence written by an LLM for each chunk (contextual retrieval).

### Not doing

- **GraphRAG or a knowledge graph (LightRAG, SAT-Graph):** in HyPA-RAG, adding a knowledge graph to adaptive retrieval lowered correctness from 0.814 to 0.792.
- **Always expanding cross-references:** small gains that disappear once the extra tokens are counted.
- **Indexing the original act's articles next to the consolidated ones:** when two versions of the same text coexist, version-blind retrieval almost never returns the right one first (see the law-in-force paper).

## Evidence

### Structure-aware chunking is the biggest single gain

- **StrucChunk** ([arXiv 2610.26313](https://arxiv.org/pdf/2610.26313)), a preprint **(read)**:
  - **Method:**
    - A section stays whole up to 1.5 times the limit (512 tokens). A longer one is split at paragraphs, then sentences, with 15% overlap.
    - Each chunk gets a breadcrumb.
    - Up to three cited sections are summarised in 200 characters and appended to the chunk.
    - Search is BGE-M3 plus BM25, merged with RRF (k = 60).
  - **Results:**
    - On LegalBench-RAG, character recall at 8 doubled, from 23.6% to 48.2%, against recursive splitting with the same embedder.
    - Chunking explains 88% (CrPC) and 73% (CPC) of the gain in a 2×2 ablation (chunking × retrieval method).
  - **Thai statutes:** splitting along section boundaries alone gave +44.9% recall at 5. Adding breadcrumbs and cross-reference summaries changed the overall result by −0.6%: +2.3% on questions that involve a cross-reference, −1.8% on the others.
  - **Failures:** 63% of the misses on CrPC were questions whose wording did not match the statute's. The authors point to query rewriting as the fix.
  - **Limits:**
    - No chunk-size ablation.
    - The questions for CrPC, CPC and the GDPR were AI-generated and checked by one annotator.
    - The annotator-agreement figure is still a placeholder ("X/100").
- **German federal statutes, knowledge graph** ([arXiv 2610.13695](https://arxiv.org/pdf/2610.13695)):
  - Sentence and numbered-point chunks clearly beat whole-paragraph chunks.
  - Citation expansion gave a small gain (2.28 → 2.40), and lost to no expansion once its token cost was counted.
  - Its queries are court decisions, not user questions.
- **Multi-level indexing** (Lima, [arXiv 2411.07739](https://arxiv.org/abs/2411.07739v1)) **(read)**:
  - **Method:** embeds the document, chapters, articles, paragraphs and enumerated items side by side. Each item is embedded together with the lead-in above it (2,954 chunks instead of 276 for the Brazilian Constitution).
  - **Results:** on 8 questions, 37.9% of the retrieved chunks were essential, against 16.4% for one chunk per article.
  - **Limits:** a qualitative study with no recall figures.
  - **Its selection rule:**
    - Stop at 2,500 tokens, or when similarity falls 25% below the best hit.
    - Take at least 7 chunks.
    - Skip any chunk whose text an earlier hit already contains.
- **HyPA-RAG** ([NAACL 2025](https://aclanthology.org/2025.naacl-industry.79)) **(read)**: on NYC Local Law 144, splitting at the law's own section marks gave the best context recall (0.905) and correctness (0.792). Sentence and semantic chunking scored lower.
- **Legal Chunking** ([FAIA](https://ebooks.iospress.nl/doi/10.3233/FAIA241255)): on the GDPR, none of three generic chunkers worked reliably. It used 17 questions and tested no structure-aware method.

### Keyword search: the evidence conflicts

- **StrucChunk** **(read)**, using its own structure-aware chunks, recall at 5:

  | Corpus | Embeddings only | BM25 only | Hybrid (RRF) |
  |---|---|---|---|
  | GDPR (EU regulation) | **0.908** | 0.816 | 0.868 |
  | CrPC (Indian criminal procedure) | 0.800 | 0.737 | **0.804** |
  | CPC (Indian civil procedure) | 0.198 | **0.269** | 0.259 |

  - On the GDPR, embeddings alone were best, and recall at 1 was 0.880 against 0.715 for hybrid.
  - The GDPR's article titles are distinctive, and BM25 pulled in recitals that cite the article number.
  - BM25 helped where queries contain section and rule numbers. We route those to the exact-reference lookup instead.
- **Know When to Fuse** ([arXiv 2409.01357](https://arxiv.org/abs/2409.01357)) **(read)**, on French statutes (LLeQA):
  - **Without fine-tuning:**
    - BM25 alone reached recall at 10 of 0.367, ahead of BGE-M3 at 0.325.
    - The best fusion reached 0.407.
    - Fusion beat its parts in 72 of 88 configurations (82%).
  - **With fine-tuned models:** about 70% of fusions did worse than their best part, and the best gain was 1.4%.
  - **CPU latency per query:** BM25 0.14 s, BGE-M3 0.11 s, and a cross-encoder about 2,350 times slower than the other learned models.
- **RegNLP 2025 shared task** ([proceedings](https://aclanthology.org/2025.regnlp-1/), [LeSeR](https://arxiv.org/html/2412.06009v1)):
  - On financial regulations, BM25 was competitive with dense models used without fine-tuning.
  - One paper reports recall at 10 of 0.678 for BM25, 0.758 for dense and 0.774 for hybrid ([arXiv 2609.30009](https://arxiv.org/pdf/2609.30009)).
- **Contextual retrieval** ([Anthropic](https://www.anthropic.com/news/contextual-retrieval)):
  - Adding context to chunks cut failed top-20 retrievals by 35%, and by 49% with BM25 over the same text.
  - Our breadcrumb and lead-in are the deterministic version of the same idea, and StrucChunk argues for exactly that.

### Hungarian needs morphology for keyword search

- Studies from the CLEF 2005 evaluation found stemming essential for Hungarian retrieval.
  - Light stemmers that handle noun inflection did as well as heavier ones.
  - Splitting compound words helped further.
  - Sources: [Tordai and de Rijke](https://irlab.science.uva.nl/wp-content/papercite-data/pdf/tordai-hungarian-wn-2005.pdf), [Savoy](https://libra.unine.ch/bitstreams/1cc2576e-f30d-4b5b-9fb7-27125bd95246/download).
- **Implementation:** `bm25s`, the library StrucChunk used, accepts a PyStemmer stemmer, and PyStemmer includes Snowball Hungarian ([bm25s](https://github.com/xhluca/bm25s)). Neither is installed yet, and the Hungarian output is unchecked.
- Stemming can merge legal terms that should stay distinct. Test it against no stemming.

### Embedding model choice

- **Qwen3-Embedding** ([arXiv 2506.05176](https://arxiv.org/abs/2506.05176)) is the model we use, in its 0.6B size. Its family reports strong multilingual MTEB results, but it has no Hungarian legal results.
- Hungarian studies rank BGE-M3 among the strongest models ([BDCC 2025](https://real.mtak.hu/231265/1/BDCC-09-00315.pdf), [BDCC 2024](https://mdpi.com/2504-2289/8/12/185)), and StrucChunk and LLeQA both use it.
- Run BGE-M3 as the comparison in the retrieval test.
- On an Apple CPU, BGE-M3 embedded 503 chunks in about 4 minutes and used 4–6 GB of memory (StrucChunk).

### Version of the law

- **When the Correct Law Still Fails** ([AACL 2026](https://aclanthology.org/2026.aacl-long.42.pdf)) **(read)**:
  - **Setting:** 805 amendment pairs from US federal regulations. Each pair gives four yes/no questions whose answer flips between the old and new version.
  - **Version-blind retrieval:**
    - Recall at 1 was 0.3% for BM25 and 0.2% for ColBERT.
    - A date filter raised BM25 to 2.8%.
    - Their AuthorityFirst-RAG reached 30.9%. It identifies the governing provision, keeps only versions valid on the relevant date, then ranks.
  - **Questions that name the provision:** recall at 10 was 0.97. Questions that do not name it were almost never solved.
  - **A tool-using LLM agent did worse than the fixed pipeline:** recall at 1 of 15% against 23%.
  - **Generation:**
    - Even with the correct passage, average accuracy was 53.8%, and the best model reached 63.3%.
    - Most errors read an upper limit ("not more than", "shall not exceed") the wrong way round.
  - **For us:**
    - Index one version only, and route named provisions to the exact lookup.
    - Test the generator separately on limits such as *legfeljebb* and *nem haladhatja meg*. The AI Act's fines are written that way.
- **SAT-Graph RAG** ([arXiv 2505.00039](https://arxiv.org/html/2505.00039v5)): versions each provision for point-in-time questions. It is the full solution and out of scope here.
- **Note:** the AI Act's articles apply from different dates (Article 113), so "in force" and "applies from" are separate questions.

### Recitals

- Recitals explain the intent behind articles but are not binding.
- Work on linking them to articles: [Nanda et al.](https://cris.maastrichtuniversity.nl/en/publications/multilingual-legal-information-retrieval-system-for-mapping-recit/). GDPR article retrieval enriched with recitals was also published, but this note doesn't link it.
- StrucChunk's GDPR results show the cost of mixing recitals with articles in one index.

### Questions in everyday language and routing

- Dense retrieval fails mostly when a lay question lacks the statute's wording. Sources:
  - [Decompose-and-Refine](https://arxiv.org/html/2605.24454v1) (Korean statutes)
  - [GuRE](https://arxiv.org/html/2505.12950) (US case law)
  - [BSARD](https://aclanthology.org/2022.acl-long.468) (Belgian statutes)
  - StrucChunk's failure analysis
- Rewriting and decomposing queries helps. HyDE (embedding a generated hypothetical answer) gave mixed results.
- **HyPA-RAG** **(read)**:
  - **Method:**
    - A fine-tuned DistilBERT model sorts questions by how many passages they need (F1 0.90). A TF-IDF SVM reached 0.86.
    - Each class gets its own top-k and number of query rewrites (3–7).
  - **Results:** correctness rose from 0.766 (best fixed k) to 0.814.
  - **Costs:** each rewrite is another retrieval and LLM call, which matters for the load test.
  - **Limits:**
    - It uses a single 15-page law.
    - The questions were generated by GPT-3.5 and reviewed by experts.
    - Answers were scored by an LLM judge.
  - **Question types:** its list is a useful checklist for our test set: simple, complex, distracting, situational, double, conversational, out of scope, vague, comparative, rule–conclusion.

### Narrowing the candidates

- **Retrieve–Revise–Refine** ([IP&M](https://www.alphagalileo.org/Item-Display/ItemId/252633)): small models retrieve broadly, then an LLM keeps the set of articles that actually support the answer. F2 of 0.81–0.85 on the COLIEE statute task. Not downloaded.

### Rerankers

- **LegalBench-RAG:** a Cohere reranker lowered recall at 64 from 61.06% to 47.54% (as quoted in StrucChunk).
- **HyPA-RAG:** bge-reranker-large raised correctness slightly (0.814 → 0.818).
- In LLeQA, a cross-encoder was about 2,350 times slower on CPU than the other learned models.

### Evaluation

- Retrieval sets the ceiling for answer quality ([Legal RAG Bench](https://arxiv.org/abs/2603.01710)), so measure it separately.
- The law-in-force paper shows that answer generation must be measured separately too.
- **LegalBench-RAG** ([arXiv 2408.10343](https://arxiv.org/abs/2408.10343)) scores the exact passage retrieved, not the document.
- **AI Act Evaluation Benchmark** ([arXiv 2603.09435](https://arxiv.org/abs/2603.09435)): 339 English scenarios labelled with articles. It could extend our questions later, after translation, an expert check and a licence check.

## How we test it

Use about 20 Hungarian questions, labelled at point level and scored at both point and article level. Include:
- exact references;
- everyday wording;
- questions that span several articles;
- questions whose answer changed with 32026R1744;
- questions about an upper limit;
- one out-of-scope question.

| Test | Chunking | Retrieval |
|---|---|---|
| A | Fixed 512-token windows | Dense |
| B | Structural splitter, 512 | Dense |
| C | Structural splitter, 1024 | Dense |
| D | Point level, returning the article | Dense |
| E | Best of B–D | BM25, with and without Hungarian stemming |
| F | Best of B–D | Dense + BM25 + RRF |

- Report recall at 1, 5 and 10, MRR, and the number of context tokens sent to the LLM.
- Run the dense rows with Qwen3-Embedding 0.6B and with BGE-M3.
- With 20 questions, a difference of one or two questions is noise.
- Only add an optional component when it beats the best row on these measures.

## Papers in `docs/papers/`

| Paper | Read in full | Used for |
|---|---|---|
| StrucChunk | Yes | Chunking, breadcrumbs, hybrid vs dense |
| Know When to Fuse | Yes | When fusion helps, CPU latency |
| When the Correct Law Still Fails | Yes | Version handling, testing generation |
| Unlocking Legal Knowledge (Lima) | Yes | Multi-level indexing, selection rule |
| HyPA-RAG | Yes | Routing by question type, question types |

## Open questions

- How should units with no smaller legal division (11 of them at 256 tokens) be handled: split by sentence, or left over the limit?
- Does BM25 help on the AI Act, as on French statutes, or hurt, as on the GDPR? Does Hungarian stemming change the answer?
- Does Qwen3-Embedding 0.6B match BGE-M3 on these questions?
- Do the cross-reference and amendment questions need tools, or does retrieval already cover them?
