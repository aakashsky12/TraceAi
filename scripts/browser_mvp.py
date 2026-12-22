"""Browser smoke exercise for the investigation workflow; requires Playwright."""
import json,os,uuid
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
base=os.getenv("TRACEAI_SMOKE_URL","http://localhost:3000")
screens=os.getenv("TRACEAI_SCREENSHOTS")
with sync_playwright() as pw:
    opts={}
    if os.getenv("TRACEAI_CHROMIUM"):
        opts={"executable_path":os.environ["TRACEAI_CHROMIUM"],"args":["--no-sandbox","--disable-dev-shm-usage","--disable-gpu","--single-process"]}
    browser=pw.chromium.launch(**opts)
    page=browser.new_page(viewport={"width":1440,"height":1000},accept_downloads=True)
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto(base)
    expect(page.get_by_role("heading",name="Sign in to TraceAI")).to_be_visible()
    if screens:
        Path(screens).mkdir(parents=True,exist_ok=True)
        page.screenshot(path=str(Path(screens)/"login.png"))
    page.get_by_role("button",name="Create an account").click()
    page.get_by_label("Full name").fill("Demo Engineer")
    page.get_by_label("Workspace name").fill("TraceAI Lab")
    email="mvp-"+uuid.uuid4().hex+"@example.com"
    password=uuid.uuid4().hex
    page.get_by_label("Email address").fill(email)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button",name="Create workspace").click()
    expect(page.get_by_role("heading",name="Engineering overview")).to_be_visible()
    page.get_by_role("button",name="New project").click()
    page.get_by_label("Application name").fill("Billing Platform")
    page.get_by_role("dialog").get_by_role("button",name="Create project").click()
    expect(page.get_by_text("Billing Platform")).to_be_visible()
    page.get_by_role("button",name="Overview",exact=True).click()
    expect(page.get_by_role("heading",name="Engineering overview")).to_be_visible()
    if screens: page.screenshot(path=str(Path(screens)/"overview.png"),full_page=True)
    page.get_by_role("button",name="Investigator",exact=True).click()
    expect(page.get_by_role("heading",name="Investigator",exact=True)).to_be_visible()
    page.get_by_role("button",name="Load demo").click()
    expect(page.get_by_role("status")).to_contain_text("Synthetic incident loaded")
    page.get_by_role("button",name="Run investigation").click()
    expect(page.get_by_role("heading",name="Database connection pool exhaustion",exact=True).first).to_be_visible(timeout=15000)
    expect(page.get_by_role("status")).to_contain_text("Investigation saved")
    if screens:
        Path(screens).mkdir(parents=True,exist_ok=True)
        page.screenshot(path=str(Path(screens)/"investigation.png"),full_page=True)
    page.get_by_role("button",name="log evidence",exact=True).click()
    expect(page.get_by_text("QueuePool limit reached",exact=False).first).to_be_visible()
    page.get_by_role("button",name="code evidence",exact=True).click()
    expect(page.get_by_text("C01 · database.py",exact=False)).to_be_visible()
    if screens: page.screenshot(path=str(Path(screens)/"code-evidence.png"),full_page=True)
    with page.expect_download() as download:
        page.get_by_role("button",name="Export JSON").click()
    data=json.loads(download.value.path().read_text())
    assert data["report"]["hypotheses"][0]["key"]=="database_pool"
    with page.expect_download() as markdown:
        page.get_by_role("button",name="Export Markdown").click()
    md=markdown.value.path().read_text()
    assert "Ranked hypotheses" in md and "Supporting logs" in md and "Limitations" in md
    page.get_by_role("button",name="Log explorer").click()
    page.get_by_label("Search logs").fill("QueuePool")
    page.get_by_role("button",name="Search",exact=True).click()
    expect(page.get_by_text("1–20 of 20 matches")).to_be_visible()
    expect(page.get_by_text("QueuePool limit reached",exact=False).first).to_be_visible()
    page.get_by_label("Severity filter").select_option("INFO")
    expect(page.get_by_text("No matching log records.")).to_be_visible()
    page.get_by_label("Log contents").fill("2026-12-21T12:00:00Z ERROR ReadTimeout upstream timeout\n2026-12-21T12:00:02Z INFO recovered")
    page.get_by_role("button",name="Import log batch").click()
    expect(page.get_by_role("status")).to_contain_text("Log batch imported")
    expect(page.get_by_text("ReadTimeout upstream timeout",exact=True)).to_be_visible()
    page.get_by_role("button",name="Source code",exact=True).click()
    page.locator('input[type=file][multiple]').set_input_files({"name":"api.py","mimeType":"text/plain","buffer":b"def fetch():\n    return httpx.get(URL, timeout=2)\n# ReadTimeout upstream timeout"})
    page.get_by_role("button",name="Upload source files").click()
    expect(page.get_by_role("status")).to_contain_text("Source snapshot imported")
    expect(page.get_by_text("api.py",exact=True)).to_be_visible()
    page.get_by_role("button",name="Run investigation").click()
    expect(page.get_by_role("heading",name="Upstream service timeout",exact=True).first).to_be_visible(timeout=15000)
    page.get_by_role("button",name="compare",exact=True).click()
    page.get_by_label("Baseline investigation").select_option(index=1)
    expect(page.get_by_text("Not reported in current",exact=True)).to_be_visible()
    expect(page.get_by_text("Newly reported",exact=True)).to_be_visible()
    expect(page.get_by_text("+41.67 pp",exact=True)).to_be_visible()
    if screens: page.screenshot(path=str(Path(screens)/"comparison.png"),full_page=True)
    page.set_viewport_size({"width":390,"height":844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    if screens:page.screenshot(path=str(Path(screens)/"mobile.png"),full_page=True)
    page.set_viewport_size({"width":1440,"height":1000})
    page.get_by_role("button",name="Sign out").click()
    expect(page.get_by_role("heading",name="Sign in to TraceAI")).to_be_visible()
    page.get_by_label("Email address").fill(email)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button",name="Sign in",exact=True).click()
    expect(page.get_by_role("heading",name="Engineering overview")).to_be_visible()
    page.get_by_role("button",name="Investigator",exact=True).click()
    expect(page.get_by_role("button",name="2 error",exact=False)).to_have_count(0) # no fabricated report
    expect(page.get_by_role("button",name="1 error/critical events in 2 records.",exact=False)).to_be_visible()
    assert not errors,errors
    browser.close()
    print("MVP browser flow passed: demo, investigation, evidence, JSON and Markdown export, full-batch search, comparison, manual uploads, mobile, login and persistence.")
