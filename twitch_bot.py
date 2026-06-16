"""
Twitch бот для чтения сообщений
🆕 Отслеживает новых зрителей для авто-приветствия
🎲 Обрабатывает !роль команды для ДнД стрима
"""
from twitchio.ext import commands
from config import TWITCH_TOKEN, TWITCH_CHANNEL, IGNORE_MENTIONS
import re
import os
import json
import dnd_roles

# Файл для хранения известных зрителей
KNOWN_VIEWERS_FILE = "known_viewers.json"

# Слова-приветствия для определения новых зрителей
GREETING_WORDS = ['привет', 'приветик', 'здравствуй', 'хай', 'hi', 'hello', 'здорова', 'йо', 'yo']


def load_known_viewers():
    """Загружает список известных зрителей"""
    if os.path.exists(KNOWN_VIEWERS_FILE):
        try:
            with open(KNOWN_VIEWERS_FILE, 'r', encoding='utf-8') as f:
                return set(json.load(f))
        except:
            pass
    return set()


def save_known_viewers(viewers):
    """Сохраняет список известных зрителей"""
    try:
        with open(KNOWN_VIEWERS_FILE, 'w', encoding='utf-8') as f:
            json.dump(list(viewers), f, ensure_ascii=False)
    except Exception as e:
        print(f"⚠️ Не удалось сохранить known_viewers: {e}")


class AlyaTwitchBot(commands.Bot):
    def __init__(self, message_callback=None):
        """
        message_callback: функция для обработки сообщений
        """
        super().__init__(
            token=TWITCH_TOKEN,
            prefix='!',
            initial_channels=[TWITCH_CHANNEL]
        )
        self.message_callback = message_callback
        self.known_viewers = load_known_viewers()
        print(f"📋 Загружено {len(self.known_viewers)} известных зрителей")

    async def event_ready(self):
        print(f'✅ Бот онлайн: {TWITCH_CHANNEL}')

    async def event_message(self, message):
        if message.echo:
            return
        
        # Фильтруем сообщения с @упоминаниями
        if IGNORE_MENTIONS and '@' in message.content:
            print(f"⏭️ Пропуск (упоминание): {message.author.name}: {message.content}")
            return

        user = message.author.name.lower()
        text = message.content
        text_lower = text.lower().strip()
        
        # 🎲 Проверяем команду !роль
        role_data = dnd_roles.parse_role_command(text)
        if role_data:
            role_class, description = role_data
            dnd_roles.add_pending(user, role_class, description)
            print(f"🎲 РОЛЬ: {message.author.name} хочет быть «{role_class}»")
            if description:
                print(f"   📝 Описание: {description}")
            print(f"   ⏳ Ожидает одобрения в консоли (y {user})")
            return  # Не передаём в обычную обработку
        
        # 🆕 Проверяем, новый ли это зритель
        is_new_viewer = user not in self.known_viewers
        is_greeting = any(word in text_lower for word in GREETING_WORDS)
        
        # Если новый зритель — запоминаем его
        if is_new_viewer:
            self.known_viewers.add(user)
            save_known_viewers(self.known_viewers)
            print(f"🆕 Новый зритель: {message.author.name}")
        
        print(f"📥 {message.author.name}: {text}")

        # Передаём сообщение в обработчик с флагом нового зрителя
        if self.message_callback:
            msg_data = {
                'user': message.author.name,
                'text': text,
                'is_new_viewer': is_new_viewer,
                'is_greeting': is_greeting
            }
            
            # 🎉 Если новый зритель здоровается — помечаем для приветствия
            if is_new_viewer and is_greeting:
                msg_data['force_respond'] = True
                print(f"👋 Новый зритель здоровается! Будет приветствие.")
            
            self.message_callback(msg_data)