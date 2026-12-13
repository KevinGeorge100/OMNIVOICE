"""Seed a SYNTHETIC clinic tenant ("Sunrise Medical Clinic") for demos and tests (OV-078).

Contains no real clinic, doctor or patient data. Writes only to the SQLite file you name; it never
calls a provider or carrier. Usage: python scripts/seed_clinic_demo.py --db data/demo-clinic.db
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from omnivoice.appointments import AppointmentService  # noqa: E402
from omnivoice.store import Store  # noqa: E402

DOCTORS = (("Dr. Asha Menon", "Paediatrics"), ("Dr. Ravi Nair", "General Medicine"),
           ("Dr. Meera Iyer", "Dermatology"))
HOURS = (10, 11, 15, 16, 17)


async def seed(db: Path, days: int = 5) -> dict:
    store = Store(db)
    await store.open()
    try:
        tenant = await store.create_tenant({
            "name": "Sunrise Medical Clinic", "language": "en-IN", "vertical": "clinic",
            "greeting": "Thank you for calling Sunrise Medical Clinic. How can I help you today?",
            "instructions": "Synthetic demo clinic. Book, move or cancel appointments only. "
                            "Give no medical advice.",
        })
        service = AppointmentService(store)
        zone = timezone(timedelta(hours=5, minutes=30))  # IST has no DST; avoids needing tzdata
        start_day = datetime.now(zone).date() + timedelta(days=1)
        slots = 0
        for name, department in DOCTORS:
            doctor = await service.add_doctor(tenant["id"], name, department)
            for offset in range(days):
                day = start_day + timedelta(days=offset)
                if day.weekday() == 6:
                    continue
                for hour in HOURS:
                    begin = datetime(day.year, day.month, day.day, hour, 0, tzinfo=zone)
                    await service.add_slot(
                        tenant["id"], doctor, begin.isoformat(), (begin + timedelta(minutes=30)).isoformat(),
                    )
                    slots += 1
        return {"tenant_id": tenant["id"], "doctors": len(DOCTORS), "slots": slots}
    finally:
        await store.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--days", type=int, default=5)
    args = parser.parse_args()
    print(asyncio.run(seed(args.db, args.days)))
