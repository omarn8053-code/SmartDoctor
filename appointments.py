from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional
import aiosqlite
from datetime import datetime

from app.database import DB_PATH, get_available_slots
from app.services.ai_service import summarize_session
from app.services.whatsapp_service import send_whatsapp_message

router = APIRouter()


class SummarizeRequest(BaseModel):
    appointment_id: int
    transcript: str


class ApproveRequest(BaseModel):
    appointment_id: int
    summary: str
    prescription: str
    doctor_notes: Optional[str] = ""


# ====== GET ALL TODAY'S APPOINTMENTS ======
@router.get("/appointments/today")
async def get_today_appointments():
    today = datetime.now().strftime("%Y-%m-%d")
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT a.*, p.chronic_diseases
            FROM appointments a
            LEFT JOIN patients p ON a.patient_id = p.id
            WHERE a.scheduled_date = ?
            ORDER BY a.scheduled_time ASC
        """, (today,)) as cursor:
            rows = await cursor.fetchall()
    return [dict(r) for r in rows]


# ====== GET ALL APPOINTMENTS ======
@router.get("/appointments")
async def get_appointments(status: Optional[str] = None, limit: int = 50):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        if status:
            async with db.execute("""
                SELECT * FROM appointments WHERE status = ?
                ORDER BY scheduled_date DESC, scheduled_time DESC LIMIT ?
            """, (status, limit)) as cursor:
                rows = await cursor.fetchall()
        else:
            async with db.execute("""
                SELECT * FROM appointments
                ORDER BY scheduled_date DESC, scheduled_time DESC LIMIT ?
            """, (limit,)) as cursor:
                rows = await cursor.fetchall()
    return [dict(r) for r in rows]


# ====== GET SINGLE APPOINTMENT ======
@router.get("/appointments/{appointment_id}")
async def get_appointment(appointment_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM appointments WHERE id = ?", (appointment_id,)
        ) as cursor:
            row = await cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Appointment not found")
    return dict(row)


# ====== AI SUMMARIZE SESSION ======
@router.post("/appointments/summarize")
async def summarize_appointment(req: SummarizeRequest):
    """Send transcript to AI and get medical summary"""
    try:
        summary = await summarize_session(req.transcript)
        
        # Save to DB
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE appointments SET ai_summary = ? WHERE id = ?",
                (summary, req.appointment_id)
            )
            await db.commit()
        
        return {"summary": summary, "appointment_id": req.appointment_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ====== DOCTOR APPROVES AND SENDS REPORT ======
@router.post("/appointments/approve")
async def approve_and_send(req: ApproveRequest):
    """Doctor approves summary and sends report to patient"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM appointments WHERE id = ?", (req.appointment_id,)
        ) as cursor:
            appt = await cursor.fetchone()
    
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found")
    
    appt = dict(appt)
    
    # Build report message
    report_msg = f"""📋 *تقريرك الطبي من عيادة {appt['clinic_name']}*
━━━━━━━━━━━━━━━━━━━━━
👤 الاسم: {appt['patient_name']}
📅 التاريخ: {appt['scheduled_date']}

🩺 *ملخص الحالة:*
{req.summary}

💊 *الروشتة والتعليمات:*
{req.prescription if req.prescription else 'سيتم إعطاؤها في العيادة'}

📝 *ملاحظات الطبيب:*
{req.doctor_notes if req.doctor_notes else 'لا توجد ملاحظات إضافية'}

━━━━━━━━━━━━━━━━━━━━━
هذا التقرير تم مراجعته والموافقة عليه من الطبيب ✅
للاستفسار أرسل: *مرحبا*"""
    
    # Send WhatsApp message
    sent = await send_whatsapp_message(appt["patient_phone"], report_msg)
    
    # Update appointment
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            UPDATE appointments 
            SET status = 'completed', ai_summary = ?, prescription = ?,
                doctor_notes = ?, approved_at = CURRENT_TIMESTAMP, sent_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (req.summary, req.prescription, req.doctor_notes, req.appointment_id))
        await db.commit()
    
    return {"success": True, "sent": sent, "message": "تم إرسال التقرير للمريض"}


# ====== GET STATS ======
@router.get("/stats")
async def get_stats():
    today = datetime.now().strftime("%Y-%m-%d")
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM appointments WHERE scheduled_date = ?", (today,)) as c:
            today_total = (await c.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM appointments WHERE scheduled_date = ? AND status = 'completed'", (today,)) as c:
            today_done = (await c.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM appointments WHERE scheduled_date = ? AND status = 'confirmed'", (today,)) as c:
            today_waiting = (await c.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM patients", ) as c:
            total_patients = (await c.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM appointments WHERE status = 'completed'", ) as c:
            total_completed = (await c.fetchone())[0]
    
    return {
        "today_total": today_total,
        "today_done": today_done,
        "today_waiting": today_waiting,
        "total_patients": total_patients,
        "total_completed": total_completed,
    }


# ====== GET CLINICS ======
@router.get("/clinics")
async def get_clinics():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM clinics") as cursor:
            rows = await cursor.fetchall()
    return [dict(r) for r in rows]


# ====== GET AVAILABLE SLOTS ======
@router.get("/slots/{clinic_id}/{date}")
async def get_slots(clinic_id: int, date: str):
    slots = await get_available_slots(clinic_id, date)
    return {"clinic_id": clinic_id, "date": date, "slots": slots}
