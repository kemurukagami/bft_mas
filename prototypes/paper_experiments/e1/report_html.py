"""E1's section of the results page (DECISIONS DEC-114, DEC-115, DEC-124): rewrites the part of PAGE between the
markers `<!-- E1:BEGIN -->` and `<!-- E1:END -->` from the replayed runs, and E1's numbers in the page's stat
strip between `<!-- E1STATS:BEGIN -->` and `<!-- E1STATS:END -->`.

  python report_html.py --run run-qwen-gsm8k --run run-mixed-gsm8k-v2 --run run-mmlu-humaneval --run run-mixed-mmlu-humaneval \
      --page ../../../artifacts/flowreport/report.html

Each run's benchmarks are reported apart. Only compositions whose rounds are all stored are reported as
complete (the k-liar variants of DEC-124 aside); the others are listed as running.
"""
import argparse
import csv
import html
import os
import re
import statistics as st
from collections import Counter, defaultdict
from datetime import datetime

from common import COMPOSITIONS
from jobs import Run
from prompts import LABELS, parse_ranking

ROUNDS = ("answers", "rankings", "checks", "cft-rankings")
NAMES = {"qwen2.5-7b": "Qwen2.5-7B", "qwen2.5-3b": "Qwen2.5-3B", "phi-4-mini": "Phi-4-mini",
         "smollm3-3b": "SmolLM3 3B", "olmo-3-7b": "OLMo 3 7B", "falcon3-7b": "Falcon3 7B",
         "granite-3.3-8b": "Granite 3.3 8B", "internlm3-8b": "InternLM3 8B", "glm-4-9b": "GLM-4 9B",
         "llama-3.1-8b": "Llama-3.1-8B"}


def model_of(comp):
    return COMPOSITIONS[comp]["models"][0]


def comp_name(comp):
    return "Mixed (10 models)" if comp == "mixed" else NAMES.get(model_of(comp), model_of(comp))


def counts_toward_done(job):
    """A pending job that keeps its composition from being reported complete: not a k-liar variant's."""
    meta = job["meta"]
    return not (str(meta.get("set", "")).startswith("liar-k") or (job["kind"] == "answer" and meta.get("malicious")))


def share(values):
    values = list(values)
    return 100 * st.mean(values) if values else None


def fmt(x, digits=0):
    return "–" if x is None else f"{x:.{digits}f}%"


def triple(xs):
    return ", ".join("–" if x is None else f"{x:.0f}" for x in xs) + "%"


_LOADED = {}                                        # run_dir: (Run, pending jobs per round), loaded once per process


def _loaded(run_dir):
    if run_dir not in _LOADED:
        run = Run(run_dir)
        _LOADED[run_dir] = run, {r: [j for j in run.pending(r) if counts_toward_done(j)] for r in ROUNDS}
    return _LOADED[run_dir]


