#!/bin/bash
# =============================================
# MediFlow AI — سكريبت التشغيل
# =============================================

echo "🏥 MediFlow AI — بدء التشغيل"
echo "================================"

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 مش مثبت"
    exit 1
fi

# Create venv if not exists
if [ ! -d "venv" ]; then
    echo "📦 إنشاء البيئة الافتراضية..."
    python3 -m venv venv
fi

# Activate venv
source venv/bin/activate

# Install requirements
echo "📥 تثبيت المكتبات..."
pip install -r requirements.txt -q

# Copy .env if not exists
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "⚠️  تم إنشاء ملف .env — عدّل فيه بياناتك!"
fi

# Create static dir
mkdir -p static templates

echo ""
echo "✅ السيرفر شغال على: http://localhost:8000"
echo "📊 الداشبورد: http://localhost:8000"
echo "📚 API Docs: http://localhost:8000/docs"
echo ""

# Run
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
