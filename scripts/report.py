"""Notes for the person running the site, collected while the scripts run.

On GitHub, the workflow sets REPORT_DIR; anything noted here is then turned
into a GitHub issue, which GitHub emails to you. Run locally, notes are only
printed.
"""
import os
from pathlib import Path


def _note(kind, text):
    folder = os.environ.get("REPORT_DIR")
    if folder:
        Path(folder).mkdir(parents=True, exist_ok=True)
        with open(Path(folder) / f"{kind}.md", "a") as f:
            f.write(text.rstrip() + "\n")


def added(text):
    """Something new went live on the site."""
    _note("added", text)


def problem(text):
    """Something couldn't be fetched or built."""
    print(text)
    _note("problems", f"- {text}")
