import asyncio
import base64
import hashlib
import hmac
import io
import json
import logging
import re
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlparse
from uuid import uuid4
from xml.sax.saxutils import escape, quoteattr

import httpx
from fastapi import (
    Cookie,
    Depends,
    FastAPI,
    File,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    WebSocket,
)
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pypdf import PdfReader

from .actions import ActionEngine, validate_public_url, validate_tool
from .appointments import AppointmentService, register_appointment_tools
from .capacity import Capacity
from .config import Settings
from .confirmation import get_policy
from .events import TenantEvents
from .models import (
    AppointmentSlotInput,
    DemoSlotInput,
    DialInput,
    DoctorInput,
    FAQInput,
    InviteAccept,
    InviteCreate,
    InviteLookup,
    LineInput,
    LoginInput,
    PasswordChange,
    SalesLeadInput,
    SetupInput,
    TenantInput,
    ToolInput,
    UserInput,
    UserUpdate,
)
from .passwords import weakness
from .providers import Groq
from .rag import Embedder, Knowledge
from .research_observability import ResearchObserver
from .sales import SalesService, register_sales_tools
from .session import CallSession
from .store import Store, password_hash, password_matches, token_hash
from .tools import ToolRegistry, register_business_profile
from .transport import MediaTransport
from .vad import SileroFactory
from .vobiz_callers import PendingVobizCallers, caller_reference
from .vobiz_url import public_https_origin, vobiz_answer_url


def vobiz_public_origin(raw: str) -> str:
    try:
        return public_https_origin(raw)
    except ValueError:
        raise HTTPException(409, "Set OMNI_PUBLIC_BASE_URL to a public HTTPS origin") from None


