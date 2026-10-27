"""Demo launcher control-plane checks; no carrier call or external account use."""

import json
import sqlite3
import time

import pytest

from omnivoice.config import Settings
from omnivoice.demo_fixture import prepare_demo
from scripts.demo_control import _carrier, _fixture_state, _reset, main


@pytest.fixture
def marked_database(tmp_path):
    path = tmp_path / "demo.db"
    tenant_id = prepare_demo(path)["tenant_id"]
    with sqlite3.connect(path) as db:
        db.execute(
            "INSERT INTO lines VALUES (?,?,?,?,?)",
            ("a" * 32, tenant_id, "vobiz", "+919999000001", "private-demo-secret-" + "x" * 32),
        )
        db.execute(
            "INSERT INTO calls (id,tenant_id,provider,status,started,ended) VALUES (?,?,?,?,?,?)",
            ("old-call", tenant_id, "vobiz", "completed", time.time() - 60, time.time()),
        )
        db.execute(
            "INSERT INTO actions VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            ("pending", tenant_id, "old-call", "schedule_demo", "{}", "{}", "proposal",
             "staged", time.time(), time.time() + 60, None),
        )
        db.commit()
    env_file = tmp_path / ".env"
    env_file.write_text("", encoding="utf-8")
    return path, tenant_id, env_file


def test_reset_preserves_carrier_and_history(marked_database):
    path, tenant_id, env_file = marked_database
    with sqlite3.connect(path) as db:
        db.execute(
            "DELETE FROM knowledge WHERE id=(SELECT id FROM knowledge WHERE tenant_id=? LIMIT 1)",
            (tenant_id,),
        )
        db.execute("UPDATE demo_slots SET status='booked' WHERE tenant_id=?", (tenant_id,))
        db.commit()
    settings = Settings(_env_file=None, database=path)
    _reset(settings, env_file)
    _reset(settings, env_file)
    assert _fixture_state(settings, env_file) == (0, 0, 0)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT count(*) FROM lines WHERE tenant_id=?", (tenant_id,)).fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM calls WHERE tenant_id=?", (tenant_id,)).fetchone()[0] == 1
        assert db.execute("SELECT status FROM actions WHERE id='pending'").fetchone()[0] == "cancelled"
        assert db.execute("SELECT count(*) FROM knowledge WHERE tenant_id=?", (tenant_id,)).fetchone()[0] == 6
        assert db.execute(
            "SELECT count(*) FROM demo_slots WHERE tenant_id=? AND status='available'", (tenant_id,)
        ).fetchone()[0] >= 3


def test_reset_archives_booked_evidence_and_restores_slots(marked_database):
    path, tenant_id, env_file = marked_database
    with sqlite3.connect(path) as db:
        lead_id = db.execute("SELECT id FROM leads WHERE tenant_id=?", (tenant_id,)).fetchone()[0]
        slot_id = db.execute("SELECT id FROM demo_slots WHERE tenant_id=?", (tenant_id,)).fetchone()[0]
        db.execute(
            "INSERT INTO demo_bookings VALUES (?,?,?,?,?,?,?)",
            ("booking", tenant_id, lead_id, slot_id, "old-call", "booked", time.time()),
        )
        db.commit()
    _reset(Settings(_env_file=None, database=path), env_file)
    archive = list((path.parent / "logs" / "demo" / "archives").glob("*.db"))
    assert len(archive) == 1
    with sqlite3.connect(archive[0]) as snapshot:
        assert snapshot.execute("SELECT count(*) FROM demo_bookings").fetchone()[0] == 1
        assert snapshot.execute("SELECT count(*) FROM demo_slots").fetchone()[0] == 1
        assert snapshot.execute(
            "SELECT count(*) FROM sqlite_master WHERE name IN ('lines','tenants','calls')"
        ).fetchone()[0] == 0
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT status FROM actions WHERE id='pending'").fetchone()[0] == "cancelled"
        assert db.execute("SELECT count(*) FROM demo_bookings").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM demo_slots WHERE status='available'").fetchone()[0] == 3


def test_carrier_refuses_to_update_unrelated_application(monkeypatch, marked_database):
    path, _, env_file = marked_database
    settings = Settings(
        _env_file=None, database=path, vobiz_auth_id="demo-id", vobiz_auth_token="demo-token"
    )

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"objects": [{"app_id": "7", "app_name": "OmniVoice",
                                "answer_url": "https://other.example/webhooks/vobiz/different/secret",
                                "answer_method": "POST"}]}

    class FakeClient:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def get(self, *_args, **_kwargs):
            return FakeResponse()

        def post(self, *_args, **_kwargs):
            raise AssertionError("Unrelated application must not be changed")

    monkeypatch.setattr("scripts.demo_control.httpx.Client", FakeClient)
    monkeypatch.setattr("scripts.demo_control.sys.platform", "linux")
    assert _carrier(settings, env_file, "https://demo.trycloudflare.com", update=True) == "CLIPBOARD_UNAVAILABLE"
    assert json.loads((path.parent / ".env").read_text() or "{}") == {}


def test_carrier_updates_matching_route_without_disclosing_it(monkeypatch, marked_database):
    path, _, env_file = marked_database
    settings = Settings(
        _env_file=None, database=path, vobiz_auth_id="demo-id", vobiz_auth_token="demo-token"
    )
    old_url = "https://old.trycloudflare.com/webhooks/vobiz/" + "a" * 32 + "/private-demo-secret-" + "x" * 32
    application = {"app_id": "7", "app_name": "OmniVoice", "answer_url": old_url,
                   "answer_method": "POST", "default_endpoint_app": True}
    updates = []

    class FakeResponse:
        def __init__(self, data):
            self.data = data

        def raise_for_status(self):
            return None

        def json(self):
            return self.data

    class FakeClient:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def get(self, _url, **_kwargs):
            return FakeResponse({"objects": [application]} if _url.endswith("Application/")
                                else {"application": application})

        def post(self, _url, *, json, **_kwargs):
            updates.append(json)
            application.update(json)
            return FakeResponse({"message": "changed"})

    monkeypatch.setattr("scripts.demo_control.httpx.Client", FakeClient)
    assert _carrier(settings, env_file, "https://current.trycloudflare.com", update=True) == "READY"
    assert len(updates) == 1
    assert set(updates[0]) == {"answer_url", "answer_method", "default_endpoint_app"}
    assert updates[0]["default_endpoint_app"] is True
    assert application["answer_url"].startswith("https://current.trycloudflare.com/")


def test_invalid_settings_do_not_print_values(tmp_path, monkeypatch, capsys):
    env_file = tmp_path / ".env"
    env_file.write_text("OMNI_MAX_CALLS=private-value\n", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["demo_control", "check", "--env-file", str(env_file)])
    assert main() == 2
    assert "private-value" not in capsys.readouterr().out
