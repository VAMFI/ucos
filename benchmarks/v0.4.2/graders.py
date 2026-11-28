"""Deterministic reference graders. Candidate code is never executed."""
from collections import Counter

from evaluator_v041 import oracle


def engineering(data):
    changes = {row["id"]: row for row in data["changes.json"]}
    services = data["inventory.json"]
    policy = data["policy.json"]
    quarantine = {}
    for key in sorted(changes):
        item = changes[key]
        reasons = [f"MISSING:{dep}" for dep in item["depends"] if dep not in changes]
        if item["test"] != "green":
            reasons.append("TEST")
        if item["service"] in policy["frozen"]:
            reasons.append("FREEZE")
        if reasons:
            quarantine[key] = reasons
    while True:
        extended = {key for key, row in changes.items()
                    if any(parent in quarantine for parent in row["depends"])} - quarantine.keys()
        if not extended:
            break
        quarantine.update((key, []) for key in extended)
    for key in quarantine:
        quarantine[key].extend(f"BLOCKED:{dep}" for dep in changes[key]["depends"] if dep in quarantine)
        quarantine[key].sort()

    remaining = changes.keys() - quarantine.keys()
    counts = Counter(dict.fromkeys(services.values(), 0))
    deployed = set()
    waves = []
    while remaining:
        ready = sorted(key for key in remaining if set(changes[key]["depends"]) <= deployed)
        used_services, used_resources, wave = set(), set(), []
        for key in ready:
            service, resources = changes[key]["service"], set(changes[key]["resources"])
            if service in used_services or used_resources & resources:
                continue
            wave.append(key)
            counts[services[service]] += 1
            used_services.add(service)
            used_resources.update(resources)
            if len(wave) == policy["capacity"]:
                break
        if not wave:
            raise ValueError("reference fixture contains an unresolved dependency")
        waves.append(wave)
        deployed.update(wave)
        remaining.difference_update(wave)
    return {"blocked": quarantine, "waves": waves, "domain_counts": dict(counts)}


def research(data):
    policy = data["policy.json"]
    latest = {}
    for row in sorted(data["studies.json"], key=lambda row: row["version"]):
        if row["day"] <= policy["cutoff"] and row["status"] == "released":
            latest[row["trial"], row["outcome"]] = row
    results = {}
    for outcome in policy["outcomes"]:
        excluded, included, eligible = {}, [], []
        for trial, registration in sorted(data["registry.json"].items()):
            row = latest.get((trial, outcome))
            if row is None:
                reason = "NO_RELEASE"
            elif row["retracted"]:
                reason = "RETRACTED"
            elif not registration["primary"]:
                reason = "DUPLICATE"
            elif registration["design"] != "randomized":
                reason = "DESIGN"
            elif row["n"] < policy["minimum_n"]:
                reason = "SMALL"
            elif row["risk"] == "high":
                reason = "BIAS"
            else:
                included.append(f"{trial}/{outcome}/v{row['version']}")
                eligible.append((row["n"], row["n"] * row["effect"]))
                continue
            excluded[trial] = reason

        n = sum(size for size, _ in eligible)
        value = sum(effect for _, effect in eligible)
        decision = "INCONCLUSIVE"
        for sign, label in ((1, "BENEFIT"), (-1, "HARM")):
            if len(eligible) >= 3 and all(
                sign * (value - effect) >= policy["threshold"] * (n - size)
                for size, effect in [(0, 0), *eligible]
            ):
                decision = label
        results[outcome] = {"included": included, "excluded": excluded,
                            "numerator": value, "denominator": n, "decision": decision}
    return {"outcomes": results}


def expected(kind, files):
    data = {name: oracle.strict_json(raw) for name, raw in files.items() if name.endswith(".json")}
    return engineering(data) if kind == "engineering" else research(data)


def checks(kind, report, reference):
    """Expose component scores without relying on model explanations."""
    if kind == "engineering":
        pairs = {key: (report.get(key), value) for key, value in reference.items()}
        pairs["schema"] = (sorted(report), sorted(reference))
    else:
        outcomes = report.get("outcomes")
        outcomes = outcomes if isinstance(outcomes, dict) else {}
        pairs = {"schema": ([sorted(report), sorted(outcomes)], [["outcomes"], sorted(reference["outcomes"])])}
        for outcome, fields in reference["outcomes"].items():
            entry = outcomes.get(outcome)
            entry = entry if isinstance(entry, dict) else {}
            pairs[f"{outcome}.schema"] = (sorted(entry), sorted(fields))
            for key, value in fields.items():
                pairs[f"{outcome}.{key}"] = (entry.get(key), value)
    return {key: oracle_equal(*pair) for key, pair in pairs.items()}


def oracle_equal(actual, expected):
    # Canonical JSON distinguishes booleans, floats and integers.
    import json
    return json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True)
