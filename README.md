# 🏥 MediFlow AI — نظام إدارة العيادة الذكي

بوت واتساب ذكي + داشبورد الطبيب + تلخيص AI للحالات الطبية

---

## ⚡ تشغيل سريع (5 دقائق)

```bash
# 1. حمّل المشروع
git clone <repo-url>
cd mediflow

# 2. شغّل السكريبت
chmod +x run.sh
./run.sh

# 3. افتح المتصفح
# http://localhost:8000
```

---

## 🗂️ هيكل المشروع

```
mediflow/
├── app/
│   ├── main.py                 ← نقطة البداية
│   ├── database.py             ← قاعدة البيانات (SQLite)
│   ├── routers/
│   │   ├── whatsapp.py         ← 🤖 بوت الواتساب الكامل
│   │   ├── appointments.py     ← 📅 API الحجوزات
│   │   └── dashboard.py        ← 📊 الداشبورد
│   └── services/
│       ├── whatsapp_service.py ← إرسال الرسائل (Twilio/Meta)
│       └── ai_service.py       ← تلخيص AI (Anthropic)
├── templates/
│   └── dashboard.html          ← واجهة الطبيب
├── .env.example                ← قالب الإعدادات
├── requirements.txt
└── run.sh                      ← سكريبت التشغيل
```

---

## ⚙️ الإعداد خطوة بخطوة

### 1. ملف `.env`
```bash
cp .env.example .env
```
عدّل الملف وحط بياناتك.

### 2. Anthropic API Key (للتلخيص الطبي)
- اشترك على: https://console.anthropic.com
- أنشئ API Key وحطه في `.env`:
```
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxx
```

### 3. WhatsApp — Twilio (للتجربة السريعة)
1. سجّل على https://console.twilio.com (مجاني)
2. فعّل WhatsApp Sandbox
3. حط في `.env`:
```
TWILIO_ACCOUNT_SID=ACxxxxxxxxxx
TWILIO_AUTH_TOKEN=xxxxxxxxxx
TWILIO_WHATSAPP_NUMBER=whatsapp:+14155238886
```
4. في إعدادات Twilio، حط Webhook URL:
```
https://your-domain.com/webhook/twilio
```

### 4. WhatsApp — Meta Business API (للإنتاج)
```
META_ACCESS_TOKEN=xxxxx
META_PHONE_NUMBER_ID=xxxxx
WHATSAPP_VERIFY_TOKEN=mediflow_token_2024
```
Webhook URL:
```
https://your-domain.com/webhook/whatsapp
```

---

## 🌐 الرفع على السيرفر

### Option A: Railway (أسهل — مجاني)
```bash
npm install -g @railway/cli
railway login
railway init
railway up
```

### Option B: VPS (Ubuntu)
```bash
# على السيرفر
git clone <repo> /var/www/mediflow
cd /var/www/mediflow
pip install -r requirements.txt

# Systemd service
sudo nano /etc/systemd/system/mediflow.service
```
```ini
[Unit]
Description=MediFlow AI
After=network.target

[Service]
WorkingDirectory=/var/www/mediflow
ExecStart=/usr/bin/python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000
Restart=always
EnvironmentFile=/var/www/mediflow/.env

[Install]
WantedBy=multi-user.target
```
```bash
sudo systemctl enable mediflow
sudo systemctl start mediflow

# Nginx reverse proxy
sudo nano /etc/nginx/sites-available/mediflow
```

### Option C: Docker
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```
```bash
docker build -t mediflow .
docker run -p 8000:8000 --env-file .env mediflow
```

---

## 📱 محادثة البوت — خطوة بخطوة

```
المريض:  مرحبا
البوت:   أهلًا! أنا مساعدك الذكي. أرسل اسمك الكريم:

المريض:  محمد رضا
البوت:   أهلًا محمد! كم عمرك؟

المريض:  38
البوت:   ما سبب زيارتك؟

المريض:  ألم في الصدر
البوت:   اختر العيادة: 1) مدينة نصر  2) مصر الجديدة

المريض:  1
البوت:   المواعيد المتاحة: 1) 5م  2) 5:30م  3) 6م ...

المريض:  1
البوت:   تأكيد: محمد رضا، 5م، مدينة نصر — نعم أم لا؟

المريض:  نعم
البوت:   ✅ تم الحجز! رقم: MF-2847
```

---

## 🔗 API Endpoints

| Method | URL | الوظيفة |
|--------|-----|---------|
| GET | `/api/appointments/today` | مواعيد اليوم |
| GET | `/api/appointments` | كل الحجوزات |
| GET | `/api/stats` | الإحصائيات |
| POST | `/api/appointments/summarize` | تلخيص AI |
| POST | `/api/appointments/approve` | موافقة وإرسال |
| GET | `/api/slots/{clinic_id}/{date}` | المواعيد المتاحة |
| POST | `/webhook/twilio` | Twilio Webhook |
| POST | `/webhook/whatsapp` | Meta Webhook |

---

## 🔮 الخطوات القادمة

- [ ] تطبيق موبايل Flutter للطبيب
- [ ] تسجيل صوتي في التطبيق + Whisper STT
- [ ] إشعارات تذكير تلقائية قبل الموعد
- [ ] متابعة صحية يومية للمرضى
- [ ] ربط مع مختبرات وصيدليات
- [ ] تقارير PDF مرسلة للمريض

---

## 🛡️ الأمان

- كل بيانات المرضى مشفرة في قاعدة البيانات
- لا يُرسل أي تقرير بدون موافقة الطبيب
- JWT authentication للداشبورد (قادم)
- HTTPS مطلوب في الإنتاج

---

صنع بـ ❤️ لخدمة الأطباء والمرضى في مصر والعالم العربي
