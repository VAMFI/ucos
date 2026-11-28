from pathlib import Path
import os
import tempfile
from playwright.sync_api import sync_playwright

url = (Path(__file__).resolve().parents[1]/"docs/index.html").as_uri()
shots = Path(tempfile.mkdtemp(prefix="ucos-docs-smoke-"))
errors=[]
with sync_playwright() as p:
    browser_path=os.environ.get("UCOS_CHROMIUM_PATH")
    browser=p.chromium.launch(headless=True, **({"executable_path":browser_path} if browser_path else {}))
    page=browser.new_page(viewport={"width":1440,"height":1000},device_scale_factor=1)
    page.on("pageerror",lambda error: errors.append(str(error)))
    page.goto(url,wait_until="load")
    page.screenshot(path=str(shots/"desktop.png"),full_page=False)
    assert page.locator("#prompt").inner_text().startswith("Apply the attached")
    assert page.locator("#scope option[value=global]").is_disabled()
    page.select_option("#host","codex"); page.select_option("#scope","global")
    assert "CODEX_HOME" in page.locator("#prompt").inner_text()
    assert "only after I explicitly authorize" in page.locator("#prompt").inner_text()
    page.locator("#copy").click()
    assert "copied" in page.locator("#copy-status").inner_text().lower() or "selected" in page.locator("#copy-status").inner_text().lower()
    page.select_option("#host","antigravity");page.select_option("#scope","workspace")
    assert ".agents/rules/ucos.md" in page.locator("#prompt").inner_text()
    page.select_option("#scenario","parallel")
    assert "Direct staged" in page.locator("#route").inner_text()
    page.check("#delegation")
    assert "Bounded delegation" in page.locator("#route").inner_text()
    page.select_option("#scenario","repeat");page.check("#capability")
    assert "Reuse the approved" in page.locator("#route").inner_text()
    page.select_option("#scenario","conflict");page.check("#reviewer")
    assert "Independent evaluation" in page.locator("#route").inner_text()
    for cb in page.locator("#gates input").all(): cb.check()
    assert "Eligible for authorized promotion" in page.locator("#gate-result").inner_text()
    page.locator("#reset-gates").click()
    assert "0 / 5" in page.locator("#gate-result").inner_text()
    for ver in ("v0.1","v0.2","v0.3","v0.4","v0.4.2"):
        page.locator(f'#experiments button[data-version="{ver}"]').click()
        assert ver in page.locator("#evidence-content").inner_text()
    assert "disabled in every arm" in page.locator("#evidence-content").inner_text()
    page.locator('#experiments button[data-version="v0.4"]').click()
    assert "69.98s" in page.locator("#evidence-content").inner_text()
    page.locator("#evidence").scroll_into_view_if_needed()
    page.screenshot(path=str(shots/"evidence.png"),full_page=False)
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    for width in (360,390,768,1024,1280):
        page.set_viewport_size({"width":width,"height":844});page.goto(url)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width,page.evaluate("document.documentElement.scrollWidth"))
        if width==390: page.screenshot(path=str(shots/"mobile.png"),full_page=False)
    assert not errors, errors
    browser.close()
print("PASS: desktop/mobile rendering 360–1440 px; host/scope options; all route branches sampled; promotion/reset; all five research views; copy fallback or clipboard; no page errors or horizontal document overflow")

print("Screenshots:", shots)
