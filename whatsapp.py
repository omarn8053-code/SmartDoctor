"""
WhatsApp Bot Router
يستقبل رسائل WhatsApp ويدير محادثة الحجز خطوة بخطوة
"""
from fastapi import APIRouter, Request, Form, HTTPException
from fastapi.responses import PlainTextResponse
import os
import json
import re
from datetime import datetime, timedelta

from app.database import (
    get_session, save_session, clear_session,
    get_or_create_patient, get_available_slots,
    create_appointment
)
from app.services.whatsapp_service import send_whatsapp_message
from app.services.ai_service import generate_booking_confirmation

router = APIRouter()

DOCTOR_NAME = os.getenv("DOCTOR_NAME", "د. أحمد سالم")
CLINICS = [
    {"id": 1, "name": "عيادة مدينة نصر", "address": "شارع عباس العقاد، مدينة نصر"},
    {"id": 2, "name": "عيادة مصر الجديدة", "address": "شارع مصطفى النحاس، مصر الجديدة"},
]


# ====== WEBHOOK VERIFICATION (Meta/Twilio) ======
@router.get("/whatsapp")
async def verify_webhook(request: Request):
    """Meta WhatsApp API webhook verification"""
    params = dict(request.query_params)
    verify_token = os.getenv("WHATSAPP_VERIFY_TOKEN", "mediflow_token_2024")
    
    if params.get("hub.verify_token") == verify_token:
        return PlainTextResponse(params.get("hub.challenge", ""))
    raise HTTPException(status_code=403, detail="Invalid verify token")


# ====== MAIN WEBHOOK - receives messages ======
@router.post("/whatsapp")
async def whatsapp_webhook(request: Request):
    """Receives incoming WhatsApp messages from Meta API"""
    try:
        body = await request.json()
        
        # Extract message from Meta API format
        entry = body.get("entry", [{}])[0]
        changes = entry.get("changes", [{}])[0]
        value = changes.get("value", {})
        messages = value.get("messages", [])
        
        if not messages:
            return {"status": "no messages"}
        
        message = messages[0]
        phone = message.get("from", "")
        msg_type = message.get("type", "text")
        
        if msg_type == "text":
            text = message.get("text", {}).get("body", "").strip()
        elif msg_type == "interactive":
            # Button reply
            text = message.get("interactive", {}).get("button_reply", {}).get("id", "")
        else:
            await send_whatsapp_message(phone, "عذرًا، أقدر أستقبل نصوص فقط حاليًا 📝")
            return {"status": "unsupported type"}
        
        await handle_conversation(phone, text)
        return {"status": "ok"}
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"status": "error", "detail": str(e)}


# ====== TWILIO WEBHOOK (alternative) ======
@router.post("/twilio")
async def twilio_webhook(
    From: str = Form(...),
    Body: str = Form(...)
):
    """Receives incoming WhatsApp messages from Twilio"""
    phone = From.replace("whatsapp:", "").replace("+", "")
    text = Body.strip()
    await handle_conversation(phone, text)
    return PlainTextResponse("", status_code=200)


# ====== CORE CONVERSATION HANDLER ======
async def handle_conversation(phone: str, text: str):
    """Main conversation state machine"""
    session = await get_session(phone)
    step = session["step"]
    data = session["data"]
    
    text_lower = text.lower().strip()
    
    # Global commands
    if text_lower in ["مرحبا", "هلا", "السلام عليكم", "اهلا", "hi", "hello", "start", "ابدأ", "أهلا"]:
        await start_conversation(phone)
        return
    
    if text_lower in ["الغاء", "الغاء الحجز", "cancel", "إلغاء"]:
        await clear_session(phone)
        await send_whatsapp_message(phone, "تم إلغاء العملية ✅\nللبدء من جديد أرسل: *مرحبا*")
        return

    # State machine
    handlers = {
        "start": handle_start,
        "collect_name": handle_name,
        "collect_age": handle_age,
        "collect_complaint": handle_complaint,
        "select_clinic": handle_clinic_selection,
        "select_date": handle_date_selection,
        "select_time": handle_time_selection,
        "confirm": handle_confirmation,
    }
    
    handler = handlers.get(step, handle_start)
    await handler(phone, text, data)


