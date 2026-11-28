# Getting started

[Back to README](../README.md) · [Interactive guide](index.html) · [Protocol](protocol/universal-chief-of-staff-v0.4.md)

Start with one low-risk task in one conversation. UCoS is an instruction, not a process that installs itself, and not an executable package. The host retains its own authority and capabilities.

## 1. Choose the scope

| Scope | Best for | Persistence |
| --- | --- | --- |
| Single conversation | First test, plain web chat | Only supported conversation context; reattach as needed |
| Workspace | One repository or project | Host-specific project instruction mechanism |
| User/global | Repeated work across projects | Only if explicitly authorized and supported by the installed host |

Do not install globally during a controlled benchmark. Even a seemingly harmless inherited instruction can contaminate the protocol-off arm.

## 2. Verify the canonical file

[Download UCoS v0.4](protocol/universal-chief-of-staff-v0.4.md). SHA-256:

```
e4206e69707ce6b8fd995a6e057e089339c8c4691166517f19ded8d660ba68b9
```

From the repository root on macOS:

```sh
shasum -a 256 docs/protocol/universal-chief-of-staff-v0.4.md
```

On Linux use `sha256sum` instead. Do not use checksum equality as proof that instructions were actually loaded or as a signature of author identity.

## 3. Use in a new conversation

Attach the exact file or provide its real local path. Send:

> Apply the attached UCoS v0.4 protocol within this conversation and respect all higher-priority instructions and existing permissions. Discover only relevant capabilities, establish task acceptance criteria, choose the simplest effective strategy, execute, verify and disclose blockers. Do not create persistent state, launch unauthorized processes or change configuration. My objective is: [describe your goal].

A plain ChatGPT, Gemini or Claude conversation can use the conversational portions of UCoS. Tool use, real subagents, file writes and memory must be confirmed individually; they are not made available by the Markdown. Do not claim installation across future chats unless the host provides and verifies a supported persistence mechanism.

## 4. Optional persistent installation

Use the interactive guide to compose an installation prompt for the host and scope you want. A good setup is auditable and reversible.

### Codex (CLI / supported coding surfaces)

Codex recognizes instruction files during session initialization. Its user instruction location defaults to `~/.codex/AGENTS.md` (or the home specified by `CODEX_HOME`); a nonempty `AGENTS.override.md` can take precedence. Project-level instructions are discovered along the project-root-to-working-directory chain. The combined document-size budget may prevent full injection (the documented default is 32 KiB).

**Workspace recommended first:** inspect the active project instruction chain, back up the effective file, and merge one marked copy of the frozen Markdown within the actual size budget. Preserve existing instructions and review conflicts. Do not assume that a link to another Markdown file automatically loads its bytes.

**User scope:** only after explicit authorization, use the current Codex home and effective global instruction file. Avoid creating competing overrides. Keep the original version, backup and rollback path outside the public repository. Start a fresh session and examine actual loaded instructions where supported; an agent's self-report alone is not proof.

[Official Codex AGENTS.md documentation](https://learn.chatgpt.com/docs/agent-configuration/agents-md).

### Google Antigravity

Prefer a workspace rule first. The documented App/CLI/IDE mechanism recognizes workspace `AGENTS.md` and modular rules such as `.agents/rules/ucos.md`. A modular rule needs valid YAML frontmatter:

```yaml
---
trigger: always_on
description: "UCoS v0.4 operating protocol"
---
```

Append the exact protocol body below the frontmatter; keep the original file unchanged. For a deliberately authorized workstation-wide rule, current Antigravity documentation describes `~/.gemini/config/rules/*.md` among the supported global locations. Check the installed surface and existing rules; global rules accumulate. Do not install a second copy via AGENTS.md or GEMINI.md. Documented rule budgets can truncate files or replace full text with pointers; inspect loaded rules and verify full availability before claiming activation.

[Official Antigravity rules documentation](https://antigravity.google/docs/rules/).

### Portable installer prompt

Attach the frozen file first, substitute your intended scope, and send:

> Prepare a reversible UCoS v0.4 installation for **[host and scope]**. Discover the installed version, authoritative instruction mechanism, currently effective files, permissions, size limits and conflicts. Verify the source SHA-256 and report the exact proposed changes and backup/rollback procedure. Preserve all existing instructions. Do not bypass policies, copy the protocol into multiple active rule locations, or alter tools or permissions. Apply the plan only if I explicitly authorize its scope and the write is permitted; otherwise stop with a ready-to-review proposal. Keep learned candidates separate from the governing protocol. After installation, read back the bytes and guide me through a fresh-session activation check. Distinguish file existence, actual instruction loading and observed behavior. Report changed paths, checksums, limitations and rollback steps.

### Fresh-session check

Ask a fresh session, without attaching the protocol again:

> Without modifying files, identify the active instruction sources and the UCoS version if present. Explain the acceptance, evidence, promotion and rollback principles. Distinguish verified tools from unavailable or unknown ones. Do not perform unrelated actions. Tell me how you know the instructions were loaded.

Inspect host-provided instruction logs/diagnostics when available. Use a disposable task with an objective verification check (not merely the agent repeating a phrase). If the full rule is missing, duplicated, truncated or in conflict, stop and restore the backup or remove only the verified managed block. Do not overwrite intervening user edits during rollback.

## 5. First real objective

Provide an outcome with boundaries, e.g.:

> Find and fix a failing test in this copy of a repository. Preserve the original behavior, run the impacted regression tests, show the evidence, and report any unresolved risk. No deployment, network calls, or global configuration changes.

Good results are task-specific and supported by evidence. You should not need to explicitly ask for four workers or a new tool. The protocol should choose the strategy proportionately.

Host documentation links were checked on 2026-11-28; this guide does not report a live cross-host installation test.
