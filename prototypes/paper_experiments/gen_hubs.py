"""Batch generator of E3 (DECISIONS DEC-94): agents around real cities, running E1's models.

The user's notes for E3 ask for agents placed near major cities, with some cities denser than others,
the distribution drawn anew for every run, nodes that run the models of the earlier experiment design
(E1) in equal numbers, and direct, CFT and BFT tasks in equal shares. This module builds such a batch
as a schema-4 scenario *without* regions or links; `derive` then clusters the agents' locations with
the package's own `bft-mas regions` code, at a width limit.

Locations
  20 cities (`CITIES`). Each agent sits at a uniformly random point within `SPREAD_KM` of its city
  (exact WGS84 geodesics). `even`: agents are dealt to the cities in a shuffled order, so counts differ
  by at most one. `uneven`: the r-th city of a shuffled order has weight 1/r (Zipf), and every agent
  draws its city by weight, so which cities are dense changes from seed to seed. Clients and the
  orchestrator are placed the same way, with the same weights.

Nodes
  E1's ten models (`MODELS`), each on one H100, in equal numbers (for an agent count that is not a
  multiple of ten, counts differ by at most one), assigned in a shuffled order. Speeds: the catalog's
  Llama-3.1-8B-Instruct H100 profile (`examples/catalogs/published_nodes.json`), with its
  per-output-token and prefill times scaled by the
  model's parameter count over 8.0 B. This is E1's own argument for the stand-in (on one GPU, writing a
  token reads every weight once); E1 keeps the 8B profile unscaled, E3 scales it so that the models
  differ. Output lengths are the 8B profile's for every model: there is no per-model source. Price: the
  catalog's H100 rate (US$ 4.29 per GPU-hour) times a per-node factor drawn from 0.5 to 1.5, because
  providers and sites charge differently; without it every node of a model would quote the same price,
  and equal prices make many plans tie. Quotes come from the package's `quoting` code with the
  catalog's settings: time at the 90th percentile, price at the mean, credits of US$ 1e-6.

Tasks
  `round(task_share * agents)` tasks. Modes and fault tolerance are dealt in equal shares from
  (direct, 0), (cft, 1), (bft, 1), (direct, 0), (cft, 2), (bft, 2), so a third are direct, a third CFT
  and a third BFT, and CFT and BFT tasks are half f = 1, half f = 2 (a batch of fewer than six tasks
  takes the first kinds of that cycle, so it has no f = 2 committee of some mode). Half the tasks are `math`
  (GSM8K-like, 200 prompt tokens) and half `code` (HumanEval-like, 700), the catalog's two categories
  and prompt lengths. Each task's deadline is the 90th-percentile time of its mode's fault-free path on the
  unscaled 8B profile (the run; for CFT the run and a check, for BFT the run and a ranking; DECISIONS DEC-102)
  times a factor drawn from 1.0 to 2.0, so it binds for the slower models on some tasks.
  Budgets never bind. Each agent has `slots[1]` slots, of which `slots[0]` to `slots[1]` are free
  (E3: 2 slots, 1 or 2 free; E2 gives more, DECISIONS DEC-95).

Judgments (DEC-102, DEC-103): every quote of a CFT task also carries a check (one output) and a ranking (the
committee's `2f + 1` versions), and every quote of a BFT task a ranking (`3f + 1` outputs), quoted by the package's
`quoting.judgment_estimate` with the catalog's assumed judgment lengths, on the node's own profile and price.

`legacy=True` builds the batches of the recorded X25 and X26 runs: no judgments, deadlines on the run alone, and the
legacy cost model `textbook-v1`, under which those records were made.

Randomness: one `random.Random(seed)` stream draws everything, in a fixed order; the sampled quote
estimates are the package's seeded draws and do not depend on the seed. The judgments and the deadline references
draw nothing from it, so the agents, tasks and prices of a seed are those of the recorded runs.
"""
import random
import sys
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

from geographiclib.geodesic import Geodesic

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))                 # this repository's package, whichever checkout runs the script

from bft_mas.interfaces.catalog import load_catalog                     # noqa: E402
from bft_mas.interfaces.regions import apply_regions, region_settings   # noqa: E402
from bft_mas.quoting import GpuBilling, Node, estimate, judgment_estimate, quote_values   # noqa: E402

CATALOG = load_catalog(ROOT / "examples" / "catalogs" / "published_nodes.json")
BASE = next(n for n in CATALOG.nodes if n.profile.name == "llama8b-instruct-h100")

