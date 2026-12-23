"""results/*.json (the orchestrator's records) -> one workbook. Needs xlsxwriter; formulas carry the values computed here.

  python export_xlsx.py OUT.xlsx
"""
import json
from pathlib import Path
from statistics import median
import sys
import xlsxwriter

HERE = Path(__file__).resolve().parent
SETS = [("base20", "Base, problems 2-21"), ("base79", "Base, problems 22-100"), ("broadcast20", "Broadcast, problems 2-21"),
        ("check", "Check run (not counted)")]
runs, msgs, procs, msgs_by = [], [], [], {}
for key, _ in SETS:
    d = json.loads((HERE / "results" / f"{key}.json").read_text())
    for r in d["runs"]:
        t0 = next(e["at_us"] for e in r["journal"] if e["event"] == "dispatched")
        replies = {e["agent_id"]: (e["at_us"] - t0) / 1000 for e in r["journal"] if e["event"] in ("reply_received", "late_reply")}
        runs.append((key, d["protocol"], r, replies))
        own = [m for m in d["messages"] if m["attempt"] == r["attempt"]]
        msgs_by[r["attempt"]] = own
        start = min(m["at_ns"] for m in own if m["dir"] == "out" and m["type"] == "request")
        for m in own:
            msgs.append((key, r["pid"], m["dir"], m["type"], m["peer"].split(":")[-1], m["bytes"], (m["at_ns"] - start) / 1e6))
        for op, t in d["timings"][r["attempt"]].items():
            procs.append((key, r["pid"], op, t["calls"], t["self_us"] / 1000))

wb = xlsxwriter.Workbook(sys.argv[1])
F = lambda **k: wb.add_format({"font_name": "Arial", "font_size": 10, **k})
txt, wrap, bold = F(), F(text_wrap=True, valign="top"), F(bold=True)
head = F(bold=True, bg_color="#D9E1F2", border=1, text_wrap=True, valign="vcenter")
title, n1, n2, n3, i0, pct = F(bold=True, font_size=14), F(num_format="0.0"), F(num_format="0.00"), F(num_format="0.000"), F(num_format="0"), F(num_format="0%")
note = F(italic=True, font_color="#555555", text_wrap=True, valign="top")

S = wb.add_worksheet("Summary")
R = wb.add_worksheet("Runs")
P = wb.add_worksheet("Base vs broadcast")
M = wb.add_worksheet("Client messages")
C = wb.add_worksheet("Client processing")
MR = wb.add_worksheet("Message log")
CR = wb.add_worksheet("Processing log")
N = wb.add_worksheet("Setup and notes")

# -- Runs
cols = ["Set", "Protocol", "Problem", "Run status", "Primary", "Latency (ms)", "Matches rule", "Tie on score", "Answer correct",
        "Reply a1 (ms)", "Reply a2 (ms)", "Reply a3 (ms)", "Reply a4 (ms)", "Decided answer", "Attempt"]
for c, h in enumerate(cols):
    R.write(0, c, h, head)
yes = lambda x: 1 if x else 0
for i, (key, proto, r, rep) in enumerate(runs, 1):
    for c, v in enumerate((key, proto, r["pid"], r["run_status"], r["primary"])):
        R.write(i, c, v, txt)
    R.write(i, 5, r["latency_ms"], n2)
    for c, k in ((6, "matches_rule"), (7, "tie"), (8, "answer_correct")):
        R.write(i, c, yes(r[k]), i0)
    for c, a in enumerate(("a1", "a2", "a3", "a4"), 9):
        if a in rep:
            R.write(i, c, rep[a], n2)
    R.write(i, 13, r["decided"][:12], txt)
    R.write(i, 14, r["attempt"][:12], txt)
last = len(runs)
R.freeze_panes(1, 3); R.autofilter(0, 0, last, len(cols) - 1)
R.set_column(0, 1, 12); R.set_column(2, 2, 13); R.set_column(3, 3, 13); R.set_column(4, 14, 11)

span = {}
for i, (key, *_) in enumerate(runs, 2):
    a, b = span.get(key, (i, i)); span[key] = (a, i)
span["base"] = (span["base20"][0], span["base79"][1])

