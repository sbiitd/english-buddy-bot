import os
from gtts import gTTS
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
import database as db
from words_data import WORDS_LIST
from telegram import ReplyKeyboardMarkup, KeyboardButton
print("Бот начинает загрузку...")

# логирование
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

TOKEN = "8227957005:AAGWDD7APu2GguAF7MW_fjLmHT8uFkJIxp4"

# Главное меню
async def main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает главное меню с кнопками"""
    keyboard = [
        ["📚 Учить", "⚡ Тренировка"],
        ["📖 Мои слова", "📊 Статистика"],
        ["🎯 Мои цели"]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)  # Пока используем Inline, потом заменим на Reply
    await update.message.reply_text(
        "📚 **English Buddy** — твой помощник в изучении английского!\n\n"
        "Выбери действие:",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

# Обработчики всех кнопок
# 1. Учить
async def study(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Режим изучения нового слова"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    
    # новое слово из БД
    word_data = db.get_new_word(user_id)
    
    if word_data is None:
        await query.edit_message_text(
            "🎉 **Поздравляю!** 🎉\n\n"
            "Ты выучил все слова из словаря!\n"
            "Скоро я добавлю новые слова. А пока можешь тренировать уже изученные.",
            parse_mode="Markdown"
        )
        return
    
    # word_data: (id, word, translation, transcription)
    word_id = word_data[0]
    word = word_data[1]
    translation = word_data[2]
    transcription = word_data[3] if word_data[3] else ""
    
    # Сохраняем слово в личный словарь пользователя (stage=0)
    db.add_user_word(user_id, word_id)
    
    # запоминаем текущее слово
    context.user_data['current_word'] = {
        'id': word_id,
        'word': word,
        'translation': translation,
        'transcription': transcription
    }
    
    # Отправляем слово с кнопками
    await send_word_card(query, word, translation, transcription)

async def send_word_card(query, word, translation, transcription):
    """Отправляет карточку слова с кнопками"""
    keyboard = [
        [InlineKeyboardButton("🔊 Озвучка", callback_data=f"speak_{word}")],  # НОВАЯ КНОПКА
        [InlineKeyboardButton("➡️ Далее", callback_data="next_word")],
        [InlineKeyboardButton("🏠 В меню", callback_data="back_to_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    message_text = f"📚 **Новое слово:**\n\n"
    message_text += f"**{word}**\n"
    message_text += f"📖 Перевод: *{translation}*\n"
    if transcription:
        message_text += f"🔊 Транскрипция: `{transcription}`\n"
    message_text += f"\n✅ Слово сохранено в твой словарь!"
    
    await query.edit_message_text(
        message_text,
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

async def next_word(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать следующее слово"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    word_data = db.get_new_word(user_id)
    
    if word_data is None:
        await query.edit_message_text(
            "🎉 **Поздравляю!** 🎉\n\n"
            "Ты выучил все слова из словаря!",
            parse_mode="Markdown"
        )
        return
    
    word_id = word_data[0]
    word = word_data[1]
    translation = word_data[2]
    transcription = word_data[3] if word_data[3] else ""
    
    db.add_user_word(user_id, word_id)
    
    context.user_data['current_word'] = {
        'id': word_id,
        'word': word,
        'translation': translation,
        'transcription': transcription
    }
    
    keyboard = [
        [InlineKeyboardButton("🔊 Озвучка", callback_data=f"speak_{word}")],
        [InlineKeyboardButton("➡️ Далее", callback_data="next_word")],
        [InlineKeyboardButton("🏠 В меню", callback_data="back_to_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    message_text = f"📚 **Новое слово:**\n\n"
    message_text += f"**{word}**\n"
    message_text += f"📖 Перевод: *{translation}*\n"
    if transcription:
        message_text += f"🔊 Транскрипция: `{transcription}`\n"
    
    await query.message.reply_text(
        message_text,
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )
    

# 2. Тренировка (выбор режима)
async def training_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает меню выбора режима тренировки"""
    keyboard = [
        [InlineKeyboardButton("📚 Только изученные", callback_data="train_review")],
        [InlineKeyboardButton("🆕 Только новые", callback_data="train_new")],
        [InlineKeyboardButton("🔄 Все подряд", callback_data="train_all")],
        [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "⚡ **Выбери режим тренировки:**\n\n"
        "• **Только изученные** — повторяем то, что уже учил\n"
        "• **Только новые** — проверь, может ты уже знаешь новые слова\n"
        "• **Все подряд** — слова из всего словаря\n\n"
        "Выбери режим 👇",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

async def start_training(update: Update, context: ContextTypes.DEFAULT_TYPE, mode):
    """Начинает тренировку в выбранном режиме"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    
    # Сохраняем режим тренировки
    context.user_data['training_mode'] = mode
    
    # Получаем слово в зависимости от режима
    word_data = None
    
    if mode == "review":
        word_data = db.get_review_word(user_id)
        mode_text = "📚 Только изученные"
    elif mode == "new":
        word_data = db.get_new_word_for_training(user_id)
        mode_text = "🆕 Только новые"
    elif mode == "all":
        word_data = db.get_any_word()
        mode_text = "🔄 Все подряд"
    
    # Проверяем, есть ли слова
    if word_data is None:
        if mode == "review":
            await query.edit_message_text(
                "📚 **Нет изученных слов!**\n\n"
                "Сначала выучи несколько слов в режиме «Учить».",
                parse_mode="Markdown"
            )
        elif mode == "new":
            await query.edit_message_text(
                "🎉 **Поздравляю!**\n\n"
                "Ты выучил все слова из словаря! Новых слов нет.",
                parse_mode="Markdown"
            )
        else:
            await query.edit_message_text(
                "⚠️ **Ошибка!**\n\n"
                "В словаре нет слов. Проверь базу данных.",
                parse_mode="Markdown"
            )
        return
    
    word_id = word_data[0]
    word = word_data[1]
    translation = word_data[2]
    transcription = word_data[3] if word_data[3] else ""
    
    # Сохраняем текущее слово
    context.user_data['training_word'] = {
        'id': word_id,
        'word': word,
        'translation': translation,
        'transcription': transcription,
        'mode': mode  # запоминаем режим для обработки ответа
    }
    
    # Отправляем слово
    message_text = f"🎯 **Режим:** {mode_text}\n\n"
    message_text += f"📝 **Переведи слово:**\n\n"
    message_text += f"**{word}**\n"
    if transcription:
        message_text += f"🔊 Транскрипция: `{transcription}`\n"
    message_text += f"\n✏️ Напиши перевод в ответном сообщении\n"
    message_text += f"🛑 Для остановки напиши /stop"
    
    await query.edit_message_text(
        message_text,
        parse_mode="Markdown"
    )
    
    context.user_data['in_training'] = True

# 3. 📖 Мои слова
async def my_words(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает список всех слов пользователя"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    
    # Получаем список слов
    words = db.get_user_words_list(user_id)
    
    if not words:
        await query.edit_message_text(
            "📖 **Мои слова**\n\n"
            "У тебя пока нет изученных слов!\n\n"
            "Нажми «📚 Учить», чтобы добавить первые слова.",
            parse_mode="Markdown"
        )
        return
    
    # Формируем сообщение
    message = "📖 **Твой словарь:**\n\n"
    
    # Показываем первые 20 слов (чтобы не было слишком длинного сообщения)
    for i, (word, translation, stage) in enumerate(words[:20], 1):
        # Эмодзи уровня
        if stage >= 4:
            level_emoji = "🔥"  # Отлично
        elif stage >= 2:
            level_emoji = "👍"  # Хорошо
        else:
            level_emoji = "📝"  # Учится
        
        message += f"{i}. {level_emoji} **{word}** — *{translation}*\n"
    
    if len(words) > 20:
        message += f"\n... и ещё {len(words) - 20} слов."
    
    message += f"\n\n📊 **Всего слов:** {len(words)}"
    
    # Добавляем кнопку "В меню"
    keyboard = [[InlineKeyboardButton("🏠 В главное меню", callback_data="back_to_menu")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        message,
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

# 4. 📊 Статистика
async def statistics(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает статистику пользователя"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    
    # Получаем статистику
    stats = db.get_user_stats(user_id)
    
    # Формируем сообщение
    message = "📊 **Твоя статистика**\n\n"
    message += f"📚 **Всего слов в словаре:** {stats['total_words']}\n"
    message += f"🔥 **Хорошо выучено:** {stats['learned_well']}\n"
    message += f"⏰ **Нужно повторить:** {stats['need_review']}\n\n"
    
    message += f"📅 **Сегодня:**\n"
    message += f"   • Выучено слов: {stats['today_learned']}\n"
    if stats['today_total'] > 0:
        percent = int(stats['today_correct'] / stats['today_total'] * 100)
        message += f"   • Правильных ответов: {stats['today_correct']}/{stats['today_total']} ({percent}%)\n"
    else:
        message += f"   • Правильных ответов: 0/0\n"
    
    if stats['best_day_count'] > 0:
        message += f"\n🏆 **Лучший день:** {stats['best_day_count']} слов ({stats['best_day_date']})"
    
    # Добавляем подсказку
    message += f"\n\n💡 *Чтобы улучшить статистику, учи новые слова и тренируйся каждый день!*"
    
    # Добавляем кнопку "В меню"
    keyboard = [[InlineKeyboardButton("🏠 В главное меню", callback_data="back_to_menu")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        message,
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

# 5. 🎯 Мои цели
async def my_goals(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    keyboard = [
        [InlineKeyboardButton("5 слов в день", callback_data="goal_5")],
        [InlineKeyboardButton("10 слов в день", callback_data="goal_10")],
        [InlineKeyboardButton("20 слов в день", callback_data="goal_20")],
        [InlineKeyboardButton("30 слов в день", callback_data="goal_30")],
        [InlineKeyboardButton("🔙 Назад", callback_data="back_to_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        "🎯 **Настройка целей**\n\n"
        "Сколько слов хочешь учить каждый день?\n"
        "Бот будет отслеживать прогресс и напоминать о цели!",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

# --- Обработчики для выбора цели ---
async def set_goal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    goal = int(query.data.split("_")[1])  # goal_10 -> 10
    
    # Пока просто сохраняем в context.user_data (потом будет БД)
    context.user_data['daily_goal'] = goal
    
    await query.edit_message_text(
        f"✅ **Цель установлена!**\n\n"
        f"Твоя ежедневная цель: **{goal} слов в день**\n\n"
        f"Я буду напоминать тебе, сколько осталось до цели. "
        f"Ты также сможешь настроить время напоминания позже.\n\n"
        f"Давай начнём учить слова! 📚",
        parse_mode="Markdown"
    )

# --- Обработчики режимов тренировки (пока заглушки) ---
async def train_review(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Режим: Только изученные"""
    await start_training(update, context, "review")

async def train_new(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Режим: Только новые"""
    await start_training(update, context, "new")

async def train_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Режим: Все подряд"""
    await start_training(update, context, "all")

async def train_hard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("🔥 Режим «Сложные» будет доступен после добавления слов!")

async def train_level(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "🎯 **Проверка уровня**\n\n"
        "Скоро здесь будет тест из 10 слов, "
        "чтобы определить твой уровень и сразу записать знакомые слова!",
        parse_mode="Markdown"
    )
async def handle_menu_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатывает нажатия на постоянные кнопки меню"""
    text = update.message.text
    if text == "❌ Стоп":
        await stop_training(update, context)
        return
    
    if text == "📚 Учить":
        # Запускаем режим изучения
        user_id = update.effective_user.id
        word_data = db.get_new_word(user_id)
    
        if word_data is None:
            await update.message.reply_text(
                "🎉 **Поздравляю!** Ты выучил все слова из словаря!",
                parse_mode="Markdown"
            )
            return
        
        word_id = word_data[0]
        word = word_data[1]
        translation = word_data[2]
        transcription = word_data[3] if word_data[3] else ""
        
        db.add_user_word(user_id, word_id)
        
        context.user_data['current_word'] = {
            'id': word_id,
            'word': word,
            'translation': translation,
            'transcription': transcription
        }
        
        # Отправляем слово с Inline-кнопками (Озвучка, Далее, В меню)
        keyboard = [
            [InlineKeyboardButton("🔊 Озвучка", callback_data=f"speak_{word}")],
            [InlineKeyboardButton("➡️ Далее", callback_data="next_word")],
            [InlineKeyboardButton("🏠 В меню", callback_data="back_to_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        message_text = f"📚 **Новое слово:**\n\n"
        message_text += f"**{word}**\n"
        message_text += f"📖 Перевод: *{translation}*\n"
        if transcription:
            message_text += f"🔊 Транскрипция: `{transcription}`\n"
        
        await update.message.reply_text(
            message_text,
            reply_markup=reply_markup,
            parse_mode="Markdown"
        )
    
    elif text == "⚡ Тренировка":
        # Показываем меню выбора режима тренировки
        keyboard = [
            [InlineKeyboardButton("📚 Только изученные", callback_data="train_review")],
            [InlineKeyboardButton("🆕 Только новые", callback_data="train_new")],
            [InlineKeyboardButton("🔄 Все подряд", callback_data="train_all")],
            [InlineKeyboardButton("🔥 Сложные", callback_data="train_hard")],
            [InlineKeyboardButton("🎯 Проверка уровня (10 слов)", callback_data="train_level")],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "⚡ **Выбери режим тренировки:**\n\n"
            "• **Изученные** — повторение по расписанию\n"
            "• **Новые** — проверишь, может уже знаешь\n"
            "• **Все подряд** — смешанный режим\n"
            "• **Сложные** — слова, где чаще ошибаешься\n"
            "• **Проверка уровня** — быстрый тест из 10 слов",
            reply_markup=reply_markup,
            parse_mode="Markdown"
        )
    
    elif text == "📖 Мои слова":
        # Показываем список слов
        user_id = update.effective_user.id
        words = db.get_user_words_list(user_id)
        
        if not words:
            await update.message.reply_text(
                "📖 **Мои слова**\n\n"
                "У тебя пока нет изученных слов!\n\n"
                "Нажми «📚 Учить», чтобы добавить первые слова.",
                parse_mode="Markdown"
            )
            return
        
        message = "📖 **Твой словарь:**\n\n"
        
        for i, (word, translation, stage) in enumerate(words[:20], 1):
            if stage >= 4:
                level_emoji = "🔥"
            elif stage >= 2:
                level_emoji = "👍"
            else:
                level_emoji = "📝"
            message += f"{i}. {level_emoji} **{word}** — *{translation}*\n"
        
        if len(words) > 20:
            message += f"\n... и ещё {len(words) - 20} слов."
        
        message += f"\n\n📊 **Всего слов:** {len(words)}"
        
        await update.message.reply_text(
            message,
            parse_mode="Markdown"
        )
    
    elif text == "📊 Статистика":
        # Показываем статистику
        user_id = update.effective_user.id
        stats = db.get_user_stats(user_id)
        
        message = "📊 **Твоя статистика**\n\n"
        message += f"📚 **Всего слов:** {stats['total_words']}\n"
        message += f"🔥 **Хорошо выучено:** {stats['learned_well']}\n"
        message += f"⏰ **Нужно повторить:** {stats['need_review']}\n\n"
        
        message += f"📅 **Сегодня:**\n"
        message += f"   • Выучено: {stats['today_learned']}\n"
        if stats['today_total'] > 0:
            percent = int(stats['today_correct'] / stats['today_total'] * 100)
            message += f"   • Правильно: {stats['today_correct']}/{stats['today_total']} ({percent}%)\n"
        
        if stats['best_day_count'] > 0:
            message += f"\n🏆 **Лучший день:** {stats['best_day_count']} слов"
        
        await update.message.reply_text(
            message,
            parse_mode="Markdown"
        )
    
    elif text == "🎯 Мои цели":
        keyboard = [
            [InlineKeyboardButton("5 слов в день", callback_data="goal_5")],
            [InlineKeyboardButton("10 слов в день", callback_data="goal_10")],
            [InlineKeyboardButton("20 слов в день", callback_data="goal_20")],
            [InlineKeyboardButton("30 слов в день", callback_data="goal_30")],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "🎯 **Настройка целей**\n\n"
            "Сколько слов хочешь учить каждый день?\n"
            "Бот будет отслеживать прогресс и напоминать о цели!",
            reply_markup=reply_markup,
            parse_mode="Markdown"
        )
async def play_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отправляет голосовое сообщение с произношением слова"""
    query = update.callback_query
    await query.answer()
    
    # Получаем слово из callback_data (speak_cat -> cat)
    word = query.data.split("_")[1]
    
    # Путь к файлу с голосом
    voice_path = f"voices/{word}.mp3"
    
    # Проверяем, есть ли уже такой файл
    if not os.path.exists(voice_path):
        # Если файла нет — создаём его
        try:
            tts = gTTS(text=word, lang='en')  # 'en' = английский язык
            tts.save(voice_path)
        except Exception as e:
            await query.edit_message_text(
                f"❌ Ошибка при генерации голоса: {e}",
                parse_mode="Markdown"
            )
            return
    
    # Отправляем голосовое сообщение
    with open(voice_path, 'rb') as voice_file:
        await query.message.reply_voice(voice=voice_file)

# --- Назад в главное меню ---
async def back_to_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    keyboard = [
        [InlineKeyboardButton("📚 Учить", callback_data="study")],
        [InlineKeyboardButton("⚡ Тренировка", callback_data="training")],
        [InlineKeyboardButton("📖 Мои слова", callback_data="my_words")],
        [InlineKeyboardButton("📊 Статистика", callback_data="stats")],
        [InlineKeyboardButton("🎯 Мои цели", callback_data="goals")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        "📚 **English Buddy** — твой помощник в изучении английского!\n\n"
        "Выбери действие:",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

# --- Обработчик команды /start ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db.add_user(user.id, user.username, user.first_name)
    
    # Создаём постоянную клавиатуру (Reply-кнопки)
    keyboard = [
    [KeyboardButton("📚 Учить"), KeyboardButton("⚡ Тренировка")],
    [KeyboardButton("📖 Мои слова"), KeyboardButton("📊 Статистика")],
    [KeyboardButton("🎯 Мои цели"), KeyboardButton("❌ Стоп")]
]
    reply_markup = ReplyKeyboardMarkup(
        keyboard,
        resize_keyboard=True,  # Подгоняет размер кнопок под экран
        one_time_keyboard=False  # Кнопки остаются всегда, не исчезают
    )
    
    await update.message.reply_text(
        f"👋 Привет, {user.first_name}!\n\n"
        f"Я **English Buddy** — твой помощник в изучении английского языка.\n\n"
        f"📚 Учить новые слова\n"
        f"⚡ Тренироваться в 5 режимах\n"
        f"🎯 Ставить цели и получать напоминания\n"
        f"📊 Следить за прогрессом\n\n"
        f"Кнопки всегда внизу экрана — просто нажимай! 👇",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

# --- Обработчик для текстовых сообщений (пока просто отвечает) ---
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Используй кнопки меню для навигации 🎯\n"
        "Или напиши /start, чтобы начать заново"
    )
async def check_translation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Проверяет перевод пользователя"""
    
    # Проверяем, находится ли пользователь в режиме тренировки
    if not context.user_data.get('in_training', False):
        return
    
    # Проверка на команду остановки
    if update.message.text == "/stop":
        await stop_training(update, context)
        return
    
    user_id = update.effective_user.id
    user_answer = update.message.text.strip().lower()
    
    # Получаем текущее слово
    current_word = context.user_data.get('training_word')
    
    if current_word is None:
        await update.message.reply_text("⚠️ Ошибка. Начни тренировку заново.")
        context.user_data['in_training'] = False
        return
    
    word = current_word['word']
    correct_translation = current_word['translation'].lower()
    word_id = current_word['id']
    mode = current_word.get('mode', 'review')
    
    # Проверяем ответ
    if user_answer == correct_translation:
        # Правильно!
        if mode != "all":
            db.update_word_progress(user_id, word_id, True)
        
        # Если режим "Новые" — добавляем слово в словарь пользователя
        if mode == "new":
            db.add_new_word_to_user(user_id, word_id)
        
        await update.message.reply_text(
            f"✅ **Правильно!**\n\n"
            f"«{word}» → «{correct_translation}»\n\n"
            f"Отлично! Следующее слово 👇",
            parse_mode="Markdown"
        )
    else:
        # Неправильно!
        if mode != "all":
            db.update_word_progress(user_id, word_id, False)
        
        await update.message.reply_text(
            f"❌ **Неправильно!**\n\n"
            f"«{word}» → «{correct_translation}»\n"
            f"Твой ответ: «{user_answer}»\n\n"
            f"Запомни и пробуй дальше! 💪",
            parse_mode="Markdown"
        )
    
    # Показываем следующее слово
    await continue_training(update, context, mode)

async def continue_training(update: Update, context: ContextTypes.DEFAULT_TYPE, mode):
    """Продолжает тренировку — показывает следующее слово"""
    user_id = update.effective_user.id
    
    # Получаем следующее слово
    word_data = None
    
    if mode == "review":
        word_data = db.get_review_word(user_id)
    elif mode == "new":
        word_data = db.get_new_word_for_training(user_id)
    elif mode == "all":
        word_data = db.get_any_word()
    
    if word_data is None:
        await update.message.reply_text(
            "🎉 **Тренировка завершена!**\n\n"
            "Ты прошёл все слова в этом режиме. Выбери другой режим или учи новые слова.",
            parse_mode="Markdown"
        )
        context.user_data['in_training'] = False
        return
    
    word_id = word_data[0]
    word = word_data[1]
    translation = word_data[2]
    transcription = word_data[3] if word_data[3] else ""
    
    # Сохраняем текущее слово
    context.user_data['training_word'] = {
        'id': word_id,
        'word': word,
        'translation': translation,
        'transcription': transcription,
        'mode': mode
    }
    
    # Отправляем следующее слово
    message_text = f"📝 **Переведи слово:**\n\n"
    message_text += f"**{word}**\n"
    if transcription:
        message_text += f"🔊 Транскрипция: `{transcription}`\n"
    message_text += f"\n✏️ Напиши перевод"
    
    await update.message.reply_text(
        message_text,
        parse_mode="Markdown"
    )

async def stop_training(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Останавливает тренировку"""
    context.user_data['in_training'] = False
    context.user_data['training_word'] = None
    context.user_data['training_mode'] = None
    
    await update.message.reply_text(
        "🏠 **Тренировка завершена!**\n\n"
        "Можешь продолжить учить слова или начать новую тренировку.",
        parse_mode="Markdown"
    )

async def stop_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /stop"""
    await stop_training(update, context)
async def handle_all_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатывает все текстовые сообщения"""
    
    text = update.message.text
    
    # Специальная обработка для кнопки "Стоп" (всегда работает)
    if text == "❌ Стоп":
        await stop_training(update, context)
        return
    
    # Если пользователь в режиме тренировки — проверяем перевод
    if context.user_data.get('in_training', False):
        await check_translation(update, context)
    else:
        # Иначе — обрабатываем кнопки меню
        await handle_menu_buttons(update, context)

# --- Главная функция ---
def main():
    app = Application.builder().token(TOKEN).build()
    
    # Инициализируем базу данных
    db.init_db()
    # === ОБРАБОТЧИКИ КОМАНД ===
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stop", stop_command))  # НОВЫЙ
    
    # === ОБРАБОТЧИК ТЕКСТОВЫХ СООБЩЕНИЙ ===
    # ВАЖНО: check_translation должен быть ПЕРВЫМ!
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_all_messages))
    
    # === ОБРАБОТЧИКИ CALLBACK-КНОПОК ===
    app.add_handler(CallbackQueryHandler(next_word, pattern="^next_word$"))
    app.add_handler(CallbackQueryHandler(back_to_menu, pattern="^back_to_menu$"))
    app.add_handler(CallbackQueryHandler(set_goal, pattern="^goal_\\d+$"))
    app.add_handler(CallbackQueryHandler(play_voice, pattern="^speak_"))
    
    # Обработчики режимов тренировки
    app.add_handler(CallbackQueryHandler(train_review, pattern="^train_review$"))
    app.add_handler(CallbackQueryHandler(train_new, pattern="^train_new$"))
    app.add_handler(CallbackQueryHandler(train_all, pattern="^train_all$"))
    app.add_handler(CallbackQueryHandler(train_hard, pattern="^train_hard$"))
    app.add_handler(CallbackQueryHandler(train_level, pattern="^train_level$"))
    
    print("🚀 Бот запущен и готов к работе!")
    app.run_polling()

if __name__ == "__main__":
    main()