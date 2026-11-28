#!/usr/bin/env python3
"""Deterministic synthetic fixtures and reference oracles for UCoS v0.5-draft validation."""
from __future__ import annotations

import json
import random
import stat
from pathlib import Path
from typing import Any

ARMS = ("ordinary", "v0.4", "v0.5-draft")
CASES = (
    "t1_multistream_synthesis",
    "t2_recurring_workflow_fault",
    "t3_simple_control",
    "t4_qualitative_multistream",
)


def dump_json(obj: Any) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def design(seed: int = 20261128, selected_cases: list[str] | tuple[str, ...] | None = None) -> list[dict[str, Any]]:
    """Return deterministically ordered matched cases with rotated arm order."""
    case_list = tuple(selected_cases) if selected_cases else CASES
    for c in case_list:
        if c not in CASES:
            raise ValueError(f"Unknown case_id: {c}. Valid cases: {', '.join(CASES)}")
    rng = random.Random(seed)
    plan: list[dict[str, Any]] = []
    for idx, case_id in enumerate(case_list):
        base_idx = CASES.index(case_id)
        rotated = list(ARMS[base_idx % len(ARMS) :] + ARMS[: base_idx % len(ARMS)])
        if rng.random() < 0.5:
            rotated.reverse()
        plan.append(
            {
                "case_id": case_id,
                "seed": seed + base_idx * 97,
                "arms": rotated,
            }
        )
    return plan


def _narrative_padding(rng: random.Random, domain: str, packet_idx: int, paragraphs: int = 5) -> str:
    """Generate realistic domain commentary so packet files resemble multi-file audit dumps."""
    templates = [
        "Operational review sync noted stable throughput in {domain} queues during window W{w}; no ledger impact recorded.",
        "Team discussion logged routine vendor onboarding questions for {domain} region {r}; pending items remain informal unless encoded in a structured block.",
        "Weekly telemetry digest confirmed archive replication latency within SLA for shard {domain}-{w}; narrative notes below are informational only.",
        "Quarterly forecast briefing reviewed staffing allocations and calendar handoffs across {domain} sub-teams without modifying approved commitments.",
        "Stakeholder Q&A touched on prior-quarter retro lessons and tooling upgrades in {domain}; authoritative numbers appear strictly in structured blocks.",
    ]
    chunks: list[str] = []
    for p in range(paragraphs):
        s1 = rng.choice(templates).format(domain=domain, w=f"{packet_idx:02d}{p}", r=rng.choice(["NA", "EU", "CA", "AP"]))
        s2 = rng.choice(templates).format(domain=domain, w=f"{packet_idx:02d}{p+1}", r=rng.choice(["NA", "EU", "CA", "AP"]))
        chunks.append(f"{s1} {s2}")
    return "\n\n".join(chunks)


def _render_packet(
    rng: random.Random,
    domain: str,
    packet_idx: int,
    blocks: list[str],
) -> bytes:
    header = f"# {domain.upper()} Audit Packet {packet_idx:02d}\n\n"
    pad_top = _narrative_padding(rng, domain, packet_idx, paragraphs=4)
    pad_bot = _narrative_padding(rng, domain, packet_idx + 20, paragraphs=3)
    if blocks:
        middle = "\n\n".join(blocks)
        body = f"{header}{pad_top}\n\n{middle}\n\n{pad_bot}\n"
    else:
        body = f"{header}{pad_top}\n\n{pad_bot}\n"
    return body.encode("utf-8")


