"""Bounded, short-lived masked caller correlation for Vobiz callbacks."""

import hashlib
import hmac
import re
import time
from collections import OrderedDict


def caller_reference(secret: bytes, tenant_id: str, number: str) -> str | None:
    """Stable, tenant-scoped, non-reversible reference for a caller's number (keyed HMAC).

    Matches on the last ten digits so +91 and 0 prefixes of the same number agree. The number
    itself is never stored; without the installation secret the reference cannot be brute-forced.
    """
    digits = re.sub(r"\D", "", number or "")[-10:]
    if len(digits) < 8:
        return None
    digest = hmac.new(secret, f"{tenant_id}|{digits}".encode(), hashlib.sha256).hexdigest()
    return "cid:" + digest[:24]


class PendingVobizCallers:
    def __init__(self, *, limit: int = 100, ttl_seconds: float = 60):
        self.limit = limit
        self.ttl_seconds = ttl_seconds
        self._entries: OrderedDict[tuple[str, str], tuple[float, str, str | None]] = OrderedDict()

    def _key(self, line_id: str, call_id: str) -> tuple[str, str]:
        return line_id, hashlib.sha256(call_id.encode()).hexdigest()

    def _expire(self, now: float) -> None:
        for key, (created, _, _ref) in list(self._entries.items()):
            if now - created >= self.ttl_seconds:
                del self._entries[key]

    def remember(self, line_id: str, call_id: object, caller: object, ref: str | None = None) -> None:
        if (
            not isinstance(call_id, str) or not 1 <= len(call_id) <= 128
            or not isinstance(caller, str) or not re.fullmatch(r"\+?[0-9]{8,15}", caller)
        ):
            return
        now = time.monotonic()
        self._expire(now)
        key = self._key(line_id, call_id)
        self._entries[key] = (now, "••••" + caller[-4:], ref)
        self._entries.move_to_end(key)
        while len(self._entries) > self.limit:
            self._entries.popitem(last=False)

    def take(self, line_id: str, call_id: str) -> str | None:
        identity = self.take_identity(line_id, call_id)
        return identity[0] if identity else None

    def take_identity(self, line_id: str, call_id: str) -> tuple[str, str | None] | None:
        """Masked display value and keyed reference for this call, once."""
        self._expire(time.monotonic())
        entry = self._entries.pop(self._key(line_id, call_id), None)
        return (entry[1], entry[2]) if entry else None
