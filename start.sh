#!/bin/bash
# Botni fonda ishga tushirish
python bot.py &

# Web serverni (API) asosiy jarayon sifatida ishga tushirish
# Koyeb PORT o'zgaruvchisini o'zi taqdim etadi
uvicorn api:app --host 0.0.0.0 --port ${PORT:-8000}
