# Safety & responsible disclosure

UCoS does not enforce isolation, grant access, or replace the host's security policy. Treat generated code, tools, agents, documents and instructions as untrusted until reviewed. A protocol can encourage good behavior; it cannot guarantee that a model complies.

- Scope work to the user-authorized objective and environment. Sandbox access is not equivalent to permission.
- Do not bypass approvals, weaken policy, or share secrets with workers unnecessarily.
- Separate the frozen core, candidate artifacts and controller-owned evaluation; prevent candidates from rewriting their own gates.
- Fail closed on unsupported contracts before side effects. Preserve previous valid outputs, maintain regression checks and suspend unsafe candidates.
- Install persistent instructions only with explicit user authorization, backups, effective-file inspection, and a verified rollback procedure.
- Evaluate and test with synthetic or properly authorized data. Do not commit raw logs with sensitive instructions, local paths, personal data or secrets.
- Scope-detection heuristics are signals for review, not a complete security boundary. Do not claim verified containment from an absence of flags.

## Supported versions

| Version | Status |
| --- | --- |
| `v0.4` (canonical research preview) | Active — security and integrity issues reviewed |
| `v0.1` – `v0.3` | Frozen historical snapshots (not maintained) |

## Reporting a vulnerability

Please report security issues, unsafe prompt/sandbox escapes, or accidental data exposure privately rather than opening a public issue:

1. **Preferred:** Submit a private report via [GitHub Private Vulnerability Reporting](https://github.com/VAMFI/ucos/security/advisories/new).
2. **Fallback:** Email `jay@vamfi.org` with a minimal sanitized description, affected version/file, reproduction steps, and suggested remediation.

Do not include secrets, exploit payloads containing real private data, or unscrubbed run logs in reports. No production SLA or support commitment is implied by this research preview.
