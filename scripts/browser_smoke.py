"""Optional browser smoke test against a running TraceAI instance.
Install playwright and run python -m playwright install chromium first.
Creates a unique test account and project. No deletion API in Phase 1.
"""
import os
import uuid
from playwright.sync_api import sync_playwright, expect

base = os.getenv("TRACEAI_SMOKE_URL", "http://localhost:3000")
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width":1440,"height":900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base)
    expect(page.get_by_role("heading",name="Sign in to TraceAI")).to_be_visible()
    page.get_by_role("button",name="Create an account").click()
    page.get_by_label("Full name").fill("Browser Test")
    page.get_by_label("Workspace name").fill("Engineering Lab")
    email = "browser-"+uuid.uuid4().hex+"@example.com"
    password = uuid.uuid4().hex
    page.get_by_label("Email address").fill(email)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button",name="Create workspace").click()
    expect(page.get_by_role("heading",name="Engineering overview")).to_be_visible()
    page.get_by_role("button",name="New project").click()
    page.get_by_label("Application name").fill("MatchLedger API")
    page.get_by_label("Description").fill("Invoice reconciliation service")
    page.get_by_label("Environment").select_option("staging")
    page.get_by_role("dialog").get_by_role("button",name="Create project").click()
    expect(page.get_by_role("cell",name="MatchLedger API Invoice reconciliation service")).to_be_visible()
    page.get_by_role("button",name="Overview").click()
    expect(page.get_by_text("MatchLedger API")).to_be_visible()
    page.get_by_role("button",name="Audit log").click()
    expect(page.get_by_text("project.created")).to_be_visible()
    page.get_by_role("button",name="Members").click()
    expect(page.get_by_text(email)).to_be_visible()
    page.get_by_role("button",name="Sign out").click()
    expect(page.get_by_role("heading",name="Sign in to TraceAI")).to_be_visible()
    page.get_by_label("Email address").fill(email)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button",name="Sign in",exact=True).click()
    expect(page.get_by_text("MatchLedger API")).to_be_visible()
    page.set_viewport_size({"width":390,"height":844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert not errors, errors
    print("Browser smoke test passed.")
    browser.close()