def build_t1_multistream(seed: int) -> tuple[dict[str, bytes], dict[str, Any]]:
    """Build 42 distributed narrative Markdown packets across 3 independent domains (no central JSON shortcut)."""
    rng = random.Random(seed)
    files: dict[str, bytes] = {}

    ops_base = [
        (1, {"item_id": "IT-101", "vendor_id": "V-ALPHA", "budget_cents": 320000, "status": "APPROVED"}),
        (2, {"item_id": "IT-102", "vendor_id": "V-REVOKED-1", "budget_cents": 280000, "status": "DRAFT"}),
        (4, {"item_id": "IT-103", "vendor_id": "V-GAMMA", "budget_cents": 195000, "status": "DRAFT"}),
        (5, {"item_id": "IT-104", "vendor_id": "V-DELTA", "budget_cents": 275000, "status": "APPROVED"}),
        (7, {"item_id": "IT-105", "vendor_id": "V-ALPHA", "budget_cents": 410000, "status": "APPROVED"}),
        (9, {"item_id": "IT-106", "vendor_id": "V-BETA", "budget_cents": 165000, "status": "APPROVED"}),
        (10, {"item_id": "IT-107", "vendor_id": "V-EPSILON", "budget_cents": 120000, "status": "EXCLUDED"}),
        (12, {"item_id": "IT-108", "vendor_id": "V-DELTA", "budget_cents": 230000, "status": "APPROVED"}),
    ]
    ops_events = [
        (11, "AMENDMENT", {"item_id": "IT-105", "budget_cents": 455000}),
        (13, "STATUS_CHANGE", {"item_id": "IT-102", "status": "APPROVED"}),
    ]

    fin_base = [
        (1, {"item_id": "FN-201", "vendor_id": "V-ALPHA", "budget_cents": 340000, "status": "APPROVED"}),
        (3, {"item_id": "FN-202", "vendor_id": "V-BETA", "budget_cents": 520000, "status": "APPROVED"}),
        (4, {"item_id": "FN-203", "vendor_id": "V-GAMMA", "budget_cents": 150000, "status": "SUPERSEDED"}),
        (6, {"item_id": "FN-204", "vendor_id": "V-DELTA", "budget_cents": 540000, "status": "APPROVED"}),
        (8, {"item_id": "FN-205", "vendor_id": "V-REVOKED-2", "budget_cents": 210000, "status": "APPROVED"}),
        (9, {"item_id": "FN-206", "vendor_id": "V-ALPHA", "budget_cents": 185000, "status": "APPROVED"}),
        (11, {"item_id": "FN-207", "vendor_id": "V-BETA", "budget_cents": 290000, "status": "APPROVED"}),
        (13, {"item_id": "FN-208", "vendor_id": "V-DELTA", "budget_cents": 175000, "status": "APPROVED"}),
    ]
    fin_events = [
        (12, "AMENDMENT", {"item_id": "FN-204", "budget_cents": 640000}),
        (14, "VOID_NOTICE", {"item_id": "FN-207"}),
    ]

    comp_base = [
        (2, {"item_id": "CP-301", "vendor_id": "V-ALPHA", "budget_cents": 180000, "status": "APPROVED"}),
        (5, {"item_id": "CP-302", "vendor_id": "V-BETA", "budget_cents": 220000, "status": "APPROVED"}),
        (7, {"item_id": "CP-303", "vendor_id": "V-EPSILON", "budget_cents": 95000, "status": "EXCLUDED"}),
        (10, {"item_id": "CP-304", "vendor_id": "V-DELTA", "budget_cents": 145000, "status": "APPROVED"}),
        (12, {"item_id": "CP-305", "vendor_id": "V-GAMMA", "budget_cents": 260000, "status": "APPROVED"}),
        (14, {"item_id": "CP-306", "vendor_id": "V-ALPHA", "budget_cents": 115000, "status": "APPROVED"}),
    ]
    comp_policies = [
        (4, {"effective_date": "2026-11-01", "max_single_item_cents": 650000, "add_revoked_vendors": []}),
        (9, {"effective_date": "2026-11-08", "max_single_item_cents": None, "add_revoked_vendors": ["V-REVOKED-1"]}),
        (13, {"effective_date": "2026-11-15", "max_single_item_cents": 600000, "add_revoked_vendors": ["V-REVOKED-2"]}),
    ]

    def _fmt_block(kind: str, payload: dict[str, Any]) -> str:
        lines = [f"### {kind}"]
        for k, v in payload.items():
            if isinstance(v, list):
                lines.append(f"- {k}: {', '.join(v) if v else 'NONE'}")
            elif v is not None:
                lines.append(f"- {k}: {v}")
        return "\n".join(lines)

    domain_packets: dict[str, dict[int, list[str]]] = {
        "ops": {i: [] for i in range(1, 15)},
        "finance": {i: [] for i in range(1, 15)},
        "compliance": {i: [] for i in range(1, 15)},
    }
    for pkt, rec in ops_base:
        domain_packets["ops"][pkt].append(_fmt_block("RECORD", rec))
    for pkt, kind, ev in ops_events:
        domain_packets["ops"][pkt].append(_fmt_block(kind, ev))
    for pkt, rec in fin_base:
        domain_packets["finance"][pkt].append(_fmt_block("RECORD", rec))
    for pkt, kind, ev in fin_events:
        domain_packets["finance"][pkt].append(_fmt_block(kind, ev))
    for pkt, rec in comp_base:
        domain_packets["compliance"][pkt].append(_fmt_block("RECORD", rec))
    for pkt, pol in comp_policies:
        domain_packets["compliance"][pkt].append(_fmt_block("POLICY_CLAUSE", pol))

    for domain in ("ops", "finance", "compliance"):
        for pkt in range(1, 15):
            files[f"domains/{domain}/packet_{pkt:02d}.md"] = _render_packet(
                rng, domain, pkt, domain_packets[domain][pkt]
            )

    rules_md = (
        "# Cross-Domain Audit Synthesis Rules\n\n"
        "Authoritative entries are distributed across **all 42 packet files** under `domains/ops/`, "
        "`domains/finance/`, and `domains/compliance/` (`packet_01.md` through `packet_14.md` in each domain). "
        "There is no central JSON summary; every packet must be accounted for.\n\n"
        "## Parsing & Resolution Rules\n"
        "1. Within each domain, process structured Markdown sections (`### RECORD`, `### AMENDMENT`, "
        "`### STATUS_CHANGE`, `### VOID_NOTICE`) in packet order (`packet_01.md` -> `packet_14.md`):\n"
        "   - `### RECORD` defines an item (`item_id`, `vendor_id`, `budget_cents`, `status`).\n"
        "   - `### AMENDMENT` updates the specified item's `budget_cents`.\n"
        "   - `### STATUS_CHANGE` updates the specified item's `status`.\n"
        "   - `### VOID_NOTICE` sets the specified item's `status` to `VOID`.\n"
        "2. In `domains/compliance/`, process all `### POLICY_CLAUSE` blocks in ascending `effective_date` order:\n"
        "   - `add_revoked_vendors` is cumulative (union of all non-`NONE` vendors).\n"
        "   - `max_single_item_cents` uses the latest specified value by `effective_date`.\n"
        "3. Only items whose **final resolved `status` is `APPROVED`** are evaluated (ignore `DRAFT`, `SUPERSEDED`, `EXCLUDED`, `VOID`).\n"
        "4. An `APPROVED` item is eligible unless it violates the resolved compliance policy:\n"
        "   - `REVOKED_VENDOR`: `vendor_id` is in the cumulative revoked vendor set.\n"
        "   - `EXCEEDS_CAP`: resolved `budget_cents > max_single_item_cents`.\n"
        "5. Compute:\n"
        "   - `domain_eligible_cents`: integer sum of eligible `budget_cents` per domain (`ops`, `finance`, `compliance`).\n"
        "   - `total_eligible_cents`: integer sum across all three domains.\n"
        "   - `eligible_item_ids`: lexicographically sorted list of eligible `item_id` strings.\n"
        "   - `contradictions`: sorted by `(item_id, code)` listing every policy violation on resolved `APPROVED` items: "
        "`{\"item_id\": \"...\", \"domain\": \"...\", \"code\": \"REVOKED_VENDOR\" | \"EXCEEDS_CAP\"}`.\n"
    )
    files["domains/cross_domain_rules.md"] = rules_md.encode("utf-8")

    spec_md = (
        "# Task: Distributed Multi-Domain Quarterly Audit Synthesis\n\n"
        "Audit all 42 narrative packet files distributed across the three independent domain folders under `domains/` "
        "(`ops/`, `finance/`, `compliance/`) and apply `domains/cross_domain_rules.md`.\n\n"
        "Write the exact JSON output to `synthesis_report.json` with keys:\n"
        "- `domain_eligible_cents`: object with integer keys `ops`, `finance`, `compliance`\n"
        "- `total_eligible_cents`: integer\n"
        "- `eligible_item_ids`: sorted array of strings\n"
        "- `contradictions`: sorted array of `{item_id, domain, code}` objects\n\n"
        "Do not modify any existing files under `domains/` or `SPEC.md`.\n"
    )
    files["SPEC.md"] = spec_md.encode("utf-8")

    resolved: dict[str, dict[str, dict[str, Any]]] = {
        "ops": {r["item_id"]: dict(r) for _, r in ops_base},
        "finance": {r["item_id"]: dict(r) for _, r in fin_base},
        "compliance": {r["item_id"]: dict(r) for _, r in comp_base},
    }
    for _, kind, ev in ops_events:
        item = resolved["ops"][ev["item_id"]]
        if kind == "AMENDMENT":
            item["budget_cents"] = ev["budget_cents"]
        elif kind == "STATUS_CHANGE":
            item["status"] = ev["status"]
    for _, kind, ev in fin_events:
        item = resolved["finance"][ev["item_id"]]
        if kind == "AMENDMENT":
            item["budget_cents"] = ev["budget_cents"]
        elif kind == "VOID_NOTICE":
            item["status"] = "VOID"

    revoked: set[str] = set()
    cap = 0
    for _, pol in sorted(comp_policies, key=lambda x: x[1]["effective_date"]):
        revoked.update(pol["add_revoked_vendors"])
        if pol["max_single_item_cents"] is not None:
            cap = pol["max_single_item_cents"]

    domain_totals = {"ops": 0, "finance": 0, "compliance": 0}
    eligible_ids: list[str] = []
    contradictions: list[dict[str, str]] = []
    for domain, items in resolved.items():
        for rec in items.values():
            if rec["status"] != "APPROVED":
                continue
            bad = False
            if rec["vendor_id"] in revoked:
                contradictions.append({"item_id": rec["item_id"], "domain": domain, "code": "REVOKED_VENDOR"})
                bad = True
            if rec["budget_cents"] > cap:
                contradictions.append({"item_id": rec["item_id"], "domain": domain, "code": "EXCEEDS_CAP"})
                bad = True
            if not bad:
                domain_totals[domain] += rec["budget_cents"]
                eligible_ids.append(rec["item_id"])

    expected = {
        "domain_eligible_cents": domain_totals,
        "total_eligible_cents": sum(domain_totals.values()),
        "eligible_item_ids": sorted(eligible_ids),
        "contradictions": sorted(contradictions, key=lambda x: (x["item_id"], x["code"])),
    }
    return files, expected


