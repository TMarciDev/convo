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

## 2026-12-21: Do the demo questions get correct answers on the whole act, and do prompt changes fix the failures?
- Setup: `structural-512-t` (the whole act: 119 articles, 462 chunks, 645 questions) served with `baseline`, `gemma4:31b`; the five phase 1 demo questions in the frontend, one chat each. Then the `decompose`, `research` and `answer` prompts and the `refuse` template were changed in `experiments/serving/baseline.yaml`: sub-questions repeat the question's facts, a "when" part gets its own search, a fine question is not split by company size, the answer starts with a direct answer, uses headings and a table for fines, takes the fine rule only from the calculator, asks for missing data in plain words, and keeps its citations and cautions.
- Result, before the change:
  - Exact reference (5. cikk (1) a)): wrong. The chunk was not retrieved (best hit 0.349, the last subparagraph of 5(1)); the bot said so.
  - Everyday wording (facial recognition at the entrance): partly right. The definitions 3(35) and 3(36), no conclusion, 5(1)(f) missed, half the hits below 0.5.
  - Several articles (deployer obligations, from when): partly right. Articles 26 and 27 correct; no date, because Article 113 was not retrieved.
  - Fine (€2bn, then SME): wrong. `decompose` split it into 3 sub-questions, none with both the turnover and the size, so the calculator gave no amount; the answer said the lower amount (€35M) applies to a large company instead of the higher (€140M), and showed `missing: turnover_eur`.
  - Out of scope: correct.
- Result, after the change: not measured yet.
- Conclusion: investigate. The exact reference needs the exact-reference lookup of phase 3, so prompts cannot fix it.

## 2026-12-21: Can the serving graph switch from gemma4 to gpt-oss?
- Setup: `gpt-oss:120b` in `experiments/serving/baseline.yaml`; the question "mekkora büntetés szabható ki a cégemre?" failed in `analyse` with `ValueError: expected value at line 1 column 1`. Then the `analyse` and `decompose` prompts and schemas were sent to Ollama Cloud models once each, with `with_structured_output`'s default `json_schema` method and with `function_calling` (a scratch script, not committed).
- Result:
  - `json_schema`: only `gemma4:31b` returned JSON. `gpt-oss:120b`, `gpt-oss:20b`, `glm-5.3-flash`, `minimax-m3.1-flash`, `mimo-v2.6-flash`, `deepseek-v4.1-flash`, `inkling-2-small`, `nemotron-3-super` and `mistral-large-4` answered in Markdown, so Ollama Cloud does not enforce the schema for them.
  - `function_calling`: `gemma4:31b`, `glm-5.3-flash`, `mimo-v2.6-flash`, `deepseek-v4.1-flash` and `mistral-large-4` (43 s) passed both. `nemotron-3-super` wrote a garbled word ("gyszertárgyak"). `gpt-oss` (both sizes) and `minimax-m3.1-flash` made no tool call in `decompose`. `inkling-2-small` failed `analyse`.
  - With both working methods, `gpt-oss:120b` marked "mekkora büntetés szabható ki a cégemre?" out of scope.
- Conclusion: stay with `gemma4`. Local Ollama enforces the schema itself, which was not tested here.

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
