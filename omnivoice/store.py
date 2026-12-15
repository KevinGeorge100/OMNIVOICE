import asyncio
import hashlib
import json
import secrets
import time
from pathlib import Path
from uuid import uuid4

import aiosqlite


def token_hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS tenants (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, token_hash TEXT NOT NULL UNIQUE,
 config TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS knowledge (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
 kind TEXT NOT NULL, title TEXT NOT NULL, text TEXT NOT NULL,
 approved INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL);
CREATE INDEX IF NOT EXISTS knowledge_tenant ON knowledge(tenant_id);
CREATE TABLE IF NOT EXISTS lines (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
 provider TEXT NOT NULL, number TEXT NOT NULL UNIQUE, stream_secret TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tools (
 tenant_id TEXT NOT NULL REFERENCES tenants(id), name TEXT NOT NULL,
 config TEXT NOT NULL, PRIMARY KEY(tenant_id,name));
CREATE TABLE IF NOT EXISTS calls (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
 provider TEXT NOT NULL, status TEXT NOT NULL, started REAL NOT NULL,
 ended REAL, metrics TEXT NOT NULL DEFAULT '{}');
CREATE INDEX IF NOT EXISTS calls_tenant ON calls(tenant_id, started);
CREATE TABLE IF NOT EXISTS actions (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id), call_id TEXT NOT NULL,
 tool TEXT NOT NULL, arguments TEXT NOT NULL, tool_config TEXT NOT NULL, summary TEXT NOT NULL,
 status TEXT NOT NULL, created REAL NOT NULL, expires REAL NOT NULL, result TEXT);
CREATE TABLE IF NOT EXISTS leads (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
 name TEXT NOT NULL, identifier TEXT NOT NULL, email TEXT,
 status TEXT NOT NULL, source TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
 created_at REAL NOT NULL, updated_at REAL NOT NULL,
 UNIQUE(tenant_id, identifier), UNIQUE(tenant_id, id));
CREATE INDEX IF NOT EXISTS leads_tenant_name ON leads(tenant_id, name);
CREATE TABLE IF NOT EXISTS demo_slots (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
 start_at TEXT NOT NULL, end_at TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('available','booked')),
 created_at REAL NOT NULL, UNIQUE(tenant_id, id));
CREATE INDEX IF NOT EXISTS demo_slots_tenant_date ON demo_slots(tenant_id, start_at, status);
CREATE TABLE IF NOT EXISTS demo_bookings (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
 lead_id TEXT NOT NULL, slot_id TEXT NOT NULL UNIQUE, call_id TEXT NOT NULL,
 status TEXT NOT NULL, created_at REAL NOT NULL,
 FOREIGN KEY(tenant_id, lead_id) REFERENCES leads(tenant_id, id),
 FOREIGN KEY(tenant_id, slot_id) REFERENCES demo_slots(tenant_id, id));
CREATE TABLE IF NOT EXISTS followups (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
 lead_id TEXT NOT NULL, call_id TEXT NOT NULL, note TEXT NOT NULL,
 status TEXT NOT NULL, created_at REAL NOT NULL,
 FOREIGN KEY(tenant_id, lead_id) REFERENCES leads(tenant_id, id));
CREATE INDEX IF NOT EXISTS followups_tenant_lead ON followups(tenant_id, lead_id);
CREATE TABLE IF NOT EXISTS installation_secrets (
 name TEXT PRIMARY KEY, value BLOB NOT NULL, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS doctors (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
 name TEXT NOT NULL, department TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1,
 created_at REAL NOT NULL, UNIQUE(tenant_id, id));
CREATE INDEX IF NOT EXISTS doctors_tenant_department ON doctors(tenant_id, department);
CREATE TABLE IF NOT EXISTS appointment_slots (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
 doctor_id TEXT NOT NULL, start_at TEXT NOT NULL, end_at TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('available','booked')),
 created_at REAL NOT NULL, UNIQUE(tenant_id, id), UNIQUE(tenant_id, doctor_id, start_at),
 FOREIGN KEY(tenant_id, doctor_id) REFERENCES doctors(tenant_id, id));
CREATE INDEX IF NOT EXISTS appointment_slots_tenant_date ON appointment_slots(tenant_id, start_at, status);
CREATE TABLE IF NOT EXISTS appointments (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
 slot_id TEXT NOT NULL, patient_name TEXT NOT NULL, patient_ref TEXT NOT NULL,
 call_id TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('booked','cancelled')),
 created_at REAL NOT NULL, updated_at REAL NOT NULL,
 FOREIGN KEY(tenant_id, slot_id) REFERENCES appointment_slots(tenant_id, id));
