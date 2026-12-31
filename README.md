# harness-lab

A tiny AI coding harness in Python, and the logs of what happened when I broke it a little.

This is the code behind my post [What does a harness actually do?](https://bulentturkmen.com/posts/what-does-a-harness-actually-do/)

> **Be careful:** `run_command` runs real shell commands that the model asks for, and the block list is very weak. That is the point of the post. Don't run this next to files you care about.

## Files

- `harness.py`: the harness, with the `edit_file` that says "OK" even when it changes nothing
- `experiment.py`: runs three versions of `edit_file`, 10 times each
- `login-demo/`: the small project with the failing test
- `run-logs/run-1`, `run-2`, `run-3`: raw logs of the three runs in the post
- `run-logs/experiment`: raw logs of the 30 extra runs, and `results.csv`

## Setup

You need Python, Node.js, and an OpenAI API key.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
npm install --prefix login-demo
echo "OPENAI_API_KEY=your-key" > .env
```

## Run it

```bash
python3 harness.py
```

The model changes `login-demo/auth.js`. To bring the bug back:

```bash
git checkout login-demo/auth.js
```

To repeat the experiment:

```bash
python3 experiment.py 1   # one run per version
python3 experiment.py     # 10 runs per version
```

The results go to `runs/`. If that folder already exists, rename it first.

## The invisible spaces

`login-demo/auth.js` has non-breaking spaces (`\u00a0`) at the start and the end of line 6. They are there on purpose. If your editor removes or replaces them, the trap is gone.

- Run 1 used normal spaces.
- Run 2 had three non-breaking spaces at the start of the line. Run 3 and the experiment had two. All of them had three at the end.
- Run 3 used `edit_file` with an error message. It is `edit_v2` in `experiment.py`.