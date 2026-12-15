"""Isolated browser check of the client setup checklist (OV-089).

A hospital owner joins by invite and works through the clinic checklist: progress is derived from
real data (so it survives a reload), steps unlock in order, and the phone-line step says it is done
by the OmniVoice team. Temporary in-process server and database. Evidence class: automated browser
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

ADMIN_TOKEN = "isolated-wizard-test-token"


def api(port, path, body):
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(), method="POST",
        headers={"Authorization": f"Bearer {ADMIN_TOKEN}", "Content-Type": "application/json"},
    )
    return json.load(urllib.request.urlopen(request, timeout=10))


def step(page, label):
    return page.locator(".check-item", has_text=label)


def main():
    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from omnivoice.app import create_app
    from omnivoice.config import Settings

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        settings = Settings(
            _env_file=None, database=Path(directory) / "wizard.db",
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
        tenant = api(port, "/api/tenants", {
            "name": "Sunrise Clinic", "greeting": "Hello and welcome", "vertical": "clinic",
        })
        token = api(port, f"/api/tenants/{tenant['id']}/invites", {"role": "owner"})["token"]

        checks = []
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{port}/#invite={token}")
            page.get_by_role("heading", name="Join Sunrise Clinic").wait_for()
            page.fill("#auth-name", "Sunrise Owner")
            page.fill("#auth-email", "owner@sunrise.example")
            page.fill("#auth-password", "lantern-orchard-shelf-1")
            page.click("#auth-submit")
            page.get_by_role("button", name="Disconnect", exact=True).wait_for()
            page.select_option("#tenant-picker", label="Sunrise Clinic")

            progress = page.locator("#checklist-progress-label")
            page.locator("#checklist-progress-label", has_text="of 6").wait_for()
            assert "1 of 6" in progress.inner_text(), progress.inner_text()
            assert step(page, "Add your doctors").locator("button").is_enabled()
            assert step(page, "appointment slots").locator("button").is_disabled()  # needs a doctor first
            assert "Add a doctor first" in step(page, "appointment slots").inner_text()
            line = step(page, "Connect your phone number").locator("button")
            assert line.is_disabled() and "By OmniVoice" in line.inner_text()
            checks.append("checklist starts at 1 of 6 and gates steps by role and order")

            step(page, "Add your doctors").locator("button").click()
            page.fill("#modal input[name=name]", "Dr. Asha Menon")
            page.fill("#modal input[name=department]", "Paediatrics")
            page.click("#submit-modal")
            page.locator("#checklist-progress-label", has_text="2 of 6").wait_for()
            checks.append("adding a doctor advances the checklist")

            step(page, "appointment slots").locator("button").click()
            page.fill("#modal input[name=start]", "2030-01-07T10:00")
            page.click("#submit-modal")
            page.locator("#checklist-progress-label", has_text="3 of 6").wait_for()
            checks.append("adding a slot advances the checklist")

            step(page, "approved answers").locator("button").click()
            assert page.locator("#faq-suggestions option").count() == 7
            page.fill("#modal input[name=question]", "What are your opening hours?")
            page.fill("#modal textarea[name=answer]", "Nine to five, Monday to Saturday.")
            page.check("#modal input[name=approved]")
            page.click("#submit-modal")
            page.locator("#checklist-progress-label", has_text="4 of 6").wait_for()
            checks.append("suggested questions offered; an approved answer advances the checklist")

            page.reload()
            page.locator("#checklist-progress-label", has_text="4 of 6").wait_for()
            checks.append("progress survives a reload (derived from data)")

            assert not errors, errors
            browser.close()
        server.should_exit = True
        print({"result": "passed", "checks": checks})


if __name__ == "__main__":
    main()