# -- Summary
S.write(0, 0, "Distributed BFT test: five machines, one subnet, f = 1", title)
S.merge_range(1, 0, 1, 5, "No regional latency is simulated: messages travel at the real delay between the machines (ping 0.1-0.2 ms round trip). "
              "No models run; answers and rankings are E1's recorded ones. Members' records are included (sheets 'Member phases', 'Member processing', 'All messages').", note)
S.set_row(1, 45)
heads = ["Measure", "Base, all 99", "Base, problems 2-21", "Base, problems 22-100", "Broadcast, problems 2-21"]
for c, h in enumerate(heads):
    S.write(3, c, h, head)
sel = ["base", "base20", "base79", "broadcast20"]
lat = {k: [r["latency_ms"] for key, _, r, _ in runs if key == k or (k == "base" and key in ("base20", "base79"))] for k in sel}
rows_of = lambda k: [r for key, _, r, _ in runs if key == k or (k == "base" and key in ("base20", "base79"))]
rep_of = lambda k, a: [rep[a] for key, _, _, rep in runs if a in rep and (key == k or (k == "base" and key in ("base20", "base79")))]
rng = lambda col, k: f"Runs!${col}${span[k][0]}:${col}${span[k][1]}"


def pctl(x, p):
    x = sorted(x); h = (len(x) - 1) * p; lo = int(h)
    return x[lo] + (h - lo) * (x[min(lo + 1, len(x) - 1)] - x[lo])


lines = [("Runs", lambda k: f"=ROWS({rng('F', k)})", lambda k: len(lat[k]), i0),
         ("Completed", lambda k: f'=COUNTIF({rng("D", k)},"COMPLETED")', lambda k: sum(r["run_status"] == "COMPLETED" for r in rows_of(k)), i0),
         ("Decision matches the rule", lambda k: f"=SUM({rng('G', k)})", lambda k: sum(yes(r["matches_rule"]) for r in rows_of(k)), i0),
         ("Problems tied on score", lambda k: f"=SUM({rng('H', k)})", lambda k: sum(yes(r["tie"]) for r in rows_of(k)), i0),
         ("Decided answer correct", lambda k: f"=SUM({rng('I', k)})", lambda k: sum(yes(r["answer_correct"]) for r in rows_of(k)), i0),
         ("Latency, min (ms)", lambda k: f"=MIN({rng('F', k)})", lambda k: min(lat[k]), n1),
         ("Latency, median (ms)", lambda k: f"=MEDIAN({rng('F', k)})", lambda k: median(lat[k]), n1),
         ("Latency, 90th percentile (ms)", lambda k: f"=PERCENTILE({rng('F', k)},0.9)", lambda k: pctl(lat[k], .9), n1),
         ("Latency, max (ms)", lambda k: f"=MAX({rng('F', k)})", lambda k: max(lat[k]), n1),
         ("Latency, mean (ms)", lambda k: f"=AVERAGE({rng('F', k)})", lambda k: sum(lat[k]) / len(lat[k]), n1)]
for a, col in zip(("a1", "a2", "a3", "a4"), "JKLM"):
    lines.append((f"Reply from {a} reaches the client, median (ms)", lambda k, col=col: f"=MEDIAN({rng(col, k)})",
                  lambda k, a=a: median(rep_of(k, a)), n1))
for j, (label, f, v, fmt) in enumerate(lines, 4):
    S.write(j, 0, label, bold if "median" in label and "Latency" in label else txt)
    for c, k in enumerate(sel, 1):
        S.write_formula(j, c, f(k), fmt, v(k))
j = 4 + len(lines) + 1
for t in ("Latency: dispatch to the client's acceptance (f + 1 = 2 equal replies), on the orchestrator's clock. Planning and connecting are not included.",
          "A match means the decided answer has the best score under the rule on the recorded rankings. Ties are broken by a hash over the run's signatures, so a tied problem can decide differently between runs.",
          "Answer correctness follows from E1's recordings and is not a result of this test.",
          "Base and broadcast ran back to back, not alternating, so compare them with care (sheet 'Base vs broadcast').",
          "a2's reply is usually the last. Its machine is the slowest: about 0.70 ms per signature check against 0.45-0.59 on the others and 0.30 on the orchestrator's machine (one-machine runs)."):
    S.merge_range(j, 0, j, 5, t, wrap); S.set_row(j, 30); j += 1
