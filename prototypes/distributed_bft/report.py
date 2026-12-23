"""Put the records of the five parties together: copy every machine's out/*.json into one folder first.

  python report.py [DIR]      (default: out/)

Clock offsets are not assumed: for two parties, offset = half the difference of the smallest observed one-way times
in the two directions (exact if the fastest message takes equally long both ways)."""
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
records = {}
for path in sorted((Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "out").glob("*.json")):
    data = json.loads(path.read_text())
    records[data["party"]] = data
orch = records["orchestrator"]
good = [r for r in orch["runs"] if r.get("attempt")]
ids = {r["attempt"] for r in good}
members = sorted(p for p in records if p != "orchestrator")
short = lambda p: p.partition(":")[2] or p
out = print
out(f"runs {len(orch['runs'])} ({orch['protocol']}), statuses {dict(Counter(r['run_status'] for r in orch['runs']))}")
missing = {f"agent:{a}" for a in orch["agents"]} - set(records)
if missing:
    out("records missing from:", sorted(missing), "- the counts and times below leave them out")

lat = sorted(r["latency_ms"] for r in good if r["latency_ms"] is not None)
if lat:
    out(f"dispatch to the client's acceptance, ms: min {lat[0]:.1f}, median {median(lat):.1f}, max {lat[-1]:.1f} ({len(lat)} runs)")
out(f"decision matches the rule on the recorded rankings: {sum(bool(r['matches_rule']) for r in good)} of {len(good)}"
    f" ({sum(r['tie'] for r in good)} tied on score); answer right: {sum(bool(r['answer_correct']) for r in good)}")

# what each member decided, from its journal
decided = defaultdict(dict)
for p in members:
    for e in records[p]["journal"]:
        if e["event"] == "decided" and e["attempt_id"] in ids:
            decided[e["attempt_id"]][p] = e["detail"]
split = [a for a, d in decided.items() if len({x.get("bundle_digest") for x in d.values()}) > 1]
out(f"runs where every recorded member decided: {sum(len(d) == len(members) for d in decided.values())} of {len(good)}; "
    f"members decided different bundles: {len(split)}")
views = Counter(x.get("view") for d in decided.values() for x in d.values())
out("members' decisions by view:", dict(views))
events = Counter(e["event"] for p in members for e in records[p]["journal"]
                 if any(k in e["event"] for k in ("reject", "forged", "proof", "equivoc", "incomplete", "view_timer", "failed",
                                                  "error", "dropped")))
out("problem events on members:", dict(events) or "none",
    "| refused envelopes:", {short(p): records[p]["rejected"] for p in members if records[p]["rejected"]} or "none",
    "| handler errors:", sum(len(records[p]["errors"]) for p in members))

# messages
sent = defaultdict(lambda: [0, 0])
for p in records:
    for m in records[p]["messages"]:
        if m["dir"] == "out" and m["attempt"] in ids:
            sent[m["type"]][0] += 1
            sent[m["type"]][1] += m["bytes"]
out("\nmessages per run, and bytes of an average message")
order = ["request", "output", "ranking", "pre_prepare", "prepare", "commit", "view_change", "new_view", "reply", "completion", "cancel"]
proto = 0
for t in sorted(sent, key=lambda t: order.index(t) if t in order else 99):
    n, b = sent[t]
    if t not in ("request", "completion", "cancel", "reply"):
        proto += n
    out(f"  {t:12s} {n / len(good):6.2f}   {b / n:9.0f} B")
out(f"  between members {proto / len(good):.2f}; all bytes per run {sum(b for _, b in sent.values()) / len(good):.0f}")

# clocks and one-way times
ins = {}
for p in records:
    for m in records[p]["messages"]:
        if m["dir"] == "in":
            ins[m["peer"], p, m["boot"], m["seq"]] = m["at_ns"]
oneway = defaultdict(list)
for p in records:
    for m in records[p]["messages"]:
        if m["dir"] == "out" and (p, m["peer"], m["boot"], m["seq"]) in ins:
            oneway[p, m["peer"]].append((ins[p, m["peer"], m["boot"], m["seq"]] - m["at_ns"]) / 1e6)
out("\npairs: clock offset (second minus first), and one-way time corrected for it, ms: min / median (messages both ways)")
for a in records:
    for b in records:
        if a < b and oneway[a, b] and oneway[b, a]:
            off = (min(oneway[a, b]) - min(oneway[b, a])) / 2
            both = [x - off for x in oneway[a, b]] + [x + off for x in oneway[b, a]]
            out(f"  {short(a):12s} {short(b):12s} {off:10.3f}   {min(both):8.3f} / {median(both):8.3f}   ({len(both)})")

# phases at each member, on its own clock
out("\nmember phases, ms after its own request arrived: median over runs")
steps = ["output_sent", "ranking_started", "ranked", "proposed", "prepared", "decided"]
for p in members:
    start, at = {}, defaultdict(list)
    for e in records[p]["journal"]:
        if e["event"] == "request_received":
            start[e["attempt_id"]] = e["wall_ns"]
        elif e["event"] in steps and e["attempt_id"] in start and e["attempt_id"] in ids:
            at[e["event"]].append((e["wall_ns"] - start[e["attempt_id"]]) / 1e6)
    out(f"  {short(p):6s}" + "  ".join(f"{s} {median(at[s]):.2f}" for s in steps if at[s]))

# processing
out("\nprocessing per run, ms of the party's own time (self time: parts add up), and calls per run")
names = sorted({n for p in records for a in ids for n in records[p]["timings"].get(a, {})})
out("  " + " " * 30 + "".join(f"{short(p)[:12]:>19s}" for p in records))
total = Counter()
for n in names:
    cells = ""
    for p in records:
        rows = [records[p]["timings"].get(a, {}).get(n) for a in ids]
        us, calls = sum(r["self_us"] for r in rows if r), sum(r["calls"] for r in rows if r)
        total[p] += us
        cells += f"{us / len(good) / 1000:10.3f} ({calls / len(good):5.1f})"
    out(f"  {n:30s}" + cells)
out(f"  {'total':30s}" + "".join(f"{total[p] / len(good) / 1000:10.3f}        " for p in records))
