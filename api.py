from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
import random
import sqlite3
import database
from aiogram import Bot
import config
import os

app = FastAPI()

# Enable CORS for WebApp
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class PlayRequest(BaseModel):
    user_id: int
    box_index: int

@app.get("/get-user-data/{user_id}")
async def get_user_data(user_id: int):
    user = database.get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return {
        "id": user['user_id'],
        "fullname": user['first_name'],
        "current_tries": user['tries'],
        "has_won": user['has_won']
    }

@app.post("/play-game")
async def play_game(request: PlayRequest):
    user_id = request.user_id
    user = database.get_user(user_id)
    
    if not user:
        return {"status": "error", "message": "User not found"}
    if user['tries'] <= 0:
        return {"status": "error", "message": "Imkoniyatlar tugadi"}
    if user['has_won']:
        return {"status": "error", "message": "Siz allaqachon yutgansiz"}

    win_prob = float(database.get_setting("win_probability", "0.05"))
    
    # Try to play internally to reduce tries
    if not database.try_play(user_id):
        return {"status": "error", "message": "Baza xatosi"}
    
    result = "lose"
    box_content = "bo'sh"

    if random.random() < win_prob:
        result = "win"
        box_content = "🎁 Ramazon Sovg'asi"
        
        # Log winner and get assigned admin
        win_id, assigned_admin_username = database.add_winner(user_id, win_type=box_content)
        
        # Notify Admin via Bot
        admin_chat_id = database.get_admin_id(assigned_admin_username)
        if admin_chat_id:
            msg = (f"🎉 G'OLIB BO'LDI! (API WebApp)\n"
                   f"Ism: {user['first_name']}\n"
                   f"Tel: {user['phone']}\n"
                   f"ID: {user_id}\n"
                   f"Admin: @{assigned_admin_username}")
            try:
                bot = Bot(token=config.BOT_TOKEN)
                await bot.send_message(admin_chat_id, msg)
                await bot.session.close()
            except Exception as e:
                print(f"Admin notify error: {e}")

    updated_user = database.get_user(user_id)
    return {
        "status": "success",
        "game_result": result,
        "box_content": box_content,
        "remaining_tries": updated_user['tries']
    }

# Production: Serve the WebApp files
if os.path.exists("webapp"):
    app.mount("/webapp", StaticFiles(directory="webapp"), name="webapp")

@app.get("/")
async def serve_webapp():
    return FileResponse("webapp/index.html")
