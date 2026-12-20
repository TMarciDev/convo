# Working agreement

Claude Code loads this file into every session. Keep it short: only commands, rules and gotchas that can't be found by reading the code.

## Where things are

Read these when the task needs them, not by default.

- `task_overview.md`: the original assignment. Do not edit it.
- `docs/SPEC.md`: what we are building and how we know it is right.
- `docs/ROADMAP.md`: the remaining tasks, in order.
- `docs/DECISIONS.md`: why things are the way they are.
- `docs/EXPERIMENTS.md`: what we measured and what it changed.

## Workflow

1. Work on one roadmap task per session.
2. For a non-trivial task, agree on a plan before writing code.
3. A task is done when its check passes. Show the command and its output.
4. When it is done, tick it in the roadmap and record any decision or measurement. Commit only when asked.
5. If the work shows that the spec or roadmap is wrong, say so and propose a change instead of working around it.

## Commands

Run from the repository root, in a Python 3.11 virtual environment.

- Setup: `python -m pip install -r research/requirements.txt` (includes the app's `requirements.txt`)
- Get the AI Act: `python src/download-eurlex.py 02024R1689-20260727 -l HU`
- Test: `python -m unittest discover tests` (the AI Act tests are skipped if it is not downloaded)
- Re-run the article analysis: `python -m nbconvert --to notebook --execute --inplace research/article-analysis.ipynb`