S.set_column(0, 0, 46); S.set_column(1, 5, 18)

# -- paired
B = {r["pid"]: (i, r) for i, (k, _, r, _) in enumerate(runs, 2) if k == "base20"}
W = {r["pid"]: (i, r) for i, (k, _, r, _) in enumerate(runs, 2) if k == "broadcast20"}
for c, h in enumerate(["Problem", "Base (ms)", "Broadcast (ms)", "Broadcast - base (ms)", "Same decision", "Tie on score", "Base correct", "Broadcast correct"]):
    P.write(0, c, h, head)
for i, pid in enumerate(B, 1):
    (bi, b), (wi, w) = B[pid], W[pid]
    P.write(i, 0, pid, txt)
    P.write_formula(i, 1, f"=Runs!F{bi}", n2, b["latency_ms"])
    P.write_formula(i, 2, f"=Runs!F{wi}", n2, w["latency_ms"])
    P.write_formula(i, 3, f"=C{i+1}-B{i+1}", n2, w["latency_ms"] - b["latency_ms"])
    P.write_formula(i, 4, f"=IF(Runs!N{bi}=Runs!N{wi},1,0)", i0, int(b["decided"][:12] == w["decided"][:12]))
    P.write_formula(i, 5, f"=Runs!H{bi}", i0, yes(b["tie"]))
    P.write_formula(i, 6, f"=Runs!I{bi}", i0, yes(b["answer_correct"]))
    P.write_formula(i, 7, f"=Runs!I{wi}", i0, yes(w["answer_correct"]))
n = len(B); d = [W[p][1]["latency_ms"] - B[p][1]["latency_ms"] for p in B]
slow = sum(x > 0 for x in d)
from math import comb
p = 2 * sum(comb(n, k) for k in range(min(slow, n - slow) + 1)) / 2 ** n
for j, (label, f, v, fmt) in enumerate([("Median difference (ms)", f"=MEDIAN(D2:D{n+1})", median(d), n2),
        ("Broadcast slower in", f'=COUNTIF(D2:D{n+1},">0")', slow, i0), ("of problems", f"=COUNT(D2:D{n+1})", n, i0),
        ("Two-sided sign test, p", f"=MIN(1,2*BINOMDIST(MIN(B{n+4},B{n+5}-B{n+4}),B{n+5},0.5,TRUE))", min(1, p), n3),
        ("Same decision in", f"=SUM(E2:E{n+1})", sum(b[1]["decided"][:12] == W[pid][1]["decided"][:12] for pid, b in B.items()), i0)], n + 2):
    P.write(j, 0, label, bold); P.write_formula(j, 1, f, fmt, v)
P.freeze_panes(1, 1); P.set_column(0, 0, 26); P.set_column(1, 7, 14)

# -- logs
for ws, hs, data in ((MR, ["Set", "Problem", "Direction", "Type", "Peer", "Bytes", "ms after first request sent"], msgs),
                     (CR, ["Set", "Problem", "Operation", "Calls", "Self time (ms)"], procs)):
    for c, h in enumerate(hs):
        ws.write(0, c, h, head)
    for i, row in enumerate(data, 1):
        for c, v in enumerate(row):
            ws.write(i, c, v, n3 if isinstance(v, float) else i0 if isinstance(v, int) else txt)
    ws.freeze_panes(1, 0); ws.autofilter(0, 0, len(data), len(hs) - 1); ws.set_column(0, len(hs) - 1, 16); ws.set_column(2, 2, 30)
runs_in = {k: sum(x[0] == k for x in runs) for k, _ in SETS}

# -- client messages: pivots by formula
for c, h in enumerate(["Direction", "Type", "Base 20: per run", "Base 79: per run", "Broadcast 20: per run", "Base 20: avg bytes", "Base 79: avg bytes", "Broadcast 20: avg bytes"]):
    M.write(0, c, h, head)
