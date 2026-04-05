import aiosqlite
import os
from datetime import datetime

DB_PATH = os.getenv("DB_PATH", "mediflow.db")

async def get_db():
    return await aiosqlite.connect(DB_PATH)

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS patients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                phone TEXT UNIQUE NOT NULL,
                age INTEGER,
                chronic_diseases TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS appointments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id INTEGER NOT NULL,
                patient_name TEXT NOT NULL,
                patient_phone TEXT NOT NULL,
                complaint TEXT NOT NULL,
                clinic_id INTEGER DEFAULT 1,
                clinic_name TEXT DEFAULT 'العيادة الرئيسية',
                scheduled_date TEXT NOT NULL,
                scheduled_time TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                booking_ref TEXT UNIQUE NOT NULL,
                ai_summary TEXT DEFAULT '',
                doctor_notes TEXT DEFAULT '',
                prescription TEXT DEFAULT '',
                approved_at TIMESTAMP,
                sent_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (patient_id) REFERENCES patients(id)
            );

            CREATE TABLE IF NOT EXISTS clinics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                address TEXT NOT NULL,
                phone TEXT,
                working_days TEXT DEFAULT 'السبت,الأحد,الاثنين,الثلاثاء,الأربعاء',
                start_time TEXT DEFAULT '17:00',
                end_time TEXT DEFAULT '21:00',
                slot_duration INTEGER DEFAULT 30
            );

            CREATE TABLE IF NOT EXISTS whatsapp_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                phone TEXT NOT NULL,
                step TEXT DEFAULT 'start',
                data TEXT DEFAULT '{}',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            INSERT OR IGNORE INTO clinics (id, name, address, phone, working_days, start_time, end_time)
            VALUES 
                (1, 'عيادة مدينة نصر', 'شارع عباس العقاد، مدينة نصر، القاهرة', '0201012345678', 'السبت,الأحد,الاثنين,الثلاثاء,الأربعاء', '17:00', '21:00'),
                (2, 'عيادة مصر الجديدة', 'شارع مصطفى النحاس، مصر الجديدة', '0201098765432', 'الأثنين,الأربعاء,الجمعة', '10:00', '14:00');
        """)
        await db.commit()
        print("✅ Database initialized")


async def get_or_create_patient(phone: str, name: str = None, age: int = None) -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM patients WHERE phone = ?", (phone,)) as cursor:
            patient = await cursor.fetchone()
        
        if patient:
            return dict(patient)
        
        if name:
            await db.execute(
                "INSERT INTO patients (name, phone, age) VALUES (?, ?, ?)",
                (name, phone, age or 0)
            )
            await db.commit()
            async with db.execute("SELECT * FROM patients WHERE phone = ?", (phone,)) as cursor:
                patient = await cursor.fetchone()
            return dict(patient)
        return None


async def get_available_slots(clinic_id: int, date: str) -> list:
    """Get available time slots for a clinic on a given date"""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT scheduled_time FROM appointments WHERE clinic_id = ? AND scheduled_date = ? AND status != 'cancelled'",
            (clinic_id, date)
        ) as cursor:
            booked = [row[0] for row in await cursor.fetchall()]
    
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM clinics WHERE id = ?", (clinic_id,)) as cursor:
            clinic = dict(await cursor.fetchone())
    
    # Generate slots
    start_h, start_m = map(int, clinic["start_time"].split(":"))
    end_h, end_m = map(int, clinic["end_time"].split(":"))
    slot_min = clinic["slot_duration"]
    
    slots = []
    current_h, current_m = start_h, start_m
    while (current_h * 60 + current_m) < (end_h * 60 + end_m):
        slot = f"{current_h:02d}:{current_m:02d}"
        if slot not in booked:
            slots.append(slot)
        current_m += slot_min
        if current_m >= 60:
            current_h += 1
            current_m -= 60
    
    return slots[:6]  # Max 6 slots shown


async def create_appointment(data: dict) -> str:
    """Create appointment and return booking reference"""
    import random, string
    ref = "MF-" + "".join(random.choices(string.digits, k=4))
    
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO appointments 
            (patient_id, patient_name, patient_phone, complaint, clinic_id, clinic_name, 
             scheduled_date, scheduled_time, booking_ref, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'confirmed')
        """, (
            data["patient_id"], data["patient_name"], data["patient_phone"],
            data["complaint"], data["clinic_id"], data["clinic_name"],
            data["date"], data["time"], ref
        ))
        await db.commit()
    return ref


async def get_session(phone: str) -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM whatsapp_sessions WHERE phone = ?", (phone,)) as cursor:
            row = await cursor.fetchone()
        if row:
            import json
            return {"step": row["step"], "data": json.loads(row["data"])}
        return {"step": "start", "data": {}}


async def save_session(phone: str, step: str, data: dict):
    import json
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO whatsapp_sessions (phone, step, data, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(phone) DO UPDATE SET step=excluded.step, data=excluded.data, updated_at=CURRENT_TIMESTAMP
        """, (phone, step, json.dumps(data, ensure_ascii=False)))
        await db.commit()


async def clear_session(phone: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM whatsapp_sessions WHERE phone = ?", (phone,))
        await db.commit()
