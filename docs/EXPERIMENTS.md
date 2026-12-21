# Experiments

The record of our research and measurements: data analysis, evaluation runs and performance tests. It shows whether a change made the system better, including the attempts that did not work.

Change one thing at a time and compare against a baseline on the same test set. Add new entries at the top.

Entry format:

```markdown
## YYYY-MM-DD: Question
- Setup: what was changed or analysed, the commit, and the command to reproduce it
- Result: the numbers, before and after
- Conclusion: keep, revert or investigate, and why
```

## 2026-12-21: Questions for the whole AI Act, at temperature 0.5 and with "Csak magyar szavakat használj."
- Setup: `docker compose run --rm ingest structural-512-q`: `gemma4:31b`, 2 questions per started 500 tokens (between 2 and 10), temperature 0.5 instead of the mini run's 0.7, and one added line in the prompt.
- Result:
  - 119 articles, 646 questions, each article with the number the formula gives. The run took 2 minutes.
  - The 462 chunks are the same as in `structural-512`.
  - 5 questions (0.8%) contain a word in another script: German "unabhängig", Japanese "何を", Arabic "مخاط", Chinese "一致" and Korean "부터". At 0.7 (the mini run and the model comparison together) it was 1 in 114 (0.9%), plus 2 English words: no measurable difference, and two things changed at once.
  - Everyday questions often say "AI" instead of "MI", which is how people ask. There are also some misspellings ("kockázatu", "kötlessége").
- Conclusion: keep the run. Neither change is shown to help; telling rates below 1% apart would need the same articles run several times with each setting. Before phase 2 uses the questions, filter out the ones with non-Latin characters and read the sample that is checked by hand.

## 2026-12-21: Does another LLM write cleaner Hungarian questions than gemma4:31b?
- Setup: the first `structural-512-mini` run with `gemma4:31b` at temperature 0.7 wrote 3 of 54 questions with foreign words ("analyzing", "programlegally", the Korean "했을"). The same prompt was then sent to other Ollama Cloud models for Articles 5 and 99, 3 runs each (a scratch script, not committed).
- Result:
  - `gemma4:31b`: 60 questions, all clean this time.
  - `minimax-m3` (with tool calling): 50 clean questions.
  - `gpt-oss:120b`: "AI rendszerek" instead of "MI-rendszerek", a typo, and article numbers the prompt forbids.
  - `deepseek-v4.1-flash`, `glm-5.4`, `gpt-oss:120b`, `minimax-m3`: answer in Markdown unless asked for tool calling. With a 4,096-token cap, the reasoning models never finish.
  - `mistral-large-4`, `kimi-k3`: not tested, because Ollama Cloud started returning 429.
- Conclusion: stay with `gemma4:31b`, because every model, the ingest LLM included, must also run offline (`gemma4:e4b` locally), and the models tried are cloud-sized. The foreign words are rare (about 1 question in 20), so phase 2 should check the questions it uses.

## 2026-12-21: Chunk sizes with the embedding model's own tokenizer
- Setup: the first run, `structural-512` (experiment `baseline`), measures the 512-token limit with the tokenizer of Qwen3-Embedding 0.6B, the model that embeds the chunks, instead of XLM-RoBERTa. Reproduce with `docker compose run --rm ingest structural-512` (after deleting the run, since runs are never overwritten).
- Result:

  | Tokenizer | Articles split | Chunks | Median chunk | Largest chunk | Over 512 |
  |---|---|---|---|---|---|
  | XLM-RoBERTa (2026-12-19) | 60 | 247 | 359 | 511 | 0 |
  | Qwen3-Embedding | 88 | 462 | 392 | 631 | 8 |

  The first build embedded the act's full title in front of every chunk: 475 tokens, because EUR-Lex repeats it. The second uses the short title, "(EU) 2024/1689 rendelet (a mesterséges intelligenciáról szóló rendelet)". For "tiltott MI-gyakorlatok" the top 5 hits are in Article 5 both times, and the best cosine distance fell from 0.403 to 0.335. The archive shrank from 1.0 MB to 0.63 MB.
- Conclusion: Qwen's tokenizer needs about 1.7 times as many tokens for the same Hungarian text, so 512 now cuts much finer than in the research. The 8 chunks over the limit are single units with no smaller parts. Whether 512 or 1024 retrieves better is still the open retrieval test. Keep the short title: one query is not a benchmark, but the long title was larger than most chunks.

## 2026-12-19: Do most articles have to be split?
- Setup: the 119 articles of the Hungarian consolidated AI Act (2026-07-27), measured in XLM-RoBERTa tokens (used by BGE-M3 and multilingual-E5). Not committed yet. Reproduce with `research/article-analysis.ipynb`.
- Result: median 535 tokens, 90th percentile 1292, maximum 4374. Seven outliers above 1622 tokens: articles 3, 5, 57, 60, 75a, 26 and 75.

  | Limit | Articles split | Chunks | Median chunk | Largest chunk |
  |---|---|---|---|---|
  | 256 | 91 (76%) | 491 | 193 | 348 |
  | 512 | 60 (50%) | 247 | 359 | 511 |
  | 1024 | 22 (18%) | 153 | 490 | 1024 |
  | 2048 | 3 (3%) | 123 | 539 | 2027 |

- Conclusion: half of the articles need splitting at 512 and few at 1024, so splitting is required but not for most at larger limits. At 256, 11 chunks stay over the limit because they have no smaller legal unit. Use 512 and 1024 as the candidates for the retrieval test.