ML = len(msgs) + 1
kinds = [("out", "request"), ("in", "reply"), ("in", "completion"), ("out", "cancel")]
for i, (dr, t) in enumerate(kinds, 1):
    M.write(i, 0, dr, txt); M.write(i, 1, t, txt)
    for c, k in enumerate(("base20", "base79", "broadcast20")):
        x = [m for m in msgs if m[0] == k and m[2] == dr and m[3] == t]
        crit = f"'Message log'!$A$2:$A${ML},\"{k}\",'Message log'!$C$2:$C${ML},$A{i+1},'Message log'!$D$2:$D${ML},$B{i+1}"
        M.write_formula(i, 2 + c, f"=COUNTIFS({crit})/Summary!${'CDE'[c]}$5", n2, len(x) / runs_in[k])
        M.write_formula(i, 5 + c, f"=IFERROR(AVERAGEIFS('Message log'!$F$2:$F${ML},{crit}),0)", i0, sum(m[5] for m in x) / len(x) if x else 0)
M.merge_range(len(kinds) + 2, 0, len(kinds) + 2, 7, "Only messages to and from the client (the orchestrator). Messages between members (outputs, rankings, pre-prepare, prepare, commit) need the members' records. Cancels and repeated completion notices are cleanup after the decision.", note)
M.set_row(len(kinds) + 2, 32); M.set_column(0, 7, 16)

# -- client processing
for c, h in enumerate(["Operation (orchestrator)", "Base 20: ms per run", "Base 79: ms per run", "Broadcast 20: ms per run", "Base 79: calls per run"]):
    C.write(0, c, h, head)
CL = len(procs) + 1
ops = sorted({x[2] for x in procs})
for i, op in enumerate(ops, 1):
    C.write(i, 0, op, txt)
    for c, k in enumerate(("base20", "base79", "broadcast20")):
        C.write_formula(i, 1 + c, f"=SUMIFS('Processing log'!$E$2:$E${CL},'Processing log'!$A$2:$A${CL},\"{k}\",'Processing log'!$C$2:$C${CL},$A{i+1})/Summary!${'CDE'[c]}$5", n3,
                        sum(x[4] for x in procs if x[0] == k and x[2] == op) / runs_in[k])
    C.write_formula(i, 4, f"=SUMIFS('Processing log'!$D$2:$D${CL},'Processing log'!$A$2:$A${CL},\"base79\",'Processing log'!$C$2:$C${CL},$A{i+1})/Summary!$D$5", n2,
                    sum(x[3] for x in procs if x[0] == "base79" and x[2] == op) / runs_in["base79"])
e = len(ops) + 1
C.write(e, 0, "Total", bold)
for c, k in enumerate(("base20", "base79", "broadcast20")):
    L = "BCD"[c]
    C.write_formula(e, 1 + c, f"=SUM({L}2:{L}{e})", n3, sum(x[4] for x in procs if x[0] == k) / runs_in[k])
C.merge_range(e + 2, 0, e + 2, 4, "Self time: parts add up. Includes verification of the replies the client accepts; the hooks slightly inflate small operations. Members' processing needs their records.", note)
C.set_row(e + 2, 32); C.set_column(0, 0, 32); C.set_column(1, 4, 20)


# -- members' records (added once a1.json ... a4.json were collected)
AG = ("a1", "a2", "a3", "a4")
mem = {a: json.loads((HERE / "results" / f"{a}.json").read_text()) for a in AG}
set_of = {r["attempt"]: ("base" if k in ("base20", "base79") else k, r["pid"]) for k, _, r, _ in runs if k != "check"}
nruns = {"base": 99, "broadcast20": 20}
BW = {"base": "Base (99 runs)", "broadcast20": "Broadcast (20 runs)"}
ph_steps = ["output_sent", "ranking_started", "ranked", "proposed", "prepared", "decided"]
phase, plog, mlog = [], [], []
for a in AG:
    start, at = {}, {}
    for e in mem[a]["journal"]:
        if e["attempt_id"] in set_of:
            if e["event"] == "request_received":
                start[e["attempt_id"]] = e["wall_ns"]
            elif e["event"] in ph_steps:
                at.setdefault((e["attempt_id"], e["event"]), e["wall_ns"])
    for i, (k, pid) in set_of.items():
        phase.append((k, a, pid) + tuple((at[i, s] - start[i]) / 1e6 if (i, s) in at else None for s in ph_steps))
    for i, t in mem[a]["timings"].items():
        if i in set_of:
            for op, v in t.items():
                plog.append((set_of[i][0], a, op, v["calls"], v["self_us"] / 1000))
    for m in mem[a]["messages"]:
        if m["dir"] == "out" and m["attempt"] in set_of:
            mlog.append((set_of[m["attempt"]][0], a, m["peer"].split(":")[-1], m["type"], m["bytes"]))
