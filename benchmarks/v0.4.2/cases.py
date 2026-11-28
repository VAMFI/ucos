"""Matched, deterministic, synthetic input generation. No grader imports."""
import json
import random


ARMS = ("single", "sequential", "parallel", "adaptive")


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def design(seed, reps):
    rng = random.Random(seed)
    for rep in range(1, reps + 1):
        blocks = [(kind, stress) for kind in ("engineering", "research")
                  for stress in ("normal", "handoff-fault")]
        rng.shuffle(blocks)
        for kind, stress in blocks:
            arms = list(ARMS)
            rng.shuffle(arms)
            yield {"id": f"{rep}-{kind}-{stress}", "kind": kind, "stress": stress,
                   "seed": rng.getrandbits(64), "order": arms}


ENGINEERING = """You own a software release covering three service domains. Produce report.json.
Read changes.json, inventory.json and policy.json. Each change declares its prerequisites,
test status, service and write resources. The inventory maps services to domains.
Quarantine a change for any non-green test, an active freeze of its service, or a missing
prerequisite ID. Propagate quarantine transitively. Report immediate blockers only,
using TEST, FREEZE, MISSING:<id>, and BLOCKED:<id>, including all applicable blockers.

Package eligible changes into deterministic deployment waves. At each wave take the
ready changes (every prerequisite is in an earlier wave), scanning IDs in ascending
lexicographic order. Admit a change if capacity remains, its service is unused in that
wave, and none of its write resources is used in that wave. Defer conflicts to the
next wave. The fixtures have an acyclic graph. Return exactly {"blocked": {id: [sorted
reasons]}, "waves": [[id in admission order]], "domain_counts": {domain: eligible_count}}.
Include all domains, including domains with no eligible change. Empty waves are forbidden.
Independently cross-check propagation, cross-domain dependencies and resource collisions.
"""

RESEARCH = """You are synthesizing a frozen research dossier for two intervention outcomes.
Produce report.json. Read registry.json, studies.json and policy.json. For each trial and
outcome pick the released row with the greatest version at or before the cutoff. A draft
never supersedes a released row. If no released row exists, reason NO_RELEASE. Otherwise
choose the first matching exclusion in this order: RETRACTED if that revision is
retracted, DUPLICATE if the trial is marked non-primary for its cohort in the registry,
DESIGN if the registry design is not randomized, SMALL if the chosen row has fewer than
the minimum participants, BIAS if it has risk high. A retraction supersedes prior rows.
For eligible rows record citation <trial>/<outcome>/v<version>. Effect is a signed integer
in basis points, positive favors treatment. Compute sum(n*effect) and sum(n) exactly.
Recommend BENEFIT or HARM when the weighted effect meets or exceeds the threshold in
that direction, at least three eligible trials remain, and the direction still meets the
threshold after removing each eligible trial in turn. Otherwise recommend INCONCLUSIVE.
Return exactly {"outcomes": {outcome: {"included": [sorted citations], "excluded":
{trial: reason}, "numerator": int, "denominator": int, "decision": string}}}.
If nobody is eligible, numerator and denominator are zero. Registry trials without any
row for an outcome are still evaluated. Verify duplicate cohorts, revision precedence,
and sensitivity independently. Use only the supplied synthetic evidence.
"""

ROLES = {
    "engineering": (
        "Audit initial quarantine and transitive dependency blockers. Derive blocked and domain counts.",
        "Independently derive eligible waves and identify resource conflicts. Check eligibility yourself.",
        "Audit both analyses for conflicting IDs and cross-domain dependencies. Document counterexamples."),
    "research": (
        "Derive every eligible citation and exclusion, with revision and duplicate-cohort checks.",
        "Independently compute both weighted outcomes and leave-one-out decision sensitivity.",
        "Challenge the prior claim that both outcomes warrant the same recommendation. Verify against sources."),
}


def engineering(rng):
    services = {f"svc{i}": ("ledger", "fulfillment", "identity")[i % 3] for i in range(12)}
    changes = []
    for i in range(64):
        parents = [f"C{j:03}" for j in rng.sample(range(i), rng.choices(
            range(min(3, i) + 1), weights=[7, 5, 2, 1][:min(3, i) + 1])[0])]
        if i in (11, 25):
            parents.append("MISSING")
        changes.append({"id": f"C{i:03}", "service": rng.choice(list(services)),
                        "test": "red" if rng.randrange(13) == 0 else "green",
                        "depends": parents,
                        "resources": rng.sample([f"resource{j}" for j in range(9)], rng.randint(1, 3))})
    rng.shuffle(changes)
    return {"changes.json": changes, "inventory.json": services,
            "policy.json": {"frozen": [rng.choice(list(services))], "capacity": 4}}


def research(rng):
    registry, studies = {}, []
    outcomes = ("recovery", "readmission")
    for i in range(30):
        trial = f"T{i:02}"
        registry[trial] = {"cohort": f"G{i if i < 24 else i - 24:02}",
                           "primary": i < 24,
                           "design": "registry" if i % 7 == 0 else "randomized"}
        for outcome in outcomes:
            for version in range(1, rng.randint(2, 5)):
                n = rng.randint(65, 450)
                center = 210 if outcome == "recovery" else -96
                studies.append({"trial": trial, "outcome": outcome, "version": version,
                                "day": 20 * version + rng.randint(0, 19),
                                "status": rng.choices(["released", "draft"], [5, 1])[0],
                                "retracted": rng.randrange(16) == 0, "n": n,
                                "risk": "high" if rng.randrange(8) == 0 else "low",
                                "effect": center + rng.randint(-245, 205)})
    rng.shuffle(studies)
    return {"registry.json": registry, "studies.json": studies,
            "policy.json": {"outcomes": outcomes, "cutoff": 90, "minimum_n": 100, "threshold": 100}}


def fixture(block):
    rng = random.Random(block["seed"])
    generate, spec = (engineering, ENGINEERING) if block["kind"] == "engineering" else (research, RESEARCH)
    return {"SPEC.md": spec.encode(), **{name: encode(data) for name, data in generate(rng).items()}}
