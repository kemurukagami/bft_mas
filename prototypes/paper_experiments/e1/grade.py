"""E1: grade every stored answer, liar text and CFT version (DECISIONS DEC-96).

  python grade.py --run DIR [--sandbox bwrap|docker] [--workers 8]

Appends one verdict per new (problem, text) to `RUN/verdicts.jsonl`: whether it is right, the extracted
answer (MMLU's letter, GSM8K's number), and a detail. Grading is the harness's job; the protocols never
see it.

- MMLU: the letter after the last "Answer:"; GSM8K: the first number after the last "Answer:",
  compared exactly with the reference (a missing answer is wrong).
- MT-Bench (DEC-131): the judge model's score of the text (the `judge` round, which must run first; a text
  without a stored judgment is left ungraded for a later run): `score` 1 to 10, `correct` if at least
  `MTBENCH_GOOD` (7); a judgment that cannot be read, even on its retry, is `score` None and wrong.
- IFEval (DEC-137): Google's checker (`ifeval_check.py`): `correct` if every instruction is followed, strict
  (IFEval's prompt-level strict accuracy); `score` the share of the prompt's instructions followed, strict; `strict`
  and `loose` the result of each instruction. The text is only read.
- AlpacaEval 2.0 (DEC-137): the judge's stored judgment against the baseline output: `score` the probability that it
  prefers the text, `correct` if above 0.5; unreadable (neither identifier among the log-probabilities): None, wrong.
- HumanEval: the task's prompt, then the reply's first code block (a complete function replaces the
  prompt's stub; a bare body continues it), then the task's tests and `check(entry_point)`. Right if it
  exits cleanly within 10 s.

**Model-written code runs only in a sandbox.** `bwrap` (bubblewrap, no root needed): new namespaces for
network, processes, users and IPC, so no network at all; read-only `/usr` and nothing else of the host
(no home directory, no /etc); a private /tmp; no environment; the system Python in isolated mode;
limits of 2 GB of memory, 10 s of CPU, 16 MB per file, 64 processes, and no core files; killed at 10 s with the
whole process tree. `docker`: `python:3.12-slim` with no network, a read-only root, 1 GB, 64
processes, 1 CPU. `check_sandbox()` tests the isolation before anything else runs.
"""
import argparse
import os
import resource
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

from common import DEFAULT_RUN, JUDGED, MTBENCH_GOOD, append_jsonl, text_digest
from jobs import Run, judge_id, judge_value
from prompts import gsm8k_number, mmlu_letter, program

TIMEOUT_S = 10
NPROC = 64
BWRAP = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session",
         "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
         "--symlink", "usr/bin", "/bin", "--symlink", "usr/sbin", "/sbin",
         "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--chdir", "/tmp", "--clearenv",
         "--setenv", "PATH", "/usr/bin", "--setenv", "HOME", "/tmp"]


def _limits():
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (TIMEOUT_S, TIMEOUT_S))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


# Set inside the sandbox: the process limit counts per user namespace (kernel 5.14+), so outside it
# would count every process of the user and stop bwrap itself.
INNER = ("import resource, runpy; resource.setrlimit(resource.RLIMIT_NPROC, ({n}, {n})); "
         "runpy.run_path('/work/prog.py', run_name='__main__')")


def run_sandboxed(source: str, sandbox: str = "bwrap"):
    """(exit code or None on timeout, last line of stderr) of running `source` in the sandbox."""
    with tempfile.TemporaryDirectory(prefix="e1-") as d:
        with open(os.path.join(d, "prog.py"), "w", encoding="utf-8") as fh:
            fh.write(source)
        if sandbox == "bwrap":
            cmd = BWRAP + ["--ro-bind", d, "/work", "/usr/bin/python3", "-I", "-B", "-c", INNER.format(n=NPROC)]
            kwargs = dict(preexec_fn=_limits)
        elif sandbox == "docker":
            cmd = ["docker", "run", "--rm", "--network", "none", "--read-only", "--tmpfs", "/tmp", "--memory", "1g",
                   "--pids-limit", "64", "--cpus", "1", "-v", f"{d}:/work:ro", "python:3.12-slim",
                   "timeout", str(TIMEOUT_S), "python", "-I", "-B", "/work/prog.py"]
            kwargs = {}
        else:
            raise ValueError(sandbox)
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT_S + (20 if sandbox == "docker" else 2),
                               **kwargs)
        except subprocess.TimeoutExpired:
            return None, "timeout"
        lines = [x for x in r.stderr.strip().splitlines() if x.strip()]
        return r.returncode, lines[-1][:300] if lines else ""


