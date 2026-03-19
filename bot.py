import asyncio
import logging
import random
import datetime
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
import config
import database

logging.basicConfig(level=logging.INFO)

bot = Bot(token=config.BOT_TOKEN)
dp = Dispatcher()

# Define states for FSM
class Form(StatesGroup):
    waiting_for_phone = State()
    waiting_for_broadcast = State()
    waiting_for_probability = State()
    waiting_for_sub1_link = State()
    waiting_for_sub2_link = State()
    waiting_for_sub3_link = State()
    waiting_for_max_tries = State()

# --- Keyboard Generators ---

def get_main_keyboard():
    # Production WebApp URL from config
    webapp_url = f"{config.SERVER_URL}/" 
    
    kb = [
        [KeyboardButton(text="🎁 Omadingizni sinang!", web_app=types.WebAppInfo(url=webapp_url))],
        [KeyboardButton(text="👤 Profil"), KeyboardButton(text="📜 Qoidalar")]
    ]
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

def get_admin_keyboard():
    kb = [
        [KeyboardButton(text="📢 Xabar tarqatish"), KeyboardButton(text="🏆 G'oliblar ro'yxati")],
        [KeyboardButton(text="⚙️ Yutish foizi"), KeyboardButton(text="🔗 Kanal linklari")],
        [KeyboardButton(text="📊 Statistika"), KeyboardButton(text="🧧 Kunlik urinishlar")],
        [KeyboardButton(text="🏠 Asosiy menyu")]
    ]
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

