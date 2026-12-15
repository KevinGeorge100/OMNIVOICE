"""Isolated browser check of the Team panel and role-aware console (OV-047).

Flow: owner signs up, adds a read-only member for one enterprise, the member signs in and sees a
restricted console, the owner promotes them to admin, then removes them. Uses an in-process server
and a temporary database; never touches the user's enterprise DB. Evidence class: automated browser
check against a local temporary instance.
"""

import json
import socket
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

ADMIN_TOKEN = "isolated-team-test-token"
OWNER = ("owner@example.com", "lantern-orchard-shelf-1")
MEMBER = ("viewer@example.com", "pebble-harbor-signal-2")


def api(port, path, body):
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(), method="POST",
        headers={"Authorization": f"Bearer {ADMIN_TOKEN}", "Content-Type": "application/json"},
    )
    return json.load(urllib.request.urlopen(request, timeout=10))


def sign_in(page, email, password):
    page.get_by_role("heading", name="Sign in to your workspace").wait_for()
    page.fill("#auth-email", email)
    page.fill("#auth-password", password)
    page.click("#auth-submit")
    page.get_by_role("button", name="Disconnect", exact=True).wait_for()


def sign_out(page):
    page.get_by_role("button", name="Disconnect", exact=True).click()
    page.get_by_role("heading", name="Sign in to your workspace").wait_for()


def main():
    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from omnivoice.app import create_app
    from omnivoice.config import Settings

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        settings = Settings(
            _env_file=None, database=Path(directory) / "team.db",
            admin_token=ADMIN_TOKEN, semantic_enabled=False,
        )
        while True:  # Chromium refuses "unsafe" ports; retry until a safe one
            listener = socket.socket()
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
            if port >= 10000:
                break
            listener.close()
        listener.listen(128)
        server = uvicorn.Server(uvicorn.Config(
            create_app(settings), host="127.0.0.1", port=port, access_log=False, log_level="warning",
        ))
        threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True).start()
        for _ in range(60):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=0.5)
                break
            except OSError:
                time.sleep(0.25)
        for name in ("Clinic A", "Clinic B"):
            api(port, "/api/tenants", {"name": name, "greeting": "Hello and welcome"})

        checks = []
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{port}")
            page.get_by_role("heading", name="Prove you run this server").wait_for()
            page.fill("#auth-admin-token", ADMIN_TOKEN)
            page.click("#auth-submit")
            page.get_by_role("heading", name="Create your owner account").wait_for()
            page.fill("#auth-name", "Owner")
            page.fill("#auth-email", OWNER[0])
            page.fill("#auth-password", OWNER[1])
            page.click("#auth-submit")
            page.get_by_role("button", name="Open the console").click()
            page.get_by_role("button", name="Disconnect", exact=True).wait_for()

            team_nav = page.locator('.nav[data-page="team"]')
            team_nav.wait_for(state="visible")
            checks.append("owner sees Team")
            team_nav.click()
            page.get_by_role("cell", name=OWNER[0]).wait_for()  # the owner is always listed
            assert page.locator("[data-member-edit]").count() == 0
            page.click("#add-member")
            page.fill("#modal input[name=name]", "Vera Viewer")
            page.fill("#modal input[name=email]", MEMBER[0])
            page.fill("#modal input[name=password]", MEMBER[1])
            page.select_option("#modal select[name=role]", "read-only")
            page.get_by_label("Clinic A").check()
            page.click("#submit-modal")
            page.locator("#team-list").get_by_role("cell", name=MEMBER[0]).wait_for()
            page.get_by_role("cell", name="Added member").wait_for()  # audit trail row
            activity = page.inner_text("#audit-list")
            assert "Created client" in activity and "Clinic A" in activity, activity  # Enterprise column
            assert "Clinic A" in page.inner_text("#team-list")
            assert "Clinic B" not in page.inner_text("#team-list")
            checks.append("owner adds read-only member")

            sign_out(page)
            sign_in(page, *MEMBER)
            assert not page.locator('.nav[data-page="team"]').is_visible()
            options = page.locator("#tenant-picker option").all_inner_texts()
            assert options == ["Select a client", "Clinic A"], options
            page.click('.nav[data-page="lines"]')
            assert not page.locator("#primary-action").is_visible()
            page.click('.nav[data-page="knowledge"]')
            assert not page.locator("#add-faq").is_visible()
            assert page.locator("[data-connection]").count() == 0
            assert page.locator("[data-delete]").count() == 0
            page.click('.nav[data-page="overview"]')
            assert not page.locator("#setup-button").is_visible()
            checks.append("read-only member sees a restricted console")
            sign_out(page)

            sign_in(page, *OWNER)
            page.click('.nav[data-page="team"]')
            page.click("[data-member-edit]")
            page.select_option("#modal select[name=role]", "operator")
            page.click("#submit-modal")
            page.get_by_role("cell", name="operator", exact=True).wait_for()
            sign_out(page)
            sign_in(page, *MEMBER)
            assert not page.locator('.nav[data-page="team"]').is_visible()
            assert not page.locator("#setup-button").is_visible()
            page.click('.nav[data-page="lines"]')
            assert not page.locator("#primary-action").is_visible()
            assert page.locator("[data-connection]").count() == 0
            page.click('.nav[data-page="knowledge"]')
            assert not page.locator("#add-faq").is_visible()
            checks.append("operator member does not see admin controls")
            sign_out(page)

            sign_in(page, *OWNER)
            page.click('.nav[data-page="team"]')
            page.click("[data-member-edit]")
            page.select_option("#modal select[name=role]", "admin")
            page.click("#submit-modal")
            page.get_by_text("All clients").wait_for()
            checks.append("owner promotes member to admin")
            sign_out(page)
            sign_in(page, *MEMBER)
            assert not page.locator('.nav[data-page="team"]').is_visible()
            options = page.locator("#tenant-picker option").all_inner_texts()
            assert sorted(options) == ["Clinic A", "Clinic B", "Select a client"], options
            page.click('.nav[data-page="lines"]')
            assert page.locator("#primary-action").is_visible()
            checks.append("admin member sees every enterprise")
            sign_out(page)

            sign_in(page, *OWNER)
            page.click('.nav[data-page="team"]')
            page.click("[data-member-remove]")
            page.click("#submit-modal")
            page.wait_for_selector("[data-member-remove]", state="detached")
            sign_out(page)
            page.fill("#auth-email", MEMBER[0])
            page.fill("#auth-password", MEMBER[1])
            page.click("#auth-submit")
            page.wait_for_selector("#auth-error:not(:empty)")
            checks.append("removed member cannot sign in")
            assert not errors, errors
            browser.close()
        server.should_exit = True
        print({"result": "passed", "checks": checks})


if __name__ == "__main__":
    main()
