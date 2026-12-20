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
