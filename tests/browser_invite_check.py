"""Isolated browser check of client onboarding by invite link (OV-088).

Flow: the platform admin creates a client and a one-time owner invite; the hospital's owner opens
the link, creates an account without any server token, sees only their own client and none of the
platform controls, invites a staff member, who joins the same way; a used link is refused. Uses an
in-process server and a temporary database. Evidence class: automated browser check against a
local temporary instance.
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

ADMIN_TOKEN = "isolated-invite-test-token"
OWNER = ("owner@sunrise.example", "lantern-orchard-shelf-1")
STAFF = ("desk@sunrise.example", "pebble-harbor-signal-2")


def api(port, path, body):
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(), method="POST",
        headers={"Authorization": f"Bearer {ADMIN_TOKEN}", "Content-Type": "application/json"},
    )
    return json.load(urllib.request.urlopen(request, timeout=10))


def join(page, link, name, email, password, title):
    page.goto("about:blank")
    page.goto(link)
    page.get_by_role("heading", name=title).wait_for()
    assert page.locator("#auth-admin-token").is_hidden(), "an invite must never ask for the admin token"
    assert "invite" not in page.url, "the token must leave the address bar"
    page.fill("#auth-name", name)
    page.fill("#auth-email", email)
    page.fill("#auth-password", password)
    page.click("#auth-submit")
    page.get_by_role("button", name="Disconnect", exact=True).wait_for()


def main():
    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from omnivoice.app import create_app
    from omnivoice.config import Settings

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        settings = Settings(
            _env_file=None, database=Path(directory) / "invite.db",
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
        sunrise = api(port, "/api/tenants", {"name": "Sunrise Clinic", "greeting": "Hello and welcome"})
        api(port, "/api/tenants", {"name": "Other Clinic", "greeting": "Hello and welcome"})
        owner_token = api(port, f"/api/tenants/{sunrise['id']}/invites", {"role": "owner"})["token"]
        base = f"http://127.0.0.1:{port}"

        checks = []
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))

            join(page, f"{base}/#invite={owner_token}", "Sunrise Owner", *OWNER, "Join Sunrise Clinic")
            checks.append("owner joins by link without the admin token")

            options = page.locator("#tenant-picker option").all_inner_texts()
            assert options == ["Select a client", "Sunrise Clinic"], options
            checks.append("owner sees only their own client")

            assert page.locator('.nav[data-page="team"]').is_visible()
            assert page.locator("#primary-action").is_hidden()  # no "New client" for a client owner
            page.click('.nav[data-page="lines"]')
            assert page.locator("#primary-action").is_hidden()  # phone lines stay with the platform admin
            checks.append("no platform controls for a client owner")

            page.click('.nav[data-page="overview"]')
            page.locator("#invite-button").wait_for(state="visible")
            page.click("#invite-button")
            role_options = page.locator("#modal select[name=role] option").all_inner_texts()
            assert not any(label.startswith("Client owner") for label in role_options), role_options
            page.select_option("#modal select[name=role]", "operator")
            page.click("#submit-modal")
            page.get_by_role("heading", name="Invite link ready").wait_for()
            link = page.locator("#modal .secret-output").inner_text().strip()
            assert "#invite=" in link, link
            checks.append("owner invites staff (cannot mint another owner)")
            page.click("#cancel-modal")

            page.get_by_role("button", name="Disconnect", exact=True).click()
            page.get_by_role("heading", name="Sign in to your workspace").wait_for()

            join(page, link, "Front Desk", *STAFF, "Join Sunrise Clinic")
            assert page.locator("#invite-button").is_hidden()  # operators cannot invite
            assert page.locator('.nav[data-page="team"]').is_hidden()  # operators cannot manage staff
            checks.append("staff joins by link and cannot invite")

            # Client owner signs back in, opens Team, sees staff, and removes Front Desk.
            page.get_by_role("button", name="Disconnect", exact=True).click()
            page.get_by_role("heading", name="Sign in to your workspace").wait_for()
            page.fill("#auth-email", OWNER[0])
            page.fill("#auth-password", OWNER[1])
            page.click("#auth-submit")
            page.get_by_role("button", name="Disconnect", exact=True).wait_for()
            page.click('.nav[data-page="team"]')
            assert page.locator("#add-member").is_hidden()
            assert page.locator("#team-audit-section").is_hidden()
            page.locator("#invite-staff").wait_for(state="visible")
            page.locator("#team-list").get_by_role("cell", name=OWNER[0]).wait_for()
            page.locator("#team-list").get_by_role("cell", name=STAFF[0]).wait_for()
            assert page.locator("[data-staff-remove]").count() == 1
            page.locator("[data-staff-remove]").first.click()
            page.get_by_role("heading", name="Remove this staff member?").wait_for()
            page.click("#submit-modal")
            page.locator("#team-list").get_by_role("cell", name=STAFF[0]).wait_for(state="detached")
            checks.append("client-owner lists and removes own staff")

            page.get_by_role("button", name="Disconnect", exact=True).click()
            page.goto("about:blank")
            page.goto(link)
            page.wait_for_selector("#auth-error:not(:empty)")
            assert "invalid, used or expired" in page.locator("#auth-error").inner_text()
            checks.append("a used link is refused")

            assert not errors, errors
            browser.close()
        server.should_exit = True
        print({"result": "passed", "checks": checks})


if __name__ == "__main__":
    main()
