<p align="center">
  <img src="docs/assets/banner.svg" alt="UCoS — Universal Chief of Staff. From intent to verified outcomes." width="900">
</p>

<p align="center">
  <a href="https://vamfi.github.io/ucos/">Interactive field guide</a> ·
  <a href="docs/GETTING_STARTED.md">Get started</a> ·
  <a href="docs/ARCHITECTURE.md">Architecture</a> ·
  <a href="docs/EVALUATION.md">Research &amp; results</a> ·
  <a href="docs/ROADMAP.md">Roadmap</a> ·
  <a href="CONTRIBUTING.md">Contribute</a>
</p>

> **Research preview · v0.4.** UCoS is a portable operating protocol for AI agents, not an agent runtime. It cannot grant permissions, create unavailable tools, guarantee persistence, or make a model reliably follow instructions. Cross-harness effectiveness is still being evaluated.

## What is UCoS?

The **Universal Chief of Staff (UCoS)** helps an AI assistant take responsibility for the execution of an objective while its human retains authority. Instead of requiring the user to design a workflow for every task, it asks the agent to discover its real capabilities, establish acceptance criteria, choose the simplest credible strategy, verify the result, adapt when evidence changes, and propose reusable improvements when justified.

The product is one [versioned Markdown protocol](docs/protocol/universal-chief-of-staff-v0.4.md). It is intended to operate in a plain chat, coding assistant, or agent harness using whatever capabilities are actually available. A separate experiment runner tests the protocol; that runner is not required for ordinary use.

| Principle | What it changes |
| --- | --- |
| Intent first | Turn an ambiguous goal into an observable outcome. |
| Discover before acting | Check the tools, permissions, persistence and limits actually exposed. |
| Simplest effective strategy | Reuse, execute directly, or delegate only when the expected benefit warrants it. |
| Verify before claiming success | Test against acceptance criteria and preserve failures or blockers. |
| Learn with evidence | Version a candidate, test compatible and incompatible cases, then promote only with authorization. |
| Human authority | Preserve scope, existing policies, approvals and rollback. |

## Quick start

1. Download the [frozen v0.4 Markdown](docs/protocol/universal-chief-of-staff-v0.4.md). Read it before use.
2. In a disposable or low-risk project, attach it to a new conversation or ask the agent to read the local file.
3. Send: **“Use the attached UCoS protocol as operating guidance within this task. Discover only the capabilities you need, propose acceptance criteria, execute and verify the result. Do not change global settings or install anything without approval.”**
4. Give the assistant a real objective, not a prescribed agent hierarchy. Ask for the result, evidence and remaining limitations.
5. If useful, follow the [installation guide](docs/GETTING_STARTED.md) for a persistent, backed-up host-specific configuration.

For example: “Review this repository for one reproducible build failure. Fix it in the assigned workspace and demonstrate the fix with the relevant tests. Do not deploy.”

## The operating model

```mermaid
flowchart LR
    I["User intent"] --> D["Discover capabilities"]
    D --> C["Acceptance contract"]
    C --> S["Select strategy"]
    S --> X["Execute"]
    X --> V{"Verify"}
    V -- "Repair / adapt" --> S
    V -- "Pass" --> O["Verified outcome"]
    V -- "Blocked" --> B["Report evidence"]
    O -. "Recurring friction" .-> L["Version candidate"]
    L --> G{"Independent gates + authority"}
    G -- "Pass" --> R["Approved capability"]
    G -- "Fail / blocked" --> Q["Quarantine / retain prior"]
    R -. "Compatible next task" .-> S
```

## Evidence so far

UCoS is an ongoing controlled research project. Small early studies suggest that a compatible learned tool can reduce repeated work, and that explicit compatibility and regression gates can improve artifact safety. They do **not** demonstrate general accuracy gains or universal cross-harness effectiveness.

| Experiment | Observed result | Limit |
| --- | --- | --- |
| v0.1 learning transfer | Protocol + learned tool was 44.6% faster than protocol alone in a reported two-holdout Mac run. | All arms correct; tiny sample. |
| v0.2 guarded reuse | Protocol learner passed 4/4 artifact probes; ordinary learner did not pass drift/regression gates. | One pilot block, one model. |
| v0.3 generations | Protocol arm promoted 2/2 generations; ordinary arm 1/2. | Different active predecessors on generation two. |
| v0.4 adaptive routing | 20/20 outputs correct; 19 PASS, 1 REVIEW across 28 sessions. | All adaptive trials chose direct; ordinary direct was fastest on mean. |
| v0.4.2 runner pilot | 16/16 outputs correct; parallel team faster than sequential team. | Protocol disabled in every arm; not a UCoS effect. |

See [research methods, measured data and limitations](docs/EVALUATION.md). The original historical verdicts are preserved. A scope REVIEW is not silently changed to PASS.

## Documentation

| Audience | Read |
| --- | --- |
| First-time users | [Getting started](docs/GETTING_STARTED.md) |
| Developers / orchestration builders | [Architecture and capability lifecycle](docs/ARCHITECTURE.md) |
| Researchers | [Evaluation and reproducibility](docs/EVALUATION.md), [Sanitized evidence](evidence/README.md), [Benchmark kits](benchmarks/README.md) |
| Maintainers | [Safety, authority and disclosure](SECURITY.md), [Contribution guide](CONTRIBUTING.md) |
| Collaborators | [Roadmap and open questions](docs/ROADMAP.md) |

**Interactive field guide:** browse the live static site at [https://vamfi.github.io/ucos/](https://vamfi.github.io/ucos/) (or open `docs/index.html` locally). It includes a host-specific installation prompt, an illustrative routing sandbox, a versioned evidence explorer and a promotion-gate walkthrough. These interactive examples are educational, not live agent operations. [Publishing instructions](PUBLISHING.md).

## Status & governance

The canonical protocol is frozen at [v0.4](docs/protocol/universal-chief-of-staff-v0.4.md) (with frozen historical snapshots [v0.1](docs/protocol/universal-chief-of-staff-v0.1.md), [v0.2](docs/protocol/universal-chief-of-staff-v0.2.md), and [v0.3](docs/protocol/universal-chief-of-staff-v0.3.md) preserved for reproducibility); v0.4.3 is a proposed protocol-on/off evaluation, not a completed release. No automatic global installation, provider configuration changes or external actions are implied by this repository.

## License

Licensed under the [Apache License, Version 2.0](LICENSE) (`Copyright 2026 VAMFI`). Raw run archives containing local paths and CLI transcripts are retained privately rather than published in this repository.