def get_boxes_keyboard():
    kb = [
        [
            InlineKeyboardButton(text="📦 1-quti", callback_data="box_1"),
            InlineKeyboardButton(text="📦 2-quti", callback_data="box_2"),
            InlineKeyboardButton(text="📦 3-quti", callback_data="box_3"),
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=kb)

# --- Admin Handlers ---

@dp.message(F.text == "📊 Statistika")
async def show_bot_stats(message: types.Message):
    if (message.from_user.username or "").lower() not in config.ADMINS: return
    total_users, total_winners = database.get_stats()
    text = (
        f"📊 *Bot statistikasi:*\n\n"
        f"👥 Jami foydalanuvchilar: {total_users}\n"
        f"🎁 Jami g'oliblar: {total_winners}\n"
    )
    await message.answer(text, parse_mode="Markdown")

@dp.message(F.text == "🧧 Kunlik urinishlar")
async def show_tries_settings(message: types.Message, state: FSMContext):
    if (message.from_user.username or "").lower() not in config.ADMINS: return
    current_max = database.get_setting("max_tries", "3")
    await message.answer(
        f"Hozirgi kunlik bepul urinishlar soni: {current_max} ta.\n\n"
        "Yangi sonni kiriting (misol uchun: 1 yoki 5):"
    )
    await state.set_state(Form.waiting_for_max_tries)

@dp.message(Form.waiting_for_max_tries)
async def process_max_tries_set(message: types.Message, state: FSMContext):
    if message.text.isdigit():
        database.set_setting("max_tries", message.text)
        await message.answer(f"✅ Muvaffaqiyatli! Endi foydalanuvchilarga kuniga {message.text} ta urinish beriladi.")
        await state.clear()
    else:
        await message.answer("Xato! Faqat butun son kiriting.")

@dp.message(Command("admin", "panel", "control", "dashboard"))
async def cmd_admin(message: types.Message):
    username = (message.from_user.username or "").lower()
    if username not in config.ADMINS:
        return
    await message.answer("Xush kelibsiz admin! 🛠\nBoshqaruv paneli:", reply_markup=get_admin_keyboard())

@dp.message(F.text == "📢 Xabar tarqatish")
async def broadcast_start(message: types.Message, state: FSMContext):
    if (message.from_user.username or "").lower() not in config.ADMINS: return
    await message.answer("Barcha foydalanuvchilarga yubormoqchi bo'lgan xabaringizni kiriting (matn, rasm yoki video):")
    await state.set_state(Form.waiting_for_broadcast)

@dp.message(Form.waiting_for_broadcast)
async def broadcast_process(message: types.Message, state: FSMContext):
    users = database.get_all_users()
    count = 0
    await message.answer("⏳ Tarqatish boshlandi...")
    for uid in users:
        try:
            await message.send_copy(chat_id=uid)
            count += 1
            await asyncio.sleep(0.05)
        except Exception:
            pass
    await message.answer(f"✅ Xabar {count} ta foydalanuvchiga yetkazildi!")
    await state.clear()

@dp.message(F.text == "🏆 G'oliblar ro'yxati")
async def show_winners_list(message: types.Message):
    if (message.from_user.username or "").lower() not in config.ADMINS: return
    winners = database.get_all_winners()
    if not winners:
        await message.answer("Hozircha g'oliblar yo'q.")
        return
    
    txt = "🏆 *Barcha g'oliblar ruyxati:*\n\n"
    for w in winners:
        txt += f"{w['id']}. {w['first_name']} (@{w['username']}) - {w['phone']}\n"
    
    if len(txt) > 4000:
        txt = txt[:4000] + "..."
    await message.answer(txt, parse_mode="Markdown")

@dp.message(F.text == "⚙️ Yutish foizi")
async def show_prob_settings(message: types.Message, state: FSMContext):
    if (message.from_user.username or "").lower() not in config.ADMINS: return
    current_prob = database.get_win_probability()
    await message.answer(
        f"Hozirgi yutish foizi: {current_prob * 100}%\n\n"
        "Yangi foizni kiriting (0 dan 100 gacha son yozing, masalan 5 so'zi 5% degani):"
    )
    await state.set_state(Form.waiting_for_probability)

@dp.message(Form.waiting_for_probability)
async def process_prob_set(message: types.Message, state: FSMContext):
    try:
        val = float(message.text)
        if 0 <= val <= 100:
            # Convert percentage to probability (e.g. 50 -> 0.5)
            database.set_win_probability(val / 100.0)
            await message.answer(f"✅ Muvaffaqiyatli! Yangi ehtimollik: {val}% qilib belgilandi.")
            await state.clear()
        else:
            await message.answer("Xato! Foiz 0 va 100 oralig'ida bo'lishi kerak.")
    except Exception:
        await message.answer("Iltimos, faqat son kiriting (masalan: 1 yoki 5 yoki 50)")

@dp.message(F.text == "🔗 Kanal linklari")
async def show_channel_settings(message: types.Message):
    if (message.from_user.username or "").lower() not in config.ADMINS: return
    sub1 = database.get_setting("sub1_url", "https://t.me/phytondasturlar")
    sub2 = database.get_setting("sub2_url", "https://t.me/+PxvDnz8U514yOWZi")
    sub3 = database.get_setting("sub3_url", "")
    
    rows = [
        [InlineKeyboardButton(text="1-kanalni o'zgartirish", callback_data="edit_sub_1")],
        [InlineKeyboardButton(text="2-kanalni o'zgartirish", callback_data="edit_sub_2")]
    ]
    
    txt = (
        f"🔗 *Joriy kanallar ro'yxati:*\n\n"
        f"1. {sub1}\n"
        f"2. {sub2}\n"
    )
    
    if sub3:
        txt += f"3. {sub3}\n"
        rows.append([InlineKeyboardButton(text="3-kanalni o'zgartirish", callback_data="edit_sub_3")])
    else:
        rows.append([InlineKeyboardButton(text="➕ Yangi kanal qo'shish", callback_data="edit_sub_3")])
        
    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    
    await message.answer(
        txt + "\nQaysi kanalni o'zgartirmoqchisiz?",
        reply_markup=kb, parse_mode="Markdown"
    )

@dp.callback_query(F.data.startswith("edit_sub_"))
async def start_edit_sub(callback: types.CallbackQuery, state: FSMContext):
    sub_num = callback.data.split("_")[-1]
    await callback.message.answer(f"Yangi {sub_num}-kanal linkini yuboring (https://... shaklida):")
    if sub_num == "1":
        await state.set_state(Form.waiting_for_sub1_link)
    elif sub_num == "2":
        await state.set_state(Form.waiting_for_sub2_link)
    else:
        await state.set_state(Form.waiting_for_sub3_link)
    await callback.answer()

@dp.message(Form.waiting_for_sub1_link)
async def process_sub1_set(message: types.Message, state: FSMContext):
    if message.text.startswith("https://"):
        database.set_setting("sub1_url", message.text)
        await message.answer(f"✅ 1-kanal linki muvaffaqiyatli o'zgartirildi!")
        await state.clear()
    else:
        await message.answer("Xato! Link 'https://' bilan boshlanishi kerak.")

@dp.message(Form.waiting_for_sub2_link)
async def process_sub2_set(message: types.Message, state: FSMContext):
    if message.text.startswith("https://"):
        database.set_setting("sub2_url", message.text)
        await message.answer(f"✅ 2-kanal linki muvaffaqiyatli o'zgartirildi!")
        await state.clear()
    else:
        await message.answer("Xato! Link 'https://' bilan boshlanishi kerak.")

@dp.message(Form.waiting_for_sub3_link)
async def process_sub3_set(message: types.Message, state: FSMContext):
    if message.text.startswith("https://"):
        database.set_setting("sub3_url", message.text)
        await message.answer(f"✅ 3-kanal linki muvaffaqiyatli saqlandi!")
        await state.clear()
    else:
        await message.answer("Xato! Link 'https://' bilan boshlanishi kerak.")

@dp.message(F.text == "🏠 Asosiy menyu")
async def back_to_main(message: types.Message):
    await message.answer("Bosh menyu:", reply_markup=get_main_keyboard())

# --- User Handlers ---

@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    username = (message.from_user.username or "").lower()
    first_name = message.from_user.first_name or ""
    
    # 1. Admin tekshiruvi (faqat shu qism admin uchun ishlasin)
    if username in config.ADMINS:
        database.add_user(user_id, first_name, username)
        database.set_admin_id(username, message.chat.id)
        # Faqatgina ushbu xabar va menyu kelsin
        await message.answer("Xush kelibsiz admin! 🛠️", reply_markup=get_admin_keyboard())
        return

    # 2. Oddiy foydalanuvchilar uchun flow
    referred_by = None
    args = message.text.split()
    if len(args) > 1 and args[1].isdigit():
        referred_by = int(args[1])
    
    database.add_user(user_id, first_name, username, referred_by)
    user = database.get_user(user_id)
    
    welcome_text = (
        "Ramazon muborak! 🌙\n"
        "Ushbu muqaddas oyda sizga va oilangizga sog‘lik, iymon halovati va cheksiz baxt tilaymiz. "
        "Botingizdan foydalanayotganingiz uchun tashakkur!\n\n"
    )

    if not user['phone']:
        phone_kb = ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="📱 Telefon raqamni yuborish", request_contact=True)]],
            resize_keyboard=True, one_time_keyboard=True
        )
        await message.answer(welcome_text + "O'yinda ishtirok etish uchun telefon raqamingizni yuboring:", reply_markup=phone_kb)
        await state.set_state(Form.waiting_for_phone)
    else:
        await message.answer(welcome_text + "Raqamingiz tasdiqlangan. O'yinni boshlashingiz mumkin!", reply_markup=get_main_keyboard())