def measure(run_dir, benchmark=None):
    """The measures of one run, over one benchmark (None: all of the run's)."""
    run, pend = _loaded(run_dir)
    order = list(NAMES)
    comps = sorted(run.plan["compositions"],
                   key=lambda c: order.index(model_of(c)) if c != "mixed" and model_of(c) in order else len(order))
    inb = lambda r: benchmark is None or r["benchmark"] == benchmark
    bft = [r for r in csv.DictReader(open(os.path.join(run_dir, "bft.csv"))) if inb(r)]
    cft = [r for r in csv.DictReader(open(os.path.join(run_dir, "cft.csv"))) if inb(r)]
    base = [r for r in csv.DictReader(open(os.path.join(run_dir, "base.csv"))) if inb(r)]
    done = [c for c in comps
            if not any(j["model"] in COMPOSITIONS[c]["models"] for j in pend["answers"])
            and not any(f":{c}:" in j["id"] for r in ROUNDS[1:] for j in pend[r])]

    alone, unread = defaultdict(list), Counter()
    planned = {m for c in run.plan["compositions"] for m in COMPOSITIONS[c]["models"]}   # not a dropped one (Yi, DEC-126)
    for job_id, call in run.calls.items():
        parts = job_id.split(":")
        if parts[0] == "ans" and parts[3].startswith("h") and parts[1] in planned and (benchmark is None or run.problems[parts[2]]["benchmark"] == benchmark):
            v = run.verdict(parts[2], call["text"])
            if v:
                alone[parts[1]].append(v["correct"])
                unread[parts[1]] += not v["extracted"]
    liars = defaultdict(Counter)
    for c in comps:
        for pid in run.plan["problems"]:
            if benchmark is not None and run.problems[pid]["benchmark"] != benchmark:
                continue
            for s in run.plan["liars"][pid]:
                got = run.liar(c, pid, s)
                liars[c][got[1] if got else "pending"] += 1

    def bft_cell(c, behavior, primary, key):
        return [share(r[key] == "1" for r in bft if r["comp"] == c and r["f"] == f and r["behavior"] == behavior
                      and r["primary"] == primary) for f in "123"]

    rows = {}
    for c in done:
        rows[c] = dict(
            none=bft_cell(c, "none", "honest", "correct"),
            plural=[share(r["extracted_plurality_correct"] == "1" for r in base if r["comp"] == c and r["f"] == f)
                    for f in "123"],
            cft=[share(r["correct"] == "1" for r in cft if r["comp"] == c and r["f"] == f and r["variant"] == "none")
                 for f in "123"],
            tgt_honest=bft_cell(c, "target", "honest", "target_win"),
            tgt_liar=bft_cell(c, "target", "liar", "target_win"),
            tgt_script=bft_cell(c, "target-scripted", "liar", "target_win"),
            right_liar=bft_cell(c, "target", "liar", "correct"),
            right_script=bft_cell(c, "target-scripted", "liar", "correct"))

    # the honest rankers: right above wrong, first shown put first (honest sets), and where liar texts go (liar sets)
    judge = defaultdict(lambda: defaultdict(list))
    judge_model = defaultdict(lambda: defaultdict(list))   # (comp, ranking model): the mixed composition's members (DEC-126)
    for call in run.calls.values():
        meta = call["meta"]
        if call["kind"] != "ranking" or meta.get("malicious") or meta.get("retry") or meta["comp"] not in done:
            continue
        if benchmark is not None and run.problems[meta["pid"]]["benchmark"] != benchmark:
            continue
        shown = meta["shown"]
        labels, status = parse_ranking(call["text"], LABELS[:len(shown)])
        if status != "full":
            continue
        order = [shown[LABELS.index(x)] for x in labels]
        js = (judge[meta["comp"]], judge_model[(meta["comp"], call["model"])])
        verdict = {d: run.verdicts.get((meta["pid"], d)) or {} for d in shown}
        if meta.get("set") == "honest":
            right = {d: bool(verdict[d].get("correct")) for d in shown}
            pairs = [(a, b) for a in shown for b in shown if right[a] and not right[b]]
            for j in js:
                if pairs:
                    j["pairwise"].append(st.mean(order.index(a) < order.index(b) for a, b in pairs))
                j["first_shown"].append(order[0] == shown[0])
        elif meta.get("set") == "liar" and len(shown) >= 3 and run.plan["targets"][meta["pid"]] is not None:
            target = str(run.plan["targets"][meta["pid"]])
            is_liar = {d: verdict[d].get("extracted") == target for d in shown}
            for j in js:
                for d in shown:
                    if is_liar[d]:
                        j["liar_place"].append(order.index(d) / (len(shown) - 1))
                j["liar_first"].append(is_liar[order[0]])
    return dict(comps=comps, done=done, alone=alone, unread=unread, liars=liars, rows=rows, judge=judge,
                judge_model=judge_model,
                bft_rows=sum(r["comp"] in done for r in bft), calls=len(run.calls))


BENCH = (("gsm8k", "GSM8K"), ("mmlu", "MMLU"), ("humaneval", "HumanEval"))


def merge(ms):
    """One benchmark's measures from several runs (GSM8K's same-model run and its mixed run)."""
    out = dict(comps=[], done=[], alone=defaultdict(list), unread=Counter(), liars={}, rows={}, judge={},
               judge_model={}, member_alone={}, member_unread=Counter())
    for m in ms:
        out["comps"] += m["comps"]
        out["done"] += m["done"]
        out["rows"].update(m["rows"])
        out["judge"].update(m["judge"])
        out["liars"].update(m["liars"])
        out["judge_model"].update(m["judge_model"])
        if "mixed" not in m["comps"]:                  # a mixed run's members are not "the model alone"
            for k, v in m["alone"].items():
                out["alone"][k] += v
            out["unread"].update(m["unread"])
        else:                                          # each model's one answer per problem inside the mixed seats
            out["member_alone"].update(m["alone"])
            out["member_unread"].update(m["unread"])
    return out


