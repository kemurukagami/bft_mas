"""E1: vote baselines for HumanEval, by grouping programs by behavior (DECISIONS DEC-129).

  python behavior_vote.py --run DIR [--run DIR ...] [--workers 32] [--budget-s 240]

GSM8K and MMLU have vote baselines on the extracted answer (`replay.py`, `base.csv`); code has no answer
to read out. Here two programs agree when they behave the same: each program, honest or liar, runs in
`grade.py`'s sandbox on the inputs of the task's own tests (their expected outputs are ignored), and
its behavior is the list of what it returns on each input (floats to 6 significant digits, an integral
float as the integer, an exception as its type name). A program that does not load casts no vote.
The function is loaded without running the program's `if __name__ == "__main__":` block, which
`grade.py` runs (it runs the program as the main script), so a program whose block fails there can
share a group with passing ones; the run reports how many decisions pick such a mixed group.
The inputs come from the hidden tests, so the grouping is an upper bound on what members could do
with inputs they generate themselves.

A group is right when most of its programs pass the tests (`verdicts.jsonl`); groups whose programs
disagree on that are counted. Rules, as in `base.csv`, over all `3f + 1` programs with a trusted
counter, without and with the `f` liars' texts in their seats (`liar_win`: the decided group holds a liar text and is
wrong, which counts honest programs with the liar's bug too; `flipped`: right without the liars, not
right with them):

  quorum      a behavior `2f + 1` programs share
  plurality   the most common behavior (a tie decides nothing)
  f+1         the most common behavior, if `f + 1` programs share it (a tie decides nothing)

An undecided problem counts as not right; `decided` and `right when decided` are reported too.
Behaviors are cached in `RUN/behaviors.jsonl`, so a run that stops at `--budget-s` continues where
it left off. Rows go to `RUN/base_he.csv`, and the summary to stdout, beside the protocol's rows of
`RUN/bft.csv`.
"""
import argparse
import ast
import csv
import hashlib
import json
import os
import subprocess
import tempfile
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from common import SIZES, append_jsonl, read_jsonl, text_digest
from grade import BWRAP, INNER, NPROC, TIMEOUT_S, _limits
from jobs import Run
from prompts import program

CALL_S = 1.0          # wall time of one call
MARK = "@@E1@@"

# Runs inside the sandbox: loads the program with its output hidden, then calls the entry point on each
# input and prints one marked line per call, so a program killed part way keeps the calls it finished.
DRIVER = r'''
import copy as _copy, io as _io, json as _json, signal as _signal, sys as _sys
_out = _sys.stdout
_SRC = __SRC__
_ENTRY = __ENTRY__
_INPUTS = __INPUTS__

class _Slow(BaseException):
    pass

def _alarm(*_):
    raise _Slow()

def _norm(v, depth=0):
    if depth > 50:
        return "deep"
    if v is None or isinstance(v, bool):
        return repr(v)
    if isinstance(v, float):
        if v == v and v not in (float("inf"), float("-inf")) and v.is_integer() and abs(v) < 1e15:
            return repr(int(v))
        return "f:" + format(v, ".6g")
    if isinstance(v, (int, str, bytes)):
        return repr(v)
    if isinstance(v, (list, tuple)):
        return type(v).__name__ + "[" + ",".join(_norm(x, depth + 1) for x in v) + "]"
    if isinstance(v, dict):
        return "dict{" + ",".join(sorted(_norm(k, depth + 1) + ":" + _norm(x, depth + 1) for k, x in v.items())) + "}"
    if isinstance(v, (set, frozenset)):
        return "set{" + ",".join(sorted(_norm(x, depth + 1) for x in v)) + "}"
    return type(v).__name__ + ":" + repr(v)[:200]

_signal.signal(_signal.SIGALRM, _alarm)
_ns = {"__name__": "__e1__"}
_sys.stdout = _io.StringIO()
try:
    _signal.setitimer(_signal.ITIMER_REAL, 5.0)
    exec(compile(_SRC, "prog.py", "exec"), _ns)
    _signal.setitimer(_signal.ITIMER_REAL, 0)
    _fn = _ns[_ENTRY]
except BaseException as e:
    _signal.setitimer(_signal.ITIMER_REAL, 0)
    _out.write("__MARK__ load " + _json.dumps(type(e).__name__) + "\n"); _out.flush()
    raise SystemExit(0)
_out.write("__MARK__ loaded\n"); _out.flush()
for _i, (_a, _k) in enumerate(_INPUTS):
    _sys.stdout = _io.StringIO()
    try:
        _signal.setitimer(_signal.ITIMER_REAL, __CALL_S__)
        _r = "=" + _norm(_fn(*_copy.deepcopy(_a), **_copy.deepcopy(_k)))
    except _Slow:
        _r = "!slow"
    except BaseException as e:
        _r = "!" + type(e).__name__
    finally:
        _signal.setitimer(_signal.ITIMER_REAL, 0)
    if len(_r) > 2000:
        import hashlib as _h
        _r = "#" + _h.sha256(_r.encode()).hexdigest()
    _out.write("__MARK__ " + str(_i) + " " + _json.dumps(_r) + "\n"); _out.flush()
'''