@dp.message(F.contact)
async def process_contact(message: types.Message, state: FSMContext):
    if message.contact:
        phone = message.contact.phone_number
        database.update_phone(message.from_user.id, phone)
        await message.answer("Raqamingiz muvaffaqiyatli saqlandi! 🎉\nEndi o'ynashingiz mumkin.", reply_markup=get_main_keyboard())
        await state.clear()

@dp.message(F.text == "🎁 Omadingizni sinang!")
async def play_game(message: types.Message):
    user_id = message.from_user.id
    user = database.get_user(user_id)
    
    if not user['phone']:
        await message.answer("Iltimos, avvalo /start ni bosib telefon raqamingizni yuboring!")
        return
        
    if database.check_admin_win(user_id):
        await message.answer("Siz allaqachon sovg'a yutib olgansiz! Ushbu botda har bir ishtirokchi faqat bir marta yutishi mumkin. 😊")
        return

    has_tries = database.try_play(user_id)
    if not has_tries:
        u = database.get_user(user_id)
        if not u['sub1_bonus']:
            sub1_url = database.get_setting("sub1_url", "https://t.me/phytondasturlar")
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📢 Kanalga obuna bo'lish", url=sub1_url)],
                [InlineKeyboardButton(text="✅ Tekshirish (3 ta imkoniyat)", callback_data="check_sub_1")]
            ])
            await message.answer("Sizning bugungi 3 ta imkoniyatingiz tugadi! ❌\nYana 3 ta qo'shimcha imkoniyat olish uchun kanalga obuna bo'ling:", reply_markup=kb)
        elif not u['sub2_bonus']:
            sub2_url = database.get_setting("sub2_url", "https://t.me/+PxvDnz8U514yOWZi")
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📢 Ikkinchi kanalimiz", url=sub2_url)],
                [InlineKeyboardButton(text="✅ Tekshirish (Yana 3 ta imkoniyat)", callback_data="check_sub_2")]
            ])
            await message.answer("Imkoniyatlar yana tugadi.\nOxirgi marta yana 3 ta qo'shimcha imkoniyat olish uchun ushbu kanalga kiring:", reply_markup=kb)
        elif not u['sub3_bonus'] and database.get_setting("sub3_url", ""):
            sub3_url = database.get_setting("sub3_url")
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📢 Uchinchi kanalimiz", url=sub3_url)],
                [InlineKeyboardButton(text="✅ Tekshirish (Yana 3 ta imkoniyat)", callback_data="check_sub_3")]
            ])
            await message.answer("Imkoniyatlar tugadi.\nBonus imkoniyat olish uchun ushbu kanalga kiring:", reply_markup=kb)
        else:
            now = datetime.datetime.now()
            midnight = (now + datetime.timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
            diff = midnight - now
            hours, remainder = divmod(diff.seconds, 3600)
            minutes, _ = divmod(remainder, 60)
            await message.answer(f"Siz bugungi barcha (shuningdek bonusli) imkoniyatlardan foydalanib bo'ldingiz! ⏳\nYangi imkoniyatlar berilishiga *{hours} soat {minutes} daqiqa* qoldi.", parse_mode="Markdown")
        return
        
    await message.answer("Omadingizni sinab ko'ring! Qutilardan birini tanlang:", reply_markup=get_boxes_keyboard())

@dp.callback_query(F.data.startswith("check_sub_"))
async def check_subscription(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    sub_num = int(callback.data.split("_")[-1])
    database.give_bonus_tries(user_id, sub_num)
    await callback.message.edit_text(f"🎉 Rahmat! Sizga bonus sifatida yana 3 ta imkoniyat berildi. O'yinni davom ettirishingiz mumkin!")
    await callback.answer("3 ta imkoniyat qo'shildi!", show_alert=True)

@dp.callback_query(F.data.startswith("box_"))
async def process_box_click(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    if database.check_admin_win(user_id):
        await callback.answer("Siz allaqachon sovg'a egasisiz!", show_alert=True)
        return

    try: await callback.message.edit_reply_markup(reply_markup=None)
    except Exception: pass

    prob = database.get_win_probability()
    if random.random() < prob:
        win_number = database.add_winner(user_id)
        await callback.message.edit_text("🎉 Tabriklaymiz! Siz yutdingiz!\n\nTez orada admin siz bilan bog'lanadi.")
        await callback.answer("Siz sovg'a yutib oldingiz!", show_alert=True)
        
        # Log winner and get assigned admin using new DB logic
        win_id, assigned_admin_username = database.add_winner(user_id, win_type="🎁 Ramazon Sovg'asi")
        
        # Notify Admin via Bot in requested format
        admin_chat_id = database.get_admin_id(assigned_admin_username)
        user_info = database.get_user(user_id)
        
        msg = (f"🎉 *G'OLIB BO'LDI!*\n\n"
               f"👤 *Ism:* {user_info['first_name']}\n"
               f"📱 *Tel:* {user_info['phone']}\n"
               f"🆔 *ID:* `{user_id}`\n"
               f"🎁 *Yutuq:* Ramazon Sovg'asi")
               
        if admin_chat_id:
            try: await bot.send_message(admin_chat_id, msg, parse_mode="Markdown")
            except Exception: pass
    else:
        user = database.get_user(user_id)
        await callback.message.edit_text(f"😔 Afsuski bu quti bo'sh chiqdi.\n\nSizning bugungi qolgan urinishlaringiz: {user['tries']} ta.")

@dp.message(F.text == "👤 Profil")
async def show_profile(message: types.Message):
    user_id = message.from_user.id
    user = database.get_user(user_id)
    if not user: return
    
    # Calculate time until midnight
    now = datetime.datetime.now()
    midnight = (now + datetime.timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    diff = midnight - now
    hours, remainder = divmod(diff.seconds, 3600)
    minutes, _ = divmod(remainder, 60)
    time_str = f"{hours} soat {minutes} daqiqa"
    
    bot_info = await bot.get_me()
    ref_link = f"https://t.me/{bot_info.username}?start={user_id}"
    
    phone = user['phone'] if user['phone'] else "Kiritilmagan"
    txt = (
        f"👤 *Sizning profilingiz:*\n\n"
        f"💳 ID: `{user_id}`\n"
        f"📞 Tel: {phone}\n"
        f"🎁 Urinishlar: {user['tries']} ta\n"
        f"👥 Takliflar: {user['referrals_count']} ta\n\n"
        f"⏳ Yangi urinishlargacha: *{time_str}* qoldi.\n\n"
        f"🔗 *Sizning taklif havolangiz:*\n{ref_link}\n\n"
        f"_(Har bir taklif qilingan do'stingiz uchun +1 ta qo'shimcha urinish beriladi!)_"
    )
    await message.answer(txt, parse_mode="Markdown")

@dp.message(F.text == "📜 Qoidalar")
async def show_rules(message: types.Message):
    text = "📜 *Bot qoidalari:*\n\n1. Har kuni urinishlarga egasiz.\n2. Yutuq omadga bog'liq.\n3. Har bir odam 1 marta yuta oladi."
    await message.answer(text, parse_mode="Markdown")

async def main():
    database.init_db()
    me = await bot.get_me()
    print(f"Bot ishga tushirildi: @{me.username}")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