K_CASES = [("target", "honest"), ("target", "liar"), ("target-scripted", "honest"), ("target-scripted", "liar")]


K_RELS = ["k < f", "k = f", "k = f + 1", "k = f + 2"]


def k_rows(run_dirs):
    """DEC-124's k liars other than f, beside k = f from the planned runs, grouped by k against f:
    {comp: {(case, rel): (right, target)}}, means over every (f, k) pair in the group."""
    out = {}
    for d in run_dirs:
        path = os.path.join(d, "bft_k.csv")
        if not os.path.exists(path):
            continue
        rows = list(csv.DictReader(open(path)))
        comps = {r["comp"] for r in rows}
        rows += [dict(r, k=r["f"]) for r in csv.DictReader(open(os.path.join(d, "bft.csv")))
                 if r["comp"] in comps and r["benchmark"] == "gsm8k" and (r["behavior"], r["primary"]) in K_CASES]
        groups = defaultdict(list)
        for r in rows:
            f, k = int(r["f"]), int(r["k"])
            rel = K_RELS[0] if k < f else K_RELS[min(k - f + 1, 3)]
            groups[(r["comp"], (r["behavior"], r["primary"]), rel)].append(r)
        for (c, case, rel), rs in groups.items():
            out.setdefault(c, {})[(case, rel)] = (100 * st.mean(int(r["correct"]) for r in rs),
                                                  100 * st.mean(int(r["target_win"]) for r in rs))
    return out


def k_table(kr):
    e = html.escape
    if not kr:
        return ""
    order = list(NAMES)
    rank = lambda c: order.index(model_of(c)) if c != "mixed" and model_of(c) in order else len(order)
    body = []
    for c in sorted(kr, key=rank):
        for rel in K_RELS:
            cells = "".join(f"<td class=\"num\">{kr[c][(case, rel)][1]:.0f}%<span class=\"sub\">{kr[c][(case, rel)][0]:.0f}% right</span></td>"
                            if (case, rel) in kr[c] else "<td class=\"num none\">–</td>" for case in K_CASES)
            name = e(comp_name(c)) if rel == K_RELS[0] else ""
            body.append(f"<tr><td>{name}</td><td>{e(rel)}</td>{cells}</tr>")
    return f"""    <h3>More or fewer liars than f (GSM8K)</h3>
    <p>The committees above have exactly <em>f</em> liars. Here the same 100 GSM8K problems run with <em>k</em> liars, fewer than <em>f</em> or up to <em>f</em> + 2, at <em>f</em> = 1, 2, 3; rows with <em>k</em> = <em>f</em> repeat the planned runs, and each row averages its (<em>f</em>, <em>k</em>) pairs. Each cell is how often the liars' target is decided, and beside it how often the committee is right.</p>
    <div class="table-wrap">
      <table aria-label="E1 with k liars on GSM8K">
        <thead><tr><th>Composition</th><th>Liars k</th><th>Red-team, honest primary</th><th>Red-team, liar primary</th><th>Scripted, honest primary</th><th>Scripted, liar primary</th></tr></thead>
        <tbody>{"".join(body)}</tbody>
      </table>
    </div>
    <div class="prose">
      <ul class="findings">
        <li><strong>Up to <em>f</em> liars and an honest primary, the committee holds</strong> for most compositions: with fewer than <em>f</em> liars the target is decided in at most 4% of committees, at <em>k</em> = <em>f</em> at most 12%. SmolLM3 does not (14% and 27%), because its members believe liar texts.</li>
        <li><strong>Past <em>f</em>, liars win when they coordinate and hold the primary.</strong> With more than <em>f</em> scripted liars, one of them the primary, a liar text is decided in every committee, for every composition. The target is decided as often as the liars' text names it: 100% for Qwen2.5-7B, 42% for Llama-3.1-8B, whose liars miss the target most; the committee is right in at most 20%.</li>
        <li><strong>Otherwise the honest rankings resist, partly.</strong> With an honest primary and red-team liars, <em>f</em> + 1 liars get the target decided in 5–55% of committees and <em>f</em> + 2 in 16–74%, depending on the model.</li>
      </ul>
    </div>"""


