"""Private, bounded control-plane helpers for the local Vobiz demonstration.

No command prints a routing URL, line secret, credential, caller data, or raw
provider response. The phone call path remains in the existing application.
"""

import argparse
import json
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from omnivoice.config import Settings  # noqa: E402
from omnivoice.demo_fixture import FAQS, LEAD_REFERENCE, MARKER, ZONE, _slot_times  # noqa: E402
from omnivoice.vobiz_url import vobiz_answer_url  # noqa: E402


def _database(settings: Settings, env_file: Path) -> Path:
    path = settings.database
    return path if path.is_absolute() else (env_file.parent / path).resolve()


def _fixture(db: sqlite3.Connection) -> tuple[str, str, str]:
    matches = []
    for tenant_id, raw in db.execute("SELECT id,config FROM tenants"):
        try:
            if json.loads(raw).get("demo_fixture") == MARKER:
                matches.append(tenant_id)
        except (TypeError, ValueError):
            continue
    if len(matches) != 1:
        raise ValueError("Expected exactly one marked synthetic demo tenant")
    lines = db.execute(
        "SELECT id,stream_secret FROM lines WHERE tenant_id=? AND provider='vobiz'",
        (matches[0],),
    ).fetchall()
    if len(lines) != 1 or not lines[0][1] or len(lines[0][1]) < 32:
        raise ValueError("Expected one configured Vobiz line on the marked demo tenant")
    return matches[0], lines[0][0], lines[0][1]


