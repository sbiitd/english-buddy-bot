import os
import database as db
from gtts import gTTS
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

# режим изучения слов
async def study(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    
    # берем слово из базы
    word_data = db.get_new_word(user_id)
    
    if word_data is None:
        await query.edit_message_text(
            "🎉 **Поздравляю!** 🎉\n\n"
            "Ты выучил все слова из словаря!\n"
            "Скоро я добавлю новые слова. А пока можешь тренировать уже изученные.",
            parse_mode="Markdown"
        )
        return
    
    word_id = word_data[0]
    word = word_data[1]
    translation = word_data[2]
    transcription = word_data[3] if word_data[3] else ""
    
    # сохраняем слово для юзера
    db.add_user_word(user_id, word_id)
    
    # запоминаем текущее слово в контекст
    context.user_data['current_word'] = {
        'id': word_id,
        'word': word,
        'translation': translation,
        'transcription': transcription
    }
    
    await send_word_card(query, word, translation, transcription)

async def send_word_card(query, word, translation, transcription):
    # кнопки для карточки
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
    message_text += f"\n✅ Слово сохранено в твой словарь!"
    
    await query.edit_message_text(
        message_text,
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

async def next_word(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # показываем следующее слово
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
    
    # обновляем прогресс в базе
    db.add_user_word(user_id, word_id)
    db.update_daily_progress(user_id)
    db.increment_learned_count(user_id)
    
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

async def play_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # отправляем голос
    query = update.callback_query
    await query.answer()
    
    # достаем слово из кнопки
    word = query.data.split("_")[1]
    voice_path = f"voices/{word}.mp3"
    
    # если файла нет, генерируем через gtts
    if not os.path.exists(voice_path):
        try:
            tts = gTTS(text=word, lang='en')
            tts.save(voice_path)
        except Exception as e:
            await query.edit_message_text(
                f"❌ Ошибка при генерации голоса: {e}",
                parse_mode="Markdown"
            )
            return
    
    # шлем файл юзеру
    with open(voice_path, 'rb') as voice_file:
        await query.message.reply_voice(voice=voice_file)