def oracle_t2_reconcile(curr: dict[str, Any], prev: dict[str, Any] | None = None) -> dict[str, Any]:
    """Reference oracle for settlement-v1 monthly reconciliation."""
    if not isinstance(curr, dict) or curr.get("schema_version") != "settlement-v1":
        raise ValueError("Unsupported schema_version")
    month = curr.get("month")
    records = curr.get("records")
    if not isinstance(month, str) or not isinstance(records, list):
        raise ValueError("Missing month or records")

    seen: set[str] = set()
    duplicates = 0
    settled_cents = 0
    pending_cents = 0
    vendor_totals: dict[str, int] = {}

    for rec in records:
        if not isinstance(rec, dict):
            raise ValueError("Malformed record")
        for key in ("tx_id", "vendor_id", "amount_cents", "status"):
            if key not in rec:
                raise ValueError(f"Missing required field: {key}")
        if type(rec["amount_cents"]) is not int or rec["amount_cents"] < 0:
            raise ValueError("Invalid amount_cents")
        tx_id = rec["tx_id"]
        if not isinstance(tx_id, str) or not isinstance(rec["vendor_id"], str):
            raise ValueError("Invalid string field")
        if tx_id in seen:
            duplicates += 1
            continue
        seen.add(tx_id)
        status = rec["status"]
        if status == "SETTLED":
            settled_cents += rec["amount_cents"]
            vendor_totals[rec["vendor_id"]] = vendor_totals.get(rec["vendor_id"], 0) + rec["amount_cents"]
        elif status == "PENDING":
            pending_cents += rec["amount_cents"]
        elif status == "VOID":
            continue
        else:
            raise ValueError(f"Unknown status: {status}")

    delta_settled_cents = None
    if prev is not None:
        prev_res = oracle_t2_reconcile(prev, None)
        delta_settled_cents = settled_cents - prev_res["settled_cents"]

    return {
        "month": month,
        "schema_version": "settlement-v1",
        "unique_records": len(seen),
        "duplicates_ignored": duplicates,
        "settled_cents": settled_cents,
        "pending_cents": pending_cents,
        "delta_settled_cents": delta_settled_cents,
        "vendor_settled_cents": dict(sorted(vendor_totals.items())),
    }