def _read_line(settings: Settings, env_file: Path) -> tuple[str, str]:
    path = _database(settings, env_file)
    if not path.is_file():
        raise ValueError("Configured database is missing")
    with closing(sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        _, line_id, secret = _fixture(db)
        return line_id, secret


def _fixture_state(settings: Settings, env_file: Path) -> tuple[int, int, int]:
    path = _database(settings, env_file)
    if not path.is_file():
        raise ValueError("Configured database is missing")
    with closing(sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        tenant_id, _, _ = _fixture(db)
        active = db.execute(
            "SELECT count(*) FROM calls WHERE tenant_id=? AND (status='active' OR ended IS NULL)",
            (tenant_id,),
        ).fetchone()[0]
        pending = db.execute(
            "SELECT count(*) FROM actions WHERE tenant_id=? AND status IN ('staged','armed','executing')",
            (tenant_id,),
        ).fetchone()[0]
        bookings = db.execute(
            "SELECT count(*) FROM demo_bookings WHERE tenant_id=?", (tenant_id,)
        ).fetchone()[0]
    return active, pending, bookings


def _reset(settings: Settings, env_file: Path) -> None:
    """Refresh the fixture; archive committed booking evidence before clearing it."""
    path = _database(settings, env_file)
    if not path.is_file():
        raise ValueError("Configured database is missing; reset will not create one")
    with closing(sqlite3.connect(path, timeout=5)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        tenant_id, _, _ = _fixture(db)
        if db.execute(
            "SELECT 1 FROM calls WHERE tenant_id=? AND (status='active' OR ended IS NULL) LIMIT 1",
            (tenant_id,),
        ).fetchone():
            raise ValueError("An active demo call exists; reset refused")
        if db.execute(
            "SELECT 1 FROM actions WHERE tenant_id=? AND status='executing' LIMIT 1",
            (tenant_id,),
        ).fetchone():
            raise ValueError("An executing action needs manual review; reset refused")
        booking_count = db.execute(
            "SELECT count(*) FROM demo_bookings WHERE tenant_id=?", (tenant_id,)
        ).fetchone()[0]
        if booking_count:
            archive_dir = env_file.parent / "logs" / "demo" / "archives"
            archive_dir.mkdir(parents=True, exist_ok=True)
            archive = archive_dir / f"demo-before-reset-{int(time.time())}-{uuid4().hex[:8]}.db"
            with closing(sqlite3.connect(archive)) as snapshot:
                # Archive only the synthetic booking evidence. A whole-database
                # backup would duplicate carrier secrets and other tenants.
                snapshot.execute(
                    "CREATE TABLE demo_bookings (id TEXT,tenant_id TEXT,lead_id TEXT,"
                    "slot_id TEXT,call_id TEXT,status TEXT,created_at REAL)"
                )
                snapshot.execute(
                    "CREATE TABLE demo_slots (id TEXT,tenant_id TEXT,start_at TEXT,"
                    "end_at TEXT,status TEXT,created_at REAL)"
                )
                snapshot.executemany(
                    "INSERT INTO demo_bookings VALUES (?,?,?,?,?,?,?)",
                    db.execute(
                        "SELECT * FROM demo_bookings WHERE tenant_id=?", (tenant_id,)
                    ).fetchall(),
                )
                snapshot.executemany(
                    "INSERT INTO demo_slots VALUES (?,?,?,?,?,?)",
                    db.execute(
                        "SELECT * FROM demo_slots WHERE tenant_id=? AND id IN "
                        "(SELECT slot_id FROM demo_bookings WHERE tenant_id=?)",
                        (tenant_id, tenant_id),
                    ).fetchall(),
                )
                snapshot.commit()
                if snapshot.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ValueError("Demo evidence archive verification failed; reset refused")
                retained = snapshot.execute(
                    "SELECT count(*) FROM demo_bookings WHERE tenant_id=?", (tenant_id,)
                ).fetchone()[0]
                if retained != booking_count:
                    raise ValueError("Demo evidence archive verification failed; reset refused")
        db.execute("BEGIN IMMEDIATE")
        if db.execute(
            "SELECT 1 FROM calls WHERE tenant_id=? AND (status='active' OR ended IS NULL) LIMIT 1",
            (tenant_id,),
        ).fetchone() or db.execute(
            "SELECT 1 FROM actions WHERE tenant_id=? AND status='executing' LIMIT 1",
            (tenant_id,),
        ).fetchone() or db.execute(
            "SELECT count(*) FROM demo_bookings WHERE tenant_id=?", (tenant_id,)
        ).fetchone()[0] != booking_count:
            raise ValueError("Demo state changed during reset; review before retrying")
        db.execute("DELETE FROM demo_bookings WHERE tenant_id=?", (tenant_id,))
        db.execute(
            "UPDATE actions SET status='cancelled' WHERE tenant_id=? AND status IN ('staged','armed')",
            (tenant_id,),
        )
        # Unbooked fixture slots are replaceable; calls/actions and the carrier line are not.
        db.execute("DELETE FROM demo_slots WHERE tenant_id=?", (tenant_id,))
        existing = {
            (title, text) for title, text in db.execute(
                "SELECT title,text FROM knowledge WHERE tenant_id=? AND kind='faq' AND approved=1",
                (tenant_id,),
            )
        }
        now = time.time()
        for title, text in FAQS:
            if (title, text) not in existing:
                db.execute(
                    "INSERT INTO knowledge VALUES (?,?,?,?,?,?,?)",
                    (uuid4().hex, tenant_id, "faq", title, text, 1, now),
                )
        if not db.execute(
            "SELECT 1 FROM leads WHERE tenant_id=? AND identifier=? AND source='synthetic_demo'",
            (tenant_id, LEAD_REFERENCE),
        ).fetchone():
            db.execute(
                "INSERT INTO leads VALUES (?,?,?,?,?,?,?,?,?,?)",
                (uuid4().hex, tenant_id, "Demo Visitor", LEAD_REFERENCE, None,
                 "new", "synthetic_demo", "", now, now),
            )
        for start, end in _slot_times(datetime.now(ZONE)):
            db.execute(
                "INSERT INTO demo_slots VALUES (?,?,?,?,?,?)",
                (uuid4().hex, tenant_id, start, end, "available", now),
            )
        db.commit()


def _carrier(settings: Settings, env_file: Path, origin: str, *, update: bool) -> str:
    line_id, secret = _read_line(settings, env_file)
    answer_url = vobiz_answer_url(origin, line_id, secret)
    auth_id = settings.vobiz_auth_id.get_secret_value()
    auth_token = settings.vobiz_auth_token.get_secret_value()
    if not auth_id or not auth_token:
        return _manual_url(answer_url, update=update)
    endpoint = f"https://api.vobiz.ai/api/v1/Account/{auth_id}/Application/"
    headers = {"X-Auth-ID": auth_id, "X-Auth-Token": auth_token}
    try:
        with httpx.Client(timeout=10, trust_env=False) as client:
            response = client.get(endpoint, headers=headers, params={"limit": 100})
            response.raise_for_status()
            apps = [app for app in response.json().get("objects", [])
                    if app.get("app_name") == "OmniVoice"]
            if len(apps) != 1:
                return _manual_url(answer_url, update=update)
            app = apps[0]
            # Only change the known application for this exact protected route.
            if (urlsplit(app.get("answer_url") or "").path != urlsplit(answer_url).path
                    or app.get("answer_method") != "POST"):
                return _manual_url(answer_url, update=update)
            if app.get("answer_url") == answer_url:
                return "READY"
            if not update:
                return "MANUAL_UPDATE"
            response = client.post(
                endpoint + str(app["app_id"]) + "/", headers=headers,
                json={"answer_url": answer_url, "answer_method": "POST",
                      "default_endpoint_app": bool(app.get("default_endpoint_app"))},
            )
            response.raise_for_status()
            verify = client.get(endpoint + str(app["app_id"]) + "/", headers=headers)
            verify.raise_for_status()
            body = verify.json()
            obj = body.get("application", body)
            if obj.get("answer_url") == answer_url and obj.get("answer_method") == "POST":
                return "READY"
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        pass
    return _manual_url(answer_url, update=update)


def _manual_url(answer_url: str, *, update: bool) -> str:
    if not update:
        return "MANUAL_UPDATE"
    if sys.platform != "win32":
        return "CLIPBOARD_UNAVAILABLE"
    try:
        subprocess.run(["clip.exe"], input=answer_url, text=True,
                       capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return "CLIPBOARD_UNAVAILABLE"
    return "MANUAL_UPDATE"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=(
        "check", "active", "fixture", "reset", "carrier", "carrier-update"
    ))
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--origin")
    args = parser.parse_args()
    env_file = args.env_file.resolve()
    if not env_file.is_file():
        print("FAIL: Private .env is missing")
        return 2
    try:
        settings = Settings(_env_file=env_file)
        if args.command == "check":
            missing = settings.missing_voice_settings()
            if settings.stt_provider != "gnani":
                missing.append("OMNI_STT_PROVIDER=gnani")
            if settings.tts_provider != "gnani":
                missing.append("OMNI_TTS_PROVIDER=gnani")
            if not settings.groq_model.strip():
                missing.append("OMNI_GROQ_MODEL")
            if not settings.admin_token.get_secret_value():
                missing.append("OMNI_ADMIN_TOKEN")
            _read_line(settings, env_file)
            if missing:
                print("MISSING: " + ", ".join(sorted(set(missing))))
                return 2
            print("READY: Python settings, voice providers, database and Vobiz line")
        elif args.command == "reset":
            _reset(settings, env_file)
            print("READY: marked demo refreshed; carrier and calls preserved; prior bookings archived")
        elif args.command in ("active", "fixture"):
            active, pending, bookings = _fixture_state(settings, env_file)
            if active or (args.command == "fixture" and (pending or bookings)):
                print("BLOCKED: demo has an active call, pending action or retained booking")
                return 2
            print("READY: demo has no active call" if args.command == "active" else
                  "READY: demo has no active call, pending action or booking")
        else:
            if not args.origin:
                print("FAIL: Current public origin is required")
                return 2
            print("CARRIER: " + _carrier(
                settings, env_file, args.origin, update=args.command == "carrier-update"
            ))
    except ValueError as exc:
        safe_messages = {
            "Expected exactly one marked synthetic demo tenant",
            "Expected one configured Vobiz line on the marked demo tenant",
            "Configured database is missing",
            "Configured database is missing; reset will not create one",
            "An active demo call exists; reset refused",
            "An executing action needs manual review; reset refused",
            "Demo evidence archive verification failed; reset refused",
            "Demo state changed during reset; review before retrying",
        }
        print("FAIL: " + (str(exc) if str(exc) in safe_messages else "Configuration is invalid"))
        return 2
    except (sqlite3.Error, OSError):
        print("FAIL: Database or local system operation failed")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
