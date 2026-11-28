# Contributing to UCoS

UCoS is a research prototype. Useful contributions include reproducible task failures, simpler instructions, capability compatibility tests, evaluator calibration, host activation checks, and documentation fixes.

## Before proposing a protocol change

- Describe a real observed problem and an unchanged baseline.
- Define the expected benefit, risks and acceptance criteria.
- Keep the original protocol and benchmark inputs immutable; propose a new version. Do not edit frozen v0.4 bytes.
- Separate development tests from representative unseen evaluation.
- Record actual environment, model/effort, active instructions, permissions, tools, cost and failures.
- Provide independent evidence or explain why it is unavailable. Never silently relabel a failed or REVIEW result.
- Compare outcome quality and total cost, not only token savings or worker launches.
- Preserve host authority, privacy and rollback.

## Documentation changes

The static field guide uses HTML, CSS and JavaScript in `docs/index.html` and needs no build system. The Markdown documents are usable directly on GitHub. Update both surfaces consistently, and keep research-data.json aligned with the original reports. Use relative URLs so GitHub project Pages can serve the site under a repository subpath.

Run `python3 -B scripts/check_docs.py` and `python3 -B scripts/check_release_hygiene.py` before opening a pull request. Also open the field guide on desktop and mobile, check keyboard controls, test the copy prompt, route examples, gate simulation, evidence explorer and links. Do not include live inference or credentials in docs tests.

All accepted contributions are licensed under the project's [Apache License, Version 2.0](LICENSE).

Optional automated checks:

- `node scripts/check_ui.mjs` uses a minimal DOM test double to exercise the JavaScript behavior (no package installation).
- `python3 scripts/browser_smoke.py` uses Playwright and Chromium for actual rendering, responsive-width checks, browser events and screenshots. Requires Python Playwright and an installed Playwright Chromium browser; set `UCOS_CHROMIUM_PATH` if using another installed Chromium binary. It performs no live inference or configuration writes.
