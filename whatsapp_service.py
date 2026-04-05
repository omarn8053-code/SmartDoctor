"""
WhatsApp Sending Service
يدعم Twilio و Meta WhatsApp Business API
"""
import os
import httpx
import logging

logger = logging.getLogger(__name__)

WHATSAPP_PROVIDER = os.getenv("WHATSAPP_PROVIDER", "twilio")  # "twilio" or "meta"

# Twilio config
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_WHATSAPP_NUMBER = os.getenv("TWILIO_WHATSAPP_NUMBER", "whatsapp:+14155238886")

# Meta config
META_ACCESS_TOKEN = os.getenv("META_ACCESS_TOKEN", "")
META_PHONE_NUMBER_ID = os.getenv("META_PHONE_NUMBER_ID", "")


async def send_whatsapp_message(to_phone: str, message: str) -> bool:
    """
    Send WhatsApp message via configured provider.
    Returns True on success, False on failure.
    In development (no keys), just logs the message.
    """
    
    # Clean phone number
    phone = to_phone.replace("+", "").replace(" ", "").replace("-", "")
    if not phone.startswith("20"):
        phone = "20" + phone.lstrip("0")
    
    logger.info(f"📤 Sending to {phone}: {message[:50]}...")
    
    if WHATSAPP_PROVIDER == "meta" and META_ACCESS_TOKEN:
        return await _send_via_meta(phone, message)
    elif WHATSAPP_PROVIDER == "twilio" and TWILIO_ACCOUNT_SID:
        return await _send_via_twilio(phone, message)
    else:
        # Development mode - just log
        logger.info(f"""
╔══════════════════════════════════╗
║  📱 WhatsApp Message (DEV MODE)  ║
╠══════════════════════════════════╣
║  To: +{phone}
║  Message:
{message}
╚══════════════════════════════════╝
""")
        return True


async def _send_via_meta(phone: str, message: str) -> bool:
    """Send via Meta WhatsApp Business API"""
    url = f"https://graph.facebook.com/v18.0/{META_PHONE_NUMBER_ID}/messages"
    
    payload = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "text",
        "text": {"body": message}
    }
    
    headers = {
        "Authorization": f"Bearer {META_ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }
    
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json=payload, headers=headers, timeout=10)
            if resp.status_code == 200:
                logger.info(f"✅ Meta: Message sent to {phone}")
                return True
            else:
                logger.error(f"❌ Meta error: {resp.status_code} - {resp.text}")
                return False
    except Exception as e:
        logger.error(f"❌ Meta exception: {e}")
        return False


async def _send_via_twilio(phone: str, message: str) -> bool:
    """Send via Twilio WhatsApp API"""
    import base64
    
    url = f"https://api.twilio.com/2010-04-01/Accounts/{TWILIO_ACCOUNT_SID}/Messages.json"
    
    auth = base64.b64encode(f"{TWILIO_ACCOUNT_SID}:{TWILIO_AUTH_TOKEN}".encode()).decode()
    
    payload = {
        "From": TWILIO_WHATSAPP_NUMBER,
        "To": f"whatsapp:+{phone}",
        "Body": message
    }
    
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                url,
                data=payload,
                headers={"Authorization": f"Basic {auth}"},
                timeout=10
            )
            if resp.status_code in [200, 201]:
                logger.info(f"✅ Twilio: Message sent to {phone}")
                return True
            else:
                logger.error(f"❌ Twilio error: {resp.status_code} - {resp.text}")
                return False
    except Exception as e:
        logger.error(f"❌ Twilio exception: {e}")
        return False