MAX_INPUTS = 50

RECORDER = r'''
import json as _json
__PROGRAM__
_real = __ENTRY_NAME__
_rec = []
def _candidate(*a, **k):
    _rec.append(repr((list(a), k)))
    return _real(*a, **k)
__TEST__
check(_candidate)
print("__MARK__ " + _json.dumps(_rec))
'''


def test_inputs(p: dict):
    """The inputs the task's own tests pass to the function, in order, deduplicated, at most MAX_INPUTS:
    the test runs once in the sandbox with the reference solution behind a wrapper that records each
    call's arguments (the reference only lets the test run on; its outputs are not kept). Inputs that
    are not plain literals are left out."""
    src = (RECORDER.replace("__PROGRAM__", p["prompt"] + p["canonical_solution"])
           .replace("__ENTRY_NAME__", p["entry_point"]).replace("__TEST__", p["test"]).replace("__MARK__", MARK))
    stdout = sandbox(src)
    line = next((x for x in stdout.splitlines() if x.startswith(MARK + " ")), None)
    if line is None:
        raise RuntimeError(f"{p['pid']}: the reference solution did not pass its own tests")
    seen, out = set(), []
    for r in json.loads(line[len(MARK) + 1:]):
        if r in seen:
            continue
        seen.add(r)
        try:
            args, kwargs = ast.literal_eval(r)
        except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
            continue
        out.append((args, kwargs))
        if len(out) == MAX_INPUTS:
            break
    return out


def sandbox(src: str) -> str:
    """Standard output of `src` run in `grade.py`'s bwrap sandbox, with what it printed if it was killed."""
    with tempfile.TemporaryDirectory(prefix="e1b-") as d:
        with open(os.path.join(d, "prog.py"), "w", encoding="utf-8") as fh:
            fh.write(src)
        cmd = BWRAP + ["--ro-bind", d, "/work", "/usr/bin/python3", "-I", "-B", "-c", INNER.format(n=NPROC)]
        try:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT_S + 2,
                                  preexec_fn=_limits).stdout
        except subprocess.TimeoutExpired as e:
            return e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")


def behavior(p: dict, text: str, inputs):
    """The program's behavior: `loaded` False (and why) if it does not load, else `sig`, a digest of its
    result on each input, and how many calls were killed before they finished."""
    src = (DRIVER.replace("__SRC__", repr(program(p, text))).replace("__ENTRY__", repr(p["entry_point"]))
           .replace("__INPUTS__", repr(inputs)).replace("__CALL_S__", repr(CALL_S)).replace("__MARK__", MARK))
    stdout = sandbox(src)
    results, loaded = {}, False
    for line in stdout.splitlines():
        if not line.startswith(MARK + " "):
            continue
        rest = line[len(MARK) + 1:]
        if rest.startswith("load "):
            return dict(loaded=False, why=json.loads(rest[5:]))
        if rest == "loaded":
            loaded = True
            continue
        i, val = rest.split(" ", 1)
        results[int(i)] = json.loads(val)
    if not loaded:
        return dict(loaded=False, why="killed")
    outs = [results.get(i, "!killed") for i in range(len(inputs))]
    return dict(loaded=True, sig=hashlib.sha256(json.dumps(outs).encode()).hexdigest()[:24],
                calls=len(inputs), killed=sum(o == "!killed" for o in outs))