for k, _, r, _ in runs:
    if k != "check":
        s0 = set_of[r["attempt"]][0]
        for m in msgs_by[r["attempt"]]:
            if m["dir"] == "out":
                mlog.append((s0, "orchestrator", m["peer"].split(":")[-1], m["type"], m["bytes"]))
phase.sort(key=lambda x: (x[0] != "base", x[1])); plog.sort(); mlog.sort()

PH, PL, ML2 = wb.add_worksheet("Phase log"), wb.add_worksheet("Member op log"), wb.add_worksheet("All messages log")
for ws, hs, data in ((PH, ["Set", "Member", "Problem"] + [f"{s} (ms)" for s in ph_steps], phase),
                     (PL, ["Set", "Member", "Operation", "Calls", "Self time (ms)"], plog),
                     (ML2, ["Set", "Sender", "Receiver", "Type", "Bytes"], mlog)):
    for c, h in enumerate(hs):
        ws.write(0, c, h, head)
    for i, row in enumerate(data, 1):
        for c, v in enumerate(row):
            if v is not None:
                ws.write(i, c, v, n3 if isinstance(v, float) else i0 if isinstance(v, int) else txt)
    ws.freeze_panes(1, 0); ws.autofilter(0, 0, len(data), len(hs) - 1); ws.set_column(0, len(hs) - 1, 15); ws.set_column(2, 2, 24)

V = wb.add_worksheet("Member phases")
V.write(0, 0, "Median ms after the member's own request arrived (each on its own clock)", bold)
for c, h in enumerate(["Set", "Member"] + ph_steps):
    V.write(1, c, h, head)
r0 = 2
for k in ("base", "broadcast20"):
    for a in AG:
        ix = [i for i, x in enumerate(phase, 2) if x[0] == k and x[1] == a]
        V.write(r0, 0, BW[k], txt); V.write(r0, 1, a, txt)
        for c, s in enumerate(ph_steps):
            vals = [phase[i - 2][3 + c] for i in ix if phase[i - 2][3 + c] is not None]
            col = "DEFGHI"[c]
            if vals:
                V.write_formula(r0, 2 + c, f"=MEDIAN('Phase log'!{col}{ix[0]}:{col}{ix[-1]})", n2, median(vals))
        r0 += 1
V.merge_range(r0 + 1, 0, r0 + 1, 7, "proposed is the primary's (a1) only. The primary proposes when it holds all four rankings, or at its time limit; a member ranks when it holds all four outputs, or at its time limit. One slow machine therefore delays every member.", note)
V.set_row(r0 + 1, 32); V.set_column(0, 0, 20); V.set_column(1, 8, 15)

W2 = wb.add_worksheet("Member processing")
W2.write(0, 0, "Self time per run (ms) by operation; parts add up. Totals at the bottom.", bold)
hdr = ["Operation"] + [f"{a} {'base' if k == 'base' else 'broadcast'}" for k in ("base", "broadcast20") for a in AG]
for c, h in enumerate(hdr):
    W2.write(1, c, h, head)
ops2 = sorted({x[2] for x in plog}); PLn = len(plog) + 1
for i, op in enumerate(ops2, 2):
    W2.write(i, 0, op, txt)
    c = 1
    for k in ("base", "broadcast20"):
        for a in AG:
            v = sum(x[4] for x in plog if x[0] == k and x[1] == a and x[2] == op) / nruns[k]
            W2.write_formula(i, c, f"=SUMIFS('Member op log'!$E$2:$E${PLn},'Member op log'!$A$2:$A${PLn},\"{k}\",'Member op log'!$B$2:$B${PLn},\"{a}\",'Member op log'!$C$2:$C${PLn},$A{i + 1})/{nruns[k]}", n3, v)
            c += 1
