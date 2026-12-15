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
            page.get_by_role("heading", name="Prove you run this server").wait_for()
            assert page.locator(".auth-mark img").evaluate("img => img.complete && img.naturalWidth > 0")
            assert page.locator('#auth-steps li[aria-current="step"]').inner_text().strip().endswith("Server")
            assert page.locator("#auth-email").is_hidden() and page.locator("#auth-password").is_hidden()
            # Step 1: a wrong token is refused here, before any account details are asked for.
            page.fill("#auth-admin-token", "not-the-token")
            page.click("#auth-submit")
            page.wait_for_selector("#auth-error:not(:empty)")
            assert "not correct" in page.locator("#auth-error").inner_text()
            page.get_by_role("heading", name="Prove you run this server").wait_for()
            # The token can be revealed and hidden.
            assert page.locator("#auth-admin-token").get_attribute("type") == "password"
            page.locator('[data-reveal="auth-admin-token"]').click()
            assert page.locator("#auth-admin-token").get_attribute("type") == "text"
            page.locator('[data-reveal="auth-admin-token"]').click()
            page.fill("#auth-admin-token", "isolated-account-test-token")
            page.click("#auth-submit")
            # Step 2: account details, with a live password rule and a way back.
            page.get_by_role("heading", name="Create your owner account").wait_for()
            assert page.locator("#auth-admin-token").is_hidden()
            page.fill("#auth-password", "short")
            assert "5 of 12" in page.locator("#auth-password-rules").inner_text()
            page.get_by_role("button", name="Back").click()
            page.get_by_role("heading", name="Prove you run this server").wait_for()
            page.click("#auth-submit")
            page.get_by_role("heading", name="Create your owner account").wait_for()
            page.fill("#auth-name", "QA Owner")
            page.fill("#auth-email", "qa@example.com")
            page.fill("#auth-password", password)
            assert "12 or more" in page.locator("#auth-password-rules").inner_text()
            page.click("#auth-submit")
            # Step 3: ready, then the console opens.
            page.get_by_role("heading", name="You are all set").wait_for()
            page.get_by_role("button", name="Open the console").click()
            disconnect = page.get_by_role("button", name="Disconnect", exact=True)
            disconnect.wait_for()
            checks.append("guided setup: token checked first, account, ready, console")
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