# (name, latitude, longitude): city centers, 4 decimals.
CITIES = [
    ("new-york", 40.7128, -74.0060), ("san-francisco", 37.7749, -122.4194), ("chicago", 41.8781, -87.6298),
    ("toronto", 43.6532, -79.3832), ("mexico-city", 19.4326, -99.1332), ("sao-paulo", -23.5505, -46.6333),
    ("london", 51.5074, -0.1278), ("paris", 48.8566, 2.3522), ("frankfurt", 50.1109, 8.6821),
    ("lagos", 6.5244, 3.3792), ("johannesburg", -26.2041, 28.0473), ("dubai", 25.2048, 55.2708),
    ("mumbai", 19.0760, 72.8777), ("singapore", 1.3521, 103.8198), ("hong-kong", 22.3193, 114.1694),
    ("shanghai", 31.2304, 121.4737), ("beijing", 39.9042, 116.4074), ("seoul", 37.5665, 126.9780),
    ("tokyo", 35.6762, 139.6503), ("sydney", -33.8688, 151.2093),
]
SPREAD_KM = 50

# E1's ten models (EXPERIMENTS.md, "Candidate models") and their sizes in billions of parameters.
# InternLM3's card gives "8-9 B"; the midpoint is used.
MODELS = [
    ("llama-3.1-8b", 8.0), ("qwen2.5-7b", 7.6), ("granite-3.3-8b", 8.2), ("glm-4-9b", 9.0), ("phi-4-mini", 3.8),
    ("olmo-3-7b", 7.0), ("falcon3-7b", 7.0), ("internlm3-8b", 8.5), ("ministral-8b", 8.0), ("smollm3-3b", 3.0),
]
CATEGORIES = {"math": 200, "code": 700}           # category -> prompt tokens (the catalog's m1 and c1)
KINDS = [("direct", 0), ("cft", 1), ("bft", 1), ("direct", 0), ("cft", 2), ("bft", 2)]
PRICE_FACTOR = (0.5, 1.5)
DEADLINE_FACTOR = (1.0, 2.0)
PLANNING_TIME = datetime(2026, 9, 28, 12, 0, tzinfo=timezone.utc)

_estimates, _judgments = {}, {}


def profile(model: str):
    size = dict(MODELS)[model]
    p = BASE.profile
    return replace(p, name=f"{model}-h100", tpot_ms=p.tpot_ms * size / 8.0,
                   prefill_ms_per_1k_tokens=p.prefill_ms_per_1k_tokens * size / 8.0)


def sampled(model: str | None, category: str):
    """The package's sampled estimate for a model (None: the unscaled 8B profile) and category."""
    key = (model, category)
    if key not in _estimates:
        node = BASE if model is None else Node(profile(model), BASE.billing)
        _estimates[key] = estimate(node, category, CATEGORIES[category], CATALOG)
    return _estimates[key]


def judged(model: str | None, kind: str, category: str, candidates: int):
    """(estimate, prompt tokens) of a judgment ("check" or "ranking") by a model (None: the unscaled 8B profile)."""
    key = (model, kind, category, candidates)
    if key not in _judgments:
        node = BASE if model is None else Node(profile(model), BASE.billing)
        _judgments[key] = judgment_estimate(node, kind, category, CATEGORIES[category], candidates, CATALOG,
                                            sampled(model, category))
    return _judgments[key]


def judgments(mode: str, f: int) -> list[tuple[str, int]]:
    """The judgments a task's committees make: (kind, candidates)."""
    if mode == "cft" and f:
        return [("check", 1), ("ranking", 2 * f + 1)]
    if mode == "bft":
        return [("ranking", 3 * f + 1)]
    return []


def task_judgments(modes, f: int) -> list[tuple[str, int]]:
    """The judgments of a task that allows several modes: a ranking reads the most candidates any mode lists."""
    kinds = {}
    for mode in modes:
        for kind, candidates in judgments(mode, f):
            kinds[kind] = max(kinds.get(kind, 0), candidates)
    return sorted(kinds.items())


def _stamp(t: datetime) -> str:
    return t.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _near(rng, city: int) -> dict:
    _, lat, lon = CITIES[city]
    g = Geodesic.WGS84.Direct(lat, lon, rng.uniform(0, 360), SPREAD_KM * 1000 * rng.random() ** 0.5)
    return {"latitude": round(g["lat2"], 5), "longitude": round(g["lon2"], 5)}


def build(agents: int, task_share: float, distribution: str, seed: int, slots=(1, 2), legacy=False, allow=None) -> dict:
    """A scenario without regions: `distribution` is `even` or `uneven`. `allow(mode, f)`, when given, lists the modes
    a task dealt `mode` allows (default: that mode alone)."""
    return build_with_models(agents, task_share, distribution, seed, slots, legacy, allow)[0]


