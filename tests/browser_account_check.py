"""Isolated browser check of operator account setup, session reload, logout and sign-in (OV-035).

Uses an in-process server and a temporary database; never touches the user's enterprise DB.
"""

import socket
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright


def main():
    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from omnivoice.app import create_app
    from omnivoice.config import Settings

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        settings = Settings(
            _env_file=None, database=Path(directory) / "account.db",
            admin_token="isolated-account-test-token", semantic_enabled=False,
        )
        while True:  # Chromium refuses "unsafe" ports (e.g. 6665-6669); retry until a safe one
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
        password = "correct-horse-battery"
        checks = []
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{port}")
            page.get_by_role("heading", name="Set up this OmniVoice server").wait_for()
            assert page.locator(".auth-mark img").evaluate("img => img.complete && img.naturalWidth > 0")
            page.fill("#auth-admin-token", "isolated-account-test-token")
            page.fill("#auth-name", "QA Owner")
            page.fill("#auth-email", "qa@example.com")
            page.fill("#auth-password", password)
            page.click("#auth-submit")
            disconnect = page.get_by_role("button", name="Disconnect", exact=True)
            disconnect.wait_for()
            checks.append("account setup")
            assert page.locator("#bookings-list").count() == 1
            checks.append("bookings panel")
            page.reload()
            disconnect.wait_for()
            checks.append("session survives reload")
            disconnect.click()
            page.get_by_role("heading", name="Sign in to your workspace").wait_for()
            checks.append("logout")

            # After setup the page is a client sign-in: no admin token field, token path tucked away.
            assert page.get_by_label("Administrator token").is_hidden()
            assert page.get_by_text("invite link that your OmniVoice team sends you").is_visible()
            assert page.get_by_role("button", name="Connect console", exact=True).is_hidden()
            page.get_by_role("button", name="Platform admin? Connect with a token").click()
            assert page.get_by_role("button", name="Connect console", exact=True).is_visible()
            page.get_by_role("button", name="Platform admin? Connect with a token").click()
            assert page.get_by_role("button", name="Connect console", exact=True).is_hidden()
            checks.append("client sign-in hides the token path behind a platform-admin toggle")
            page.fill("#auth-email", "qa@example.com")
            page.fill("#auth-password", "wrong-password-xx")
            page.click("#auth-submit")
            page.wait_for_selector("#auth-error:not(:empty)")
            assert page.inner_text("#auth-error") == "Email or password is incorrect"
            checks.append("rejected bad password")
            page.fill("#auth-password", password)
            page.click("#auth-submit")
            disconnect.wait_for()
            checks.append("sign in after reload+logout")
            new_password = "changed-passphrase-77"
            page.click("#change-password-button")
            page.fill("#modal input[name=current]", "wrong-current-pass")
            page.fill("#modal input[name=next]", new_password)
            page.fill("#modal input[name=confirm]", new_password)
            page.click("#submit-modal")
            page.wait_for_selector("#form-error:not(:empty)")
            assert page.inner_text("#form-error") == "Current password is incorrect"
            disconnect.wait_for()  # a wrong current password must not sign the user out
            page.fill("#modal input[name=current]", password)
            page.click("#submit-modal")
            page.get_by_text("Password changed").wait_for()
            checks.append("change own password")
            disconnect.click()
            page.get_by_role("heading", name="Sign in to your workspace").wait_for()
            page.fill("#auth-email", "qa@example.com")
            page.fill("#auth-password", password)
            page.click("#auth-submit")
            page.wait_for_selector("#auth-error:not(:empty)")
            page.fill("#auth-password", new_password)
            page.click("#auth-submit")
            disconnect.wait_for()
            checks.append("old password rejected, new password signs in")
            assert not errors, errors
            browser.close()
        server.should_exit = True
        print({"result": "passed", "checks": checks})


if __name__ == "__main__":
    main()