CREATE UNIQUE INDEX IF NOT EXISTS appointments_one_active_per_slot ON appointments(slot_id) WHERE status='booked';
CREATE INDEX IF NOT EXISTS appointments_tenant_ref ON appointments(tenant_id, patient_ref);
CREATE TABLE IF NOT EXISTS callback_requests (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
 patient_name TEXT NOT NULL, patient_ref TEXT NOT NULL, note TEXT NOT NULL,
 call_id TEXT NOT NULL, status TEXT NOT NULL, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS users (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
 password_hash TEXT NOT NULL, role TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
 id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id),
 token_hash TEXT NOT NULL UNIQUE, expires REAL NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS tenant_members (
 tenant_id TEXT NOT NULL REFERENCES tenants(id), user_id TEXT NOT NULL REFERENCES users(id),
 role TEXT NOT NULL, PRIMARY KEY(tenant_id,user_id));
CREATE TABLE IF NOT EXISTS audit_log (
 id TEXT PRIMARY KEY, at REAL NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL,
 target_id TEXT NOT NULL, target_email TEXT NOT NULL, detail TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS invites (
 id TEXT PRIMARY KEY, token_hash TEXT NOT NULL UNIQUE, tenant_id TEXT NOT NULL REFERENCES tenants(id),
 role TEXT NOT NULL, email TEXT, created_by TEXT NOT NULL, created REAL NOT NULL,
 expires REAL NOT NULL, used_at REAL);
CREATE INDEX IF NOT EXISTS audit_log_at ON audit_log(at);
"""


def password_hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    return "pbkdf2_sha256$200000$" + salt.hex() + "$" + digest.hex()


def password_matches(password: str, encoded: str) -> bool:
    try:
        algorithm, rounds, salt_hex, digest_hex = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt_hex), int(rounds),
        )
        return secrets.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


class Store:
    def __init__(self, path: Path):
        self.path = path
        self.lock = asyncio.Lock()

    async def open(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = await aiosqlite.connect(self.path)
        self.db.row_factory = aiosqlite.Row
        await self.db.executescript(SCHEMA)
        # A crashed worker cannot safely assume an external write did or did not happen.
        await self.db.execute("UPDATE actions SET status='unknown' WHERE status='executing'")
        await self.db.execute("UPDATE actions SET status='cancelled' WHERE status IN ('staged','armed')")
        await self.db.execute(
            "UPDATE calls SET status='interrupted', ended=? WHERE ended IS NULL", (time.time(),)
        )
        await self.db.commit()

    async def close(self):
        await self.db.close()

    async def rows(self, sql, args=()):
        async with self.lock:
            async with self.db.execute(sql, args) as cursor:
                return [dict(row) for row in await cursor.fetchall()]

    async def one(self, sql, args=()):
        rows = await self.rows(sql, args)
        return rows[0] if rows else None

    async def execute(self, sql, args=()):
        async with self.lock:
            cursor = await self.db.execute(sql, args)
            await self.db.commit()
            return cursor.rowcount

    async def batch(self, statements, must_change=None):
        """Run several statements as one atomic unit: all commit together or none do.

        `must_change` is the index of a statement that has to affect a row (the target still
        exists); otherwise the batch is rolled back and LookupError is raised.
        """
        async with self.lock:
            try:
                for index, (sql, args) in enumerate(statements):
                    cursor = await self.db.execute(sql, args)
                    if index == must_change and cursor.rowcount < 1:
                        raise LookupError("target no longer exists")
                await self.db.commit()
            except BaseException:
                await self.db.rollback()
                raise

    async def create_tenant(self, config: dict, extra=lambda tenant_id: ()):
        tenant_id, token = uuid4().hex, secrets.token_urlsafe(32)
        await self.batch([
            (
                "INSERT INTO tenants VALUES (?,?,?,?,0,?)",
                (
                    tenant_id,
                    config["name"],
                    token_hash(token),
                    json.dumps(config, ensure_ascii=False),
                    time.time(),
                ),
            ),
            *extra(tenant_id),
        ])
        return {"id": tenant_id, "name": config["name"], "api_token": token}

    async def installation_secret(self, name):
        """Per-database random key, created once; used to derive caller references without storing numbers."""
        row = await self.one("SELECT value FROM installation_secrets WHERE name=?", (name,))
        if not row:
            await self.execute(
                "INSERT OR IGNORE INTO installation_secrets VALUES (?,?,?)",
                (name, secrets.token_bytes(32), time.time()),
            )
            row = await self.one("SELECT value FROM installation_secrets WHERE name=?", (name,))
        return bytes(row["value"])

    async def tenant(self, tenant_id):
        row = await self.one("SELECT * FROM tenants WHERE id=?", (tenant_id,))
        if row:
            row["config"] = json.loads(row["config"])
            row.pop("token_hash")
        return row

    async def add_knowledge(self, tenant_id, kind, title, content, approved=False, extra=lambda item_id: ()):
        """`extra(item_id)` returns more statements (an audit row) committed with the insert."""
        item_id = uuid4().hex
        async with self.lock:
            try:
                await self.db.execute(
                    "INSERT INTO knowledge VALUES (?,?,?,?,?,?,?)",
                    (item_id, tenant_id, kind, title, content, int(approved), time.time()),
                )
                await self.db.execute("UPDATE tenants SET revision=revision+1 WHERE id=?", (tenant_id,))
                for sql, args in extra(item_id):
                    await self.db.execute(sql, args)
                await self.db.commit()
            except BaseException:
                await self.db.rollback()
                raise
        return item_id

    async def delete_knowledge(self, tenant_id, item_id, extra=()):
        """Returns rows deleted; `extra` statements (an audit row) commit only if a row was deleted."""
        async with self.lock:
            try:
                cursor = await self.db.execute(
                    "DELETE FROM knowledge WHERE id=? AND tenant_id=?", (item_id, tenant_id)
                )
                deleted = cursor.rowcount
                if deleted:
                    await self.db.execute("UPDATE tenants SET revision=revision+1 WHERE id=?", (tenant_id,))
                    for sql, args in extra:
                        await self.db.execute(sql, args)
                await self.db.commit()
            except BaseException:
                await self.db.rollback()
                raise
            return deleted
