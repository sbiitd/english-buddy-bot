import sqlite3
import logging
from words_data import WORDS_LIST

logging.basicConfig(level=logging.INFO)

DB_NAME = "english_buddy.db"

def load_words():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    count = 0
    for item in WORDS_LIST:
        try:
            cursor.execute('''
                INSERT OR IGNORE INTO words (word, translation, transcription)
                VALUES (?, ?, ?)
            ''', (item['word'], item['translation'], item['transcription']))
            count += 1
        except Exception as e:
            logging.error(f"Ошибка при добавлении {item['word']}: {e}")
    
    conn.commit()
    conn.close()
    
    logging.info(f"Загружено слов: {count}")

if __name__ == "__main__":
    load_words()