import sqlite3
import logging
from datetime import datetime

# Настройка логирования
logging.basicConfig(level=logging.INFO)

DB_NAME = "english_buddy.db"

def get_connection():
    """Возвращает соединение с базой данных"""
    return sqlite3.connect(DB_NAME)

def init_db():
    """Создаёт таблицы, если их нет"""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Таблица пользователей
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            daily_goal INTEGER DEFAULT 10,
            reminder_time TEXT DEFAULT '20:00',
            reminder_enabled INTEGER DEFAULT 1
        )
    ''')
    
    # Таблица слов
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS words (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word TEXT NOT NULL,
            translation TEXT NOT NULL,
            transcription TEXT
        )
    ''')
    
    # Таблица связи пользователь-слово
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_words (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            word_id INTEGER,
            stage INTEGER DEFAULT 0,
            last_reviewed TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            next_review TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id),
            FOREIGN KEY (word_id) REFERENCES words(id)
        )
    ''')
    
    # Таблица статистики
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            date DATE DEFAULT CURRENT_DATE,
            learned_count INTEGER DEFAULT 0,
            quiz_correct INTEGER DEFAULT 0,
            quiz_total INTEGER DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(user_id),
            UNIQUE(user_id, date)
        )
    ''')
    
    # Таблица ежедневного прогресса
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS daily_progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            date DATE DEFAULT CURRENT_DATE,
            words_learned INTEGER DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(user_id),
            UNIQUE(user_id, date)
        )
    ''')
    
    conn.commit()
    conn.close()
    logging.info("База данных инициализирована")

# --- Функции для работы с пользователями ---

def add_user(user_id, username, first_name):
    """Добавляет нового пользователя"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT OR IGNORE INTO users (user_id, username, first_name)
        VALUES (?, ?, ?)
    ''', (user_id, username, first_name))
    
    conn.commit()
    conn.close()

def get_user(user_id):
    """Получает данные пользователя"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
    user = cursor.fetchone()
    
    conn.close()
    return user

# --- Функции для работы со словами ---

def get_new_word(user_id):
    """Получает случайное слово, которое пользователь ещё не учил"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT * FROM words
        WHERE id NOT IN (
            SELECT word_id FROM user_words WHERE user_id = ?
        )
        ORDER BY RANDOM()
        LIMIT 1
    ''', (user_id,))
    
    word = cursor.fetchone()
    conn.close()
    return word

def add_user_word(user_id, word_id):
    """Добавляет слово в личный словарь пользователя"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO user_words (user_id, word_id)
        VALUES (?, ?)
    ''', (user_id, word_id))
    
    conn.commit()
    conn.close()

def update_word_stage(user_id, word_id, new_stage, next_review):
    """Обновляет уровень слова и дату следующего повторения"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        UPDATE user_words
        SET stage = ?, next_review = ?, last_reviewed = CURRENT_TIMESTAMP
        WHERE user_id = ? AND word_id = ?
    ''', (new_stage, next_review, user_id, word_id))
    
    conn.commit()
    conn.close()

# --- Функции для статистики и целей ---

def update_daily_progress(user_id):
    """Увеличивает счётчик выученных слов за сегодня"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO daily_progress (user_id, words_learned)
        VALUES (?, 1)
        ON CONFLICT(user_id, date) DO UPDATE SET
        words_learned = words_learned + 1
    ''', (user_id,))
    
    conn.commit()
    conn.close()

def get_today_progress(user_id):
    """Сколько слов выучено сегодня"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT words_learned FROM daily_progress
        WHERE user_id = ? AND date = CURRENT_DATE
    ''', (user_id,))
    
    result = cursor.fetchone()
    conn.close()
    return result[0] if result else 0

