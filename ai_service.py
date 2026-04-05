"""
AI Service - Medical Summarization
يستخدم Anthropic API لتلخيص الحالات الطبية
"""
import os
import httpx
import logging

logger = logging.getLogger(__name__)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
AI_MODEL = "claude-sonnet-4-20250514"

SYSTEM_PROMPT = """أنت مساعد طبي ذكي متخصص. مهمتك تلخيص محادثات الكشف الطبي بشكل مفيد للطبيب.

اكتب الملخص باللغة العربية بأسلوب طبي مختصر يشمل:
- الشكوى الرئيسية
- الأعراض المذكورة  
- الملاحظات المهمة
- أي معلومات تاريخية مرضية ذُكرت

الملخص يجب أن يكون في ٣-٥ جمل فقط، واضح ومباشر للطبيب.
لا تضع عناوين أو نقاط، فقط نص سردي مترابط."""


async def summarize_session(transcript: str) -> str:
    """
    Summarize a medical session transcript using Claude.
    Falls back to a structured summary if API key not configured.
    """
    if not ANTHROPIC_API_KEY:
        logger.warning("⚠️ ANTHROPIC_API_KEY not set, using fallback summary")
        return _fallback_summary(transcript)
    
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": ANTHROPIC_API_KEY,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json"
                },
                json={
                    "model": AI_MODEL,
                    "max_tokens": 500,
                    "system": SYSTEM_PROMPT,
                    "messages": [{
                        "role": "user",
                        "content": f"لخص هذه الجلسة الطبية للطبيب:\n\n{transcript}"
                    }]
                },
                timeout=30
            )
            
            if resp.status_code == 200:
                data = resp.json()
                summary = data["content"][0]["text"]
                logger.info("✅ AI Summary generated")
                return summary
            else:
                logger.error(f"❌ Anthropic API error: {resp.status_code}")
                return _fallback_summary(transcript)
    
    except Exception as e:
        logger.error(f"❌ AI Service error: {e}")
        return _fallback_summary(transcript)


async def generate_booking_confirmation(patient_name: str, details: dict) -> str:
    """Generate personalized booking confirmation message"""
    return f"تم حجز موعدك يا {patient_name} بنجاح!"


def _fallback_summary(transcript: str) -> str:
    """Simple fallback when AI is not available"""
    words = transcript.split()
    preview = " ".join(words[:50]) + ("..." if len(words) > 50 else "")
    return f"[ملخص تلقائي - يُنصح بإضافة ANTHROPIC_API_KEY للحصول على ملخص ذكي]\n\nالنص المُدخل: {preview}"