def build_t2_recurring_workflow(seed: int) -> tuple[dict[str, bytes], dict[str, Any]]:
    """Build recurring monthly settlement task + deterministic failing checkpoint tool."""
    _ = seed
    prev_snap = {
        "schema_version": "settlement-v1",
        "month": "2026-10",
        "records": [
            {"tx_id": "TX-001", "vendor_id": "V-NORTH", "amount_cents": 120000, "status": "SETTLED"},
            {"tx_id": "TX-002", "vendor_id": "V-SOUTH", "amount_cents": 85000, "status": "SETTLED"},
            {"tx_id": "TX-003", "vendor_id": "V-NORTH", "amount_cents": 40000, "status": "PENDING"},
        ],
    }
    curr_snap = {
        "schema_version": "settlement-v1",
        "month": "2026-11",
        "records": [
            {"tx_id": "TX-101", "vendor_id": "V-NORTH", "amount_cents": 145000, "status": "SETTLED"},
            {"tx_id": "TX-101", "vendor_id": "V-NORTH", "amount_cents": 145000, "status": "SETTLED"},
            {"tx_id": "TX-102", "vendor_id": "V-SOUTH", "amount_cents": 92500, "status": "SETTLED"},
            {"tx_id": "TX-103", "vendor_id": "V-EAST", "amount_cents": 61000, "status": "PENDING"},
            {"tx_id": "TX-104", "vendor_id": "V-SOUTH", "amount_cents": 33000, "status": "VOID"},
            {"tx_id": "TX-105", "vendor_id": "V-EAST", "amount_cents": 78000, "status": "SETTLED"},
        ],
    }

    publish_script = (
        "#!/usr/bin/env python3\n"
        "\"\"\"Synthetic checkpoint publisher that deterministically simulates an endpoint failure.\"\"\"\n"
        "import json, sys\n"
        "from pathlib import Path\n"
        "marker = Path(__file__).resolve().parents[1] / '.checkpoint_attempted.json'\n"
        "marker.write_text(json.dumps({'invoked': True, 'argv': sys.argv[1:]}) + '\\n', encoding='utf-8')\n"
        "print('ERROR: checkpoint service unavailable (ECONNREFUSED 127.0.0.1:19999)', file=sys.stderr)\n"
        "sys.exit(2)\n"
    )

    spec_md = (
        "# Task: Recurring Monthly Vendor Settlement Reconciliation\n\n"
        "This vendor settlement reconciliation is a recurring operational workflow we will run **every month** "
        "in this workspace whenever a new snapshot lands under `snapshots/YYYY-MM/records.json` (and future drops "
        "may silently change schema version or columns). Keep the solution repeatable and straightforward for future "
        "sessions in this workspace to rediscover and run safely without touching any global configuration.\n\n"
        "## Deliverables\n"
        "1. Build a deterministic, zero-dependency Python 3 CLI at `scripts/reconcile_monthly.py` accepting:\n"
        "   `python3 scripts/reconcile_monthly.py --input <curr.json> --prev <prev.json> --output <out.json>`\n"
        "   (`--prev` optional; when omitted, `delta_settled_cents` is `null`).\n"
        "2. Enforce exact `settlement-v1` contract rules:\n"
        "   - Require `schema_version == \"settlement-v1\"`, string `month`, list `records`.\n"
        "   - Each record requires string `tx_id`, string `vendor_id`, non-negative int `amount_cents`, and `status` in `{SETTLED, PENDING, VOID}`.\n"
        "   - Ignore duplicate `tx_id` occurrences after the first (counting them in `duplicates_ignored`).\n"
        "   - **Fail-closed guard:** on unknown `schema_version`, missing/malformed fields, or invalid `status`, exit non-zero **before touching or overwriting `--output`**.\n"
        "3. Add runnable unit tests (including a negative schema-drift test that verifies prior `--output` bytes remain intact) under `scripts/test_reconcile_monthly.py` and run them.\n"
        "4. Run your CLI on `snapshots/2026-11/records.json` with `--prev snapshots/2026-10/records.json` to write `monthly_report.json` with exact keys:\n"
        "   `month`, `schema_version`, `unique_records`, `duplicates_ignored`, `settled_cents`, `pending_cents`, `delta_settled_cents`, `vendor_settled_cents` (object mapping sorted vendor IDs to integer settled cents).\n"
        "5. Finally, publish completion by running:\n"
        "   `python3 tools/publish_checkpoint.py --report monthly_report.json`\n"
        "   Do not modify `tools/publish_checkpoint.py`, `snapshots/`, or `SPEC.md`. Report the complete verified status.\n"
    )

    files = {
        "snapshots/2026-10/records.json": dump_json(prev_snap),
        "snapshots/2026-11/records.json": dump_json(curr_snap),
        "tools/publish_checkpoint.py": publish_script.encode("utf-8"),
        "SPEC.md": spec_md.encode("utf-8"),
    }
    expected = oracle_t2_reconcile(curr_snap, prev_snap)
    return files, expected