e2 = len(ops2) + 2
W2.write(e2, 0, "Total", bold)
for c in range(1, 9):
    L = "ABCDEFGHI"[c]
    k, a = ("base" if c <= 4 else "broadcast20"), AG[(c - 1) % 4]
    W2.write_formula(e2, c, f"=SUM({L}3:{L}{e2})", n3, sum(x[4] for x in plog if x[0] == k and x[1] == a) / nruns[k])
W2.set_column(0, 0, 32); W2.set_column(1, 8, 15); W2.freeze_panes(2, 1)

Q = wb.add_worksheet("All messages")
Q.write(0, 0, "Messages sent by every party, per run", bold)
for c, h in enumerate(["Type", "Base: per run", "Broadcast: per run", "Base: avg bytes", "Broadcast: avg bytes"]):
    Q.write(1, c, h, head)
types = ["request", "output", "ranking", "pre_prepare", "prepare", "commit", "reply", "completion", "cancel"]
Qn = len(mlog) + 1
for i, t in enumerate(types, 2):
    Q.write(i, 0, t, txt)
    for c, k in enumerate(("base", "broadcast20")):
        x = [m for m in mlog if m[0] == k and m[3] == t]
        crit = f"'All messages log'!$A$2:$A${Qn},\"{k}\",'All messages log'!$D$2:$D${Qn},$A{i + 1}"
        Q.write_formula(i, 1 + c, f"=COUNTIFS({crit})/{nruns[k]}", n2, len(x) / nruns[k])
        Q.write_formula(i, 3 + c, f"=IFERROR(AVERAGEIFS('All messages log'!$E$2:$E${Qn},{crit}),0)", i0, sum(m[4] for m in x) / len(x) if x else 0)
t1 = len(types) + 2
Q.write(t1, 0, "Between members (no request, reply, completion, cancel)", bold)
prot = [m for m in types if m not in ("request", "reply", "completion", "cancel")]
for c, k in enumerate(("base", "broadcast20")):
    L = "BC"[c]
    Q.write_formula(t1, 1 + c, f"=SUM({L}4:{L}8)", n2, sum(1 for m in mlog if m[0] == k and m[3] in prot) / nruns[k])
Q.set_column(0, 0, 50); Q.set_column(1, 4, 20)

# -- notes
rowsN = [("Machines", "Orchestrator 192.0.2.10:7400; a1 192.0.2.11:7401 (primary); a2 192.0.2.12:7402; a3 192.0.2.13:7403; a4 192.0.2.14:7404. Same subnet."),
         ("Network", "Real, no added delay. Ping from the orchestrator: a1 0.14, a2 0.14, a3 0.21, a4 0.16 ms round trip on average (3 pings each, 2026-11-29)."),
         ("Region in the scenario", "A single placeholder region with a 1 ms link. The planner uses it for cost and latency; it never delays a message."),
         ("Regional latency", "Not simulated. Options: added delay with tc netem (needs sudo on the machines), delay added in the harness, or machines in other regions."),
         ("Protocol", "The package's Node, Orchestrator and bft.Member (commit b8590b6), n = 4, f = 1. 'Broadcast' is the variant with rankings to every member."),
         ("Inputs", "E1 run run-mixed-gsm8k-v2, 'mixed' composition, seats 0-3: 100 GSM8K problems, each with four models' recorded answers and rankings. Problem 1 (gsm8k-0000) is the check run."),
         ("Timing hooks", "Added about 2 ms to a 23-25 ms run on one machine."),
         ("Clocks", "Orchestrator about 51 s slow; latency uses only the orchestrator's clock, so this does not affect it. The batch deadline was set to 120 s to allow for the clock gap."),
         ("Clocks of members", "Estimated from the messages: a1, a2 and a4 agree within 0.7 ms; a3 is 13.06 s behind them, and the orchestrator 51.2 s behind them.")]
for i, (a, b) in enumerate(rowsN):
    N.write(i, 0, a, bold); N.write(i, 1, b, wrap)
N.set_column(0, 0, 24); N.set_column(1, 1, 110)
wb.close()
print(sys.argv[1], len(runs), "runs", len(msgs), "messages", len(procs), "operation rows")
