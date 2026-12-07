import sys
import types

from omnivoice import cli


def test_serve_uses_platform_port_and_single_worker(monkeypatch):
    captured = {}
    monkeypatch.setenv("PORT", "43127")
    monkeypatch.setattr(sys, "argv", ["omnivoice", "serve", "--host", "0.0.0.0"])
    monkeypatch.setitem(sys.modules, "uvicorn", types.SimpleNamespace(run=lambda *args, **kwargs: captured.update(kwargs)))

    cli.main()

    assert captured["host"] == "0.0.0.0"
    assert captured["port"] == 43127
    assert captured["workers"] == 1
    assert captured["access_log"] is False
