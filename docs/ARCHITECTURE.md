# Architecture

[Back to README](../README.md) · [Interactive guide](index.html)

UCoS is an operating **protocol**, not a running infrastructure component. The host provides actual tools and enforcement. The protocol provides decision rules. The user authorizes the objective, scope and consequential changes.

## Control layers

| Layer | Responsibility | Boundary |
| --- | --- | --- |
| Human and host | Goal, authority, policy, permissions and resource limits | Cannot be overridden by a prompt or candidate |
| UCoS coordinator | Interpret intent, choose strategy, integrate outcomes | One accountable owner; no implied privilege |
| Execution capabilities | Direct reasoning, documents, scripts, skills, true delegated agents | Discover, authorize and verify compatibility |
| Evaluation | Acceptance contract, tests, independent evidence and failure diagnosis | Must not be weakened to make a candidate pass |
| Learning | Candidate versioning, validation, approval, suspension and rollback | Optional persistence; no self-promotion |

## Fast loop: deliver

1. **Discover:** inspect the relevant host capabilities and limits, not unrelated private data.
2. **Contract:** specify deliverable, hard gates, quality criteria, evidence and stopping conditions before meaningful execution.
3. **Choose:** start with the simplest credible approach. Prefer a compatible existing capability or deterministic tool before inventing one. Delegate only if real delegation is available and authorized and expected benefit exceeds its overhead.
4. **Execute:** work in scope, isolate concurrent writes, give delegated workers specific objectives and evidence contracts.
5. **Verify:** use deterministic tests and observable results where possible; then independent review, or clearly labeled in-session critique when stronger checks are unavailable.
6. **Adapt or stop:** classify meaningful criteria PASS, FAIL, BLOCKED or NOT APPLICABLE. Repair, recheck regressions, preserve last valid state, and stop after success, a blocker or finite budget.

A hard-gate failure cannot be offset by a good aggregate score. A worker returning successfully is not proof of a correct contribution.

## Slow loop: improve future work

```mermaid
flowchart TD
    F["Evidence of repeatable friction"] --> B["Preserve baseline and define candidate"]
    B --> R["Version candidate + regressions"]
    R --> H["Freeze candidate & evaluator"]
    H --> E{"Unseen validation + compatibility + authority"}
    E -- "Pass" --> P["Promote scoped compatible version"]
    E -- "Fail or blocked" --> Q["Quarantine candidate"]
    P --> M["Monitor next use for drift"]
    M -- "Drift or regression" --> S["Suspend; restore verified compatible predecessor"]
    Q --> S
```

Promotion is distinct from building a useful script for today's task. Preserve provenance, dependencies, exact contract or schema, invocation, side effects, independent evidence and rollback. For a runnable artifact with an explicit contract, a fingerprint or other machine-checkable guard should reject unknown inputs **before any output write**. Exact fingerprints can reject harmless edits; revalidate rather than bypassing the guard.

The host or a trusted controller must own promotion authority. A candidate cannot authorize itself, edit the grader, or silently deploy. If no verified compatible predecessor exists, use another safe method or report a blocker.

## Orchestration choice

| Condition | Candidate strategy |
| --- | --- |
| Small, clear request | Direct, with proportionate checks |
| Structured repeated task | Compatible verified deterministic tool |
| Ambiguous multi-step problem | Incremental plan, checks and evidence |
| Independent workstreams with clear interfaces | Bounded parallel workers, if actually exposed and authorized |
| High-consequence or contradictory evidence | Independent evaluator or stronger deterministic/source check |
| Missing capability or permission | Authorized fallback, feasible portion, or handoff |

This is a **qualitative policy**. UCoS does not contain a deterministic numerical router, fixed threshold or universal number of agents. The interactive guide's example choices illustrate principles, not model predictions.

## Three separate artifacts

- **Core:** [the frozen Markdown](protocol/universal-chief-of-staff-v0.4.md), usable directly in a supported environment.
- **Research tools:** version-specific benchmark, fixture generator, evaluator and host adapter; optional for reproducing experiments.
- **Learned capabilities:** task-specific versioned candidates with a scope, evidence and lifecycle. They are not universally trusted skills.

For a host without persistence, return a portable checkpoint or approved artifact for authorized installation. Do not pretend it survives beyond the session.
