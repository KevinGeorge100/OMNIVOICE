"""Offline owner-password reset (OV-052).

    python -m omnivoice.reset_owner

Run on the server by someone who already has shell access to the database. It prompts for the new
password (twice, without echo), replaces the owner's password hash, signs the owner out everywhere
and records an audit row. It never creates a database and never prints the password.
`--password-stdin` reads the password from standard input instead, for scripted use.
"""
import argparse
import getpass
import json
import sqlite3
import sys
import time
from uuid import uuid4

from .config import Settings
from .passwords import MAX_LENGTH, MIN_LENGTH, weakness
from .store import password_hash


def main(argv=None, settings=None, stdin_lines=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m omnivoice.reset_owner", description=__doc__.split("\n\n")[0])
    parser.add_argument("--password-stdin", action="store_true", help="read the new password from standard input")
    args = parser.parse_args(argv)
    settings = settings or Settings()
    path = settings.database
    if not path.exists():
        print(f"No database at {path}. Nothing was changed.", file=sys.stderr)
        return 2
    connection = sqlite3.connect(path)
    try:
        owner = connection.execute("SELECT id,email FROM users WHERE role='owner' LIMIT 1").fetchone()
    except sqlite3.OperationalError:
        owner = None
    if not owner:
        connection.close()
        print("No owner account exists. Use first-time setup instead. Nothing was changed.", file=sys.stderr)
        return 2
    if args.password_stdin:
        lines = stdin_lines if stdin_lines is not None else [sys.stdin.readline().rstrip("\r\n")]
        password = lines[0] if lines else ""
    else:
        password = getpass.getpass(f"New password for {owner[1]}: ")
        if password != getpass.getpass("Repeat the new password: "):
            connection.close()
            print("The passwords did not match. Nothing was changed.", file=sys.stderr)
            return 1
    problem = None
    if not MIN_LENGTH <= len(password) <= MAX_LENGTH:
        problem = f"The password must be {MIN_LENGTH} to {MAX_LENGTH} characters."
    else:
        problem = weakness(password, owner[1])
    if problem:
        connection.close()
        print(problem + " Nothing was changed.", file=sys.stderr)
        return 1
    hashed = password_hash(password)
    try:
        with connection:  # one transaction: the reset, the sign-out and its audit row, or nothing
            connection.execute("UPDATE users SET password_hash=? WHERE id=?", (hashed, owner[0]))
            connection.execute("DELETE FROM sessions WHERE user_id=?", (owner[0],))
            connection.execute(
                "INSERT INTO audit_log VALUES (?,?,?,?,?,?,?)",
                (uuid4().hex, time.time(), "offline-reset", "user.password_reset_offline",
                 owner[0], owner[1], json.dumps({"sessions_revoked": True})),
            )
    except sqlite3.OperationalError as error:
        print(f"The database is not ready ({error}). Start the server once, then retry. Nothing was changed.",
              file=sys.stderr)
        return 2
    finally:
        connection.close()
    print(f"Password reset for {owner[1]}. All of their sessions were signed out.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