def build_with_models(agents: int, task_share: float, distribution: str, seed: int,
                      slots=(1, 2), legacy=False, allow=None) -> tuple[dict, dict]:
    """`build`'s scenario and each agent's model."""
    rng = random.Random(seed)
    order = list(range(len(CITIES)))
    rng.shuffle(order)
    if distribution == "even":
        weights = [1.0] * len(CITIES)
        home = [order[i % len(CITIES)] for i in range(agents)]
    elif distribution == "uneven":
        weights = [0.0] * len(CITIES)
        for rank, city in enumerate(order):
            weights[city] = 1 / (rank + 1)
        home = rng.choices(range(len(CITIES)), weights=weights, k=agents)
    else:
        raise ValueError(distribution)
    city = lambda: rng.choices(range(len(CITIES)), weights=weights)[0]
    models = [MODELS[i % len(MODELS)][0] for i in range(agents)]       # equal counts, or within one of equal
    rng.shuffle(models)

    agent_records, nodes = [], {}
    for i in range(agents):
        agent_id = f"a{i:05}"
        factor = round(rng.uniform(*PRICE_FACTOR), 3)
        nodes[agent_id] = (models[i], Node(profile(models[i]), GpuBilling(BASE.billing.usd_per_gpu_hour * factor, 1)))
        agent_records.append({
            "agent_id": agent_id, "version": 1, "skills": ["compute"], "capacity_slots": slots[1],
            "available_slots": rng.randint(*slots), "modes": ["direct", "cft", "bft"], "executors": ["x"],
            "result_policies": ["y"], "location": _near(rng, home[i]), "public_identity": f"k{i}",
            "available": True, "last_heartbeat": _stamp(PLANNING_TIME)})

    count = round(task_share * agents)
    kinds = [KINDS[i % len(KINDS)] for i in range(count)]
    rng.shuffle(kinds)
    categories = [("math", "code")[i % 2] for i in range(count)]
    rng.shuffle(categories)
    tasks = []
    for i, ((mode, f), category) in enumerate(zip(kinds, categories)):
        reference = sampled(None, category).percentile_ms
        if not legacy:                                   # the mode's fault-free path: the run, then its judgment
            path = [kind for kind in judgments(mode, f) if kind[0] != "ranking" or mode == "bft"]
            reference += sum(judged(None, kind, category, candidates)[0].percentile_ms for kind, candidates in path)
        deadline = PLANNING_TIME + timedelta(milliseconds=round(reference * rng.uniform(*DEADLINE_FACTOR)))
        tasks.append({
            "task_id": f"t{i:04}", "version": 1, "required_skills": ["compute"], "input_ref": "inline:0",
            "input_digest": "0" * 64, "budget": 10**9, "deadline_at": _stamp(deadline),
            "allowed_modes": list(allow(mode, f)) if allow else [mode],
            "fault_tolerance": f, "executor": "x", "result_policy": "y", "client_location": _near(rng, city())})
    orchestrator = _near(rng, city())

    expires = _stamp(PLANNING_TIME + timedelta(hours=1))
    quotes = []
    for task, category in zip(tasks, categories):
        kinds = [] if legacy else task_judgments(task["allowed_modes"], task["fault_tolerance"])
        for agent in agent_records:
            model, node = nodes[agent["agent_id"]]
            ms, credits, _ = quote_values(node, sampled(model, category), CATEGORIES[category], CATALOG)
            quote = {"task_id": task["task_id"], "agent_id": agent["agent_id"], "version": 1,
                     "compute_cost": credits, "execution_ms": ms, "expires_at": expires}
            for kind, candidates in kinds:
                est, prompt = judged(model, kind, category, candidates)
                quote[f"{kind}_ms"], quote[f"{kind}_cost"], _ = quote_values(node, est, prompt, CATALOG)
            quotes.append(quote)
    document = {
        "schema_version": 4, "planning_time": _stamp(PLANNING_TIME), "skills": ["compute"],
        "network": {"orchestrator_location": orchestrator},
        "agents": agent_records, "tasks": tasks, "quotes": quotes,
        "config": {"credit_unit": "credit", "setup_ms": 10, "bound_provenance": "assumed",
                   "agreement_ms": {"direct": {"0": 0}, "cft": {"1": 50, "2": 70}, "bft": {"1": 100, "2": 150}}},
    }
    if legacy:
        document["config"]["cost_model"] = "textbook-v1"
    return document, {agent: model for agent, (model, _) in nodes.items()}


def derive(document: dict, width_km: float) -> tuple[dict, dict]:
    """Regions and links from the agents' locations (`bft-mas regions` with its default link rates)."""
    return apply_regions(document, region_settings(width_km, max_regions=10_000))


def scale_messages(network: dict, factor: int) -> dict:
    """`network` with every link's message price multiplied by a whole number (E2's message factor).
    Latencies, centers and the triangle inequality are unchanged."""
    return dict(network, links=[dict(link, message_price=link["message_price"] * factor) for link in network["links"]])


def derive_network(document: dict, width_km: float) -> dict:
    """`derive`'s `network`, computed on a copy that keeps only the first task and its quotes. Only agents
    define regions and links (clients and the orchestrator cannot move them; an invariant of the tool),
    so the network is the same, and the tool's validating parse does not have to read every quote."""
    first = document["tasks"][0]["task_id"]
    small = dict(document, tasks=document["tasks"][:1], quotes=[q for q in document["quotes"] if q["task_id"] == first])
    return derive(small, width_km)[0]["network"]