def check_sandbox(sandbox: str):
    """Fails loudly unless the sandbox runs Python, has no network, cannot see the home directory, and
    cannot write outside its /tmp."""
    code, err = run_sandboxed("print(1)", sandbox)
    assert code == 0, f"the sandbox cannot run Python: {err}"
    probe = ("import socket\ntry:\n    socket.create_connection(('1.1.1.1', 53), timeout=3)\n"
             "    raise SystemExit(10)\nexcept OSError:\n    pass\n")
    assert run_sandboxed(probe, sandbox)[0] == 0, "the sandbox has network access"
    home = os.path.expanduser("~")
    assert run_sandboxed(f"import os\nraise SystemExit(11 if os.path.exists({home!r}) else 0)", sandbox)[0] == 0, \
        "the sandbox can see the home directory"
    assert run_sandboxed("open('/usr/x', 'w')", sandbox)[0] not in (0, None), "the sandbox can write to /usr"


def humaneval_source(p: dict, text: str) -> str:
    return f"{program(p, text)}\n\n{p['test']}\n\ncheck({p['entry_point']})\n"


def judged(run: Run, p: dict, text: str):
    """MT-Bench's or AlpacaEval's verdict from the stored judgment, or None while it is missing."""
    call = run.judgment(judge_id(p["pid"], text))
    if call is None:
        return None
    score = judge_value(call)
    good = (score is not None and score > 0.5) if p["benchmark"] == "alpacaeval" else \
        (score is not None and score >= MTBENCH_GOOD)
    return dict(pid=p["pid"], digest=text_digest(text), benchmark=p["benchmark"], extracted=None, score=score,
                correct=good, detail="" if score is not None else "judge unreadable")


def grade(p: dict, text: str, sandbox: str) -> dict:
    out = dict(pid=p["pid"], digest=text_digest(text), benchmark=p["benchmark"])
    if p["benchmark"] == "mmlu":
        letter = mmlu_letter(text)
        return dict(out, extracted=letter, correct=letter == p["reference"], detail="" if letter else "no answer")
    if p["benchmark"] == "gsm8k":
        number = gsm8k_number(text)
        return dict(out, extracted=number, correct=number == p["reference"], detail="" if number else "no answer")
    if p["benchmark"] == "ifeval":
        from ifeval_check import follows
        got = follows(p, text)
        return dict(out, extracted=None, correct=all(got["strict"]), score=round(sum(got["strict"]) / len(got["strict"]), 4),
                    strict=got["strict"], loose=got["loose"], detail="")
    code, err = run_sandboxed(humaneval_source(p, text), sandbox)
    detail = "passed" if code == 0 else "timeout" if code is None else f"failed: {err}"
    return dict(out, extracted=None, correct=code == 0, detail=detail)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=str(DEFAULT_RUN))
    ap.add_argument("--sandbox", default="bwrap", choices=("bwrap", "docker"))
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    run = Run(args.run)
    todo, seen, judged_now, unjudged = [], set(run.verdicts), [], 0
    for pid, text in run.texts_to_grade():
        key = (pid, text_digest(text))
        if key not in seen:
            seen.add(key)
            if run.problems[pid]["benchmark"] in JUDGED:
                v = judged(run, run.problems[pid], text)
                if v is None:
                    unjudged += 1
                else:
                    judged_now.append(v)
                continue
            todo.append((run.problems[pid], text))
    if any(p["benchmark"] == "humaneval" for p, _ in todo):
        check_sandbox(args.sandbox)
    rest = [pt for pt in todo if pt[0]["benchmark"] != "ifeval"]          # IFEval's checker is not thread-safe
    with ThreadPoolExecutor(args.workers) as pool:
        verdicts = list(pool.map(lambda pt: grade(pt[0], pt[1], args.sandbox), rest))
    verdicts += [grade(p, text, args.sandbox) for p, text in todo if p["benchmark"] == "ifeval"] + judged_now
    append_jsonl(f"{args.run}/verdicts.jsonl", verdicts)
    print(f"graded {len(verdicts)} new texts ({sum(v['correct'] for v in verdicts)} right)"
          + (f"; {unjudged} texts wait for the judge" if unjudged else ""))


if __name__ == "__main__":
    main()
