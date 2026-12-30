"""Parsing, code generation and `lc new`, checked against saved LeetCode responses (no network)."""
import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from support import all_slugs, load_lc, response, snippet

lc = load_lc()


def saved(slug):
    q = response(slug)
    return q, json.loads(q["metaData"])


def made_up(examples, content, nparams):
    return {"exampleTestcases": examples, "content": content}, {"params": [{}] * nparams}


# name -> ((question, meta), expected cases, number of warnings)
EXAMPLES = {
    "several params": (saved("two-sum"), [
        {"input": [[2, 7, 11, 15], 9], "expected": [0, 1]},
        {"input": [[3, 2, 4], 6], "expected": [1, 2]},
        {"input": [[3, 3], 6], "expected": [0, 1]}], 0),
    "design problem": (saved("lru-cache"), [
        {"input": [["LRUCache", "put", "put", "get", "put", "get", "put", "get", "get", "get"],
                   [[2], [1, 1], [2, 2], [1], [3, 3], [2], [4, 4], [1], [3], [4]]],
         "expected": [None, None, None, 1, None, -1, None, -1, 3, 4]}], 0),
    "newer example markup": (saved("find-the-original-typed-string-i"), [
        {"input": ["abbcccc"], "expected": 5},
        {"input": ["abcd"], "expected": 1},
        {"input": ["aaaa"], "expected": 4}], 0),
    "output isn't JSON": (saved("remove-element"), [
        {"input": [[3, 2, 2, 3], 3], "expected": "2, nums = [2,2,_,_]"},
        {"input": [[0, 1, 2, 2, 3, 0, 4, 2], 2], "expected": "5, nums = [0,1,4,0,3,_,_,_]"}], 2),
    "output on its own line": (made_up("1", "<p>Output:</p>\n<pre>&quot;a&quot;</pre>", 1), [
        {"input": [1], "expected": "a"}], 0),
    "missing output": (made_up("1\n2", "Output: 5", 1), [
        {"input": [1], "expected": 5}, {"input": [2]}], 1),
    "inputs don't divide evenly": (made_up("1\n2\n3", "", 2), [], 1),
}


class Parsing(unittest.TestCase):
    def test_build_cases(self):
        for name, ((q, meta), expected, nwarnings) in EXAMPLES.items():
            with self.subTest(name):
                cases, warnings = lc.build_cases(q, meta)
                self.assertEqual(cases, expected)
                self.assertEqual(len(warnings), nwarnings, warnings)

    def test_unsupported_types(self):
        meta = {"params": [{"type": "list<list<integer>>"}, {"type": "Node"}],
                "return": {"type": "TreeNode[]"}}
        self.assertEqual(lc.type_problems(meta), ["Node"])

    def test_python_starters_compile(self):  # the Rust equivalent is in test_runners.py
        for slug in all_slugs():
            with self.subTest(slug):
                compile(lc.python_source(snippet(response(slug), "python3")), slug, "exec")


class New(unittest.TestCase):
    """Runs cmd_new with the API call replaced and output going to a temp folder."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "src").mkdir()
        patch = mock.patch.multiple(
            lc, ROOT=self.root, PROBLEMS=self.root / "problems",
            graphql=lambda query, variables, slug="": {"question": response(variables["titleSlug"])})
        patch.start()
        self.addCleanup(patch.stop)

    def new(self, slug, *langs, force=False):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            lc.cmd_new(argparse.Namespace(problem=slug, langs=langs, force=force))
        return out.getvalue()

    def test_writes_problem_folder(self):
        for slug, folder, langs, solutions, unordered in [
            ("two-sum", "0001-two-sum", ["py", "rb", "rs"],
             {"solution.py", "solution.rb", "solution.rs", "tests.rs"}, True),  # "in any order"
            ("rotate-array", "0189-rotate-array", ["rb"], {"solution.rb"}, False),
        ]:
            with self.subTest(slug):
                self.new(slug, *langs)
                pdir = self.root / "problems" / folder
                self.assertEqual({p.name for p in pdir.iterdir()}, {"README.md", "cases.json"} | solutions)
                self.assertIs(json.loads((pdir / "cases.json").read_text())["unordered"], unordered)

    def test_existing_solution_survives_unless_forced(self):
        self.new("two-sum", "rb")
        solution = self.root / "problems" / "0001-two-sum" / "solution.rb"
        solution.write_text("my work")
        self.assertIn("already exists", self.new("two-sum", "rb"))
        self.assertEqual(solution.read_text(), "my work")
        self.new("two-sum", "rb", force=True)
        self.assertNotEqual(solution.read_text(), "my work")


if __name__ == "__main__":
    unittest.main()