# ====== STEP HANDLERS ======

async def start_conversation(phone: str):
    await save_session(phone, "collect_name", {})
    msg = f"""مرحبًا بك في عيادة *{DOCTOR_NAME}* 🏥

أنا مساعدك الذكي MediFlow ⚡
بساعدك تحجز موعدك في ثوانٍ!

للبدء، من فضلك أرسل *اسمك الكريم كاملًا*:"""
    await send_whatsapp_message(phone, msg)


async def handle_start(phone: str, text: str, data: dict):
    await start_conversation(phone)


async def handle_name(phone: str, text: str, data: dict):
    if len(text) < 3:
        await send_whatsapp_message(phone, "الاسم قصير جدًا، من فضلك أرسل اسمك الكامل:")
        return
    
    data["name"] = text
    await save_session(phone, "collect_age", data)
    await send_whatsapp_message(phone, f"أهلًا *{text}* 😊\n\nكم عمرك؟ (أرسل الرقم فقط)")


async def handle_age(phone: str, text: str, data: dict):
    try:
        age = int(re.search(r'\d+', text).group())
        if not 1 <= age <= 120:
            raise ValueError
    except:
        await send_whatsapp_message(phone, "من فضلك أرسل عمرك كرقم صحيح (مثال: 35)")
        return
    
    data["age"] = age
    await save_session(phone, "collect_complaint", data)
    await send_whatsapp_message(phone, "ما سبب زيارتك للطبيب؟\n_(اكتب شكواك الرئيسية بكلمة أو جملة)_")


async def handle_complaint(phone: str, text: str, data: dict):
    if len(text) < 3:
        await send_whatsapp_message(phone, "من فضلك اكتب شكواك بشكل أوضح:")
        return
    
    data["complaint"] = text
    await save_session(phone, "select_clinic", data)
    
    clinics_text = "\n".join([f"{i+1}️⃣ *{c['name']}*\n   📍 {c['address']}" for i, c in enumerate(CLINICS)])
    msg = f"""اختر العيادة المناسبة لك:

{clinics_text}

_(أرسل رقم العيادة)_"""
    await send_whatsapp_message(phone, msg)


async def handle_clinic_selection(phone: str, text: str, data: dict):
    try:
        choice = int(re.search(r'\d', text).group()) - 1
        if not 0 <= choice < len(CLINICS):
            raise ValueError
    except:
        await send_whatsapp_message(phone, f"من فضلك أرسل رقم من 1 إلى {len(CLINICS)}")
        return
    
    clinic = CLINICS[choice]
    data["clinic_id"] = clinic["id"]
    data["clinic_name"] = clinic["name"]
    await save_session(phone, "select_date", data)
    
    # Generate next 5 weekdays
    dates = []
    day_names = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
    d = datetime.now()
    for _ in range(7):
        d += timedelta(days=1)
        if d.weekday() < 6:  # Skip Friday (5) only
            ar_day = day_names[d.weekday()]
            dates.append({"label": f"{ar_day} {d.strftime('%d/%m')}", "value": d.strftime("%Y-%m-%d")})
        if len(dates) == 5:
            break
    
    data["available_dates"] = dates
    dates_text = "\n".join([f"{i+1}️⃣ {d['label']}" for i, d in enumerate(dates)])
    
    msg = f"""*{clinic['name']}* ✅

اختر التاريخ المناسب:

{dates_text}

_(أرسل رقم اليوم)_"""
    await send_whatsapp_message(phone, msg)


