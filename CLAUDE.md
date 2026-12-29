# Working agreement

Claude Code loads this file into every session. Keep it short: only commands, rules and gotchas that can't be found by reading the code.

## Where things are

Read these when the task needs them, not by default.

- `docs/SPEC.md`: what we are building and how we know it is right.
- `docs/ROADMAP.md`: the remaining tasks, in order.
- `docs/ROADMAP-DATABRICKS.md`: the second roadmap, moving to AWS with Bedrock and Databricks. Its task numbers are its own; tasks of the first are named "main 2.3".
- `docs/DECISIONS.md`: why things are the way they are.
- `docs/EXPERIMENTS.md`: what we measured and what it changed.

## Workflow

1. Work on one roadmap task per session.
2. For a non-trivial task, agree on a plan before writing code.
3. A task is done when its check passes. Show the command and its output.
4. When it is done, tick it in the roadmap and record any decision or measurement. Commit only when asked.
5. If the work shows that the spec or roadmap is wrong, say so and propose a change instead of working around it.

## Commands

Run from the repository root. The services run in Docker, see `README.md`.

- Get an act without building a run: `docker compose run --rm --entrypoint python ingest -m ingest.download 02024R1689-20260727 -l HU`
- Build a run from `experiments/ingest/<run>.yaml`: `docker compose run --rm --build ingest <run>`
- Test ingest: `docker compose run --rm --build --entrypoint python ingest -m unittest discover -s tests/ingest -t .` (the AI Act tests are skipped if it is not in `data/sources/`)
- Test the toolbox schema: `docker compose run --rm --entrypoint python ingest -m unittest discover -s tests/shared -t .` (the reviewed-run tests are skipped until `data/runs/structural-512-mini-t/toolbox.yaml` is reviewed)
- Test the backend: `docker compose run --rm --build backend python -m unittest discover -s tests/backend -t .`
- Test eval: `docker compose run --rm --build --entrypoint python eval -m unittest discover -s tests/eval -t .`
- Load test, with the backend up (all questions of `data/eval/qa-*.jsonl` at once through MCP `ask`; `--sample N` for a local model, `--dataset qa-e` for one set): `docker compose run --rm --build eval load`
- Local setup for research, in the Python 3.11 virtual environment `.venv` (activate it in Git Bash with `source .venv/Scripts/activate`): `python -m pip install -r research/requirements.txt`. Not in the global Python, where another `langchain` conflicts with our `langgraph`.
- Test ingest and the toolbox schema locally: `PYTHONPATH=src python -m unittest discover -s tests/ingest -t .` and the same with `tests/shared`
- Type-check, with that environment active, before calling a change done: `npx -y pyright src tests` (must report 0 errors)
- Re-run the article analysis (ask first, it rewrites the saved results): `python -m nbconvert --to notebook --execute --inplace research/article-analysis.ipynb`

Gotchas:
- `NotebookEdit` clears the outputs of the cell it edits.
- `ingest` has a Compose profile, so `docker compose up` does not start it.