def create_app(settings=None, *, research_client=None):
    settings = settings or Settings()
    services = SimpleNamespace(
        settings=settings, active={}, events=TenantEvents(), vad=None, model_error=None,
        capacity=Capacity(settings), vobiz_callers=PendingVobizCallers(),
    )

    @asynccontextmanager
    async def lifespan(app):
        services.store = Store(settings.database)
        await services.store.open()
        await services.store.execute(
            "UPDATE calls SET status='interrupted', ended=? WHERE status='active' OR ended IS NULL",
            (time.time(),),
        )
        services.http = httpx.AsyncClient(
            limits=httpx.Limits(max_connections=100, max_keepalive_connections=30),
            follow_redirects=False,
            trust_env=False,
        )
        embedder = None
        if settings.semantic_enabled:
            try:
                embedder = await asyncio.to_thread(
                    Embedder, settings.embedding_model, settings.embedding_cache
                )
            except Exception as exc:
                services.model_error = "Semantic retrieval unavailable; falling back to lexical retrieval"
                logging.getLogger("omnivoice.rag").warning(
                    "Semantic retrieval disabled: %s", type(exc).__name__
                )
        if settings.silero_model.is_file():
            try:
                services.vad = await asyncio.to_thread(SileroFactory, settings.silero_model)
            except Exception:
                services.model_error = "Silero model failed to load"
        services.knowledge = Knowledge(
            services.store, embedder, settings.cache_threshold, settings.cache_ttl_seconds
        )
        services.actions = ActionEngine(
            services.store, services.http, policy=get_policy(settings.confirmation_protocol)
        )
        mcp = None
        if settings.mcp_enabled:
            from .mcp_reference import server
            from .mcp_tools import MCPToolProvider

            allowed = {name.strip() for name in settings.mcp_allowed_tools.split(",") if name.strip()}
            mcp = MCPToolProvider(server, allowed, settings.tool_timeout_ms)
        services.tool_registry = ToolRegistry(
            services.store, services.actions, timeout_ms=settings.tool_timeout_ms,
            events=services.events, mcp=mcp,
        )
        register_business_profile(services.tool_registry)
        services.sales = SalesService(services.store)
        register_sales_tools(services.tool_registry, services.sales)
        services.appointments = AppointmentService(services.store)
        register_appointment_tools(services.tool_registry, services.appointments)
        services.llm = Groq(settings, services.http, capacity=services.capacity)
        try:
            services.research = ResearchObserver.from_settings(
                settings, client_override=research_client
            )
            services.research.start_live()
        except Exception as error:
            logging.getLogger("omnivoice.research").warning(
                "research_observability_unavailable failure_type=%s", type(error).__name__
            )
            services.research = ResearchObserver(enabled=True, error="configuration_unavailable")
        async def purge_expired_sessions():
            while True:
                await asyncio.sleep(settings.session_purge_interval_seconds)
                try:
                    await services.store.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
                    if settings.audit_retention_days:
                        await services.store.execute(
                            "DELETE FROM audit_log WHERE at<?",
                            (time.time() - settings.audit_retention_days * 86400,),
                        )
                except Exception as error:
                    logging.getLogger("omnivoice.auth").warning(
                        "session_purge_failed failure_type=%s", type(error).__name__
                    )

        purge_task = asyncio.create_task(purge_expired_sessions())
        try:
            yield
        finally:
            purge_task.cancel()
            await asyncio.gather(purge_task, return_exceptions=True)
            await services.research.close()
            if mcp:
                await mcp.close()
            if services.actions.tasks:
                await asyncio.gather(*services.actions.tasks, return_exceptions=True)
            await services.http.aclose()
            await services.store.close()

    app = FastAPI(title="OmniVoice", version="0.1.0", lifespan=lifespan)
    app.state.services = services

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        if request.url.path == "/":
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'"
            )
        return response

    async def session_user(cookie: str | None):
        if not cookie:
            return None
        session_row = await services.store.one(
            "SELECT s.user_id,s.expires,u.role FROM sessions s "
            "JOIN users u ON u.id=s.user_id WHERE s.token_hash=?",
            (token_hash(cookie),),
        )
        if not session_row or session_row["expires"] <= time.time():
            return None
        return session_row

    async def session_identity(cookie: str | None):
        session_row = await session_user(cookie)
        if not session_row:
            return None
        if session_row["role"] in {"owner", "admin"}:
            return "admin"
        return "member:" + session_row["user_id"]

    def reject_cross_site(request: Request):
        """CSRF defence for cookie-authenticated writes (SameSite=lax is not enough on its own).

        Browsers always send Origin on cross-origin POST/PATCH/DELETE; non-browser clients that
        omit it are not CSRF vectors because they do not carry the victim's cookie automatically.
        """
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return
        if request.headers.get("sec-fetch-site", "").lower() == "cross-site":
            raise HTTPException(403, "Cross-site request blocked")
        origin = request.headers.get("origin")
        if origin is None:
            return

        def normal(netloc: str) -> str:
            netloc = netloc.strip().lower()
            return netloc.removesuffix(":443").removesuffix(":80")

        hosts = {request.headers.get("host", ""),
                 request.headers.get("x-forwarded-host", "").split(",")[0],
                 urlparse(settings.public_base_url).netloc} - {""}
        if normal(urlparse(origin).netloc) not in {normal(host) for host in hosts if normal(host)}:
            raise HTTPException(403, "Cross-site request blocked")

    async def identity(
        request: Request,
        authorization: str = Header(default=""),
        omni_session: str | None = Cookie(default=None, alias="omni_session"),
    ):
        source = request.client.host if request.client else "unknown"
        credential = ""
        if authorization.startswith("Bearer ") and authorization[7:].strip():
            credential = authorization[7:]
        else:
            who = await session_identity(omni_session)
            if who:
                reject_cross_site(request)
                return who
        if not credential:
            if not services.capacity.allow_api("auth_failure", source, 20):
                raise HTTPException(429, "Authentication rate limited", headers={"Retry-After": "60"})
            raise HTTPException(401, "Sign in required")
        admin = settings.admin_token.get_secret_value()
        if admin and secrets.compare_digest(credential, admin):
            return "admin"
        row = await services.store.one("SELECT id FROM tenants WHERE token_hash=?", (token_hash(credential),))
        if not row:
            # A stale or placeholder bearer value must not hide a valid account session.
            who = await session_identity(omni_session)
            if who:
                reject_cross_site(request)
                return who
            if not services.capacity.allow_api("auth_failure", source, 20):
                raise HTTPException(429, "Authentication rate limited", headers={"Retry-After": "60"})
            raise HTTPException(401, "Invalid token")
        return row["id"]

    def limit_api(scope: str, tenant_id: str, limit: int):
        if not services.capacity.allow_api(scope, tenant_id, limit):
            raise HTTPException(429, "Request rate limited", headers={"Retry-After": "60"})

    async def admin(who=Depends(identity)):
        if who != "admin":
            raise HTTPException(403, "Administrator access required")

    async def admin_actor(
        who=Depends(identity),
        authorization: str = Header(default=""),
        omni_session: str | None = Cookie(default=None, alias="omni_session"),
    ):
        """Administrator access; returns who acted: "server-admin" or the account's user id."""
        if who != "admin":
            raise HTTPException(403, "Administrator access required")
        admin_token = settings.admin_token.get_secret_value()
        if (admin_token and authorization.startswith("Bearer ")
                and secrets.compare_digest(authorization[7:], admin_token)):
            return "server-admin"
        row = await session_user(omni_session)
        if row and row["role"] in ("owner", "admin"):
            return row["user_id"]
        raise HTTPException(403, "Administrator access required")

    async def owner(actor=Depends(admin_actor), omni_session: str | None = Cookie(default=None, alias="omni_session")):
        """Member management: the server admin token or a signed-in account with the owner role."""
        if actor == "server-admin":
            return actor
        row = await session_user(omni_session)
        if row and row["role"] == "owner":
            return actor
        raise HTTPException(403, "Owner access required")

    async def resolve_actor(who: str, authorization: str, omni_session: str | None):
        """Who is acting, for the audit trail: "server-admin", an account id, or "tenant-token:<id>"."""
        if who == "admin":
            admin_token = settings.admin_token.get_secret_value()
            if (admin_token and authorization.startswith("Bearer ")
                    and secrets.compare_digest(authorization[7:], admin_token)):
                return "server-admin"
            row = await session_user(omni_session)
            return row["user_id"] if row else "server-admin"
        if who.startswith("member:"):
            return who.removeprefix("member:")
        return f"tenant-token:{who}"

    async def acting(
        who=Depends(identity),
        authorization: str = Header(default=""),
        omni_session: str | None = Cookie(default=None, alias="omni_session"),
    ):
        return await resolve_actor(who, authorization, omni_session)

    # "owner" is the client's own administrator (one tenant only): it manages that client's content
    # and staff, but not tools, phone lines or outbound dialling, which stay with the platform admin.
    role_rank = {"read-only": 1, "operator": 2, "owner": 3, "admin": 4}

    async def tenant_role(tenant_id: str, who: str):
        """Effective role of an identity inside one tenant, or None when it has no access."""
        if who in ("admin", tenant_id):
            return "admin"  # server admin token, owner/admin account, or this tenant's own token
        if who.startswith("member:"):
            member = await services.store.one(
                "SELECT role FROM tenant_members WHERE tenant_id=? AND user_id=?",
                (tenant_id, who.removeprefix("member:")),
            )
            if member and member["role"] in role_rank:
                return member["role"]
        return None

    def tenant_requires(minimum: str):
        async def dependency(tenant_id: str, who=Depends(identity)):
            role = await tenant_role(tenant_id, who)
            if role is None:
                raise HTTPException(404, "Tenant not found")
            if role_rank[role] < role_rank[minimum]:
                raise HTTPException(403, "Your role does not allow this action")
            tenant = await services.store.tenant(tenant_id)
            if not tenant:
                raise HTTPException(404, "Tenant not found")
            return tenant
        return dependency

    tenant_access = tenant_requires("read-only")  # any role may read
    tenant_operator = tenant_requires("operator")  # operational data entry
    tenant_owner = tenant_requires("owner")  # client content (FAQs, knowledge) and client staff
    tenant_manager = tenant_requires("admin")  # platform admin: tools, lines, spend

    async def create_user_session(user_id: str, remember: bool):
        raw = secrets.token_urlsafe(32)
        now = time.time()
        expires = now + (30 * 86400 if remember else 12 * 3600)
        await services.store.execute(
            "INSERT INTO sessions VALUES (?,?,?,?,?)",
            (uuid4().hex, user_id, token_hash(raw), expires, now),
        )
        await services.store.execute(
            "DELETE FROM sessions WHERE expires<=?", (now,),
        )
        return raw, expires

    dummy_password_hash = password_hash("omnivoice-timing-placeholder")

    def cookie_secure(request: Request) -> bool:
        # "auto": Secure when this request arrived over HTTPS (directly or via a proxy that
        # sets X-Forwarded-Proto), so plain-HTTP local use keeps working while HTTPS
        # deployments never issue a cookie that can travel in clear. "true"/"false" force it.
        mode = settings.cookie_secure
        if mode != "auto":
            return mode == "true"
        forwarded = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
        return request.url.scheme == "https" or forwarded == "https"

    # Client accounts (joined by invite) must not close platform setup: only platform roles count.
    PLATFORM_ACCOUNT = "SELECT id FROM users WHERE role IN ('owner','admin') LIMIT 1"

    @app.get("/api/auth/status")
    async def auth_status(request: Request):
        cookie = request.cookies.get("omni_session")
        if cookie:
            row = await services.store.one(
                "SELECT s.expires,u.id,u.name,u.email,u.role FROM sessions s "
                "JOIN users u ON u.id=s.user_id WHERE s.token_hash=?",
                (token_hash(cookie),),
            )
            if row and row["expires"] > time.time():
                return {
                    "authenticated": True,
                    "user": {key: row[key] for key in ("id", "name", "email", "role")},
                }
        return {
            "authenticated": False,
            "setup_required": await services.store.one(PLATFORM_ACCOUNT) is None,
        }

    async def prove_setup(request: Request) -> None:
        """Shared gate for first-time setup and its pre-check; raises unless setup is allowed."""
        reject_cross_site(request)
        source = request.client.host if request.client else "unknown"
        if not services.capacity.allow_api("auth_setup", source, 10):
            raise HTTPException(429, "Too many setup attempts", headers={"Retry-After": "60"})
        if await services.store.one(PLATFORM_ACCOUNT):
            raise HTTPException(409, "Initial setup is already complete")
        # The first owner gets administrator access, so setup must be proven, not first-come:
        # the configured admin token, or (with no admin token configured) a loopback client.
        admin_token = settings.admin_token.get_secret_value()
        header = request.headers.get("authorization", "")
        if admin_token:
            allowed = header.startswith("Bearer ") and secrets.compare_digest(header[7:], admin_token)
        else:
            allowed = source in {"127.0.0.1", "::1", "localhost"}
        if not allowed:
            raise HTTPException(403, "Initial setup requires the administrator token")

    @app.post("/api/auth/setup/check", status_code=204)
    async def auth_setup_check(request: Request):
        """Lets the setup page reject a wrong token at step 1. Changes nothing; same proof and rate limit."""
        await prove_setup(request)

    @app.post("/api/auth/setup")
    async def auth_setup(body: SetupInput, request: Request, response: Response):
        await prove_setup(request)
        email = body.email.strip().lower()
        if problem := weakness(body.password, email):
            raise HTTPException(422, problem)
        user_id = uuid4().hex
        hashed = await asyncio.to_thread(password_hash, body.password)
        # Atomic: the row is inserted only while the users table is still empty.
        inserted = await services.store.execute(
            "INSERT INTO users SELECT ?,?,?,?,?,? WHERE NOT EXISTS (SELECT 1 FROM users WHERE role IN ('owner','admin'))",
            (user_id, body.name.strip(), email, hashed, "owner", time.time()),
        )
        if not inserted:
            raise HTTPException(409, "Initial setup is already complete")
        raw, expires = await create_user_session(user_id, remember=True)
        response.set_cookie(
            "omni_session", raw, max_age=int(expires - time.time()),
            httponly=True, samesite="lax", secure=cookie_secure(request),
        )
        return {"authenticated": True, "user": {"id": user_id, "name": body.name.strip(), "email": email, "role": "owner"}}

    @app.post("/api/auth/login")
    async def auth_login(body: LoginInput, request: Request, response: Response):
        reject_cross_site(request)
        email = body.email.strip().lower()
        source = request.client.host if request.client else "unknown"
        if not (
            services.capacity.allow_api("auth_login", source, 10)
            and services.capacity.allow_api("auth_login_email", email, 10)
        ):
            raise HTTPException(429, "Too many sign-in attempts", headers={"Retry-After": "60"})
        row = await services.store.one(
            "SELECT id,name,email,password_hash,role FROM users WHERE email=?", (email,),
        )
        # Always run one PBKDF2 verification (off the event loop) so timing does not reveal
        # whether the email exists.
        matched = await asyncio.to_thread(
            password_matches, body.password, row["password_hash"] if row else dummy_password_hash,
        )
        if not row or not matched:
            raise HTTPException(401, "Email or password is incorrect")
        raw, expires = await create_user_session(row["id"], body.remember)
        response.set_cookie(
            "omni_session", raw, max_age=int(expires - time.time()),
            httponly=True, samesite="lax", secure=cookie_secure(request),
        )
        return {
            "authenticated": True,
            "user": {key: row[key] for key in ("id", "name", "email", "role")},
        }

    @app.post("/api/auth/password")
    async def auth_password(body: PasswordChange, request: Request):
        """Change the signed-in account's own password; every other session is signed out."""
        reject_cross_site(request)
        cookie = request.cookies.get("omni_session")
        session_row = await session_user(cookie)
        if not session_row:
            raise HTTPException(401, "Sign in required")  # API tokens have no account password
        user_id = session_row["user_id"]
        # A wrong password answers 403, not 401: the console treats 401 as an expired session.
        if not (
            services.capacity.allow_api("password_change", user_id, 10)
            and services.capacity.allow_api(
                "password_change_ip", request.client.host if request.client else "unknown", 30,
            )
        ):
            raise HTTPException(429, "Too many attempts", headers={"Retry-After": "60"})
        row = await services.store.one("SELECT email,password_hash FROM users WHERE id=?", (user_id,))
        if not row or not await asyncio.to_thread(
            password_matches, body.current_password, row["password_hash"],
        ):
            raise HTTPException(403, "Current password is incorrect")
        if body.current_password == body.new_password:  # not compare_digest: it rejects non-ASCII str
            raise HTTPException(422, "Choose a password different from the current one")
        if problem := weakness(body.new_password, row["email"]):
            raise HTTPException(422, problem)
        hashed = await asyncio.to_thread(password_hash, body.new_password)
        try:
            await services.store.batch([
                ("UPDATE users SET password_hash=? WHERE id=?", (hashed, user_id)),
                ("DELETE FROM sessions WHERE user_id=? AND token_hash<>?", (user_id, token_hash(cookie))),
                audit_statement(user_id, "user.password_changed", user_id, row["email"],
                                {"other_sessions_revoked": True}),
            ], must_change=0)
        except LookupError:  # the account was removed while this request was in flight
            raise HTTPException(401, "Sign in required") from None
        return {"changed": True}

    @app.post("/api/auth/logout")
    async def auth_logout(request: Request, response: Response):
        reject_cross_site(request)
        cookie = request.cookies.get("omni_session")
        if cookie:
            await services.store.execute(
                "DELETE FROM sessions WHERE token_hash=?", (token_hash(cookie),),
            )
        response.delete_cookie(
            "omni_session", httponly=True, samesite="lax", secure=cookie_secure(request),
        )
        return {"authenticated": False}

    async def valid_member_tenants(tenant_ids: list[str]):
        unique = list(dict.fromkeys(tenant_ids))
        for tenant_id in unique:
            if not await services.store.one("SELECT id FROM tenants WHERE id=?", (tenant_id,)):
                raise HTTPException(422, "Unknown tenant in tenant_ids")
        return unique

    async def user_view(user_id: str):
        row = await services.store.one(
            "SELECT id,name,email,role,created FROM users WHERE id=?", (user_id,),
        )
        if not row:
            return None
        row["tenant_ids"] = [m["tenant_id"] for m in await services.store.rows(
            "SELECT tenant_id FROM tenant_members WHERE user_id=? ORDER BY tenant_id", (user_id,),
        )]
        return row

    def audit_statement(actor: str, action: str, target_id: str, target_email: str, detail: dict):
        """An audit-log INSERT to run in the same transaction as the change it records.

        Never put passwords, hashes or tokens in `detail`.
        """
        return (
            "INSERT INTO audit_log VALUES (?,?,?,?,?,?,?)",
            (uuid4().hex, time.time(), actor, action, target_id, target_email,
             json.dumps(detail, ensure_ascii=False, sort_keys=True)),
        )

    def membership_statements(user_id: str, role: str, tenant_ids: list[str]):
        statements = [("DELETE FROM tenant_members WHERE user_id=?", (user_id,))]
        if role in ("operator", "read-only", "client-owner"):
            member_role = "owner" if role == "client-owner" else role
            statements += [
                ("INSERT INTO tenant_members VALUES (?,?,?)", (tenant_id, user_id, member_role))
                for tenant_id in tenant_ids
            ]
        return statements

    @app.get("/api/audit", dependencies=[Depends(owner)])
    async def list_audit(limit: int = Query(default=100, ge=1, le=500)):
        rows = await services.store.rows(
            "SELECT id,at,actor,action,target_id,target_email,detail FROM audit_log "
            "ORDER BY at DESC, rowid DESC LIMIT ?", (limit,),
        )
        names = {u["id"]: u["email"] for u in await services.store.rows("SELECT id,email FROM users")}
        for row in rows:
            try:
                row["detail"] = json.loads(row["detail"])
            except ValueError:
                row["detail"] = {"unreadable": True}
            if row["actor"] == "server-admin":
                row["actor_label"] = "server admin token"
            elif row["actor"] == "offline-reset":
                row["actor_label"] = "offline reset command"
            elif row["actor"].startswith("tenant-token:"):
                row["actor_label"] = "enterprise API token"
            else:
                row["actor_label"] = names.get(row["actor"], "deleted account")
        return rows

    invite_lifetime = 7 * 86400

    async def open_invite(token: str):
        """The invite behind a raw token while it is unused and unexpired, else None."""
        row = await services.store.one(
            "SELECT i.id,i.tenant_id,i.role,i.email,i.expires,i.used_at,t.name AS tenant_name "
            "FROM invites i JOIN tenants t ON t.id=i.tenant_id WHERE i.token_hash=?",
            (token_hash(token),),
        )
        if not row or row["used_at"] is not None or row["expires"] <= time.time():
            return None
        return row

    @app.post("/api/tenants/{tenant_id}/invites", status_code=201)
    async def create_invite(
        body: InviteCreate, tenant=Depends(tenant_owner), who=Depends(identity),
        actor: str = Depends(acting),
    ):
        """One-time invite link. The raw token is returned once and only its hash is stored."""
        limit_api("invite_create", tenant["id"], 30)
        if body.role == "owner" and who != "admin":
            raise HTTPException(403, "Only the platform admin can invite a client owner")
        email = body.email.strip().lower() if body.email else None
        if email and await services.store.one("SELECT id FROM users WHERE email=?", (email,)):
            raise HTTPException(409, "A user with that email already exists")
        raw = secrets.token_urlsafe(32)
        now = time.time()
        await services.store.batch([
            ("INSERT INTO invites VALUES (?,?,?,?,?,?,?,?,NULL)",
             (uuid4().hex, token_hash(raw), tenant["id"], body.role, email, actor, now, now + invite_lifetime)),
            audit_statement(actor, "invite.created", tenant["id"], email or "",
                            {"role": body.role, "tenant": tenant["name"]}),
        ])
        return {"token": raw, "role": body.role, "tenant": tenant["name"], "expires": now + invite_lifetime}

    @app.get("/api/tenants/{tenant_id}/staff")
    async def list_tenant_staff(tenant=Depends(tenant_owner)):
        """List staff assigned to this tenant without exposing cross-tenant memberships."""
        return await services.store.rows(
            "SELECT u.id, u.name, u.email, tm.role AS role, u.role AS global_role, u.created "
            "FROM tenant_members tm JOIN users u ON u.id=tm.user_id "
            "WHERE tm.tenant_id=? ORDER BY u.created, u.id",
            (tenant["id"],),
        )

    @app.delete("/api/tenants/{tenant_id}/staff/{user_id}", status_code=204)
    async def remove_tenant_staff(
        user_id: str,
        tenant=Depends(tenant_owner),
        who=Depends(identity),
        actor: str = Depends(acting),
    ):
        """Remove a staff member from this tenant; deletes the user if no other tenant remains."""
        limit_api("staff_remove", tenant["id"], 30)
        target = await services.store.one(
            "SELECT u.id, u.email, u.role AS global_role, tm.role AS tenant_role "
            "FROM tenant_members tm JOIN users u ON u.id=tm.user_id "
            "WHERE tm.tenant_id=? AND tm.user_id=?",
            (tenant["id"], user_id),
        )
        if not target:
            raise HTTPException(404, "Staff member not found")
        if actor == user_id:
            raise HTTPException(400, "You cannot remove your own account here")
        if target["global_role"] in ("owner", "admin"):
            raise HTTPException(403, "Platform accounts cannot be removed here")
        if target["tenant_role"] == "owner" and who not in ("admin", tenant["id"]):
            raise HTTPException(403, "Only the platform admin can remove a client owner")
        remaining = await services.store.one(
            "SELECT 1 FROM tenant_members WHERE user_id=? AND tenant_id<>? LIMIT 1",
            (user_id, tenant["id"]),
        )
        statements = [
            ("DELETE FROM tenant_members WHERE tenant_id=? AND user_id=?", (tenant["id"], user_id)),
            ("DELETE FROM sessions WHERE user_id=?", (user_id,)),
        ]
        if not remaining:
            statements.append(("DELETE FROM users WHERE id=?", (user_id,)))
        statements.append(
            audit_statement(
                actor,
                "staff.removed",
                user_id,
                target["email"],
                {"tenant_id": tenant["id"], "role": target["tenant_role"]},
            )
        )
        try:
            await services.store.batch(statements, must_change=0)
        except LookupError:
            raise HTTPException(404, "Staff member not found") from None
        return Response(status_code=204)

    @app.post("/api/invites/lookup")
    async def lookup_invite(body: InviteLookup, request: Request):
        source = request.client.host if request.client else "unknown"
        if not services.capacity.allow_api("invite_lookup", source, 30):
            raise HTTPException(429, "Too many attempts", headers={"Retry-After": "60"})
        row = await open_invite(body.token)
        if not row:
            raise HTTPException(404, "This invite link is invalid, used or expired")
        return {"tenant": row["tenant_name"], "role": row["role"], "email": row["email"]}

    @app.post("/api/invites/accept")
    async def accept_invite(
        body: InviteAccept, request: Request, response: Response,
    ):
        reject_cross_site(request)
        source = request.client.host if request.client else "unknown"
        if not services.capacity.allow_api("invite_accept", source, 10):
            raise HTTPException(429, "Too many attempts", headers={"Retry-After": "60"})
        row = await open_invite(body.token)
        if not row:
            raise HTTPException(404, "This invite link is invalid, used or expired")
        email = body.email.strip().lower()
        if row["email"] and row["email"] != email:
            raise HTTPException(422, "Use the email address this invite was sent to")
        if problem := weakness(body.password, email):
            raise HTTPException(422, problem)
        if await services.store.one("SELECT id FROM users WHERE email=?", (email,)):
            raise HTTPException(409, "A user with that email already exists")
        user_id = uuid4().hex
        global_role = "client-owner" if row["role"] == "owner" else row["role"]
        hashed = await asyncio.to_thread(password_hash, body.password)
        now = time.time()
        try:
            # The claim is the first statement: if another request used the invite first it
            # changes no row and the whole batch is rolled back.
            await services.store.batch([
                ("UPDATE invites SET used_at=? WHERE id=? AND used_at IS NULL AND expires>?",
                 (now, row["id"], now)),
                ("INSERT INTO users VALUES (?,?,?,?,?,?)",
                 (user_id, body.name.strip(), email, hashed, global_role, now)),
                ("INSERT INTO tenant_members VALUES (?,?,?)", (row["tenant_id"], user_id, row["role"])),
                audit_statement(user_id, "invite.accepted", user_id, email,
                                {"role": row["role"], "tenant_ids": [row["tenant_id"]]}),
            ], must_change=0)
        except LookupError:
            raise HTTPException(404, "This invite link is invalid, used or expired") from None
        except sqlite3.IntegrityError:
            raise HTTPException(409, "A user with that email already exists") from None
        raw, expires = await create_user_session(user_id, remember=False)
        response.set_cookie(
            "omni_session", raw, max_age=int(expires - time.time()),
            httponly=True, samesite="lax", secure=cookie_secure(request),
        )
        return {"authenticated": True, "user": {
            "id": user_id, "name": body.name.strip(), "email": email, "role": global_role,
        }}

    @app.get("/api/users", dependencies=[Depends(owner)])
    async def list_users():
        rows = await services.store.rows("SELECT id FROM users ORDER BY created")
        return [await user_view(row["id"]) for row in rows]

    @app.post("/api/users", status_code=201)
    async def create_user(body: UserInput, actor: str = Depends(owner)):
        limit_api("user_admin", "owner", 30)
        email = body.email.strip().lower()
        if problem := weakness(body.password, email):
            raise HTTPException(422, problem)
        tenant_ids = await valid_member_tenants(body.tenant_ids)
        if body.role in ("operator", "read-only") and not tenant_ids:
            raise HTTPException(422, "Operators and read-only members need at least one tenant")
        if body.role == "admin" and tenant_ids:
            raise HTTPException(422, "Administrators have access to every tenant; omit tenant_ids")
        if await services.store.one("SELECT id FROM users WHERE email=?", (email,)):
            raise HTTPException(409, "A user with that email already exists")
        user_id = uuid4().hex
        hashed = await asyncio.to_thread(password_hash, body.password)
        try:
            await services.store.batch([
                ("INSERT INTO users VALUES (?,?,?,?,?,?)",
                 (user_id, body.name.strip(), email, hashed, body.role, time.time())),
                *membership_statements(user_id, body.role, tenant_ids),
                audit_statement(actor, "user.created", user_id, email,
                                {"role": body.role, "tenant_ids": tenant_ids}),
            ])
        except sqlite3.IntegrityError:
            raise HTTPException(409, "A user with that email already exists") from None
        return await user_view(user_id)

    @app.patch("/api/users/{user_id}")
    async def update_user(user_id: str, body: UserUpdate, actor: str = Depends(owner)):
        limit_api("user_admin", "owner", 30)
        current = await services.store.one("SELECT id,email,role FROM users WHERE id=?", (user_id,))
        if not current:
            raise HTTPException(404, "User not found")
        if current["role"] == "owner":
            raise HTTPException(403, "The owner account cannot be changed here")
        before = await user_view(user_id)
        role, tenant_ids = before["role"], before["tenant_ids"]
        statements = []
        if body.tenant_ids is not None or body.role:
            role = body.role or current["role"]
            tenant_ids = await valid_member_tenants(
                body.tenant_ids if body.tenant_ids is not None else before["tenant_ids"],
            )
            if role in ("operator", "read-only", "client-owner") and not tenant_ids:
                raise HTTPException(422, "Operators, read-only members and client owners need at least one tenant")
            if role == "admin":
                if body.tenant_ids:
                    raise HTTPException(422, "Administrators have access to every tenant; omit tenant_ids")
                tenant_ids = []
            statements += [("UPDATE users SET role=? WHERE id=?", (role, user_id)),
                           *membership_statements(user_id, role, tenant_ids)]
        if (role, tenant_ids) != (before["role"], before["tenant_ids"]):
            statements.append(audit_statement(actor, "user.access_changed", user_id, current["email"], {
                "role": [before["role"], role],
                "tenant_ids": [before["tenant_ids"], tenant_ids],
            }))
        if body.password:
            if problem := weakness(body.password, current["email"]):
                raise HTTPException(422, problem)
            hashed = await asyncio.to_thread(password_hash, body.password)
            statements += [
                ("UPDATE users SET password_hash=? WHERE id=?", (hashed, user_id)),
                ("DELETE FROM sessions WHERE user_id=?", (user_id,)),
                audit_statement(actor, "user.password_reset", user_id, current["email"],
                                {"sessions_revoked": True}),
            ]
        if statements:
            try:
                await services.store.batch(
                    [("UPDATE users SET name=name WHERE id=?", (user_id,)), *statements], must_change=0,
                )
            except LookupError:
                raise HTTPException(404, "User not found") from None
        return await user_view(user_id)

    @app.delete("/api/users/{user_id}", status_code=204)
    async def delete_user(user_id: str, actor: str = Depends(owner)):
        limit_api("user_admin", "owner", 30)
        current = await services.store.one("SELECT id,email,role FROM users WHERE id=?", (user_id,))
        if not current:
            raise HTTPException(404, "User not found")
        if current["role"] == "owner":
            raise HTTPException(403, "The owner account cannot be deleted")
        try:
            await services.store.batch([
                ("DELETE FROM sessions WHERE user_id=?", (user_id,)),
                ("DELETE FROM tenant_members WHERE user_id=?", (user_id,)),
                ("DELETE FROM users WHERE id=?", (user_id,)),
                audit_statement(actor, "user.deleted", user_id, current["email"], {"role": current["role"]}),
            ], must_change=2)
        except LookupError:
            raise HTTPException(404, "User not found") from None
        return Response(status_code=204)

    @app.get("/healthz")
    async def health():
        return {"status": "ok", "version": "0.1.0"}

    def readiness():
        missing = settings.missing_voice_settings()
        if services.vad is None and "SILERO_MODEL" not in missing:
            missing.append("SILERO_MODEL_INVALID")
        if not settings.admin_token.get_secret_value():
            missing.append("ADMIN_TOKEN")

        semantic_active = services.knowledge.embedder is not None
        if semantic_active:
            retrieval_mode = "FAISS semantic + exact FAQ"
        elif settings.semantic_enabled:
            retrieval_mode = (
                "exact FAQ + lexical document retrieval (degraded: semantic backend unavailable)"
            )
        else:
            retrieval_mode = "exact FAQ + lexical document retrieval"

        return {
            "voice_ready": not missing,
            "missing": missing,
            "semantic_cache": semantic_active,
            "retrieval_mode": retrieval_mode,
            "model_error": services.model_error,
            "outbound_enabled": settings.enable_outbound,
            "active_calls": services.capacity.snapshot()["active_calls"],
            "max_calls": settings.max_calls,
            "providers": {
                "speech": (
                    "Sarvam"
                    if settings.stt_provider == settings.tts_provider == "sarvam"
                    else f"STT: {settings.stt_provider.title()} · TTS: {settings.tts_provider.title()}"
                ),
                "stt": settings.stt_provider,
                "tts": settings.tts_provider,
                "reasoning": "Groq",
                "reasoning_model": settings.groq_model,
                "telephony": ["Exotel", "Twilio", "Vobiz"],
            },
        }

    @app.get("/readyz")
    async def ready():
        state = readiness()
        return JSONResponse({"ready": state["voice_ready"]}, status_code=200 if state["voice_ready"] else 503)

    @app.get("/api/status", dependencies=[Depends(identity)])
    async def status(who=Depends(identity)):
        state = readiness()
        if who == "admin":
            state["capacity"] = services.capacity.snapshot()
            state["research_observability"] = services.research.snapshot()
        else:
            if who.startswith("member:"):
                ids = [row["tenant_id"] for row in await services.store.rows(
                    "SELECT tenant_id FROM tenant_members WHERE user_id=?", (who.removeprefix("member:"),),
                )]
                state["active_calls"] = sum(services.capacity.tenant_calls(item) for item in ids)
            else:
                state["active_calls"] = services.capacity.tenant_calls(who)
            state["capacity"] = {
                "active_calls": state["active_calls"],
                "tenant_call_limit": settings.tenant_max_calls,
                "scope": "tenant_single_process",
            }
        return state

    @app.get("/api/tenants")
    async def tenants(who=Depends(identity)):
        if who == "admin":
            return await services.store.rows("SELECT id,name,created,COALESCE(json_extract(config,'$.vertical'),'sales') AS vertical FROM tenants ORDER BY created DESC")
        if who.startswith("member:"):
            return await services.store.rows(
                "SELECT t.id,t.name,t.created,COALESCE(json_extract(t.config,'$.vertical'),'sales') AS vertical FROM tenants t JOIN tenant_members m ON m.tenant_id=t.id "
                "WHERE m.user_id=? AND m.role IN ('operator','read-only','owner') ORDER BY t.created DESC",
                (who.removeprefix("member:"),),
            )
        return await services.store.rows("SELECT id,name,created,COALESCE(json_extract(config,'$.vertical'),'sales') AS vertical FROM tenants WHERE id=?", (who,))

    @app.post("/api/tenants", status_code=201)
    async def create_tenant(body: TenantInput, actor: str = Depends(admin_actor)):
        limit_api("tenant_create", "admin", 30)
        if {s.casefold().strip() for s in body.backchannels} & {
            s.casefold().strip() for s in body.confirmation_phrases
        }:
            raise HTTPException(422, "Confirmation phrases must differ from backchannels")
        return await services.store.create_tenant(
            body.model_dump(),
            extra=lambda tenant_id: [audit_statement(
                actor, "tenant.created", tenant_id, "", {"name": body.name},
            )],
        )

    @app.get("/api/tenants/{tenant_id}")
    async def tenant(tenant=Depends(tenant_access)):
        return tenant

    @app.get("/api/tenants/{tenant_id}/knowledge")
    async def knowledge(tenant=Depends(tenant_access)):
        return await services.store.rows(
            "SELECT id,kind,title,approved,created FROM knowledge WHERE tenant_id=? ORDER BY created DESC",
            (tenant["id"],),
        )

    @app.post("/api/tenants/{tenant_id}/faqs", status_code=201)
    async def faq(body: FAQInput, tenant=Depends(tenant_owner), actor: str = Depends(acting)):
        limit_api("knowledge_write", tenant["id"], 12)
        item = await services.store.add_knowledge(
            tenant["id"], "faq", body.question, body.answer, body.approved,
            extra=lambda item_id: [audit_statement(
                actor, "knowledge.faq_added", item_id, "",
                {"tenant_id": tenant["id"], "title": body.question[:120], "approved": body.approved},
            )],
        )
        services.knowledge.invalidate(tenant["id"])
        await services.knowledge.refresh(tenant["id"])
        return {"id": item}

    @app.post("/api/tenants/{tenant_id}/leads", status_code=201)
    async def create_lead(body: SalesLeadInput, tenant=Depends(tenant_operator)):
        limit_api("sales_write", tenant["id"], 30)
        try:
            lead_id = await services.sales.add_lead(tenant["id"], **body.model_dump())
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Lead identifier is already registered") from None
        return {"id": lead_id}

    @app.post("/api/tenants/{tenant_id}/demo-slots", status_code=201)
    async def create_demo_slot(body: DemoSlotInput, tenant=Depends(tenant_operator)):
        limit_api("sales_write", tenant["id"], 30)
        slot_id = await services.sales.add_slot(
            tenant["id"], body.start_at.isoformat(), body.end_at.isoformat(),
        )
        return {"id": slot_id}

    @app.get("/api/tenants/{tenant_id}/doctors")
    async def list_clinic_doctors(tenant=Depends(tenant_access)):
        return await services.store.rows(
            "SELECT id,name,department FROM doctors WHERE tenant_id=? AND active=1 ORDER BY department,name",
            (tenant["id"],),
        )

    @app.post("/api/tenants/{tenant_id}/doctors", status_code=201)
    async def create_clinic_doctor(body: DoctorInput, tenant=Depends(tenant_operator)):
        limit_api("sales_write", tenant["id"], 30)
        return {"id": await services.appointments.add_doctor(tenant["id"], body.name, body.department)}

    @app.post("/api/tenants/{tenant_id}/appointment-slots", status_code=201)
    async def create_appointment_slot(body: AppointmentSlotInput, tenant=Depends(tenant_operator)):
        limit_api("sales_write", tenant["id"], 30)
        try:
            slot_id = await services.appointments.add_slot(
                tenant["id"], body.doctor_id, body.start_at.isoformat(), body.end_at.isoformat(),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(409, "That doctor already has a slot at this time") from None
        except ValueError:
            raise HTTPException(404, "Doctor not found") from None
        return {"id": slot_id}

    @app.get("/api/tenants/{tenant_id}/appointment-slots")
    async def appointment_slot_summary(tenant=Depends(tenant_access)):
        """Counts only (no patient data): lets the setup checklist tell whether slots exist."""
        rows = await services.store.rows(
            "SELECT status,COUNT(*) AS n FROM appointment_slots WHERE tenant_id=? GROUP BY status",
            (tenant["id"],),
        )
        counts = {row["status"]: row["n"] for row in rows}
        return {"available": counts.get("available", 0), "booked": counts.get("booked", 0)}

    @app.get("/api/tenants/{tenant_id}/appointments")
    async def list_appointments(tenant=Depends(tenant_access)):
        return await services.store.rows(
            "SELECT a.id,a.call_id,a.patient_name,d.name AS doctor,d.department,s.start_at,s.end_at,"
            "a.status,a.created_at FROM appointments a "
            "JOIN appointment_slots s ON s.id=a.slot_id AND s.tenant_id=a.tenant_id "
            "JOIN doctors d ON d.id=s.doctor_id AND d.tenant_id=s.tenant_id "
            "WHERE a.tenant_id=? ORDER BY s.start_at DESC LIMIT 100",
            (tenant["id"],),
        )

    @app.post("/api/tenants/{tenant_id}/documents", status_code=201)
    async def document(
        file: UploadFile = File(...), tenant=Depends(tenant_owner), actor: str = Depends(acting),
    ):
        limit_api("knowledge_write", tenant["id"], 12)
        raw = await file.read(5 * 1024 * 1024 + 1)
        if len(raw) > 5 * 1024 * 1024:
            raise HTTPException(413, "Documents are limited to 5 MiB")
        name = Path(file.filename or "document").name
        extension = Path(name).suffix.lower()

        def extract():
            if extension == ".pdf":
                pdf = PdfReader(io.BytesIO(raw))
                if len(pdf.pages) > 100:
                    raise ValueError("PDFs are limited to 100 pages")
                return "\n".join(page.extract_text() or "" for page in pdf.pages)
            if extension in {".txt", ".md", ".json", ".sql"}:
                return raw.decode("utf-8-sig")
            raise ValueError("Use PDF, TXT, MD, JSON or SQL schema files")

        try:
            text = await asyncio.to_thread(extract)
        except Exception:
            raise HTTPException(
                422, "Could not extract document text; use a text PDF or UTF-8 text file"
            ) from None
        if not text.strip() or len(text) > 300000:
            raise HTTPException(422, "Document must contain 1–300,000 extracted characters")
        item = await services.store.add_knowledge(
            tenant["id"], "document", name, text,
            extra=lambda item_id: [audit_statement(
                actor, "knowledge.document_added", item_id, "",
                {"tenant_id": tenant["id"], "title": name[:120], "characters": len(text)},
            )],
        )
        services.knowledge.invalidate(tenant["id"])
        await services.knowledge.refresh(tenant["id"])
        return {"id": item, "characters": len(text)}

    @app.delete("/api/tenants/{tenant_id}/knowledge/{item_id}")
    async def delete_knowledge(
        item_id: str, tenant=Depends(tenant_owner), actor: str = Depends(acting),
    ):
        item = await services.store.one(
            "SELECT kind,title FROM knowledge WHERE id=? AND tenant_id=?", (item_id, tenant["id"]),
        )
        if not item or not await services.store.delete_knowledge(
            tenant["id"], item_id,
            extra=[audit_statement(
                actor, "knowledge.deleted", item_id, "",
                {"tenant_id": tenant["id"], "kind": item["kind"], "title": item["title"][:120]},
            )],
        ):
            raise HTTPException(404, "Knowledge item not found")
        services.knowledge.invalidate(tenant["id"])
        return {"deleted": True}

    @app.get("/api/tenants/{tenant_id}/lines")
    async def lines(tenant=Depends(tenant_access)):
        return await services.store.rows(
            "SELECT id,provider,number FROM lines WHERE tenant_id=?", (tenant["id"],)
        )

    @app.post("/api/tenants/{tenant_id}/lines", status_code=201)
    async def add_line(body: LineInput, tenant=Depends(tenant_manager), actor: str = Depends(acting)):
        line_id, stream_secret = uuid4().hex, secrets.token_urlsafe(32)
        try:
            await services.store.batch([
                ("INSERT INTO lines VALUES (?,?,?,?,?)",
                 (line_id, tenant["id"], body.provider, body.number, stream_secret)),
                audit_statement(actor, "line.added", line_id, "", {
                    "tenant_id": tenant["id"], "provider": body.provider, "number": body.number,
                }),
            ])
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Phone number is already configured") from None
        return {
            "id": line_id,
            "note": "Configure your carrier with the protected URL from the connection endpoint",
        }

    @app.get("/api/tenants/{tenant_id}/lines/{line_id}/connection")
    async def connection(line_id: str, tenant=Depends(tenant_manager), actor: str = Depends(acting)):
        line = await services.store.one(
            "SELECT * FROM lines WHERE id=? AND tenant_id=?", (line_id, tenant["id"])
        )
        if not line:
            raise HTTPException(404, "Line not found")
        config = line_connection(line, tenant)
        if line["provider"] != "twilio":  # Twilio's URL carries no secret; the others do
            # The secret leaves the server only after its viewing is on record.
            await services.store.batch([audit_statement(
                actor, "line.connection_viewed", line_id, "",
                {"tenant_id": tenant["id"], "provider": line["provider"]},
            )])
        return config

    def line_connection(line, tenant):
        line_id = line["id"]
        base = settings.public_base_url.rstrip("/")
        if not base.startswith("https://"):
            raise HTTPException(409, "Set OMNI_PUBLIC_BASE_URL to your public HTTPS origin first")
        if line["provider"] == "twilio":
            return {"provider": "twilio", "webhook_url": base + "/telephony/twilio/" + line_id}
        if line["provider"] == "vobiz":
            try:
                answer_url = vobiz_answer_url(settings.public_base_url, line_id, line["stream_secret"])
            except ValueError:
                raise HTTPException(409, "Vobiz Answer URL configuration is invalid") from None
            return {
                "provider": "vobiz",
                "webhook_url": answer_url,
            }
        return {
            "provider": "exotel",
            "stream_url": base.replace("https://", "wss://", 1)
            + "/ws/exotel/"
            + line_id
            + "/"
            + line["stream_secret"],
        }

    @app.get("/api/tenants/{tenant_id}/calls")
    async def calls(
        tenant=Depends(tenant_access),
        limit: int = Query(100, ge=1, le=100),
        offset: int = Query(0, ge=0),
        provider: str | None = None,
        status: str | None = None,
        search: str = Query("", max_length=80),
        since: float | None = None,
    ):
        if provider not in (None, "exotel", "twilio", "vobiz") or status not in (
            None, "active", "completed", "failed", "interrupted"
        ):
            raise HTTPException(422, "Invalid call filter")
        clauses = ["tenant_id=?"]
        args = [tenant["id"]]
        if provider:
            clauses.append("provider=?")
            args.append(provider)
        if status:
            clauses.append("status=?")
            args.append(status)
        if search:
            clauses.append("id LIKE ?")
            args.append("%" + search.replace("%", "\\%").replace("_", "\\_") + "%")
            clauses[-1] += " ESCAPE '\\'"
        if since is not None:
            clauses.append("started>=?")
            args.append(since)
        rows = await services.store.rows(
            "SELECT id,tenant_id,provider,status,started,ended,metrics FROM calls WHERE "
            + " AND ".join(clauses)
            + " ORDER BY started DESC LIMIT ? OFFSET ?",
            (*args, limit, offset),
        )
        for row in rows:
            row["metrics"] = json.loads(row["metrics"])
            if row["id"] in services.active:
                session = services.active[row["id"]]
                row["metrics"] = session.metrics
                row["state"] = session.fsm.state
                row["line_number"] = session.line_number
        return rows

    @app.get("/api/tenants/{tenant_id}/analytics")
    async def analytics(tenant=Depends(tenant_access)):
        tenant_id = tenant["id"]
        limit_api("analytics", tenant_id, 60)
        summary = await services.store.one(
            "SELECT COUNT(*) total_calls, "
            "AVG(CASE WHEN ended IS NOT NULL THEN MAX(0,ended-started) END) avg_duration_seconds "
            "FROM calls WHERE tenant_id=?",
            (tenant_id,),
        )
        summary["active_calls"] = sum(
            1 for s in services.active.values() if s.tenant.get("id") == tenant_id
        )
        providers = await services.store.rows(
            "SELECT provider, COUNT(*) calls FROM calls WHERE tenant_id=? GROUP BY provider",
            (tenant_id,),
        )
        outcomes = await services.store.rows(
            "SELECT status, COUNT(*) calls FROM calls WHERE tenant_id=? GROUP BY status",
            (tenant_id,),
        )
        daily = await services.store.rows(
            "SELECT strftime('%Y-%m-%d',started,'unixepoch') day, COUNT(*) calls "
            "FROM calls WHERE tenant_id=? AND started>=? GROUP BY day ORDER BY day",
            (tenant_id, time.time() - 30 * 86400),
        )
        turns = await services.store.one(
            "SELECT AVG(json_array_length(metrics,'$.turns')) avg_turns_per_call "
            "FROM calls WHERE tenant_id=? AND status!='active'",
            (tenant_id,),
        )
        timing = await services.store.one(
            "SELECT AVG(json_extract(j.value,'$.final_transcript_to_first_audio_sent_ms')) "
            "avg_server_first_audio_ms, "
            "COALESCE(SUM(json_extract(j.value,'$.interrupted')=1),0) interruptions "
            "FROM calls c, json_each(c.metrics,'$.turns') j WHERE c.tenant_id=?",
            (tenant_id,),
        )
        return {
            **summary,
            **turns,
            **timing,
            "providers": providers,
            "outcomes": outcomes,
            "daily": daily,
            "scope": "single-worker live state; persisted historical aggregates",
        }

    @app.get("/api/tenants/{tenant_id}/events")
    async def events(
        request: Request, tenant=Depends(tenant_access), who=Depends(identity),
    ):
        tenant_id = tenant["id"]
        cookie = request.cookies.get("omni_session")
        via_cookie = bool(cookie) and await session_identity(cookie) == who

        async def still_allowed():
            # A stream opened with an account session ends when that session, role or tenant
            # access is revoked; bearer-token streams are not affected.
            if not via_cookie:
                return True
            current = await session_identity(cookie)
            return current is not None and await tenant_role(tenant_id, current) is not None

        async def stream():
            queue = services.events.subscribe(tenant_id)
            try:
                yield ": connected\n\n"
                while True:
                    try:
                        event = await asyncio.wait_for(queue.get(), timeout=settings.event_recheck_seconds)
                    except TimeoutError:
                        if not await still_allowed():
                            return
                        yield ": keepalive\n\n"
                        continue
                    if not await still_allowed():
                        return
                    yield "event: " + event["type"] + "\ndata: " + json.dumps(event["call"]) + "\n\n"
            finally:
                services.events.unsubscribe(tenant_id, queue)

        return StreamingResponse(
            stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
        )

    @app.get("/api/tenants/{tenant_id}/actions")
    async def actions(tenant=Depends(tenant_access)):
        return await services.store.rows(
            "SELECT id,call_id,tool,summary,status,created FROM actions WHERE tenant_id=? ORDER BY created DESC LIMIT 100",
            (tenant["id"],),
        )

    @app.get("/api/tenants/{tenant_id}/bookings")
    async def bookings(tenant=Depends(tenant_access)):
        if (tenant.get("config") or {}).get("vertical") == "clinic":
            # Same shape as sales bookings so the console panel renders appointments unchanged.
            return await services.store.rows(
                "SELECT a.id,a.call_id,NULL AS lead_id,a.patient_name||' with '||d.name AS lead_name,"
                "a.slot_id,s.start_at,s.end_at,a.status,a.created_at FROM appointments a "
                "JOIN appointment_slots s ON s.id=a.slot_id AND s.tenant_id=a.tenant_id "
                "JOIN doctors d ON d.id=s.doctor_id AND d.tenant_id=s.tenant_id "
                "WHERE a.tenant_id=? ORDER BY a.created_at DESC LIMIT 100",
                (tenant["id"],),
            )
        return await services.store.rows(
            "SELECT b.id,b.call_id,b.lead_id,l.name AS lead_name,b.slot_id,"
            "s.start_at,s.end_at,b.status,b.created_at "
            "FROM demo_bookings b "
            "JOIN leads l ON l.id=b.lead_id AND l.tenant_id=b.tenant_id "
            "JOIN demo_slots s ON s.id=b.slot_id AND s.tenant_id=b.tenant_id "
            "WHERE b.tenant_id=? ORDER BY b.created_at DESC LIMIT 100",
            (tenant["id"],),
        )

    @app.get("/api/tenants/{tenant_id}/tools")
    async def tools(tenant=Depends(tenant_access), who=Depends(identity)):
        reserved = services.tool_registry.reserved_names()
        remote = [item for item in await services.actions.tools(tenant["id"])
                  if item["name"] not in reserved]
        if role_rank[await tenant_role(tenant["id"], who) or "read-only"] < role_rank["admin"]:
            # Endpoint URLs and the name of the secret env var are configuration, not call data.
            remote = [{k: v for k, v in item.items() if k not in ("url", "auth_env")} for item in remote]
        local = [{**item.llm_schema(), "transport": "local"}
                 for item in services.tool_registry.local_definitions()]
        return [*remote, *local]

    @app.post("/api/tenants/{tenant_id}/tools", dependencies=[Depends(admin)])
    async def add_tool(body: ToolInput, tenant=Depends(tenant_manager), actor: str = Depends(acting)):
        config = body.model_dump()
        if body.name in services.tool_registry.reserved_names():
            raise HTTPException(422, "Tool name is reserved by the agent registry")
        try:
            validate_tool(config)
            await validate_public_url(body.url)
        except Exception:
            raise HTTPException(
                422, "Invalid tool schema, public HTTPS endpoint, or confirmation template"
            ) from None
        replaced = bool(await services.store.one(
            "SELECT 1 FROM tools WHERE tenant_id=? AND name=?", (tenant["id"], body.name),
        ))
        await services.store.batch([
            ("INSERT INTO tools VALUES (?,?,?) ON CONFLICT(tenant_id,name) DO UPDATE SET config=excluded.config",
             (tenant["id"], body.name, json.dumps(config))),
            # Only names and kinds: never the endpoint URL or the secret's env var name.
            audit_statement(actor, "tool.registered", f"{tenant['id']}:{body.name}", "", {
                "tenant_id": tenant["id"], "name": body.name, "kind": body.kind, "replaced": replaced,
            }),
        ])
        return {"registered": body.name}

    @app.post("/api/tenants/{tenant_id}/dial")
    async def dial(body: DialInput, tenant=Depends(tenant_manager), actor: str = Depends(acting)):
        limit_api("dial", tenant["id"], 6)
        snapshot = services.capacity.snapshot()
        if snapshot["saturated"] or services.capacity.tenant_calls(tenant["id"]) >= settings.tenant_max_calls:
            raise HTTPException(503, "Local call capacity exhausted", headers={"Retry-After": "1"})
        if not settings.enable_outbound or not body.consent_confirmed:
            raise HTTPException(409, "Outbound calling must be enabled and recipient consent confirmed")
        if not readiness()["voice_ready"]:
            raise HTTPException(409, "Voice providers are not ready")
        line = await services.store.one(
            "SELECT * FROM lines WHERE id=? AND tenant_id=?", (body.line_id, tenant["id"])
        )
        if not line:
            raise HTTPException(404, "Line not found")
        config = line_connection(line, tenant)
        if line["provider"] == "exotel":
            if not all(
                (
                    settings.exotel_account_sid,
                    settings.exotel_api_key.get_secret_value(),
                    settings.exotel_api_token.get_secret_value(),
                )
            ):
                raise HTTPException(409, "Exotel credentials are missing")
            url = (
                f"https://api-stream.exotel.com/v1/Accounts/{settings.exotel_account_sid}/Calls/connect.json"
            )
            auth = (settings.exotel_api_key.get_secret_value(), settings.exotel_api_token.get_secret_value())
            data = {
                "From": body.to,
                "CallerId": line["number"],
                "StreamType": "bidirectional",
                "StreamUrl": config["stream_url"],
                "Record": "false",
            }
        elif line["provider"] == "twilio":
            if not settings.twilio_account_sid or not settings.twilio_auth_token.get_secret_value():
                raise HTTPException(409, "Twilio credentials are missing")
            url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Calls.json"
            auth = (settings.twilio_account_sid, settings.twilio_auth_token.get_secret_value())
            data = {"To": body.to, "From": line["number"], "Url": config["webhook_url"]}
        elif line["provider"] == "vobiz":
            vobiz_auth_id = settings.vobiz_auth_id.get_secret_value()
            if not re.fullmatch(r"[A-Za-z0-9_-]+", vobiz_auth_id) or not settings.vobiz_auth_token.get_secret_value():
                raise HTTPException(409, "Vobiz credentials are missing or invalid")
            url = f"https://api.vobiz.ai/api/v1/Account/{vobiz_auth_id}/Call/"
            data = {
                "from": line["number"], "to": body.to,
                "answer_url": config["webhook_url"], "answer_method": "POST",
            }
        else:
            raise HTTPException(422, "Unsupported carrier")
        # Spend is recorded first: without an audit row the carrier is never called. The callee's
        # number is caller data and is deliberately not stored.
        correlation_id = uuid4().hex
        await services.store.batch([audit_statement(
            actor, "call.dial_requested", body.line_id, "", {
                "tenant_id": tenant["id"], "line_id": body.line_id, "provider": line["provider"],
                "correlation_id": correlation_id,
            },
        )])

        async def record_outcome(action: str, **extra):
            """The outcome row is best effort: losing it must not hide a call already placed."""
            try:
                await services.store.batch([audit_statement(
                    actor, action, body.line_id, "", {
                        "tenant_id": tenant["id"], "line_id": body.line_id,
                        "provider": line["provider"], "correlation_id": correlation_id, **extra,
                    },
                )])
            except Exception:
                logging.getLogger("omnivoice.dial").exception(
                    "Could not record %s for dial %s", action, correlation_id)

        try:
            if line["provider"] == "vobiz":
                response = await services.http.post(
                    url, json=data, headers={
                        "X-Auth-ID": vobiz_auth_id,
                        "X-Auth-Token": settings.vobiz_auth_token.get_secret_value(),
                    }, timeout=15,
                )
            else:
                response = await services.http.post(url, auth=auth, data=data, timeout=15)
            response.raise_for_status()
        except httpx.HTTPError as error:
            status = error.response.status_code if isinstance(error, httpx.HTTPStatusError) else None
            await record_outcome("call.dial_failed", status=status, error=type(error).__name__)
            raise HTTPException(
                502, "Carrier request failed or its outcome is uncertain; check carrier logs before retrying",
                headers={"X-Correlation-Id": correlation_id},
            ) from None
        await record_outcome("call.dial_submitted", status=response.status_code)
        return {"submitted": True, "correlation_id": correlation_id}

    @app.post("/telephony/twilio/{line_id}")
    async def twiml(line_id: str, request: Request):
        line = await services.store.one("SELECT * FROM lines WHERE id=? AND provider='twilio'", (line_id,))
        secret = settings.twilio_auth_token.get_secret_value()
        if not line or not secret or not settings.public_base_url.startswith("https://"):
            raise HTTPException(403, "Invalid carrier request")
        form = await request.form()
        url = settings.public_base_url.rstrip("/") + request.url.path
        signed = url + "".join(
            key + value for key in sorted(form) for value in sorted(set(form.getlist(key)))
        )
        signature = base64.b64encode(
            hmac.new(secret.encode(), signed.encode(), hashlib.sha1).digest()
        ).decode()
        if not secrets.compare_digest(signature, request.headers.get("X-Twilio-Signature", "")):
            raise HTTPException(403, "Invalid carrier signature")
        stream = settings.public_base_url.replace("https://", "wss://", 1).rstrip("/") + "/ws/twilio"
        xml = (
            "<Response><Connect><Stream url="
            + quoteattr(stream)
            + '><Parameter name="line_id" value='
            + quoteattr(line_id)
            + '/><Parameter name="token" value='
            + quoteattr(line["stream_secret"])
            + "/></Stream></Connect></Response>"
        )
        return Response(xml, media_type="application/xml")

    @app.post("/webhooks/vobiz/{line_id}/{stream_secret}")
    async def vobiz_answer(line_id: str, stream_secret: str, request: Request):
        if not re.fullmatch(r"[a-f0-9]{32}", line_id) or len(stream_secret) > 128:
            raise HTTPException(403, "Invalid carrier request")
        line = await services.store.one(
            "SELECT stream_secret,tenant_id FROM lines WHERE id=? AND provider='vobiz'", (line_id,)
        )
        if not line or not secrets.compare_digest(stream_secret, line["stream_secret"]):
            raise HTTPException(403, "Invalid carrier request")
        origin = vobiz_public_origin(settings.public_base_url)
        # Vobiz signs the callback URL + nonce only when callback credentials are
        # configured. The protected line URL remains mandatory in both cases.
        signatures = (
            ("v3", "x-vobiz-signature-v3", "x-vobiz-signature-v3-nonce", "."),
            ("v2", "x-vobiz-signature-v2", "x-vobiz-signature-v2-nonce", ""),
        )
        if any(request.headers.get(key) for _, key, _, _ in signatures):
            signing_key = settings.vobiz_auth_token.get_secret_value()
            callback_url = origin + request.url.path
            valid_signature = False
            for _, key, nonce_key, separator in signatures:
                provided = request.headers.get(key, "")
                nonce = request.headers.get(nonce_key, "")
                if signing_key and provided and re.fullmatch(r"\d{20}", nonce):
                    expected = base64.b64encode(hmac.new(
                        signing_key.encode(), (callback_url + separator + nonce).encode(), hashlib.sha256
                    ).digest()).decode()
                    valid_signature |= secrets.compare_digest(provided, expected)
            if not valid_signature:
                raise HTTPException(403, "Invalid carrier signature")
        if request.headers.get("content-type", "").split(";", 1)[0] not in {
            "application/x-www-form-urlencoded", "multipart/form-data",
        }:
            raise HTTPException(415, "Unsupported carrier request")
        form = await request.form()
        caller = form.get("From")
        ref = None
        if isinstance(caller, str):
            ref = caller_reference(
                await services.store.installation_secret("caller_reference"), line["tenant_id"], caller,
            )
        services.vobiz_callers.remember(line_id, form.get("CallUUID"), caller, ref)
        stream = (
            origin.replace("https://", "wss://", 1)
            + "/ws/vobiz/" + line_id + "/" + line["stream_secret"]
        )
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Response><Stream bidirectional="true" keepCallAlive="true" '
            'audioTrack="inbound" contentType="audio/x-mulaw;rate=8000">'
            + escape(stream) + "</Stream></Response>"
        )
        return Response(xml, media_type="application/xml")

    async def serve_media(ws, provider, line_id=None, token=None):
        if provider == "vobiz":
            if not line_id or not re.fullmatch(r"[a-f0-9]{32}", line_id) or not token or len(token) > 128:
                await ws.close(1008)
                return
            permitted = await services.store.one(
                "SELECT stream_secret FROM lines WHERE id=? AND provider='vobiz'", (line_id,)
            )
            if not permitted or not secrets.compare_digest(token, permitted["stream_secret"]):
                await ws.close(1008)
                return
        await ws.accept()
        call_id = None
        try:
            async with asyncio.timeout(5):
                message = await ws.receive_json()
                if message.get("event") == "connected":
                    message = await ws.receive_json()
            if message.get("event") != "start":
                await ws.close(1008)
                return
            start = message["start"]
            if provider == "twilio":
                params = start.get("customParameters", {})
                line_id, token = params.get("line_id"), params.get("token")
                fmt = start.get("mediaFormat", {})
                if (
                    fmt.get("sampleRate") != 8000
                    or fmt.get("encoding") != "audio/x-mulaw"
                    or fmt.get("channels") != 1
                ):
                    await ws.close(1003)
                    return
                stream_id = start["streamSid"]
            elif provider == "vobiz":
                stream_id = start.get("streamId")
                carrier_call_id = start.get("callId")
                fmt = start.get("mediaFormat", {})
                if (
                    not isinstance(stream_id, str) or not 1 <= len(stream_id) <= 128
                    or not isinstance(carrier_call_id, str) or not 1 <= len(carrier_call_id) <= 128
                    or fmt.get("sampleRate") != 8000
                    or fmt.get("encoding") != "audio/x-mulaw"
                    or "inbound" not in start.get("tracks", [])
                ):
                    await ws.close(1003)
                    return
            else:
                stream_id = start.get("stream_sid") or message.get("stream_sid")
                fmt = start.get("media_format", {})
                if str(fmt.get("sample_rate", 8000)) != "8000" or fmt.get("encoding", "raw/slin") not in {
                    "base64",
                    "raw/slin",
                    "audio/x-l16",
                    "pcm",
                    "linear16",
                }:
                    await ws.close(1003)
                    return
            line = await services.store.one(
                "SELECT * FROM lines WHERE id=? AND provider=?", (line_id, provider)
            )
            if not line or not token or not secrets.compare_digest(token, line["stream_secret"]):
                await ws.close(1008)
                return
            if not readiness()["voice_ready"] or not stream_id:
                await ws.close(1013)
                return
            tenant = await services.store.tenant(line["tenant_id"])
            call_id = uuid4().hex
            reason = await services.capacity.admit(call_id, tenant["id"])
            if reason:
                await ws.close(1013, reason=reason)
                return
            session = CallSession(call_id, tenant, MediaTransport(ws, provider, stream_id), services)
            session.line_number = line["number"]
            if provider == "vobiz":
                session.metrics["carrier_call_id_hash"] = hashlib.sha256(carrier_call_id.encode()).hexdigest()
                session.metrics["carrier_stream_id_hash"] = hashlib.sha256(stream_id.encode()).hexdigest()
                identity = services.vobiz_callers.take_identity(line_id, carrier_call_id)
                if identity:
                    session.metrics["caller_masked"] = identity[0]
                    if identity[1]:
                        session.sales_state["caller_ref"] = identity[1]
            services.active[call_id] = session
            started = time.time()
            await services.store.execute(
                "INSERT INTO calls (id,tenant_id,provider,status,started) VALUES (?,?,?,?,?)",
                (call_id, tenant["id"], provider, "active", started),
            )
            try:
                services.events.publish(
                    tenant["id"], "call.started",
                    {"id": call_id, "provider": provider, "status": "active", "started": started,
                     "line_number": line["number"], "state": session.fsm.state, "turn_count": 0,
                     "caller_masked": session.metrics.get("caller_masked")},
                )
            except Exception as error:
                logging.getLogger("omnivoice.media").warning(
                    "Failed to publish call.started event: %s", type(error).__name__
                )
            await session.run()
        except Exception as error:
            logging.getLogger("omnivoice.media").warning(
                "Media session ended: %s", type(error).__name__
            )
            if call_id and call_id in services.active:
                services.active[call_id].metrics["errors"] += 1
        finally:
            try:
                if call_id and call_id in services.active:
                    session = services.active.pop(call_id)
                    ended = time.time()
                    final_status = "failed" if session.metrics["errors"] else "completed"
                    await services.store.execute(
                        "UPDATE calls SET status=?,ended=?,metrics=? WHERE id=?",
                        (final_status, ended, json.dumps(session.metrics), call_id),
                    )
                    try:
                        services.research.submit_live(session.metrics, provider, final_status)
                    except Exception as error:
                        logging.getLogger("omnivoice.research").warning(
                            "research_projection_failed failure_type=%s", type(error).__name__
                        )
                    try:
                        services.events.publish(
                            session.tenant["id"], "call.ended",
                            {"id": call_id, "status": final_status, "ended": ended},
                        )
                    except Exception as error:
                        logging.getLogger("omnivoice.media").warning(
                            "Failed to publish call.ended event: %s", type(error).__name__
                        )
            finally:
                if call_id:
                    await services.capacity.release(call_id)
                try:
                    await ws.close()
                except Exception:
                    pass

    @app.websocket("/ws/twilio")
    async def twilio(ws: WebSocket):
        await serve_media(ws, "twilio")

    @app.websocket("/ws/exotel/{line_id}/{token}")
    async def exotel(ws: WebSocket, line_id: str, token: str):
        await serve_media(ws, "exotel", line_id, token)

    @app.websocket("/ws/vobiz/{line_id}/{stream_secret}")
    async def vobiz(ws: WebSocket, line_id: str, stream_secret: str):
        await serve_media(ws, "vobiz", line_id, stream_secret)

    @app.websocket("/ws/audio/{line_id}/{token}")
    async def audio(ws: WebSocket, line_id: str, token: str):
        # Alias for authenticated, Exotel-format PCM telephony gateways.
        await serve_media(ws, "exotel", line_id, token)

    @app.websocket("/ws/audio")
    async def generic_audio(ws: WebSocket):
        # Gateway clients can keep credentials in headers instead of the URL.
        authorization = ws.headers.get("authorization", "")
        token = authorization[7:] if authorization.startswith("Bearer ") else None
        await serve_media(ws, "exotel", ws.headers.get("x-omni-line"), token)

    static = Path(__file__).parent / "static"
    app.mount("/static", StaticFiles(directory=static), name="static")

    @app.get("/", include_in_schema=False)
    async def console():
        return FileResponse(static / "index.html")

    return app
