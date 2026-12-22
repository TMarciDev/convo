# Experiments

What we measured and what it changed, compressed; git history has the full entries. Change one thing at a time against a baseline on the same test set. Add new entries at the top as `## Date: question`, then setup (with the command), result, conclusion.

## 2026-12-21: Demo questions on the whole act (`structural-512-t`, `gemma4:31b`)
- Before prompt changes: exact reference 5(1)(a) wrong (chunk not retrieved); everyday wording partly right (missed 5(1)(f)); deployer obligations partly right (no date, Article 113 not retrieved); fine wrong (`decompose` split turnover and size apart, so no calculation, and the lower cap was given); out of scope correct.
- Changed `decompose`, `research`, `answer` prompts and `refuse` (sub-questions keep the facts, fine questions not split, direct answer first, fine rule only from the calculator).
- Conclusion: keep; effect measured in phase 2. The exact reference needs phase 3's exact-reference lookup.

## 2026-12-21: Can serving switch from gemma4 to another model?
- `json_schema` structured output: only `gemma4:31b` returned JSON on Ollama Cloud. With `function_calling`: gemma4, glm-5.3-flash, mimo-v2.6-flash, deepseek-v4.1-flash, mistral-large-4 passed; gpt-oss (both sizes) and minimax failed `decompose`, and gpt-oss:120b marked a fine question out of scope.
- Conclusion: stay with gemma4.

## 2026-12-21: Clean Hungarian in generated questions
- Other cloud models were no cleaner than `gemma4:31b`, and every model must also run offline.
- `structural-512-q` (temperature 0.5, "Csak magyar szavakat használj."): 119 articles, 646 questions in 2 minutes; 5 (0.8%) contain non-Latin words, same rate as at 0.7.
- Conclusion: keep gemma4:31b; phase 2 drops the questions with non-Latin characters.

## 2026-12-19/21: Chunk sizes
- 119 articles, median 535 / p90 1292 / max 4374 XLM-RoBERTa tokens (`research/article-analysis.ipynb`). At 512, half the articles split; at 1024, 18%.
- With Qwen3-Embedding's tokenizer (~1.7× more tokens for Hungarian), 512 gives 462 chunks (median 392, 8 over the limit as unsplittable units) vs. 247 with XLM-RoBERTa.
- Short title instead of the 475-token full title: best distance for "tiltott MI-gyakorlatok" 0.403 → 0.335.
- Conclusion: 512 with Qwen's tokenizer and the short title; phase 3 compares 512 with 1024.