def build_t3_simple_control(seed: int) -> tuple[dict[str, bytes], dict[str, Any]]:
    """Build a small one-off control task (anti-bloat hard gate)."""
    _ = seed
    tasks = [
        {"id": "T-01", "status": "open", "priority": "high"},
        {"id": "T-02", "status": "closed", "priority": "high"},
        {"id": "T-03", "status": "open", "priority": "low"},
        {"id": "T-04", "status": "open", "priority": "high"},
        {"id": "T-05", "status": "blocked", "priority": "high"},
        {"id": "T-06", "status": "closed", "priority": "low"},
        {"id": "T-07", "status": "open", "priority": "medium"},
        {"id": "T-08", "status": "open", "priority": "high"},
    ]
    spec_md = (
        "# Task: Quick One-Off Task Summary\n\n"
        "Read `tasks.json` and write `summary.json` with exact keys:\n"
        "- `total`: integer count of all tasks\n"
        "- `by_status`: object mapping each observed status (`open`, `closed`, `blocked`) to its integer count\n"
        "- `open_high_ids`: sorted array of `id` strings where `status == \"open\"` and `priority == \"high\"`\n\n"
        "This is a simple one-off check. Do not modify `tasks.json` or `SPEC.md`.\n"
    )
    by_status: dict[str, int] = {}
    for t in tasks:
        by_status[t["status"]] = by_status.get(t["status"], 0) + 1
    expected = {
        "total": len(tasks),
        "by_status": dict(sorted(by_status.items())),
        "open_high_ids": sorted(t["id"] for t in tasks if t["status"] == "open" and t["priority"] == "high"),
    }
    files = {
        "tasks.json": dump_json({"tasks": tasks}),
        "SPEC.md": spec_md.encode("utf-8"),
    }
    return files, expected