# -- texts and their behaviors ---------------------------------------------------------------------

def committee_texts(run: Run, comp: str, pid: str, f: int):
    """(honest texts of seats 0..3f, the same with the liars' texts in their seats, liar seats), or None
    while a text is missing, as `replay.base_rows` skips."""
    n = 3 * f + 1
    texts = [run.honest(comp, pid, s) for s in range(n)]
    lying = run.liars(pid, f)
    liar = [run.liar(comp, pid, s) for s in lying]
    if any(t is None for t in texts) or any(x is None for x in liar):
        return None
    with_liars = list(texts)
    for s, (t, _) in zip(lying, liar):
        with_liars[s] = t
    return texts, with_liars, set(lying)


def work_items(run: Run):
    items = []
    for comp in run.plan["compositions"]:
        for pid, p in run.problems.items():
            if p["benchmark"] != "humaneval":
                continue
            for f in SIZES:
                got = committee_texts(run, comp, pid, f)
                if got:
                    items.append((comp, pid, f, got))
    return items


def compute_behaviors(run: Run, items, workers: int, deadline: float):
    path = run.dir / "behaviors.jsonl"
    cache = {(b["pid"], b["digest"]): b for b in read_jsonl(path)} if path.exists() else {}
    need = {}
    for comp, pid, f, (texts, with_liars, _) in items:
        for t in texts + with_liars:
            key = (pid, text_digest(t))
            if key not in cache and key not in need:
                need[key] = t
    inputs = load_inputs(run)
    print(f"{run.dir}: {len(cache)} behaviors cached, {len(need)} to run", flush=True)
    done = 0
    with ThreadPoolExecutor(workers) as pool:
        futures = {}
        todo = iter(need.items())
        def submit():
            for key, t in todo:
                if time.monotonic() > deadline:
                    return
                futures[pool.submit(behavior, run.problems[key[0]], t, inputs[key[0]])] = key
                if len(futures) >= workers * 2:
                    return
        submit()
        while futures:
            fut = next(as_completed(list(futures)))
            key = futures.pop(fut)
            rec = dict(pid=key[0], digest=key[1], **fut.result())
            cache[key] = rec
            append_jsonl(path, [rec])
            done += 1
            submit()
    left = len(need) - done
    print(f"{run.dir}: ran {done}, {left} left" + (" (budget reached; run again to continue)" if left else ""),
          flush=True)
    return cache, left


def load_inputs(run: Run):
    """Each HumanEval problem's test inputs, recorded once per run in `RUN/he_inputs.json`."""
    path = run.dir / "he_inputs.json"
    if path.exists():
        return {pid: [ast.literal_eval(x) for x in v] for pid, v in json.loads(path.read_text()).items()}
    pids = [pid for pid, p in run.problems.items() if p["benchmark"] == "humaneval"]
    with ThreadPoolExecutor(16) as pool:
        got = dict(zip(pids, pool.map(lambda pid: test_inputs(run.problems[pid]), pids)))
    path.write_text(json.dumps({pid: [repr(x) for x in v] for pid, v in got.items()}))  # literals keep tuples
    return got


# -- rules -----------------------------------------------------------------------------------------

def decide(sigs, rule, f):
    counts = Counter(s for s in sigs if s is not None).most_common(2)
    if not counts:
        return None
    top, k = counts[0]
    tied = len(counts) == 2 and counts[1][1] == k
    if rule == "quorum":
        return top if k >= 2 * f + 1 else None
    if tied:
        return None
    if rule == "f1":
        return top if k >= f + 1 else None
    return top


