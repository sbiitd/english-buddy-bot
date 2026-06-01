import database as db
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

# меню выбора режима тренировки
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

# запускаем тренировку в выбранном режиме (review, new, all)
async def start_training(update: Update, context: ContextTypes.DEFAULT_TYPE, mode):
    """Начинает тренировку в выбранном режиме"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    
    # запоминаем, в каком режиме будем тренироваться
    context.user_data['training_mode'] = mode
    
    # получаем слово из бд в зависимости от режима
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
    
    # если слов для тренировки нет – сообщаем об этом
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
    
    # извлекаем данные слова
    word_id = word_data[0]
    word = word_data[1]
    translation = word_data[2]
    transcription = word_data[3] if word_data[3] else ""
    
    # сохраняем текущее слово, чтобы потом проверить перевод
    context.user_data['training_word'] = {
        'id': word_id,
        'word': word,
        'translation': translation,
        'transcription': transcription,
        'mode': mode
    }
    
    # отправляем пользователю слово для перевода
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
    
    # ставим флаг, что пользователь сейчас внутри тренировки
    context.user_data['in_training'] = True

# обработчики для каждого режима (просто вызывают start_training с нужным mode)
async def train_review(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Режим: Только изученные"""
    await start_training(update, context, "review")

async def train_new(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Режим: Только новые"""
    await start_training(update, context, "new")

async def train_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Режим: Все подряд"""
    await start_training(update, context, "all")

# режим "сложные слова" – берём слова с низким stage (0-1)
async def train_hard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Режим: Сложные слова (stage 0-1)"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    
    # запрашиваем до 10 сложных слов из базы
    words = db.get_hard_words(user_id, limit=10)
    
    if not words:
        await query.edit_message_text(
            "🔥 **Сложные слова**\n\n"
            "У тебя пока нет сложных слов!\n"
            "Продолжай учить новые слова, и они появятся здесь, если будешь часто ошибаться.",
            parse_mode="Markdown"
        )
        return
    
    # сохраняем список слов, текущий индекс и счётчик правильных ответов
    context.user_data['hard_words_list'] = words
    context.user_data['hard_words_index'] = 0
    context.user_data['hard_words_correct'] = 0
    context.user_data['hard_words_total'] = len(words)
    
    # показываем первое слово
    await send_hard_word(update, context, query)

# отправляет очередное слово из списка сложных слов
async def send_hard_word(update: Update, context: ContextTypes.DEFAULT_TYPE, query=None):
    """Отправляет очередное сложное слово"""
    words = context.user_data.get('hard_words_list', [])
    index = context.user_data.get('hard_words_index', 0)
    total = len(words)
    
    # если все слова уже показаны – завершаем тренировку
    if index >= total:
        correct = context.user_data.get('hard_words_correct', 0)
        msg = f"🔥 **Тренировка сложных слов завершена!**\n\n"
        msg += f"✅ Правильно: {correct} из {total}\n"
        msg += f"❌ Ошибок: {total - correct}\n\n"
        msg += f"Продолжай тренироваться, чтобы улучшить результат! 💪"
        
        if query:
            await query.edit_message_text(msg, parse_mode="Markdown")
        else:
            await update.message.reply_text(msg, parse_mode="Markdown")
        
        # очищаем временные данные
        context.user_data['hard_words_list'] = None
        context.user_data['hard_words_index'] = None
        context.user_data['hard_words_correct'] = None
        context.user_data['hard_words_total'] = None
        context.user_data['in_training'] = False
        context.user_data['training_word'] = None
        return
    
    # берём слово по индексу
    word_id, word, translation, transcription = words[index]
    
    # сохраняем текущее слово для проверки
    context.user_data['training_word'] = {
        'id': word_id,
        'word': word,
        'translation': translation,
        'transcription': transcription,
        'mode': 'hard',
        'index': index
    }
    
    # отправляем слово пользователю
    message_text = f"🔥 **Режим: Сложные слова**\n\n"
    message_text += f"📝 **Переведи слово:**\n\n"
    message_text += f"**{word}**\n"
    if transcription:
        message_text += f"🔊 Транскрипция: `{transcription}`\n"
    message_text += f"\n✏️ Напиши перевод\n"
    message_text += f"📊 Прогресс: {index + 1} из {total}"
    
    if query:
        await query.edit_message_text(message_text, parse_mode="Markdown")
    else:
        await update.message.reply_text(message_text, parse_mode="Markdown")
    
    context.user_data['in_training'] = True

# режим "проверка уровня" – тест из 10 случайных слов
async def train_level(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Режим: Проверка уровня (тест из 10 слов)"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    
    # берём 10 случайных слов из общего словаря
    words = db.get_random_words_for_level_test(limit=10)
    
    if not words:
        await query.edit_message_text(
            "⚠️ **Ошибка!**\n\n"
            "В словаре нет слов. Проверь базу данных.",
            parse_mode="Markdown"
        )
        return
    
    # сохраняем список слов, индекс и счётчик правильных ответов
    context.user_data['level_test_words'] = words
    context.user_data['level_test_index'] = 0
    context.user_data['level_test_correct'] = 0
    context.user_data['level_test_total'] = len(words)
    
    # начинаем тест
    await send_level_test_word(update, context, query)

# отправляет очередное слово для проверки уровня
async def send_level_test_word(update: Update, context: ContextTypes.DEFAULT_TYPE, query=None):
    """Отправляет очередное слово для проверки уровня"""
    words = context.user_data.get('level_test_words', [])
    index = context.user_data.get('level_test_index', 0)
    total = len(words)
    
    # если все слова пройдены – выводим результат
    if index >= total:
        correct = context.user_data.get('level_test_correct', 0)
        
        message = f"🎯 **Проверка уровня завершена!**\n\n"
        message += f"✅ Знакомых слов: {correct} из {total}\n"
        message += f"📚 Новых слов: {total - correct}\n\n"
        
        if correct >= 7:
            message += "🔥 Отличный результат! У тебя хороший словарный запас.\n"
        elif correct >= 4:
            message += "👍 Хорошо! Продолжай учить новые слова.\n"
        else:
            message += "💪 Начинай учить слова — у тебя всё получится!\n"
        
        message += f"\nДавай продолжим изучение в режиме «Учить»! 📚"
        
        if query:
            await query.edit_message_text(message, parse_mode="Markdown")
        else:
            await update.message.reply_text(message, parse_mode="Markdown")
        
        # очищаем временные данные теста
        context.user_data['level_test_words'] = None
        context.user_data['level_test_index'] = None
        context.user_data['level_test_correct'] = None
        context.user_data['level_test_total'] = None
        context.user_data['in_training'] = False
        context.user_data['training_word'] = None
        return
    
    # получаем текущее слово
    word_id, word, translation, transcription = words[index]
    
    # сохраняем для последующей проверки
    context.user_data['training_word'] = {
        'id': word_id,
        'word': word,
        'translation': translation,
        'transcription': transcription,
        'mode': 'level_test',
        'index': index
    }
    
    # отправляем слово
    message_text = f"🎯 **Режим: Проверка уровня**\n\n"
    message_text += f"📝 **Переведи слово:**\n\n"
    message_text += f"**{word}**\n"
    if transcription:
        message_text += f"🔊 Транскрипция: `{transcription}`\n"
    message_text += f"\n✏️ Напиши перевод\n"
    message_text += f"📊 Прогресс: {index + 1} из {total}"
    
    if query:
        await query.edit_message_text(message_text, parse_mode="Markdown")
    else:
        await update.message.reply_text(message_text, parse_mode="Markdown")
    
    context.user_data['in_training'] = True

# ответ на обычное сообщение вне тренировки (на случай, если пользователь что-то пишет)
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Используй кнопки меню для навигации 🎯\n"
        "Или напиши /start, чтобы начать заново"
    )

# проверяет перевод, введённый пользователем во время тренировки
async def check_translation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Проверяет перевод пользователя"""
    
    # если пользователь не в режиме тренировки – игнорируем
    if not context.user_data.get('in_training', False):
        return
    
    # команда /stop прерывает тренировку
    if update.message.text == "/stop":
        await stop_training(update, context)
        return
    
    user_id = update.effective_user.id
    user_answer = update.message.text.strip().lower()
    
    # берём текущее слово, сохранённое ранее
    current_word = context.user_data.get('training_word')
    
    if current_word is None:
        await update.message.reply_text("⚠️ Ошибка. Начни тренировку заново.")
        context.user_data['in_training'] = False
        return
    
    word = current_word['word']
    correct_translation = current_word['translation'].lower()
    word_id = current_word['id']
    mode = current_word.get('mode', 'review')
    
    # сравниваем ответ пользователя с правильным переводом
    if user_answer == correct_translation:
        # правильно
        db.update_stats(user_id, True)
        
        if mode == "review":
            db.update_word_progress(user_id, word_id, True)
        elif mode == "new":
            db.add_new_word_to_user(user_id, word_id)
        elif mode == "all":
            db.update_word_progress(user_id, word_id, True)
        elif mode == "hard":
            db.update_word_progress(user_id, word_id, True)
            context.user_data['hard_words_correct'] = context.user_data.get('hard_words_correct', 0) + 1
        elif mode == "level_test":
            db.add_word_with_stage(user_id, word_id, 2)
            context.user_data['level_test_correct'] = context.user_data.get('level_test_correct', 0) + 1
        
        await update.message.reply_text(
            f"✅ **Правильно!**\n\n"
            f"«{word}» → «{correct_translation}»\n\n"
            f"Отлично! Следующее слово 👇",
            parse_mode="Markdown"
        )
    else:
        # неправильно
        db.update_stats(user_id, False)
        
        if mode == "review":
            db.update_word_progress(user_id, word_id, False)
        elif mode == "new":
            db.add_new_word_to_user(user_id, word_id)
        elif mode == "all":
            db.update_word_progress(user_id, word_id, False)
        elif mode == "hard":
            db.update_word_progress(user_id, word_id, False)
        elif mode == "level_test":
            db.add_word_with_stage(user_id, word_id, 0)
        
        await update.message.reply_text(
            f"❌ **Неправильно!**\n\n"
            f"«{word}» → «{correct_translation}»\n"
            f"Твой ответ: «{user_answer}»\n\n"
            f"Запомни и пробуй дальше! 💪",
            parse_mode="Markdown"
        )
    
    # после проверки переходим к следующему слову
    await continue_training(update, context, mode)

# показывает следующее слово в зависимости от режима
async def continue_training(update: Update, context: ContextTypes.DEFAULT_TYPE, mode):
    """Продолжает тренировку — показывает следующее слово"""
    user_id = update.effective_user.id

    # для режима проверки уровня просто увеличиваем индекс
    if mode == "level_test":
        current_index = context.user_data.get('level_test_index', 0)
        context.user_data['level_test_index'] = current_index + 1
        await send_level_test_word(update, context)
        return
    
    # для режима сложных слов тоже увеличиваем индекс
    if mode == "hard":
        current_index = context.user_data.get('hard_words_index', 0)
        context.user_data['hard_words_index'] = current_index + 1
        await send_hard_word(update, context)
        return
    
    # для обычных режимов (review, new, all) запрашиваем следующее слово из базы
    word_data = None
    
    if mode == "review":
        word_data = db.get_review_word(user_id)
    elif mode == "new":
        word_data = db.get_new_word_for_training(user_id)
    elif mode == "all":
        word_data = db.get_any_word()
    
    # если слов больше нет – завершаем тренировку
    if word_data is None:
        await update.message.reply_text(
            "🎉 **Тренировка завершена!**\n\n"
            "Ты прошёл все слова в этом режиме. Выбери другой режим или учи новые слова.",
            parse_mode="Markdown"
        )
        context.user_data['in_training'] = False
        return
    
    # извлекаем данные и сохраняем как текущее слово
    word_id = word_data[0]
    word = word_data[1]
    translation = word_data[2]
    transcription = word_data[3] if word_data[3] else ""
    
    context.user_data['training_word'] = {
        'id': word_id,
        'word': word,
        'translation': translation,
        'transcription': transcription,
        'mode': mode
    }
    
    # отправляем следующее слово пользователю
    message_text = f"📝 **Переведи слово:**\n\n"
    message_text += f"**{word}**\n"
    if transcription:
        message_text += f"🔊 Транскрипция: `{transcription}`\n"
    message_text += f"\n✏️ Напиши перевод"
    
    await update.message.reply_text(
        message_text,
        parse_mode="Markdown"
    )

# принудительная остановка любой активной тренировки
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