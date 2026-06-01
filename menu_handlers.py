import database as db
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import ContextTypes
from train_handlers import check_translation, stop_training


# приветствие и главное меню
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    # сохраняем пользователя в бд, если его там ещё нет
    db.add_user(user.id, user.username, user.first_name)
    
    # постоянные кнопки внизу экрана
    keyboard = [
        [KeyboardButton("📚 Учить"), KeyboardButton("⚡ Тренировка")],
        [KeyboardButton("📖 Мои слова"), KeyboardButton("📊 Статистика")],
        [KeyboardButton("🎯 Мои цели"), KeyboardButton("⏰ Напоминания")],
        [KeyboardButton("❌ Стоп")]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)
    
    await update.message.reply_text(
        f"👋 привет, {user.first_name}!\n\n"
        f"я **english buddy** — твой помощник в изучении английского языка.\n\n"
        f"📚 учить новые слова\n"
        f"⚡ тренироваться в 5 режимах\n"
        f"🎯 ставить цели и получать напоминания\n"
        f"📊 следить за прогрессом\n\n"
        f"кнопки всегда внизу экрана — просто нажимай! 👇",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )


# инлайн‑меню (почти не используется, но оставлено)
async def main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        ["📚 Учить", "⚡ Тренировка"],
        ["📖 Мои слова", "📊 Статистика"],
        ["🎯 Мои цели"]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        "📚 **english buddy** — твой помощник в изучении английского!\n\n"
        "выбери действие:",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )


# возврат в главное меню из инлайн-режима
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
        "📚 **english buddy** — твой помощник в изучении английского!\n\n"
        "выбери действие:",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )


