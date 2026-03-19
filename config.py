import os

# Production Configuration: Use environment variables if available
BOT_TOKEN = os.getenv("BOT_TOKEN", "8627673385:AAGf3b8WlyJSfFmiPcByYKbgKSb_nJL_AyQ")
ADMINS = os.getenv("ADMINS", "ucerll,uzbekiza").lower().split(",")
SERVER_URL = os.getenv("SERVER_URL", "https://your-domain.uz")

# Win probability (0.05 = 5%, 0.10 = 10%)
WIN_PROBABILITY = float(os.getenv("WIN_PROBABILITY", "0.05"))

# Maximum daily tries
MAX_TRIES = int(os.getenv("MAX_TRIES", "3"))
