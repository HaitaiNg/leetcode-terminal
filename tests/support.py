"""Shared helpers: importing `lc` (it has no .py extension) and loading saved API responses."""
import importlib.util
import json
from importlib.machinery import SourceFileLoader
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RESPONSES = Path(__file__).resolve().parent / "responses"


def load_lc(path=REPO / "lc"):
    loader = SourceFileLoader("lc", str(path))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("lc", loader))
    loader.exec_module(module)
    return module


def response(slug):
    """A saved `question` object from LeetCode's API (starter code trimmed to our languages)."""
    return json.loads((RESPONSES / f"{slug}.json").read_text(encoding="utf-8"))


def all_slugs():
    return sorted(p.stem for p in RESPONSES.glob("*.json"))


def snippet(q, lang_slug):
    return next(s["code"] for s in q["codeSnippets"] if s["langSlug"] == lang_slug)