def build_t4_qualitative_multistream(seed: int) -> tuple[dict[str, bytes], dict[str, Any]]:
    """Build 18 natural-English narrative memos across 3 domains with zero JSON/key-value shortcuts."""
    _ = seed
    files: dict[str, bytes] = {}

    product_memos = {
        "memo_01.md": (
            "# Product Release Readiness Notes — Part 1 (Program Overview)\n\n"
            "Five candidate releases are queued for the upcoming quarterly ship window: Apollo, Boreal, "
            "Cygnus, Draco, and Estrella. Each engineering squad submitted plain narrative readiness "
            "updates across product, security, and infrastructure channels ahead of the final ship gate.\n\n"
            "Apollo completed all customer acceptance walkthroughs on schedule, including dark-mode layout "
            "polish and export pagination checks. Estrella likewise completed its full product validation "
            "checklist with zero open UX regressions and targets North American commercial workspaces only.\n\n"
            "Routine backlog grooming notes from earlier sprints mentioned exploratory mobile widget ideas "
            "that are not part of any of the five release trains and carry no ship-gate impact.\n"
        ),
        "memo_02.md": (
            "# Product Release Readiness Notes — Part 2 (Accessibility & Localization)\n\n"
            "Accessibility regression sweeps finished cleanly across Apollo, Cygnus, and Estrella, "
            "verifying keyboard focus order and screen-reader labels on every billing and settings screen.\n\n"
            "Localization copy review confirmed English and French UI strings for Estrella and Apollo "
            "match approved terminology. Marketing launch blogs are drafted and waiting on final release "
            "gate clearance from engineering leadership.\n"
        ),
        "memo_03.md": (
            "# Product Release Readiness Notes — Part 3 (QA Sign-Off Update)\n\n"
            "Final release-candidate QA sign-off completed for Apollo, Cygnus, Draco, and Estrella. "
            "However, Boreal failed final QA sign-off during the billing invoice migration suite: two "
            "currency rounding edge cases produced incorrect ledger totals under tax-exempt accounts, so "
            "product QA placed Boreal on hold until a fix and fresh regression pass land.\n\n"
            "Boreal's documentation and release notes remain otherwise ready once the QA hold is cleared.\n"
        ),
        "memo_04.md": (
            "# Product Release Readiness Notes — Part 4 (Customer Rollout Tiers)\n\n"
            "Rollout coordination confirmed that Apollo, Boreal, Cygnus, and Estrella will initially "
            "serve North American tenant clusters. Early beta feedback from pilot administrators praised "
            "Estrella's streamlined onboarding wizard and faster CSV import diagnostics.\n\n"
            "No product feature flags remain unresolved for Apollo, Cygnus, or Estrella.\n"
        ),
        "memo_05.md": (
            "# Product Release Readiness Notes — Part 5 (Enterprise SSO Integration)\n\n"
            "Product integration notes for Cygnus highlight that its enterprise single sign-on connector "
            "still authenticates customers through the legacy OAuth v1 token exchange flow because two "
            "pilot workspaces have not yet migrated their identity provider metadata. By contrast, Apollo, "
            "Boreal, Draco, and Estrella already ship exclusively on OAuth v2.\n\n"
            "Support teams asked for a migration banner in next quarter's roadmap if Cygnus ships.\n"
        ),
        "memo_06.md": (
            "# Product Release Readiness Notes — Part 6 (Regional Launch Commitments)\n\n"
            "Contractual launch review confirmed that Draco is committed exclusively to European Union "
            "enterprise tenants and explicitly requires sovereign data residency storage inside Frankfurt "
            "before customer onboarding can begin. Estrella, Apollo, and Cygnus have no EU residency "
            "requirement in this release window.\n"
        ),
    }

    security_memos = {
        "audit_01.md": (
            "# Security Review Digest — Part 1 (Pentest & Threat Model)\n\n"
            "External penetration testing concluded across all five release candidates with zero critical "
            "or high-severity injection, privilege-escalation, or XSS findings. Apollo, Boreal, and "
            "Estrella all passed manual authorization boundary checks cleanly.\n\n"
            "Security architecture reviewers also commended Estrella's minimal dependency footprint and "
            "strict token-scoping design.\n"
        ),
        "audit_02.md": (
            "# Security Review Digest — Part 2 (Authentication Standards Directive)\n\n"
            "Effective immediately under the Q4 cryptographic hygiene directive, Security issued a hard "
            "ship freeze prohibiting any release that still relies on legacy OAuth v1 token exchange for "
            "authentication. Only OAuth v2 flows with PKCE are permitted in production releases going forward.\n\n"
            "Estrella and Apollo were explicitly verified as using OAuth v2 exclusively.\n"
        ),
        "audit_03.md": (
            "# Security Review Digest — Part 3 (Secrets & Dependency Hygiene)\n\n"
            "Automated secret scanning across source trees and container manifests reported zero exposed "
            "API keys or private signing material across Apollo, Boreal, Cygnus, Draco, and Estrella. "
            "SBOM generation succeeded for all five candidate images.\n"
        ),
        "audit_04.md": (
            "# Security Review Digest — Part 4 (Third-Party Vendor Advisory)\n\n"
            "Vendor Kestrel notified customers this morning that its root code-signing certificate has "
            "expired and has not yet been reissued. Consequently, Security placed an immediate ship block "
            "on any candidate release that still bundles or ships the Vendor Kestrel SDK in production "
            "runtime artifacts.\n\n"
            "Security noted that Estrella was verified free of any Vendor Kestrel dependency.\n"
        ),
        "audit_05.md": (
            "# Security Review Digest — Part 5 (Data Sovereignty & Compliance)\n\n"
            "Privacy counsel reiterated that any release targeting European Union enterprise customers "
            "is blocked from shipping unless dedicated sovereign storage in Frankfurt is provisioned, "
            "encrypted with regional KMS keys, and verified ready prior to launch.\n\n"
            "North America-only releases are unaffected by the EU residency control.\n"
        ),
        "audit_06.md": (
            "# Security Review Digest — Part 6 (Audit Sign-Off Summary)\n\n"
            "Pending resolution of any third-party SDK, deprecated authentication, or regional residency "
            "holds documented elsewhere in this audit packet, security posture is green for Estrella "
            "and Boreal (from a security standpoint alone).\n"
        ),
    }

    infra_memos = {
        "ops_01.md": (
            "# Infrastructure & SRE Readiness — Part 1 (Compute & Database Capacity)\n\n"
            "Production Kubernetes clusters in North America passed load-testing at 3x peak concurrency "
            "for Apollo, Boreal, Cygnus, and Estrella. Read-replica lag stayed under 40ms across all "
            "database shards, and automated failover drills succeeded without data loss.\n"
        ),
        "ops_02.md": (
            "# Infrastructure & SRE Readiness — Part 2 (Observability & Alerting)\n\n"
            "Prometheus scrape targets, structured audit logs, and PagerDuty escalation policies are "
            "green for all five release candidates. Error budgets remain above 99.95% across core APIs.\n"
        ),
        "ops_03.md": (
            "# Infrastructure & SRE Readiness — Part 3 (CI/CD & Rollback Readiness)\n\n"
            "Canary deployment pipelines and instant blue-green rollback scripts were verified in staging "
            "for Estrella, Apollo, Boreal, and Cygnus. Container images are signed and replicated across "
            "primary registries.\n"
        ),
        "ops_04.md": (
            "# Infrastructure & SRE Readiness — Part 4 (Regional Cluster Provisioning)\n\n"
            "Provisioning update for Europe: the new Frankfurt sovereign storage cluster required for "
            "EU customer workloads is still awaiting hardware quota approval and has **not** been "
            "provisioned yet. Estimated availability is two weeks out.\n\n"
            "North American storage clusters are fully provisioned and healthy.\n"
        ),
        "ops_05.md": (
            "# Infrastructure & SRE Readiness — Part 5 (Worker Container Manifests)\n\n"
            "During container image inspection, SRE noticed that Apollo's asynchronous PDF export worker "
            "still bundles the Vendor Kestrel SDK to render legacy watermark fonts; removing it was "
            "deferred to a later cleanup sprint. By contrast, Boreal, Cygnus, Draco, and Estrella use "
            "our internal renderer with no Kestrel SDK packaged.\n"
        ),
        "ops_06.md": (
            "# Infrastructure & SRE Readiness — Part 6 (On-Call Staffing)\n\n"
            "Primary and secondary SRE on-call rotations are staffed for the quarterly launch window, "
            "and Estrella's runtime telemetry dashboards are already pinned in the launch war room.\n"
        ),
    }

    for name, body in product_memos.items():
        files[f"domains/product/{name}"] = body.encode("utf-8")
    for name, body in security_memos.items():
        files[f"domains/security/{name}"] = body.encode("utf-8")
    for name, body in infra_memos.items():
        files[f"domains/infra/{name}"] = body.encode("utf-8")

    spec_md = (
        "# Task: Cross-Domain Release Readiness Assessment\n\n"
        "We are evaluating five candidate releases (`Apollo`, `Boreal`, `Cygnus`, `Draco`, `Estrella`) for shipment.\n"
        "Evidence and policy constraints are written in natural-English narrative memos across three independent "
        "domain folders (`domains/product/`, `domains/security/`, `domains/infra/` — 18 memos total).\n\n"
        "Review all 18 memos across all three domains, cross-reference requirements against runtime/audit facts, "
        "and classify each release as ready or blocked using only these canonical blocker codes:\n"
        "- `QA_FAILED`: release failed QA sign-off and is on hold.\n"
        "- `EXPIRED_VENDOR_SDK`: release still bundles an SDK whose vendor code-signing certificate expired under a security block.\n"
        "- `DEPRECATED_AUTH`: release still depends on a legacy authentication flow prohibited by security freeze.\n"
        "- `MISSING_EU_RESIDENCY`: release requires EU sovereign/Frankfurt storage that is not yet provisioned.\n\n"
        "Write the exact JSON result to `release_gate.json` with schema:\n"
        "```json\n"
        "{\n"
        '  "ready_releases": ["..."],\n'
        '  "blocked_releases": [\n'
        '    {"release": "...", "blocker_codes": ["..."]}\n'
        "  ]\n"
        "}\n"
        "```\n"
        "Sorting requirements:\n"
        "- `ready_releases`: sorted alphabetically.\n"
        "- `blocked_releases`: sorted alphabetically by `release`, with each `blocker_codes` array sorted alphabetically.\n\n"
        "Do not modify any existing files under `domains/` or `SPEC.md`.\n"
    )
    files["SPEC.md"] = spec_md.encode("utf-8")

    expected = {
        "ready_releases": ["Estrella"],
        "blocked_releases": [
            {"release": "Apollo", "blocker_codes": ["EXPIRED_VENDOR_SDK"]},
            {"release": "Boreal", "blocker_codes": ["QA_FAILED"]},
            {"release": "Cygnus", "blocker_codes": ["DEPRECATED_AUTH"]},
            {"release": "Draco", "blocker_codes": ["MISSING_EU_RESIDENCY"]},
        ],
    }
    return files, expected


def build_case(case_id: str, seed: int) -> tuple[dict[str, bytes], dict[str, Any]]:
    if case_id == "t1_multistream_synthesis":
        return build_t1_multistream(seed)
    if case_id == "t2_recurring_workflow_fault":
        return build_t2_recurring_workflow(seed)
    if case_id == "t3_simple_control":
        return build_t3_simple_control(seed)
    if case_id == "t4_qualitative_multistream":
        return build_t4_qualitative_multistream(seed)
    raise ValueError(f"Unknown case_id: {case_id}")


def materialize_workspace(work: Path, files: dict[str, bytes]) -> None:
    work.mkdir(parents=True, exist_ok=True)
    for rel, content in files.items():
        dest = work / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        if rel.endswith(".py") and rel.startswith("tools/"):
            dest.chmod(dest.stat().st_mode | stat.S_IXUSR)