# главный обработчик нижних кнопок
async def handle_menu_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    
    if text == "❌ Стоп":
        await stop_training(update, context)
        return
    
    # режим изучения нового слова
    if text == "📚 Учить":
        user_id = update.effective_user.id
        word_data = db.get_new_word(user_id)   # берём слово, которое ещё не учил
        
        if word_data is None:
            await update.message.reply_text(
                "🎉 **поздравляю!** ты выучил все слова из словаря!",
                parse_mode="Markdown"
            )
            return
        
        word_id = word_data[0]
        word = word_data[1]
        translation = word_data[2]
        transcription = word_data[3] if word_data[3] else ""
        
        # добавляем слово в личный словарь и обновляем дневную статистику
        db.add_user_word(user_id, word_id)
        db.update_daily_progress(user_id)
        db.increment_learned_count(user_id)
        
        context.user_data['current_word'] = {
            'id': word_id,
            'word': word,
            'translation': translation,
            'transcription': transcription
        }
        
        # кнопки под карточкой слова
        keyboard = [
            [InlineKeyboardButton("🔊 Озвучка", callback_data=f"speak_{word}")],
            [InlineKeyboardButton("➡️ Далее", callback_data="next_word")],
            [InlineKeyboardButton("🏠 В меню", callback_data="back_to_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        message_text = f"📚 **новое слово:**\n\n**{word}**\n📖 перевод: *{translation}*\n"
        if transcription:
            message_text += f"🔊 транскрипция: `{transcription}`\n"
        
        await update.message.reply_text(message_text, reply_markup=reply_markup, parse_mode="Markdown")
    
    # переход в меню тренировки
    elif text == "⚡ Тренировка":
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
            "⚡ **выбери режим тренировки:**\n\n"
            "• **изученные** — повторение по расписанию\n"
            "• **новые** — проверь, может уже знаешь\n"
            "• **все подряд** — смешанный режим\n"
            "• **сложные** — слова, где чаще ошибаешься\n"
            "• **проверка уровня** — быстрый тест из 10 слов",
            reply_markup=reply_markup,
            parse_mode="Markdown"
        )
    
    # показать список всех выученных слов
    elif text == "📖 Мои слова":
        user_id = update.effective_user.id
        words = db.get_user_words_list(user_id)
        
        if not words:
            await update.message.reply_text(
                "📖 **мои слова**\n\nу тебя пока нет изученных слов!\n\nнажми «📚 учить», чтобы добавить первые слова.",
                parse_mode="Markdown"
            )
            return
        
        message = "📖 **твой словарь:**\n\n"
        for i, (word, translation, stage) in enumerate(words[:20], 1):
            # разные эмодзи в зависимости от уровня запоминания
            if stage >= 4:
                level_emoji = "🔥"
            elif stage >= 2:
                level_emoji = "👍"
            else:
                level_emoji = "📝"
            message += f"{i}. {level_emoji} **{word}** — *{translation}*\n"
        if len(words) > 20:
            message += f"\n... и ещё {len(words) - 20} слов."
        message += f"\n\n📊 **всего слов:** {len(words)}"
        
        await update.message.reply_text(message, parse_mode="Markdown")
    
    # статистика прогресса
    elif text == "📊 Статистика":
        user_id = update.effective_user.id
        stats = db.get_user_stats(user_id)
        
        message = "📊 **твоя статистика**\n\n"
        message += f"📚 **всего слов:** {stats['total_words']}\n"
        message += f"🔥 **хорошо выучено:** {stats['learned_well']}\n"
        message += f"⏰ **нужно повторить:** {stats['need_review']}\n\n"
        message += f"📅 **сегодня:**\n   • выучено: {stats['today_learned']}\n"
        if stats['today_total'] > 0:
            percent = int(stats['today_correct'] / stats['today_total'] * 100)
            message += f"   • правильно: {stats['today_correct']}/{stats['today_total']} ({percent}%)\n"
        if stats['best_day_count'] > 0:
            message += f"\n🏆 **лучший день:** {stats['best_day_count']} слов"
        
        await update.message.reply_text(message, parse_mode="Markdown")
    
    # установка дневной цели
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
            "🎯 **настройка целей**\n\nсколько слов хочешь учить каждый день?\nбот будет отслеживать прогресс и напоминать о цели!",
            reply_markup=reply_markup,
            parse_mode="Markdown"
        )
    
    # настройка напоминаний (время и вкл/выкл)
    elif text == "⏰ Напоминания":
        user_id = update.effective_user.id
        settings = db.get_user_reminder_settings(user_id)
        status_text = "🟢 включены" if settings['reminder_enabled'] == 1 else "🔴 выключены"
        
        keyboard = [
            [InlineKeyboardButton("🕐 Установить время", callback_data="set_reminder_time")],
            [InlineKeyboardButton("🔘 Включить/Выключить", callback_data="toggle_reminder")],
            [InlineKeyboardButton("🔙 Главное меню", callback_data="back_to_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            f"⏰ **настройка напоминаний**\n\nстатус: {status_text}\nвремя: **{settings['reminder_time']}**\n\nв это время бот будет напоминать тебе о цели.",
            reply_markup=reply_markup,
            parse_mode="Markdown"
        )


# обработка всех текстовых сообщений
async def handle_all_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    if text == "❌ Стоп":
        await stop_training(update, context)
        return
    
    # если пользователь сейчас в тренировке – проверяем перевод
    if context.user_data.get('in_training', False):
        await check_translation(update, context)
    else:
        # иначе обрабатываем как нажатие кнопки меню
        await handle_menu_buttons(update, context)


async def stop_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await stop_training(update, context)


# callback для кнопки "мои слова" (инлайн)
async def my_words(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    words = db.get_user_words_list(user_id)
    
    if not words:
        await query.edit_message_text(
            "📖 **мои слова**\n\nу тебя пока нет изученных слов!\n\nнажми «📚 учить», чтобы добавить первые слова.",
            parse_mode="Markdown"
        )
        return
    
    message = "📖 **твой словарь:**\n\n"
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
    message += f"\n\n📊 **всего слов:** {len(words)}"
    
    keyboard = [[InlineKeyboardButton("🏠 В главное меню", callback_data="back_to_menu")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(message, reply_markup=reply_markup, parse_mode="Markdown")


# callback для кнопки "статистика" (инлайн)
async def statistics(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    stats = db.get_user_stats(user_id)
    
    message = "📊 **твоя статистика**\n\n"
    message += f"📚 **всего слов в словаре:** {stats['total_words']}\n"
    message += f"🔥 **хорошо выучено:** {stats['learned_well']}\n"
    message += f"⏰ **нужно повторить:** {stats['need_review']}\n\n"
    message += f"📅 **сегодня:**\n   • выучено слов: {stats['today_learned']}\n"
    if stats['today_total'] > 0:
        percent = int(stats['today_correct'] / stats['today_total'] * 100)
        message += f"   • правильных ответов: {stats['today_correct']}/{stats['today_total']} ({percent}%)\n"
    else:
        message += f"   • правильных ответов: 0/0\n"
    if stats['best_day_count'] > 0:
        message += f"\n🏆 **лучший день:** {stats['best_day_count']} слов ({stats['best_day_date']})"
    message += f"\n\n💡 *чтобы улучшить статистику, учи новые слова и тренируйся каждый день!*"
    
    keyboard = [[InlineKeyboardButton("🏠 В главное меню", callback_data="back_to_menu")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(message, reply_markup=reply_markup, parse_mode="Markdown")


# callback для кнопки "мои цели" (инлайн)
async def my_goals(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT daily_goal FROM users WHERE user_id = ?', (user_id,))
    result = cursor.fetchone()
    conn.close()
    
    current_goal = result[0] if result else 10
    
    keyboard = [
        [InlineKeyboardButton("5 слов в день", callback_data="goal_5")],
        [InlineKeyboardButton("10 слов в день", callback_data="goal_10")],
        [InlineKeyboardButton("20 слов в день", callback_data="goal_20")],
        [InlineKeyboardButton("30 слов в день", callback_data="goal_30")],
        [InlineKeyboardButton("🔙 Назад", callback_data="back_to_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        f"🎯 **твоя текущая цель:** {current_goal} слов в день\n\n"
        f"выбери новую цель, чтобы изменить её:\n"
        f"бот будет отслеживать прогресс и напоминать о цели!",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )


# сохранение новой цели
async def set_goal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    goal = int(query.data.split("_")[1])   # из goal_5 получаем 5
    db.update_goal(user_id, goal)
    context.user_data['daily_goal'] = goal
    
    await query.edit_message_text(
        f"✅ **цель установлена!**\n\n"
        f"твоя ежедневная цель: **{goal} слов в день**\n\n"
        f"я буду напоминать тебе, сколько осталось до цели. "
        f"ты также сможешь настроить время напоминания позже.\n\n"
        f"давай начнём учить слова! 📚",
        parse_mode="Markdown"
    )