def update_goal(user_id, goal):
    """Обновляет ежедневную цель пользователя"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('UPDATE users SET daily_goal = ? WHERE user_id = ?', (goal, user_id))
    
    conn.commit()
    conn.close()

def get_review_word(user_id):
    """Режим 1: Только изученные (слова, у которых подошло время повторения)"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT w.id, w.word, w.translation, w.transcription
        FROM words w
        JOIN user_words uw ON w.id = uw.word_id
        WHERE uw.user_id = ? AND uw.next_review <= CURRENT_TIMESTAMP
        ORDER BY uw.next_review
        LIMIT 1
    ''', (user_id,))
    
    word = cursor.fetchone()
    conn.close()
    return word

def get_new_word_for_training(user_id):
    """Режим 2: Только новые (слова, которых нет в user_words)"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT id, word, translation, transcription
        FROM words
        WHERE id NOT IN (
            SELECT word_id FROM user_words WHERE user_id = ?
        )
        ORDER BY RANDOM()
        LIMIT 1
    ''', (user_id,))
    
    word = cursor.fetchone()
    conn.close()
    return word

def get_any_word():
    """Режим 3: Все подряд (любое слово из словаря)"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT id, word, translation, transcription
        FROM words
        ORDER BY RANDOM()
        LIMIT 1
    ''')
    
    word = cursor.fetchone()
    conn.close()
    return word

def add_new_word_to_user(user_id, word_id):
    """Добавляет новое слово в словарь пользователя (для режима 'Новые')"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT OR IGNORE INTO user_words (user_id, word_id, stage)
        VALUES (?, ?, 0)
    ''', (user_id, word_id))
    
    conn.commit() 
    conn.close() 
  
def update_word_progress(user_id, word_id, is_correct):
    """Обновляет прогресс слова после тренировки (stage + next_review)"""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Получаем текущий stage
    cursor.execute('''
        SELECT stage FROM user_words
        WHERE user_id = ? AND word_id = ?
    ''', (user_id, word_id))
    
    result = cursor.fetchone()
    
    if result:
        current_stage = result[0]
        
        if is_correct:
            # Правильно: повышаем уровень (но не выше 5)
            new_stage = min(current_stage + 1, 5)
        else:
            # Ошибка: понижаем уровень (но не ниже 0)
            new_stage = max(current_stage - 1, 0)
        
        # Рассчитываем новую дату следующего повторения
        from datetime import datetime
        next_review = calculate_next_review(new_stage)
        
        # Обновляем stage и next_review
        cursor.execute('''
            UPDATE user_words
            SET stage = ?, next_review = ?, last_reviewed = CURRENT_TIMESTAMP
            WHERE user_id = ? AND word_id = ?
        ''', (new_stage, next_review, user_id, word_id))
        conn.commit()
    
    conn.close()

def update_stats(user_id, is_correct):
    """Обновляет статистику тренировок за сегодня"""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Если запись за сегодня есть — обновляем, если нет — создаём
    cursor.execute('''
        INSERT INTO stats (user_id, quiz_correct, quiz_total)
        VALUES (?, ?, 1)
        ON CONFLICT(user_id, date) DO UPDATE SET
        quiz_correct = quiz_correct + ?,
        quiz_total = quiz_total + 1
    ''', (user_id, 1 if is_correct else 0, 1 if is_correct else 0))
    
    conn.commit()
    conn.close()

def get_user_words_list(user_id):
    """Возвращает список всех слов пользователя с их уровнем"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT w.word, w.translation, uw.stage
        FROM words w
        JOIN user_words uw ON w.id = uw.word_id
        WHERE uw.user_id = ?
        ORDER BY uw.stage DESC, w.word
    ''', (user_id,))
    
    words = cursor.fetchall()
    conn.close()
    return words