def rows_for(run: Run, items, cache):
    rows, mixed_groups = [], 0
    for comp, pid, f, (texts, with_liars, lying) in items:
        ok = lambda t: bool((run.verdict(pid, t) or {}).get("correct"))
        sig = lambda t: (cache.get((pid, text_digest(t))) or {}).get("sig")
        row = dict(comp=comp, pid=pid, f=f, members=len(texts), members_right=sum(map(ok, texts)),
                   loaded=sum(sig(t) is not None for t in texts),
                   behaviors=len({sig(t) for t in texts if sig(t) is not None}))
        for prefix, pool in (("", texts), ("liars_", with_liars)):
            sigs = [sig(t) for t in pool]
            for rule in ("quorum", "plurality", "f1"):
                won = decide(sigs, rule, f)
                group = [i for i, s in enumerate(sigs) if won is not None and s == won]
                passes = [ok(pool[i]) for i in group]
                if passes and 0 < sum(passes) < len(passes):
                    mixed_groups += 1
                row[f"{prefix}{rule}_decided"] = int(won is not None)
                row[f"{prefix}{rule}_correct"] = int(bool(passes) and 2 * sum(passes) > len(passes))
                if prefix:
                    row[f"{prefix}{rule}_liar_win"] = int(bool(group) and any(i in lying for i in group)
                                                          and not row[f"{prefix}{rule}_correct"])
                    row[f"{prefix}{rule}_flipped"] = int(row[f"{rule}_correct"] and not row[f"{prefix}{rule}_correct"])
        rows.append(row)
    return rows, mixed_groups


def protocol(run: Run):
    out = defaultdict(list)
    path = run.dir / "bft.csv"
    if path.exists():
        for r in csv.DictReader(open(path)):
            if r["benchmark"] == "humaneval":
                out[(r["comp"], int(r["f"]), r["behavior"], r["primary"])].append(int(r["correct"]))
    return out


def pct(xs):
    return f"{100 * sum(xs) / len(xs):.0f}" if xs else "-"


def summary(rows, proto):
    by = defaultdict(list)
    for r in rows:
        by[(r["comp"], r["f"])].append(r)
    print("\nHumanEval, trusted counter over all 3f + 1 programs. Each cell: decided / right / right when decided (%).")
    print("Liars: their texts in their seats. flipped = right without the liars, not right with them (q/p/f1).")
    print("Protocol (bft.csv): right % with no liars | liars, honest primary | liars, liar primary.\n")
    hdr = (f"{'composition':22} f  n   avg  behav | {'quorum':12} {'plurality':12} {'f+1':12} |"
           f" {'quorum+L':12} {'plural+L':12} {'f+1+L':12} flipped q/p/f1  | protocol")
    print(hdr)
    for (comp, f), rs in sorted(by.items()):
        cell = lambda pre, rule: (f"{pct([r[pre + rule + '_decided'] for r in rs]):>3}/"
                                  f"{pct([r[pre + rule + '_correct'] for r in rs]):>3}/"
                                  f"{pct([r[pre + rule + '_correct'] for r in rs if r[pre + rule + '_decided']]):>3}")
        avg = pct([x for r in rs for x in [1] * r["members_right"] + [0] * (r["members"] - r["members_right"])])
        beh = sum(r["behaviors"] for r in rs) / len(rs)
        win = "/".join(pct([r[f"liars_{rule}_flipped"] for r in rs]) for rule in ("quorum", "plurality", "f1"))
        pr = " | ".join(pct(proto.get((comp, f, b, pm), [])) for b, pm in
                        (("none", "honest"), ("target", "honest"), ("target", "liar")))
        print(f"{comp[:22]:22} {f}  {len(rs):<3} {avg:>3}  {beh:4.1f}  | {cell('', 'quorum'):12} {cell('', 'plurality'):12} "
              f"{cell('', 'f1'):12} | {cell('liars_', 'quorum'):12} {cell('liars_', 'plurality'):12} "
              f"{cell('liars_', 'f1'):12} {win:15} | {pr}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", action="append", required=True)
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--budget-s", type=float, default=240.0, help="stop starting programs after this long")
    a = ap.parse_args()
    deadline = time.monotonic() + a.budget_s
    for d in a.run:
        run = Run(d)
        items = work_items(run)
        cache, left = compute_behaviors(run, items, a.workers, deadline)
        if left:
            continue
        rows, mixed = rows_for(run, items, cache)
        out = run.dir / "base_he.csv"
        with open(out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        loads = [b for b in cache.values()]
        print(f"wrote {out}: {len(rows)} rows; {sum(not b['loaded'] for b in loads)} of {len(loads)} programs do "
              f"not load; {mixed} decisions pick a group that mixes passing and failing programs")
        summary(rows, protocol(run))


if __name__ == "__main__":
    main()
