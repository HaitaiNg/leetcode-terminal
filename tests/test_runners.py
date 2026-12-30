"""The Python, Ruby and Rust runners must give the same verdict on the same cases.

Each fixture goes through the real `lc test` in a sandbox copy of the tool, under
target/test-sandbox (a fixed path, so cargo can reuse its build of the dependencies).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

from support import REPO, all_slugs, load_lc, response, snippet

SANDBOX = REPO / "target" / "test-sandbox"
PASS, FAIL, SHOWN = "✓", "✗", "•"  # SHOWN: no expected value, the result is only printed
NO_EXPECTED = object()


def fn_meta(name, param, ret):
    return {"name": name, "params": [{"name": "x", "type": param}], "return": {"type": ret}}


def echo(json_type, rust_type, same=(), equal=(), differ=(), unordered=False):
    """A problem that returns its argument, so a case tests only conversion and comparison.

    `same` values must equal themselves; `equal` and `differ` are (returned, expected) pairs.
    """
    return {
        "meta": fn_meta("echoValue", json_type, json_type),
        "unordered": unordered,
        "cases": [([v], v, PASS) for v in same] + [([v], e, PASS) for v, e in equal]
                 + [([v], e, FAIL) for v, e in differ],
        "py": "class Solution:\n    def echoValue(self, x):\n        return x\n",
        "rb": "def echo_value(x)\n  x\nend\n",
        "rs": f"impl Solution {{\n    pub fn echo_value(x: {rust_type}) -> {rust_type} {{\n        x\n    }}\n}}\n",
    }


LIST = "Option<Box<ListNode>>"
TREE = "Option<Rc<RefCell<TreeNode>>>"

# name -> problem; each case is (input, expected, verdict)
FIXTURES = {
    "integers": echo("integer[]", "Vec<i32>", same=[[1, 2], []],
                     differ=[([1, 2], [2, 1]), ([1, 2], [1, 2, 3])]),
    "strings": echo("string", "String", same=["añb"], differ=[("1", 1)]),
    "booleans": echo("boolean", "bool", same=[True], differ=[(True, False), (True, 1), (False, 0)]),
    "floats": echo("double", "f64", equal=[(2.0, 2), (0.5, 0.500001)], differ=[(0.5, 0.5001)]),
    "linked-list": echo("ListNode", LIST, same=[[1, 2, 3], []], differ=[([1, 2, 3], [1, 2]), ([], [0])]),
    "linked-list-array": echo("ListNode[]", f"Vec<{LIST}>", same=[[[1], [], []]],
                              differ=[([[1], []], [[1]])]),
    "tree": echo("TreeNode", TREE,
                 same=[[1, None, 2, 3], [5, 4, 8, 11, None, 13, 4, 7, 2, None, None, None, 1], []],
                 differ=[([1, None, 2], [1, 2])]),
    "tree-list": echo("list<TreeNode>", f"Vec<{TREE}>", same=[[[1, None, 2], []]]),
    "unordered": echo("list<list<integer>>", "Vec<Vec<i32>>", unordered=True,
                      equal=[([[1, 2], [3]], [[3], [1, 2]])],
                      differ=[([[1, 2], [3]], [[3], [2, 1]]), ([[1], [1], [2]], [[1], [2], [2]])]),
    "unordered-deep": echo("list<list<integer>>", "Vec<Vec<i32>>", unordered="deep",
                           equal=[([[1, 2], [3]], [[3], [2, 1]])],
                           differ=[([[1, 2], [3]], [[3], [2, 2]])]),
    "no-expected": {**echo("integer", "i32"), "cases": [([1], NO_EXPECTED, SHOWN)]},
    "in-place": {
        "meta": fn_meta("reverseInPlace", "integer[]", "void"),
        "cases": [([[1, 2, 3]], [3, 2, 1], PASS), ([[1, 2, 3]], [1, 2, 3], FAIL)],
        "py": "class Solution:\n    def reverseInPlace(self, x):\n        x.reverse()\n",
        "rb": "def reverse_in_place(x)\n  x.reverse!\n  nil\nend\n",
        "rs": "impl Solution {\n    pub fn reverse_in_place(x: &mut Vec<i32>) {\n        x.reverse();\n    }\n}\n",
    },
    "raises": {  # an exception fails its own case, and the later ones still run
        "meta": fn_meta("noNegatives", "integer", "integer"),
        "cases": [([-1], -1, FAIL), ([1], 1, PASS)],
        "py": "class Solution:\n    def noNegatives(self, x):\n"
              "        if x < 0:\n            raise ValueError('negative')\n        return x\n",
        "rb": "def no_negatives(x)\n  raise ArgumentError, 'negative' if x < 0\n  x\nend\n",
        "rs": "impl Solution {\n    pub fn no_negatives(x: i32) -> i32 {\n"
              "        if x < 0 { panic!(\"negative\") }\n        x\n    }\n}\n",
    },
    "design": {
        "meta": {
            "classname": "Counter",
            "constructor": {"params": [{"name": "start", "type": "integer"}]},
            "methods": [
                {"name": "addMany", "params": [{"name": "n", "type": "integer"}], "return": {"type": "void"}},
                {"name": "total", "params": [], "return": {"type": "integer"}},
            ],
        },
        "cases": [
            ([["Counter", "addMany", "total"], [[5], [2], []]], [None, None, 7], PASS),
            ([["Counter", "addMany", "total"], [[5], [2], []]], [None, None, 5], FAIL),
        ],
        "py": "class Counter:\n    def __init__(self, start):\n        self.n = start\n"
              "    def addMany(self, n):\n        self.n += n\n    def total(self):\n        return self.n\n",
        "rb": "class Counter\n  def initialize(start)\n    @n = start\n  end\n"
              "  def add_many(n)\n    @n += n\n  end\n  def total\n    @n\n  end\nend\n",
        "rs": "struct Counter { n: i32 }\nimpl Counter {\n    fn new(start: i32) -> Self { Counter { n: start } }\n"
              "    fn add_many(&mut self, n: i32) { self.n += n; }\n    fn total(&self) -> i32 { self.n }\n}\n",
    },
}


def write_fixture(lc, number, name, fx):
    pdir = lc.PROBLEMS / f"{number:04d}-{name}"
    pdir.mkdir(parents=True)
    q = {"questionFrontendId": str(number), "title": name, "titleSlug": name, "difficulty": "Easy"}
    cases = [{"input": i} if e is NO_EXPECTED else {"input": i, "expected": e} for i, e, _ in fx["cases"]]
    lc.write_cases(pdir / "cases.json", q, fx["meta"], cases, fx.get("unordered", False))
    (pdir / "solution.py").write_text(lc.python_source(fx["py"]), encoding="utf-8")
    (pdir / "solution.rb").write_text(lc.ruby_source(fx["rb"]), encoding="utf-8")
    (pdir / "solution.rs").write_text(lc.rust_source(fx["rs"], "classname" in fx["meta"]), encoding="utf-8")
    (pdir / "tests.rs").write_text(lc.rust_tests(fx["rs"], fx["meta"]), encoding="utf-8")


def sandbox_env():
    env = {k: v for k, v in os.environ.items() if k not in ("LC_ONLY", "LC_LANGS", "LC_COLOR")}
    return {**env, "CARGO_TARGET_DIR": str(SANDBOX / "target")}


class RunnersAgree(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        SANDBOX.mkdir(parents=True, exist_ok=True)
        for old in SANDBOX.iterdir():  # keep only cargo's build cache
            if old.name != "target":
                shutil.rmtree(old) if old.is_dir() else old.unlink()
        for name in ("runners", "src"):
            shutil.copytree(REPO / name, SANDBOX / name, copy_function=shutil.copyfile,
                            ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("lc", "lcutil.py", "lcutil.rb", "build.rs", "Cargo.toml", "Cargo.lock"):
            shutil.copyfile(REPO / name, SANDBOX / name)
        cls.lc = load_lc(SANDBOX / "lc")
        cls.numbers = {name: n for n, name in enumerate(FIXTURES, 9001)}
        for name, number in cls.numbers.items():
            write_fixture(cls.lc, number, name, FIXTURES[name])

    def test_verdicts(self):
        for lang, tool in [("py", sys.executable), ("rb", "ruby"), ("rs", "cargo")]:
            for name, fx in FIXTURES.items():
                with self.subTest(lang=lang, problem=name):
                    if not shutil.which(tool):
                        self.skipTest(f"{tool} isn't installed")
                    self.check(lang, name, [verdict for _, _, verdict in fx["cases"]])

    def check(self, lang, name, expected):
        run = subprocess.run(
            [sys.executable, str(SANDBOX / "lc"), "test", str(self.numbers[name]), lang],
            env=sandbox_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")
        self.assertEqual(re.findall(r"^  ([✓✗•]) case \d+", run.stdout, re.M), expected, run.stdout)
        self.assertEqual(run.returncode, 1 if FAIL in expected else 0, run.stdout)

    @unittest.skipUnless(shutil.which("cargo"), "cargo isn't installed")
    def test_rust_starters_compile(self):
        """Freshly generated starter code and its tests.rs must build before you've written anything."""
        for slug in all_slugs():
            q = response(slug)
            meta, code = json.loads(q["metaData"]), snippet(q, "rust")
            pdir = self.lc.PROBLEMS / f"{int(q['questionFrontendId']):04d}-{slug}"
            pdir.mkdir()
            self.addCleanup(shutil.rmtree, pdir)
            (pdir / "cases.json").write_text("{}")
            (pdir / "solution.rs").write_text(self.lc.rust_source(code, "classname" in meta), encoding="utf-8")
            (pdir / "tests.rs").write_text(self.lc.rust_tests(code, meta), encoding="utf-8")
        self.lc.regen_lib_rs()
        run = subprocess.run(["cargo", "check", "--quiet", "--tests"], cwd=SANDBOX, env=sandbox_env(),
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")
        self.assertEqual(run.returncode, 0, run.stdout)


if __name__ == "__main__":
    unittest.main()
