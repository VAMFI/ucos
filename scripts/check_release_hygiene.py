#!/usr/bin/env python3
"""Offline release hygiene checks: protocol digests, kit manifests, and PII/secret scan."""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PROTOCOL_SHA256 = {
    "docs/protocol/universal-chief-of-staff-v0.1.md": "d8ac6bb5fc963b9f6a9b2c254f0468b6c0b2be178f36b436f3b3a93550c2f399",
    "docs/protocol/universal-chief-of-staff-v0.2.md": "6d96b016eef9f9e895213ec803cf5b2b759d996fc254639c7ea8164a99e4f5ab",
    "docs/protocol/universal-chief-of-staff-v0.3.md": "2e9e340c5acbedf065f19ca0b59445d19d366188a759789e6993991f29a2bbf0",
    "docs/protocol/universal-chief-of-staff-v0.4.md": "e4206e69707ce6b8fd995a6e057e089339c8c4691166517f19ded8d660ba68b9",
}

BENCHMARK_MANIFESTS = [
    "benchmarks/v0.2/MANIFEST.sha256",
    "benchmarks/v0.3/MANIFEST.sha256",
    "benchmarks/v0.4/MANIFEST.sha256",
    "benchmarks/v0.4.2/MANIFEST.sha256",
]

# Construct patterns dynamically so this script does not contain raw personal strings.
FORBIDDEN_PATTERNS = [
    ("local macOS user path", re.compile(r"/Users/" + r"amba\b")),
    ("workstation hostname", re.compile(r"Jays-" + r"MacBook", re.I)),
    ("OpenAI-style secret key", re.compile(r"sk-" + r"[A-Za-z0-9_-]{24,}")),
    ("GitHub personal/OAuth token", re.compile(r"\bgh[opsu]_" + r"[A-Za-z0-9]{20,}")),
    ("Bearer credential", re.compile(r"Bearer\s+" + r"[A-Za-z0-9._-]{24,}")),
]

SKIP_DIRS = {".git", "__pycache__", ".venv"}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    errors = []

    for rel, expected in PROTOCOL_SHA256.items():
        path = ROOT / rel
        if not path.is_file():
            errors.append(f"Missing frozen protocol: {rel}")
        elif sha256_file(path) != expected:
            errors.append(f"Protocol SHA-256 mismatch: {rel}")

    for rel in BENCHMARK_MANIFESTS:
        manifest = ROOT / rel
        if not manifest.is_file():
            errors.append(f"Missing manifest: {rel}")
            continue
        base = manifest.parent
        for line in manifest.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            digest, name = line.split("  ", 1)
            target = base / name
            if not target.is_file():
                errors.append(f"Missing benchmark file: {base.relative_to(ROOT)}/{name}")
            elif sha256_file(target) != digest:
                errors.append(f"Benchmark SHA-256 mismatch: {base.relative_to(ROOT)}/{name}")

    for path in sorted(ROOT.rglob("*")):
        if any(part in SKIP_DIRS for part in path.parts) or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for label, pattern in FORBIDDEN_PATTERNS:
            if pattern.search(text):
                errors.append(f"Forbidden {label} in {path.relative_to(ROOT)}")

    if errors:
        for err in errors:
            print("FAIL:", err, file=sys.stderr)
        return 1

    print(
        f"PASS: {len(PROTOCOL_SHA256)} frozen protocol SHA-256s, "
        f"{len(BENCHMARK_MANIFESTS)} benchmark manifests, zero PII/secret leaks"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