def increment_learned_count(user_id):
    """Увеличивает счётчик выученных слов за сегодня"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO stats (user_id, learned_count)
        VALUES (?, 1)
        ON CONFLICT(user_id, date) DO UPDATE SET
        learned_count = learned_count + 1
    ''', (user_id,))
    
    conn.commit()
    conn.close()

def get_user_stats(user_id):
    """Возвращает полную статистику пользователя"""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Общее количество слов в словаре пользователя
    cursor.execute('SELECT COUNT(*) FROM user_words WHERE user_id = ?', (user_id,))
    total_words = cursor.fetchone()[0]
    
    # Количество слов с высоким уровнем (stage >= 3)
    cursor.execute('SELECT COUNT(*) FROM user_words WHERE user_id = ? AND stage >= 3', (user_id,))
    learned_well = cursor.fetchone()[0]
    
    # Количество слов, которые пора повторять
    cursor.execute('SELECT COUNT(*) FROM user_words WHERE user_id = ? AND next_review <= CURRENT_TIMESTAMP', (user_id,))
    need_review = cursor.fetchone()[0]
    
    # Статистика за сегодня из таблицы stats
    cursor.execute('SELECT learned_count, quiz_correct, quiz_total FROM stats WHERE user_id = ? AND date = CURRENT_DATE', (user_id,))
    today = cursor.fetchone()
    
    # Лучший день из daily_progress
    cursor.execute('SELECT date, words_learned FROM daily_progress WHERE user_id = ? ORDER BY words_learned DESC LIMIT 1', (user_id,))
    best_day = cursor.fetchone()
    
    conn.close()
    
    return {
        'total_words': total_words,
        'learned_well': learned_well,
        'need_review': need_review,
        'today_learned': today[0] if today else 0,
        'today_correct': today[1] if today else 0,
        'today_total': today[2] if today else 0,
        'best_day_date': best_day[0] if best_day else None,
        'best_day_count': best_day[1] if best_day else 0
    }

def get_user_reminder_settings(user_id):
    """Получает настройки напоминаний пользователя"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT reminder_time, reminder_enabled FROM users WHERE user_id = ?', (user_id,))
    result = cursor.fetchone()
    conn.close()
    
    return {
        'reminder_time': result[0] if result else '20:00',
        'reminder_enabled': result[1] if result else 1
    }

def update_reminder_time(user_id, reminder_time):
    """Обновляет время напоминания"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET reminder_time = ? WHERE user_id = ?', (reminder_time, user_id))
    conn.commit()
    conn.close()

def update_reminder_enabled(user_id, enabled):
    """Включает или выключает напоминания (1 = включено, 0 = выключено)"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET reminder_enabled = ? WHERE user_id = ?', (enabled, user_id))
    conn.commit()
    conn.close()

def get_all_users_with_reminder_enabled():
    """Получает всех пользователей, у которых включены напоминания, и их время"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT user_id, reminder_time, daily_goal FROM users WHERE reminder_enabled = 1')
    users = cursor.fetchall()
    conn.close()
    return users
def calculate_next_review(stage):
    """Рассчитывает дату следующего повторения на основе stage"""
    from datetime import datetime, timedelta
    
    now = datetime.now()
    
    if stage == 0:
        return now + timedelta(hours=1)
    elif stage == 1:
        return now + timedelta(hours=3)
    elif stage == 2:
        return now + timedelta(days=1)
    elif stage == 3:
        return now + timedelta(days=3)
    elif stage == 4:
        return now + timedelta(weeks=1)
    elif stage == 5:
        return now + timedelta(weeks=2)
    else:
        return now + timedelta(days=7)  # на всякий случай
    
def get_hard_words(user_id, limit=5):
    """Возвращает слова с низким stage (0-1) для режима 'Сложные'"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT w.id, w.word, w.translation, w.transcription
        FROM words w
        JOIN user_words uw ON w.id = uw.word_id
        WHERE uw.user_id = ? AND uw.stage <= 1
        ORDER BY uw.stage, RANDOM()
        LIMIT ?
    ''', (user_id, limit))
    
    words = cursor.fetchall()
    conn.close()
    return words

def get_hard_words(user_id, limit=5):
    """Возвращает слова с низким stage (0-1) для режима 'Сложные слова'"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT w.id, w.word, w.translation, w.transcription
        FROM words w
        JOIN user_words uw ON w.id = uw.word_id
        WHERE uw.user_id = ? AND uw.stage <= 1
        ORDER BY uw.stage, RANDOM()
        LIMIT ?
    ''', (user_id, limit))
    
    words = cursor.fetchall()
    conn.close()
    return words

def get_random_words_for_level_test(limit=10):
    """Получает случайные слова из словаря для проверки уровня"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT id, word, translation, transcription
        FROM words
        ORDER BY RANDOM()
        LIMIT ?
    ''', (limit,))
    
    words = cursor.fetchall()
    conn.close()
    return words

def add_word_with_stage(user_id, word_id, stage):
    """Добавляет слово в словарь пользователя с указанным stage (без проверки на существование)"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT OR IGNORE INTO user_words (user_id, word_id, stage)
        VALUES (?, ?, ?)
    ''', (user_id, word_id, stage))
    
    conn.commit()
    conn.close()