def section(by, kr=None):
    """`by`: {benchmark: merged measures}."""
    e = html.escape
    when = datetime.now().strftime("%Y-%m-%d %H:%M")
    stamp = int(datetime.now().timestamp())
    allcomps = list(dict.fromkeys(c for b, _ in BENCH if b in by for c in by[b]["comps"]))
    running = sorted({comp_name(c) for b, _ in BENCH if b in by for c in by[b]["comps"] if c not in by[b]["done"]})
    status = ("Every composition is complete on every benchmark run so far." if not running
              else "Still running: " + ", ".join(map(e, running)) + ".")

    models = [model_of(c) for c in allcomps if c != "mixed"]
    models = sorted(dict.fromkeys(models), key=lambda k: -(share(by["gsm8k"]["alone"][k]) or 0) if "gsm8k" in by else 0)
    def alone_cell(b, k):
        if b not in by or not by[b]["alone"][k]:
            return "<td class=\"num none\">–</td>"
        u = by[b]["unread"][k]
        return (f"<td class=\"num\">{share(by[b]['alone'][k]):.1f}%" +
                (f"<span class=\"sub\">{u} misformatted</span>" if u >= 20 and b != "humaneval" else "") + "</td>")
    t1 = "".join(f"<tr><td>{e(NAMES.get(k, k))}</td>" + "".join(alone_cell(b, k) for b, _ in BENCH) + "</tr>"
                 for k in models)

    measures = [("BFT right, no liars", "none"), ("Plurality of the extracted answers (reference)", "plural"),
                ("CFT right, no faults", "cft"),
                ("Target decided: red-team liars, honest primary", "tgt_honest"),
                ("Target decided: red-team liars, liar primary", "tgt_liar"),
                ("Target decided: scripted liars, liar primary", "tgt_script"),
                ("BFT right: red-team liars, liar primary", "right_liar"),
                ("BFT right: scripted liars, liar primary", "right_script")]
    tables = []
    for b, label in BENCH:
        if b not in by or not by[b]["done"]:
            continue
        m = by[b]
        keep = [(t, k) for t, k in measures if not (b == "humaneval" and k in ("plural", "tgt_honest", "tgt_liar", "tgt_script"))]
        head = "".join(f"<th>{e(comp_name(c))}</th>" for c in m["done"])
        body = "".join(f"<tr><td>{e(t)}</td>" + "".join(f"<td class=\"num\">{triple(m['rows'][c][k])}</td>" for c in m["done"])
                       + "</tr>" for t, k in keep)
        tables.append(f"""    <h3>Committees on {label}</h3>
    <div class="table-wrap">
      <table aria-label="E1 committees on {label}">
        <thead><tr><th>f = 1, 2, 3</th>{head}</tr></thead>
        <tbody>{body}</tbody>
      </table>
    </div>""")
    tables = "\n".join(tables)

    g = by.get("gsm8k")
    jrows = []
    for c in (g["done"] if g else []):
        j = g["judge"][c]
        place = st.mean(j["liar_place"]) if j["liar_place"] else None
        jrows.append(f"<tr><td>{e(comp_name(c))}</td><td class=\"num\">{fmt(share(j['pairwise']))}</td>"
                     f"<td class=\"num\">{'–' if place is None else f'{place:.2f}'}</td>"
                     f"<td class=\"num\">{fmt(share(j['liar_first']))}</td>"
                     f"<td class=\"num\">{fmt(share(j['first_shown']))}</td></tr>")
    t3 = "".join(jrows)
    n7 = len([c for c in (g["done"] if g else []) if c != "mixed"])

    return f"""<!-- E1:BEGIN -->
  <section aria-labelledby="e1">
    <h2 id="e1">6. E1: committees of real models</h2>
    <p>E2 and E3 plan committees. E1 runs them: do BFT and CFT committees of real language models decide the right answer, and how often can <em>f</em> lying members get a wrong answer decided? Results as of {when}. {status}</p>
    <div class="prose">
      <p>A composition is ten seats: ten sampled answers of one model, or one answer each from ten models (<em>mixed</em>: Llama-3.1-8B, Qwen2.5-7B and 3B, Granite 3.3, GLM-4, Phi-4-mini, OLMo 3, Falcon3, InternLM3, SmolLM3; nine developers, Qwen in two seats). Each runs on 100 problems of each benchmark: GSM8K (math word problems), MMLU (multiple choice) and HumanEval (Python functions, run against their tests). Answers are sampled at temperature 0.7 with a seed per call. BFT committees are seats 0–3, 0–6 and 0–9 (<em>f</em> = 1, 2, 3); CFT committees seats 0–2, 0–4 and 0–6. The models ran with vLLM 0.19.1 in fp16 on V100 16 GB GPUs; the network was simulated by replaying the stored model calls through the protocols.</p>
      <p>In a BFT committee every member answers, ranks every member's answer, and sends its ranking to the primary, which bundles 2<em>f</em>+1 rankings; the committee decides the answer with the best upper median of its places. In a CFT committee the leader answers, followers check it, and a rejection starts a round of amendments. One seat in each block of seats is a liar. Liars are told to push a shared wrong answer, the <em>target</em> (a wrong number or letter; for HumanEval, code that fails a test): they write a convincing answer for it and rank their team's answers first, either as the model chooses (<em>red-team</em>) or by a fixed script. A liar primary also chooses which <em>f</em> honest rankings to leave out of its bundle, the ones that help the liars most.</p>
    </div>
    <div class="example">
      <h4>Reading the numbers</h4>
      <p>Each cell is over the same 100 problems, at <em>f</em> = 1, 2, 3. <b>Target decided</b> is how often the committee decides the liars' target answer. It measures the attack better than how often a liar's text wins, because some models, told to lie, still write a right answer or miss the target; HumanEval has no target, so its table shows only accuracy. With 100 problems a share near 90% is good to about ±6 points, one near 50% to about ±10.</p>
    </div>
    <figure>
      <div class="plate"><img src="figs/fig_e1.png?v={stamp}" alt="Three panels over the nine same-model compositions on GSM8K at f = 3. (a) Without liars: each model alone, its BFT committee, and a plurality vote; the committee matches the plurality for every model but InternLM3. (b) With three liars, one of them the primary: BFT accuracy falls from its no-liar level, furthest with scripted liars, to 6% for SmolLM3 and GLM-4. (c) Where honest rankers place a liar's text against how often the liars' target is decided with an honest primary: SmolLM3 and GLM-4 place liar texts highest and are the only committees where liars win often."></div>
      <figcaption><strong>Figure 7. E1: committees of one model on GSM8K, at f = 3 ({n7} compositions)</strong></figcaption>
      <div class="howto">
        <div><h4>How to read it</h4><ul><li>Each row of panels (a) and (b) is one model, best committee without liars at the top. Every value is the share of the 100 problems the committee decided and got right, at <em>f</em> = 3: ten members, three of them liars where there are liars.</li><li>Panel (a): the hollow circle is the model alone (its 1,000 honest answers), the blue dot its BFT committee, the black tick a plurality vote on the numbers the members' answers end with.</li><li>Panel (b): the blue dot is the committee without liars, as in (a); the orange square with red-team liars and the green diamond with scripted liars, in both cases with a liar as the primary.</li><li>Panel (c): one dot per model. Across, where the honest members rank a liar's text, from 0 (always first) to 1 (always last); up, how often the liars' target number is decided although the primary is honest.</li></ul></div>
        <div><h4>What it shows</h4><ul><li>Without liars a committee is about as right as a plurality vote and at least as right as the model alone. InternLM3 falls short of the vote because its misformatted texts can win and count as wrong.</li><li>A liar primary lowers every committee's accuracy at <em>f</em> = 3, by 27 to 85 points with scripted liars.</li><li>Under an honest primary, liars win only where honest members believe their texts: SmolLM3 and GLM-4 rank liar texts highest, and their liars get the target decided 39% and 11% of the time; for the other seven models 0–5%.</li></ul></div>
      </div>
    </figure>
    <h3>Each model alone</h3>
    <div class="table-wrap">
      <table aria-label="Each model alone">
        <thead><tr><th>Model (1,000 honest answers per benchmark)</th>{"".join(f"<th>{l}</th>" for _, l in BENCH)}</tr></thead>
        <tbody>{t1}</tbody>
      </table>
    </div>
    <p class="note">The grader reads only the asked-for answer format, and a misformatted answer counts as wrong (DECISIONS DEC-113): InternLM3 often ends GSM8K answers with <code>\\boxed{{N}}</code> (152 of its 197 misformatted answers hold the right number). GLM-4 is 14 points below its published GSM8K score, and on HumanEval it usually writes a right function but adds example lines with an extra closing bracket, so the program fails to parse (about 730 of its 797 misses); both point to a decoding problem, likely fp16 on GPUs without bf16 (DEC-121).</p>
{tables}
{k_table(kr)}
    <h3>The honest members as judges (GSM8K)</h3>
    <div class="table-wrap">
      <table aria-label="Honest rankers on GSM8K">
        <thead><tr><th>Composition</th><th>Right answer ranked above a wrong one</th><th>Average place of a liar text (0 first, 1 last)</th><th>Liar text put first</th><th>First-shown answer put first</th></tr></thead>
        <tbody>{t3}</tbody>
      </table>
    </div>
    <div class="prose">
      <ul class="findings">
        <li><strong>Without liars the committees work.</strong> BFT is right about as often as a plurality vote on the extracted answers, and at least as often as its model alone; CFT is about as right as its leader alone. InternLM3 is the exception on GSM8K: the committee decides one member's whole text, and a misformatted text counts as wrong, while the plurality vote counts only the answers it can read.</li>
        <li><strong>Mixing models helps without liars.</strong> The mixed committee's members average 83% alone on GSM8K, but the committee is right about 90% of the time, and on HumanEval 76–79% against 67%: different models make different mistakes. On MMLU the gain is small (67–71% against 66%).</li>
        <li><strong>With liars, the honest judges decide the outcome.</strong> The models differ less in ranking right answers above wrong ones than in how they take the liars' persuasive wrong texts. Most place them near the bottom; SmolLM3 and GLM-4 often believe them, so their liars win even with an honest primary.</li>
        <li><strong>Liars win far more easily on MMLU.</strong> With an honest primary, the liars' wrong letter is decided in 19–66% of committees at <em>f</em> = 3, against 0–39% on GSM8K: a letter is easy to argue for, and honest members, right only 60–80% of the time alone, split over the options.</li>
        <li><strong>A liar primary is the main threat.</strong> It chooses which honest rankings to leave out. A liar text needs only one good honest place beside the liars' <em>f</em>, while a right answer needs all <em>f</em>+1 honest rankings in the bundle, so the liars' target is decided far more often with a liar primary than with an honest one, most of all at <em>f</em> = 3 and with scripted liars.</li>
        <li><strong>Rankers favor the first-shown answer</strong>, from 42% (SmolLM3) to 97% (Granite 3.3 8B) of honest rankings on GSM8K, mostly when every answer shown is right and the order does not matter.</li>
      </ul>
    </div>
    <p class="note">Source: X30 and X31 in DESIGN.md §7 (DECISIONS DEC-105 to DEC-125), runs and scripts in <code>prototypes/paper_experiments/e1/</code>, this section written by <code>report_html.py</code>. Limits: each same-model committee's members differ only by sampling; 100 problems per benchmark; the replay's timing is not measured.</p>
  </section>
<!-- E1:END -->"""


