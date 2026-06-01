import os
import asyncio
import logging
from dotenv import load_dotenv
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from apscheduler.schedulers.asyncio import AsyncIOScheduler

import menu_handlers
import study_handlers
import train_handlers
import reminder_handlers

load_dotenv()

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

class EnglishBuddyBot:
    def __init__(self, token: str):
        self.token = token
        self.app = Application.builder().token(self.token).build()
        self.scheduler = AsyncIOScheduler()
        
        # связь модуля напоминаний с приложением
        reminder_handlers.application = self.app
        
        self._register_handlers()

    async def start(self, update, context):
        await menu_handlers.start(update, context)

    async def study(self, update, context):
        await study_handlers.study(update, context)

    async def set_reminder_time(self, update, context):
        await reminder_handlers.set_reminder_time(update, context)

    def _register_handlers(self):
        # команды
        self.app.add_handler(CommandHandler("start", self.start))
        self.app.add_handler(CommandHandler("stop", menu_handlers.stop_command))
        
        # текстовые сообщения
        self.app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, menu_handlers.handle_all_messages))
        
        # изучение
        self.app.add_handler(CallbackQueryHandler(study_handlers.next_word, pattern="^next_word$"))
        self.app.add_handler(CallbackQueryHandler(study_handlers.play_voice, pattern="^speak_"))
        
        # меню и цели
        self.app.add_handler(CallbackQueryHandler(menu_handlers.back_to_menu, pattern="^back_to_menu$"))
        self.app.add_handler(CallbackQueryHandler(menu_handlers.set_goal, pattern="^goal_\\d+$"))
        
        # напоминания
        self.app.add_handler(CallbackQueryHandler(reminder_handlers.reminder_settings, pattern="^reminder_settings$"))
        self.app.add_handler(CallbackQueryHandler(self.set_reminder_time, pattern="^set_reminder_time$"))
        self.app.add_handler(CallbackQueryHandler(reminder_handlers.save_reminder_hour, pattern="^remind_hour_"))
        self.app.add_handler(CallbackQueryHandler(reminder_handlers.save_reminder_minute, pattern="^remind_minute_"))
        self.app.add_handler(CallbackQueryHandler(reminder_handlers.toggle_reminder, pattern="^toggle_reminder$"))
        
        # тренировки
        self.app.add_handler(CallbackQueryHandler(train_handlers.train_review, pattern="^train_review$"))
        self.app.add_handler(CallbackQueryHandler(train_handlers.train_new, pattern="^train_new$"))
        self.app.add_handler(CallbackQueryHandler(train_handlers.train_all, pattern="^train_all$"))
        self.app.add_handler(CallbackQueryHandler(train_handlers.train_hard, pattern="^train_hard$"))
        self.app.add_handler(CallbackQueryHandler(train_handlers.train_level, pattern="^train_level$"))

    async def _start_scheduler(self):
        if not self.scheduler.running:
            self.scheduler.add_job(reminder_handlers.check_reminders, 'interval', minutes=1)
            self.scheduler.start()
            print("⏰ планировщик запущен")

    def run(self):
        import database as db
        db.init_db()
        
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
        loop.create_task(self._start_scheduler())
        print("🚀 бот запущен")
        self.app.run_polling()

if __name__ == "__main__":
    TOKEN = os.getenv("BOT_TOKEN")
    if not TOKEN:
        print("❌ ошибка: нет токена в .env")
    else:
        bot = EnglishBuddyBot(TOKEN)
        bot.run()