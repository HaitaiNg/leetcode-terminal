"""Runs problems/<dir>/cases.json against problems/<dir>/solution.py.  Used by `lc test`."""
import json
import re
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lcutil import ListNode, TreeNode  # noqa: E402

TTY = sys.stdout.isatty()
GREEN, RED, DIM, YELLOW, RESET = (("\033[32m", "\033[31m", "\033[2m", "\033[33m", "\033[0m")
                                  if TTY else ("", "", "", "", ""))
EPS = 1e-5


def element_type(t):
    """The T in "T[]" or "list<T>"; None if t isn't a list type."""
    m = re.fullmatch(r"(.+)\[\]|list<(.+)>", t or "")
    return (m.group(1) or m.group(2)) if m else None


def from_json(v, t):
    if t == "ListNode":
        return ListNode.from_list(v)
    if t == "TreeNode":
        return TreeNode.from_list(v)
    inner = element_type(t)
    if inner and isinstance(v, list):
        return [from_json(x, inner) for x in v]
    return v


def to_json(x, t=None):
    if x is None and t in ("ListNode", "TreeNode"):
        return []
    if isinstance(x, (ListNode, TreeNode)):
        return x.to_list()
    if isinstance(x, (list, tuple)):
        inner = element_type(t)
        return [to_json(y, inner) for y in x]
    return x


def equal(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b if isinstance(a, int) and isinstance(b, int) else abs(a - b) <= EPS
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(equal(x, y) for x, y in zip(a, b))
    return a == b


def canonical(v, mode):
    """Sort lists for problems whose answer may come in any order."""
    if not mode or not isinstance(v, list):
        return v
    if mode == "deep":
        v = [canonical(x, mode) for x in v]
    return sorted(v, key=lambda x: json.dumps(x, sort_keys=True))


def fmt(v, limit=300):
    s = json.dumps(v, separators=(",", ":"))
    return s if len(s) <= limit else s[:limit] + f"... ({len(s)} chars)"


def find(obj, name):
    want = name.replace("_", "").lower()
    for attr in dir(obj):
        if attr.replace("_", "").lower() == want and callable(getattr(obj, attr)):
            return getattr(obj, attr)
    raise AttributeError(f"no method matching {name!r} on {type(obj).__name__}")


def make_runner(ns, meta):
    if "classname" in meta:
        cls = ns.get(meta["classname"])
        if cls is None:
            raise NameError(f"class {meta['classname']} isn't defined in solution.py")
        ctor_types = [p["type"] for p in meta.get("constructor", {}).get("params", [])]
        methods = {m["name"]: m for m in meta.get("methods", [])}

        def run(inp):
            ops, args = inp
            obj = cls(*[from_json(a, t) for a, t in zip(args[0], ctor_types)])
            out = [None]
            for op, a in zip(ops[1:], args[1:]):
                m = methods.get(op, {})
                types = [p["type"] for p in m.get("params", [])]
                r = find(obj, op)(*[from_json(x, t) for x, t in zip(a, types)])
                rtype = m.get("return", {}).get("type")
                out.append(None if rtype == "void" else to_json(r, rtype))
            return out
        return run

    types = [p["type"] for p in meta.get("params", [])]
    ret = meta.get("return", {}).get("type")

    def run(inp):
        args = [from_json(a, t) for a, t in zip(inp, types)]
        result = find(ns["Solution"](), meta["name"])(*args)
        if ret == "void":  # in-place problems: the answer is the mutated first argument
            return to_json(args[0], types[0])
        return to_json(result, ret)
    return run


def main():
    pdir = Path(sys.argv[1])
    spec = json.loads((pdir / "cases.json").read_text())
    path = pdir / "solution.py"
    ns = {"__name__": "solution", "__file__": str(path)}
    try:
        exec(compile(path.read_text(), str(path), "exec"), ns)
        run = make_runner(ns, spec["meta"])
    except Exception:
        traceback.print_exc()
        sys.exit(1)

    mode = spec.get("unordered")
    passed = failed = 0
    for i, case in enumerate(spec.get("cases", []), 1):
        inp = case["input"]
        start = time.perf_counter()
        try:
            got, err = run(inp), None
        except Exception:
            got, err = None, traceback.format_exc()
        ms = (time.perf_counter() - start) * 1000
        shown_input = ", ".join(fmt(x) for x in inp)
        if err:
            failed += 1
            print(f"  {RED}✗ case {i}  raised an exception{RESET}")
            print(f"      input     {shown_input}")
            print("      " + err.rstrip().replace("\n", "\n      "))
        elif "expected" not in case:
            print(f"  {YELLOW}• case {i}{RESET}  {DIM}{ms:.2f} ms  (no expected value){RESET}")
            print(f"      input     {shown_input}\n      got       {fmt(got)}")
        elif equal(canonical(got, mode), canonical(case["expected"], mode)):
            passed += 1
            print(f"  {GREEN}✓ case {i}{RESET}  {DIM}{ms:.2f} ms{RESET}")
        else:
            failed += 1
            print(f"  {RED}✗ case {i}{RESET}  {DIM}{ms:.2f} ms{RESET}")
            print(f"      input     {shown_input}")
            print(f"      expected  {fmt(case['expected'])}")
            print(f"      got       {fmt(got)}")
    color = GREEN if failed == 0 else RED
    print(f"  {color}{passed}/{passed + failed} passed{RESET}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