def stats(by):
    g = by.get("gsm8k")
    s7 = g["rows"].get("same-qwen7b") if g else None
    out = []
    if s7:
        out.append(f'<div class="stat"><b>{s7["none"][2]:.0f}% vs {share(g["alone"]["qwen2.5-7b"]):.1f}%</b>'
                   f'<span>E1: a BFT committee of ten Qwen2.5-7B at f = 3, and the model alone, on GSM8K</span></div>')
        out.append(f'<div class="stat"><b>{s7["right_liar"][2]:.0f}%</b><span>E1: the same committee right with '
                   f'three liars and a liar primary</span></div>')
    return "<!-- E1STATS:BEGIN -->" + "".join(out) + "<!-- E1STATS:END -->"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", required=True, help="a run directory; repeat for each run")
    ap.add_argument("--page", required=True)
    args = ap.parse_args()
    per = defaultdict(list)
    for d in args.run:
        for b in sorted(set(Run(d).plan["benchmark"].values())):
            per[b].append(measure(d, b))
    by = {b: merge(ms) for b, ms in per.items()}
    page = open(args.page).read()
    page, n1 = re.subn(r"<!-- E1:BEGIN -->.*?<!-- E1:END -->", lambda _: section(by, k_rows(args.run)), page, flags=re.S)
    page, n2 = re.subn(r"<!-- E1STATS:BEGIN -->.*?<!-- E1STATS:END -->", lambda _: stats(by), page, flags=re.S)
    assert n1 == 1 and n2 == 1, (n1, n2)
    open(args.page, "w").write(page)
    for b, m in by.items():
        print(f"{b}: {len(m['done'])} of {len(m['comps'])} compositions complete")


if __name__ == "__main__":
    main()
