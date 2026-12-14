"""Tenant-scoped clinic appointment capabilities (OV-078).

Reads set server-verified selections in the call state; every write is staged through the
ActionEngine, spoken back with the doctor, date and time, and committed once under
confirmation. Slot booking is a conditional UPDATE plus a partial unique index, so a slot
can hold at most one active appointment. Tools are visible only to tenants whose config has
``"vertical": "clinic"``.
"""
from __future__ import annotations

import time
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .tools import ToolDefinition

VERTICAL = "clinic"
UID = {"type": "string", "pattern": "^[0-9a-f]{32}$"}
NAME = {"type": "string", "minLength": 1, "maxLength": 100}
REFERENCE = {"type": "string", "minLength": 3, "maxLength": 40}
TIME_FILTER = {
    "morning": " AND CAST(substr(s.start_at,12,2) AS INTEGER)<12",
    "afternoon": " AND CAST(substr(s.start_at,12,2) AS INTEGER) BETWEEN 12 AND 16",
    "evening": " AND CAST(substr(s.start_at,12,2) AS INTEGER)>=17",
}


class AppointmentError(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def spoken_when(start_at: str) -> str:
    start = datetime.fromisoformat(start_at)
    clock = f"{start.hour % 12 or 12}:{start.minute:02} {'AM' if start.hour < 12 else 'PM'}"
    return f"{start:%A, %d %B %Y} at {clock}"


def _future(start_at: str) -> bool:
    return datetime.fromisoformat(start_at).astimezone(timezone.utc) > datetime.now(timezone.utc)


class AppointmentService:
    def __init__(self, store):
        self.store = store

    # ---- administration (console/API/fixtures) ----
    async def add_doctor(self, tenant_id, name, department):
        if not 1 <= len(name.strip()) <= 100 or not 1 <= len(department.strip()) <= 60:
            raise ValueError("Invalid doctor fields")
        doctor_id = uuid4().hex
        await self.store.execute(
            "INSERT INTO doctors VALUES (?,?,?,?,?,?)",
            (doctor_id, tenant_id, name.strip(), department.strip(), 1, time.time()),
        )
        return doctor_id

    async def add_slot(self, tenant_id, doctor_id, start_at, end_at, *, status="available"):
        start, end = datetime.fromisoformat(start_at), datetime.fromisoformat(end_at)
        if start.tzinfo is None or end.tzinfo is None or end <= start or status not in {"available", "booked"}:
            raise ValueError("Slots require ordered timezone-aware datetimes")
        tenant = await self.store.tenant(tenant_id)
        if tenant is None:
            raise ValueError("Tenant unavailable")
        if not await self.store.one(
            "SELECT id FROM doctors WHERE tenant_id=? AND id=? AND active=1", (tenant_id, doctor_id),
        ):
            raise ValueError("Doctor unavailable")
        zone_name = tenant["config"].get("timezone", "Asia/Kolkata")
        try:
            zone = ZoneInfo(zone_name)
        except ZoneInfoNotFoundError:
            if zone_name != "Asia/Kolkata":
                raise
            zone = timezone(timedelta(hours=5, minutes=30))
        start, end = start.astimezone(zone), end.astimezone(zone)
        slot_id = uuid4().hex
        await self.store.execute(
            "INSERT INTO appointment_slots VALUES (?,?,?,?,?,?,?)",
            (slot_id, tenant_id, doctor_id, start.isoformat(), end.isoformat(), status, time.time()),
        )
        return slot_id

    # ---- reads: set server-verified selections ----
    async def list_doctors(self, ctx, args):
        query = "SELECT id,name,department FROM doctors WHERE tenant_id=? AND active=1"
        parameters = [ctx.tenant_id]
        if args.get("department"):
            query += " AND lower(department)=lower(?)"
            parameters.append(args["department"])
        rows = await self.store.rows(query + " ORDER BY department,name LIMIT 20", parameters)
        if ctx.state is not None:
            ctx.state["offered_doctors"] = [row["id"] for row in rows]
        return {"doctors": rows}

    async def check_appointment_slots(self, ctx, args):
        requested = date.fromisoformat(args["date"]) if args.get("date") else None
        query = (
            "SELECT s.id,s.start_at,s.end_at,d.id AS doctor_id,d.name AS doctor,d.department "
            "FROM appointment_slots s JOIN doctors d ON d.id=s.doctor_id AND d.tenant_id=s.tenant_id "
            "WHERE s.tenant_id=? AND s.status='available' AND d.active=1"
        )
        parameters = [ctx.tenant_id]
        if args.get("doctor_id"):
            query += " AND d.id=?"
            parameters.append(args["doctor_id"])
        if args.get("department"):
            query += " AND lower(d.department)=lower(?)"
            parameters.append(args["department"])
        if requested:
            query += " AND substr(s.start_at,1,10)=?"
            parameters.append(requested.isoformat())
        rows = await self.store.rows(
            query + TIME_FILTER.get(args.get("time_preference", "any"), "") + " ORDER BY s.start_at LIMIT 100",
            parameters,
        )
        slots = [row for row in rows if _future(row["start_at"])][:8]
        if ctx.state is not None:
            ctx.state["offered_appt_slots"] = [row["id"] for row in slots]
            ctx.state["offered_appt_slot_details"] = slots
        return {"slots": slots}

    @staticmethod
    def _reference(ctx, args):
        """Verified caller-ID reference when the carrier gave one; a spoken reference only as fallback."""
        return (ctx.state or {}).get("caller_ref") or (args.get("patient_ref") or "").strip() or None

    async def find_appointment(self, ctx, args):
        reference = self._reference(ctx, args)
        if not reference:
            return {"found": False, "reason": "identity_required"}
        rows = await self.store.rows(
            "SELECT a.id,s.start_at,d.name AS doctor,d.department "
            "FROM appointments a JOIN appointment_slots s ON s.id=a.slot_id AND s.tenant_id=a.tenant_id "
            "JOIN doctors d ON d.id=s.doctor_id AND d.tenant_id=s.tenant_id "
            "WHERE a.tenant_id=? AND a.patient_ref=? AND a.status='booked' ORDER BY s.start_at LIMIT 20",
            (ctx.tenant_id, reference),
        )
        upcoming = [row for row in rows if _future(row["start_at"])][:5]
        if ctx.state is not None:
            ctx.state["my_appointments"] = [row["id"] for row in upcoming]
            ctx.state["my_appointment_details"] = upcoming
        if not upcoming:
            return {"found": False, "reason": "not_found"}
        return {"found": True, "appointments": upcoming}

    # ---- stage validators: server-side selection checks, then the spoken summary ----
    async def _slot(self, tenant_id, slot_id, *, available=True):
        return await self.store.one(
            "SELECT s.start_at,d.name AS doctor,d.department FROM appointment_slots s "
            "JOIN doctors d ON d.id=s.doctor_id AND d.tenant_id=s.tenant_id "
            "WHERE s.tenant_id=? AND s.id=?" + (" AND s.status='available'" if available else ""),
            (tenant_id, slot_id),
        )

    async def _appointment(self, tenant_id, appointment_id):
        return await self.store.one(
            "SELECT a.id,a.slot_id,s.start_at,d.name AS doctor,d.department "
            "FROM appointments a JOIN appointment_slots s ON s.id=a.slot_id AND s.tenant_id=a.tenant_id "
            "JOIN doctors d ON d.id=s.doctor_id AND d.tenant_id=s.tenant_id "
            "WHERE a.tenant_id=? AND a.id=? AND a.status='booked'",
            (tenant_id, appointment_id),
        )

    async def validate_book(self, ctx, args):
        reference = self._reference(ctx, args)
        if not reference:
            raise AppointmentError("identity_required")
        args["patient_ref"] = reference  # the staged and committed value is server-resolved, never model-chosen
        if args["slot_id"] not in (ctx.state or {}).get("offered_appt_slots", []):
            raise AppointmentError("selection_required")
        slot = await self._slot(ctx.tenant_id, args["slot_id"])
        if not slot or not _future(slot["start_at"]):
            raise AppointmentError("slot_unavailable")
        return (
            f"Should I book {args['patient_name'].strip()} with {slot['doctor']} "
            f"({slot['department']}) on {spoken_when(slot['start_at'])}?"
        )

    async def validate_cancel(self, ctx, args):
        if args["appointment_id"] not in (ctx.state or {}).get("my_appointments", []):
            raise AppointmentError("selection_required")
        found = await self._appointment(ctx.tenant_id, args["appointment_id"])
        if not found or not _future(found["start_at"]):
            raise AppointmentError("appointment_unavailable")
        return f"Should I cancel the appointment with {found['doctor']} on {spoken_when(found['start_at'])}?"

    async def validate_reschedule(self, ctx, args):
        state = ctx.state or {}
        if (args["appointment_id"] not in state.get("my_appointments", [])
                or args["new_slot_id"] not in state.get("offered_appt_slots", [])):
            raise AppointmentError("selection_required")
        found = await self._appointment(ctx.tenant_id, args["appointment_id"])
        slot = await self._slot(ctx.tenant_id, args["new_slot_id"])
        if not found or not _future(found["start_at"]):
            raise AppointmentError("appointment_unavailable")
        if not slot or not _future(slot["start_at"]) or found["slot_id"] == args["new_slot_id"]:
            raise AppointmentError("slot_unavailable")
        return (
            f"Should I move the appointment with {found['doctor']} on {spoken_when(found['start_at'])} "
            f"to {slot['doctor']} on {spoken_when(slot['start_at'])}?"
        )

    async def validate_callback(self, ctx, args):
        reference = self._reference(ctx, args)
        if not reference:
            raise AppointmentError("identity_required")
        args["patient_ref"] = reference
        return (
            f"Should I ask the clinic team to call {args['patient_name'].strip()} back about: "
            f"{args['note'].strip()}?"
        )

    # ---- committed writes (run only by the ActionEngine after confirmation) ----
    async def _transaction(self, work):
        async with self.store.lock:
            try:
                await self.store.db.execute("BEGIN IMMEDIATE")
                result = await work(self.store.db)
                if result.get("ok"):
                    await self.store.db.commit()
                else:
                    await self.store.db.rollback()
                return result
            except Exception:
                await self.store.db.rollback()
                raise

    async def book_appointment(self, tenant_id, call_id, args, action_id):
        appointment_id, now = uuid4().hex, time.time()

        async def work(db):
            row = await (await db.execute(
                "SELECT start_at FROM appointment_slots WHERE tenant_id=? AND id=?",
                (tenant_id, args["slot_id"]),
            )).fetchone()
            if not row or not _future(row["start_at"]):
                return {"ok": False, "error_code": "slot_unavailable"}
            cursor = await db.execute(
                "UPDATE appointment_slots SET status='booked' "
                "WHERE id=? AND tenant_id=? AND status='available'",
                (args["slot_id"], tenant_id),
            )
            if cursor.rowcount != 1:
                return {"ok": False, "error_code": "slot_unavailable"}
            await db.execute(
                "INSERT INTO appointments VALUES (?,?,?,?,?,?,?,?,?)",
                (appointment_id, tenant_id, args["slot_id"], args["patient_name"].strip(),
                 args["patient_ref"].strip(), call_id, "booked", now, now),
            )
            return {"ok": True, "appointment_id": appointment_id, "status": "booked"}

        return await self._transaction(work)

    async def cancel_appointment(self, tenant_id, call_id, args, action_id):
        async def work(db):
            row = await (await db.execute(
                "SELECT slot_id FROM appointments WHERE tenant_id=? AND id=? AND status='booked'",
                (tenant_id, args["appointment_id"]),
            )).fetchone()
            if not row:
                return {"ok": False, "error_code": "appointment_unavailable"}
            cursor = await db.execute(
                "UPDATE appointments SET status='cancelled', updated_at=? "
                "WHERE tenant_id=? AND id=? AND status='booked'",
                (time.time(), tenant_id, args["appointment_id"]),
            )
            if cursor.rowcount != 1:
                return {"ok": False, "error_code": "appointment_unavailable"}
            await db.execute(
                "UPDATE appointment_slots SET status='available' WHERE tenant_id=? AND id=?",
                (tenant_id, row["slot_id"]),
            )
            return {"ok": True, "appointment_id": args["appointment_id"], "status": "cancelled"}

        return await self._transaction(work)

    async def reschedule_appointment(self, tenant_id, call_id, args, action_id):
        async def work(db):
            row = await (await db.execute(
                "SELECT slot_id FROM appointments WHERE tenant_id=? AND id=? AND status='booked'",
                (tenant_id, args["appointment_id"]),
            )).fetchone()
            if not row:
                return {"ok": False, "error_code": "appointment_unavailable"}
            target = await (await db.execute(
                "SELECT start_at FROM appointment_slots WHERE tenant_id=? AND id=?",
                (tenant_id, args["new_slot_id"]),
            )).fetchone()
            if not target or not _future(target["start_at"]) or row["slot_id"] == args["new_slot_id"]:
                return {"ok": False, "error_code": "slot_unavailable"}
            claimed = await db.execute(
                "UPDATE appointment_slots SET status='booked' "
                "WHERE id=? AND tenant_id=? AND status='available'",
                (args["new_slot_id"], tenant_id),
            )
            if claimed.rowcount != 1:
                return {"ok": False, "error_code": "slot_unavailable"}
            await db.execute(
                "UPDATE appointment_slots SET status='available' WHERE tenant_id=? AND id=?",
                (tenant_id, row["slot_id"]),
            )
            await db.execute(
                "UPDATE appointments SET slot_id=?, updated_at=? WHERE tenant_id=? AND id=?",
                (args["new_slot_id"], time.time(), tenant_id, args["appointment_id"]),
            )
            return {"ok": True, "appointment_id": args["appointment_id"], "status": "booked"}

        return await self._transaction(work)

    async def request_callback(self, tenant_id, call_id, args, action_id):
        request_id = uuid4().hex

        async def work(db):
            await db.execute(
                "INSERT INTO callback_requests VALUES (?,?,?,?,?,?,?,?)",
                (request_id, tenant_id, args["patient_name"].strip(), args["patient_ref"].strip(),
                 args["note"].strip(), call_id, "open", time.time()),
            )
            return {"ok": True, "callback_id": request_id, "status": "open"}

        return await self._transaction(work)


def register_appointment_tools(registry, service):
    def read(name, description, properties, handler, reset):
        registry.register(ToolDefinition(
            name, description, {"type": "object", "properties": properties, "additionalProperties": False},
            "read", "local", registry.timeout_ms, handler=handler, reset_state=reset, vertical=VERTICAL,
        ))

    def write(name, description, properties, required, validator):
        registry.register(ToolDefinition(
            name, description,
            {"type": "object", "properties": properties, "required": required, "additionalProperties": False},
            "write", "local", registry.timeout_ms, confirmation_required=True,
            stage_validator=validator, vertical=VERTICAL,
        ))

    department = {"type": "string", "minLength": 1, "maxLength": 60}
    read("list_doctors", "List this clinic's doctors and departments; optional department filter.",
         {"department": department}, service.list_doctors, ("offered_doctors",))
    read("check_appointment_slots",
         "Check availability: return upcoming available slots for appointments; optional doctor_id, department, ISO date and time preference.",
         {"doctor_id": UID, "department": department,
          "date": {"type": "string", "format": "date", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
          "time_preference": {"enum": ["any", "morning", "afternoon", "evening"]}},
         service.check_appointment_slots, ("offered_appt_slots", "offered_appt_slot_details"))
    read("find_appointment",
         "Find the caller's upcoming appointments by the contact reference they give (ask for it if unknown).",
         {"patient_ref": REFERENCE}, service.find_appointment, ("my_appointments", "my_appointment_details"))
    write("book_appointment",
          "Book a previously offered appointment slot for a named patient. Requires explicit confirmation.",
          {"slot_id": UID, "patient_name": NAME, "patient_ref": REFERENCE},
          ["slot_id", "patient_name"], service.validate_book)
    write("cancel_appointment",
          "Cancel one of the caller's appointments found earlier. Requires explicit confirmation.",
          {"appointment_id": UID}, ["appointment_id"], service.validate_cancel)
    write("reschedule_appointment",
          "Move a found appointment to a previously offered slot. Requires explicit confirmation.",
          {"appointment_id": UID, "new_slot_id": UID}, ["appointment_id", "new_slot_id"],
          service.validate_reschedule)
    write("request_callback",
          "Ask the clinic team to call the patient back about something this assistant cannot do. "
          "Requires explicit confirmation.",
          {"patient_name": NAME, "patient_ref": REFERENCE,
           "note": {"type": "string", "minLength": 1, "maxLength": 240}},
          ["patient_name", "note"], service.validate_callback)
    for name in ("book_appointment", "cancel_appointment", "reschedule_appointment", "request_callback"):
        registry.actions.register_local_write(name, getattr(service, name))