async def handle_date_selection(phone: str, text: str, data: dict):
    dates = data.get("available_dates", [])
    try:
        choice = int(re.search(r'\d', text).group()) - 1
        if not 0 <= choice < len(dates):
            raise ValueError
    except:
        await send_whatsapp_message(phone, f"من فضلك أرسل رقم من 1 إلى {len(dates)}")
        return
    
    selected = dates[choice]
    data["date"] = selected["value"]
    data["date_label"] = selected["label"]
    
    # Get available slots
    slots = await get_available_slots(data["clinic_id"], selected["value"])
    
    if not slots:
        await send_whatsapp_message(phone, "عذرًا، لا توجد مواعيد متاحة في هذا اليوم 😔\nاختر يومًا آخر:")
        return
    
    data["available_slots"] = slots
    await save_session(phone, "select_time", data)
    
    # Convert to 12h Arabic format
    def to_arabic_time(t):
        h, m = map(int, t.split(":"))
        period = "م" if h >= 12 else "ص"
        h12 = h if h <= 12 else h - 12
        return f"{h12}:{m:02d} {period}"
    
    slots_text = "\n".join([f"{i+1}️⃣ الساعة {to_arabic_time(s)}" for i, s in enumerate(slots)])
    msg = f"""المواعيد المتاحة يوم *{selected['label']}*:

{slots_text}

_(أرسل رقم الوقت المناسب)_"""
    await send_whatsapp_message(phone, msg)


async def handle_time_selection(phone: str, text: str, data: dict):
    slots = data.get("available_slots", [])
    try:
        choice = int(re.search(r'\d', text).group()) - 1
        if not 0 <= choice < len(slots):
            raise ValueError
    except:
        await send_whatsapp_message(phone, f"من فضلك أرسل رقم من 1 إلى {len(slots)}")
        return
    
    data["time"] = slots[choice]
    await save_session(phone, "confirm", data)
    
    h, m = map(int, slots[choice].split(":"))
    period = "م" if h >= 12 else "ص"
    h12 = h if h <= 12 else h - 12
    time_label = f"{h12}:{m:02d} {period}"
    
    msg = f"""تأكيد موعدك:

👤 الاسم: *{data['name']}*
🏥 العيادة: *{data['clinic_name']}*
📅 التاريخ: *{data['date_label']}*
🕐 الوقت: *{time_label}*
🩺 الشكوى: *{data['complaint']}*

هل تريد تأكيد الحجز؟
✅ أرسل: *نعم*
❌ أرسل: *لا* للإلغاء"""
    await send_whatsapp_message(phone, msg)


async def handle_confirmation(phone: str, text: str, data: dict):
    if text.strip() in ["نعم", "yes", "اه", "أه", "تمام", "ok", "okay", "موافق", "1"]:
        # Create patient and appointment
        patient = await get_or_create_patient(phone, data["name"], data.get("age"))
        
        if not patient:
            await send_whatsapp_message(phone, "حدث خطأ، من فضلك أعد المحاولة")
            return
        
        data["patient_id"] = patient["id"]
        data["patient_name"] = data["name"]
        data["patient_phone"] = phone
        
        ref = await create_appointment(data)
        
        h, m = map(int, data["time"].split(":"))
        period = "م" if h >= 12 else "ص"
        h12 = h if h <= 12 else h - 12
        time_label = f"{h12}:{m:02d} {period}"
        
        msg = f"""✅ *تم الحجز بنجاح!*

🔢 رقم الحجز: *{ref}*
👤 الاسم: {data['name']}
🏥 العيادة: {data['clinic_name']}
📅 التاريخ: {data['date_label']}
🕐 الوقت: {time_label}

📌 *تذكير:*
• احضر قبل موعدك بـ 10 دقائق
• أحضر أي تقارير أو تحاليل سابقة
• سيصلك تذكير قبل موعدك بساعتين

شكرًا لثقتك بعيادة *{DOCTOR_NAME}* 🙏
لأي استفسار أرسل: *مرحبا*"""
        
        await send_whatsapp_message(phone, msg)
        await clear_session(phone)
    
    elif text.strip() in ["لا", "no", "الغاء", "إلغاء", "cancel"]:
        await clear_session(phone)
        await send_whatsapp_message(phone, "تم الإلغاء ✅\nللحجز مرة أخرى أرسل: *مرحبا*")
    
    else:
        await send_whatsapp_message(phone, "من فضلك أرسل *نعم* للتأكيد أو *لا* للإلغاء")
