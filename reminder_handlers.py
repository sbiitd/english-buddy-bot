import database as db
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from datetime import datetime
import traceback

# связь с ботом для отправки сообщений
application = None

# 6. ⏰ Напоминания
async def reminder_settings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # показываем текущие настройки напоминаний
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    settings = db.get_user_reminder_settings(user_id)
    
    status_text = "🟢 **Включены**" if settings['reminder_enabled'] == 1 else "🔴 **Выключены**"
    
    keyboard = [
        [InlineKeyboardButton("🕐 Установить время", callback_data="set_reminder_time")],
        [InlineKeyboardButton("🔘 Включить/Выключить", callback_data="toggle_reminder")],
        [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        f"⏰ **Настройка напоминаний**\n\n"
        f"Статус: {status_text}\n"
        f"Время: **{settings['reminder_time']}**\n\n"
        f"В это время бот будет напоминать тебе:\n"
        f"«Пора учить слова! Осталось X слов до цели»\n\n"
        f"Что хочешь сделать?",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

async def set_reminder_time(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # меню выбора часов
    query = update.callback_query
    await query.answer()
    
    keyboard = []
    row = []
    for hour in range(24):
        row.append(InlineKeyboardButton(f"{hour}:00", callback_data=f"remind_hour_{hour}"))
        if len(row) == 4: 
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="reminder_settings")])
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        f"⏰ **Выбери час для напоминания**\n\n"
        f"Бот будет напоминать тебе ежедневно в выбранное время.",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

async def save_reminder_hour(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # сохраняем выбранный час и идем к минутам
    query = update.callback_query
    await query.answer()
    
    hour = query.data.split("_")[2]
    context.user_data['temp_reminder_hour'] = int(hour)
    
    await set_reminder_minutes(update, context)

async def set_reminder_minutes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # меню выбора минут
    query = update.callback_query
    await query.answer()
    
    hour = context.user_data.get('temp_reminder_hour', 20)
    
    keyboard = [
        [InlineKeyboardButton("00", callback_data=f"remind_minute_{hour}_00"),
         InlineKeyboardButton("15", callback_data=f"remind_minute_{hour}_15"),
         InlineKeyboardButton("30", callback_data=f"remind_minute_{hour}_30"),
         InlineKeyboardButton("45", callback_data=f"remind_minute_{hour}_45")],
        [InlineKeyboardButton("🔙 Назад", callback_data="set_reminder_time")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        f"⏰ **Выбери минуты для напоминания**\n\n"
        f"Выбран час: **{hour}:00**\n"
        f"Теперь выбери минуты:",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

async def save_reminder_minute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # сохраняем время в базу
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    hour = int(query.data.split("_")[2])
    minute = int(query.data.split("_")[3])
    reminder_time = f"{hour:02d}:{minute:02d}"
    
    db.update_reminder_time(user_id, reminder_time)
    
    # обновляем настройки
    await reminder_settings(update, context)

async def toggle_reminder(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # вкл/выкл напоминания
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    settings = db.get_user_reminder_settings(user_id)
    
    new_status = 0 if settings['reminder_enabled'] == 1 else 1
    db.update_reminder_enabled(user_id, new_status)
    
    await reminder_settings(update, context)

async def check_reminders():
    # проверяем время у всех юзеров и шлем пуши
    from datetime import datetime
    
    now = datetime.now()
    current_time = now.strftime("%H:%M")
    
    try:
        users = db.get_all_users_with_reminder_enabled()
        
        for user in users:
            user_id = user[0]
            reminder_time = user[1]
            daily_goal = user[2]
            
            if reminder_time == current_time:
                today_progress = db.get_today_progress(user_id)
                
                if today_progress < daily_goal:
                    left = daily_goal - today_progress
                    text = f"📚 **Напоминание!**\n\nТвоя цель на сегодня: {daily_goal} слов.\nВыучено: {today_progress} слов.\nОсталось: {left} слов.\n\nДавай учить английский! 💪"
                else:
                    text = f"🎉 **Отлично!** 🎉\n\nТы уже выполнил цель на сегодня: {daily_goal} слов!\nМожешь отдохнуть или продолжать учить дальше!"
                
                try:
                    await application.bot.send_message(chat_id=user_id, text=text, parse_mode="Markdown")
                except Exception as e:
                    print(f"❌ ошибка отправки юзеру {user_id}: {e}")
                    
    except Exception as e:
        print(f"❌ ошибка в check_reminders: {e}")
        traceback.print_exc()