"""Offline documentation integrity checks; run from any directory."""
import hashlib
import json
import re
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
EXPECTED = "e4206e69707ce6b8fd995a6e057e089339c8c4691166517f19ded8d660ba68b9"
errors = []
p = DOCS / "protocol/universal-chief-of-staff-v0.4.md"
if hashlib.sha256(p.read_bytes()).hexdigest() != EXPECTED:
    errors.append("Frozen protocol checksum mismatch")
class Page(HTMLParser):
    def __init__(self):
        super().__init__(); self.ids=set(); self.links=[]; self.embedded=""; self.reading=False
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if "id" in a:
            if a["id"] in self.ids: errors.append("Duplicate id: "+a["id"])
            self.ids.add(a["id"])
        for key in ("href","src"):
            if key in a: self.links.append(a[key])
        if tag=="script" and a.get("id")=="research-data": self.reading=True
    def handle_data(self, d):
        if self.reading: self.embedded+=d
    def handle_endtag(self, tag):
        if tag=="script": self.reading=False
page=Page(); page.feed((DOCS/"index.html").read_text())
def check_link(source, link):
    if link.startswith(("https://","http://","mailto:")): return
    u=urlsplit(link)
    if u.scheme or u.netloc: return
    dest=source.parent/unquote(u.path) if u.path else source
    if not dest.exists(): errors.append(f"Missing link {source.relative_to(ROOT)}: {link}")
    if dest==DOCS/"index.html" and u.fragment and u.fragment not in page.ids:
        errors.append(f"Missing HTML anchor: {link}")
for link in page.links: check_link(DOCS/"index.html",link)
for md in ROOT.rglob("*.md"):
    if md==p: continue  # frozen upstream protocol is not altered
    body=md.read_text()
    for link in re.findall(r"\]\(([^)\s]+)\)|(?:href|src)=\"([^\"]+)\"",body):
        check_link(md,link[0] or link[1])
data=json.loads((DOCS/"research-data.json").read_text())
if data!=json.loads(page.embedded): errors.append("Evidence data does not match HTML")
v4=data["v0.4"]
if sum(a["pass"] for a in v4["arms"])!=v4["pass"] or v4["pass"]+v4["review"]!=v4["trials"] or sum(a["sessions"] for a in v4["arms"])!=v4["sessions"]:
    errors.append("v0.4 aggregate inconsistency")
if not (DOCS/".nojekyll").is_file(): errors.append("Missing .nojekyll")
for error in errors: print("FAIL:",error)
if errors: raise SystemExit(1)
print("PASS: frozen protocol SHA-256, relative links, unique HTML IDs, embedded data, v0.4 totals, static Pages marker")
