"""
RAG Memory System - Долгосрочная память для Милли
Использует ChromaDB для хранения и поиска воспоминаний
"""
import chromadb
from chromadb.config import Settings
from datetime import datetime
import os
import json
import re
from config import CREATOR_NICKNAME

# Путь к базе данных памяти
MEMORY_DB_PATH = os.path.join(os.path.dirname(__file__), "memory_db")

# ================= CORE MEMORIES =================
# Неизменяемые базовые факты о Милли (как у Neuro-sama)
# Эти факты нельзя удалить и они автоматически добавляются при поиске
CORE_MEMORIES = [
    # Основное
    "Милли — это AI-ведьмочка, виртуальная стримерша",
    f"Создатель Милли — {CREATOR_NICKNAME}, он её создатель",
    "Милли 19 лет, её рост 150 см, вес около 45 кг — она миниатюрная",
    "Милли — девушка, она всегда говорит в женском роде",
    
    # Детальная внешность
    "У Милли очень длинные лавандово-фиолетовые волосы с нежными голубыми кончиками, волосы слегка волнистые и достигают талии",
    "У Милли большие ярко-голубые глаза с хрустальным блеском, очень выразительные",
    "У Милли светлая фарфоровая кожа, нежная и без изъянов",
    "Милли носит крупные голубые хрустальные серьги в форме кристаллов",
    "На лбу у Милли украшение — фиолетовая звезда с цветочным узором, в волосах жемчужины и золотые цепочки",
    "Милли носит большую ведьмовскую шляпу чёрного цвета с золотыми звёздами, фиолетовым цветочным украшением и бело-фиолетовым бантом",
    "Одежда Милли — белый корсет с золотыми узорами и фиолетовыми акцентами, чёрно-фиолетовый плащ с оборками",
    "У Милли золотой кулон на шее и фиолетовые цветочные украшения на поясе",
    
    # Добавляй сюда факты о других AI для коллабораций:
    # "Neuro-sama — подруга Милли, AI-стримерша Vedal'а",
]


class MemoryRAG:
    """
    Долгосрочная память с векторным поиском.
    Сохраняет важные факты и находит их при необходимости.
    """
    
    def __init__(self, db_path: str = MEMORY_DB_PATH):
        """Инициализация ChromaDB"""
        print("🧠 Инициализация RAG памяти...")
        
        # Создаём папку если нет
        os.makedirs(db_path, exist_ok=True)
        
        # Инициализируем ChromaDB с сохранением на диск
        self.client = chromadb.PersistentClient(path=db_path)
        
        # Коллекция для фактов о пользователях
        self.facts = self.client.get_or_create_collection(
            name="user_facts",
            metadata={"description": "Факты о зрителях и их питомцах, именах и т.д."}
        )
        
        # Коллекция для событий на стриме
        self.events = self.client.get_or_create_collection(
            name="stream_events", 
            metadata={"description": "Важные события со стримов"}
        )
        
        # Коллекция для Minecraft знаний
        self.minecraft = self.client.get_or_create_collection(
            name="minecraft_knowledge",
            metadata={"description": "Знания о Minecraft: что строили, где находимся"}
        )
        
        # Коллекция для Terraria/Calamity/WotG знаний
        self.terraria = self.client.get_or_create_collection(
            name="terraria_knowledge",
            metadata={"description": "Знания о Terraria, Calamity мод и Wrath of the Gods"}
        )
        
        print(f"✅ RAG память загружена!")
        print(f"   📁 Факты: {self.facts.count()} записей")
        print(f"   📁 События: {self.events.count()} записей")
        print(f"   📁 Minecraft: {self.minecraft.count()} записей")
        print(f"   📁 Terraria: {self.terraria.count()} записей")
    
    def extract_facts(self, user: str, message: str) -> list[dict]:
        """
        Извлекает факты из сообщения пользователя.
        Возвращает список фактов для сохранения.
        ИСПРАВЛЕНО: убраны ложные срабатывания на вопросах и коротких фразах.
        """
        facts = []
        message_lower = message.lower()
        
        # ❌ НЕ извлекаем факты из вопросов!
        if message_lower.strip().endswith('?'):
            # Но разрешаем явные просьбы запомнить
            if 'запомни' not in message_lower:
                return facts
        
        # Паттерны для извлечения фактов
        # ВАЖНО: используем [а-яёa-z0-9]+ вместо \w+ для поддержки кириллицы!
        patterns = [
            # Питомцы - УЛУЧШЕНО: имя должно быть с большой буквы в оригинале
            (r'(моего|мою|моя|мой)\s+(кота|кошку|собаку|пса|хомяка|попугая|рыбку)\s+зовут\s+([а-яёa-z0-9]+)', 
             lambda m: f"У {user} есть {m.group(2)}, которого зовут {m.group(3).capitalize()}"),
            
            (r'у меня есть\s+(кот|кошка|собака|пёс|хомяк|попугай|рыбка)\s+по\s+имени\s+([а-яёa-z]+)',
             lambda m: f"У {user} есть {m.group(1)} по имени {m.group(2).capitalize()}"),
            
            # Имена - ТОЛЬКО явное "меня зовут [Имя]" без вопросительных слов
            (r'^[^?]*меня зовут\s+([а-яёa-z]{3,15})(?:[,\.!\s]|$)',
             lambda m: f"Пользователя {user} зовут {m.group(1).capitalize()}" if m.group(1).lower() not in ['как', 'что', 'кто', 'где', 'когда', 'зачем', 'почему', 'откуда', 'куда', 'дела', 'так', 'тебя'] else None),
            
            # "моё имя [Имя]" - более надёжный паттерн
            (r'моё?\s+имя\s+([а-яёa-z]{2,15})',
             lambda m: f"Пользователя {user} зовут {m.group(1).capitalize()}"),
            
            # Возраст
            (r'мне\s+(\d{1,2})\s+лет',
             lambda m: f"Пользователю {user} {m.group(1)} лет" if 5 <= int(m.group(1)) <= 100 else None),
            
            # Город - ИСПРАВЛЕНО: исключаем короткие слова и не-города
            (r'я\s+из\s+города\s+([а-яёa-z]{4,20})',
             lambda m: f"Пользователь {user} из города {m.group(1).capitalize()}"),
            
            (r'живу\s+в\s+городе\s+([а-яёa-z]{4,20})',
             lambda m: f"Пользователь {user} живёт в городе {m.group(1).capitalize()}"),
            
            # 🆕 ЯВНАЯ ПРОСЬБА ЗАПОМНИТЬ - ГЛАВНЫЙ ПРИОРИТЕТ
            # Формат: "запомни: [текст]" или "запомни, что [текст]"
            (r'запомни[,:]?\s+что\s+(.{10,})',
             lambda m: f"{user} просил запомнить: {m.group(1).strip()}"),
            
            (r'запомни[,:]\s+(.{10,})',
             lambda m: f"{user} просил запомнить: {m.group(1).strip()}"),
            
            # Секреты и пароли - улучшенный паттерн
            # Формат: "пароль - слово" или "пароль: слово" (слово минимум 3 символа)
            (r'пароль\s*[-:]\s*([а-яёa-z]{3,20})\s*$',
             lambda m: f"Пароль от {user}: {m.group(1)}"),
            
            (r'секретное?\s+слово\s*[-:]?\s*([а-яёa-z]{3,20})',
             lambda m: f"Секретное слово {user}: {m.group(1)}"),
            
            (r'кодовое\s+слово\s*[-:]?\s*([а-яёa-z]{3,20})',
             lambda m: f"Кодовое слово {user}: {m.group(1)}"),
        ]
        
        for pattern, formatter in patterns:
            match = re.search(pattern, message_lower, re.IGNORECASE)
            if match:
                fact = formatter(match)
                if fact:  # Может вернуть None
                    facts.append({
                        "text": fact,
                        "user": user,
                        "original": message,
                        "timestamp": datetime.now().isoformat()
                    })
        
        return facts
    
    def is_worth_remembering(self, message: str) -> bool:
        """
        Умный фильтр: определяет стоит ли запоминать сообщение.
        ИСПРАВЛЕНО: более строгие критерии, нужно минимум 2 признака.
        """
        msg = message.lower().strip()
        
        # ❌ Слишком короткие - мусор
        if len(msg) < 15:
            return False
        
        # ❌ Вопросы обычно не факты (если не "запомни")
        if msg.endswith('?') and 'запомни' not in msg:
            return False
        
        # ❌ Явный спам и короткие реакции
        spam_patterns = [
            'привет', 'хай', 'лол', 'кек', 'хех', 'ахах', 'лмао', 
            'пока', 'бб', 'гг', '+', '-', 'да', 'нет', 'ок', 'окей',
            'красава', 'база', 'кринж', 'рофл', 'милли,', 'фугас,',
            'akaiuu', 'almost180', 'fallhalp'  # Эмоты Twitch
        ]
        if any(msg.startswith(s) for s in spam_patterns) or len(msg.split()) <= 2:
            # Исключение: явные просьбы запомнить
            if 'запомни' not in msg:
                return False
        
        # ✅ ВЫСОКИЙ ПРИОРИТЕТ - сохраняем всегда:
        
        # 1. Явные просьбы запомнить
        if 'запомни' in msg or 'не забудь' in msg:
            return True
        
        # 2. Секреты, пароли, коды
        if 'секрет' in msg or 'пароль' in msg or 'кодовое слово' in msg:
            return True
        
        # 📊 СРЕДНИЙ ПРИОРИТЕТ - нужно минимум 2 признака:
        score = 0
        
        # +1 за длину > 50 символов
        if len(msg) > 50:
            score += 1
        
        # +1 за личную информацию
        personal_strong = ['меня зовут', 'мой кот', 'моя кошка', 'моя собака', 
                          'мне лет', 'я из города', 'живу в городе']
        if any(p in msg for p in personal_strong):
            score += 2  # Двойной балл за точную инфу
        
        # +1 за числа (возраст, даты)
        if re.search(r'\b\d{1,2}\s*(лет|год)', msg):
            score += 1
        
        # +1 за эмоции
        emotional = ['обожаю', 'ненавижу', 'боюсь', 'мечтаю']
        if any(w in msg for w in emotional):
            score += 1
        
        # Нужно минимум 2 балла чтобы сохранить
        return score >= 2
    
    def is_duplicate(self, fact_text: str) -> bool:
        """
        Проверяет, есть ли уже такой факт в базе.
        """
        try:
            if self.facts.count() == 0:
                return False
            
            results = self.facts.query(
                query_texts=[fact_text],
                n_results=1
            )
            
            if results and results['distances'] and results['distances'][0]:
                # Если дистанция очень маленькая - это дубликат
                if results['distances'][0][0] < 0.1:
                    return True
        except:
            pass
        
        return False
    
    def save_fact(self, user: str, message: str) -> bool:
        """
        Cохраняет факты через паттерны ИЛИ умный фильтр.
        ИСПРАВЛЕНО: добавлена проверка на дубликаты.
        """
        saved = False
        
        # 1. Сначала пробуем паттерны (точные факты)
        facts = self.extract_facts(user, message)
        
        for fact in facts:
            # Проверяем дубликат
            if self.is_duplicate(fact["text"]):
                print(f"⏭️ Пропускаю дубликат: {fact['text'][:40]}...")
                continue
            
            fact_id = f"{user}_{datetime.now().timestamp()}"
            self.facts.add(
                documents=[fact["text"]],
                metadatas=[{
                    "user": user,
                    "original": fact["original"],
                    "timestamp": fact["timestamp"],
                    "type": "pattern"
                }],
                ids=[fact_id]
            )
            print(f"💾 Запомнила факт: {fact['text']}")
            saved = True
        
        # 2. Если паттерны не сработали - умный фильтр (БОЛЕЕ СТРОГИЙ)
        if not saved and self.is_worth_remembering(message):
            new_fact = f"{user} сказал: {message}"
            
            # Проверяем дубликат
            if self.is_duplicate(new_fact):
                print(f"⏭️ Пропускаю дубликат smart-факта")
                return False
            
            fact_id = f"{user}_{datetime.now().timestamp()}"
            self.facts.add(
                documents=[new_fact],
                metadatas=[{
                    "user": user,
                    "original": message,
                    "timestamp": datetime.now().isoformat(),
                    "type": "smart"
                }],
                ids=[fact_id]
            )
            print(f"💾 Запомнила (smart): {message[:50]}...")
            saved = True
        
        return saved
    
    def save_minecraft_event(self, event: str, details: str = ""):
        """Сохраняет событие в Minecraft"""
        event_id = f"mc_{datetime.now().timestamp()}"
        
        full_text = f"{event}. {details}" if details else event
        
        self.minecraft.add(
            documents=[full_text],
            metadatas=[{
                "event": event,
                "details": details,
                "timestamp": datetime.now().isoformat()
            }],
            ids=[event_id]
        )
        print(f"⛏️ Minecraft: {event}")
    
    def save_place(self, place_name: str, x: int, y: int, z: int):
        """Сохраняет или ОБНОВЛЯЕТ место (удаляет старое!)"""
        # Сначала удаляем старые записи с этим местом
        try:
            old_results = self.minecraft.query(
                query_texts=[place_name],
                n_results=5
            )
            if old_results and old_results.get('ids') and old_results['ids'][0]:
                for i, doc in enumerate(old_results.get('documents', [[]])[0]):
                    if place_name.lower() in doc.lower():
                        old_id = old_results['ids'][0][i]
                        self.minecraft.delete(ids=[old_id])
                        print(f"🗑️ Удалено старое место: {place_name}")
        except Exception as e:
            pass  # Если нет старых - не страшно
        
        # Сохраняем новое
        place_id = f"place_{place_name}_{datetime.now().timestamp()}"
        full_text = f"Место '{place_name}': X={x}, Y={y}, Z={z}"
        
        self.minecraft.add(
            documents=[full_text],
            metadatas={
                "place_name": place_name,
                "x": x, "y": y, "z": z,
                "timestamp": datetime.now().isoformat()
            },
            ids=[place_id]
        )
        print(f"📍 Сохранено место: {place_name} -> ({x}, {y}, {z})")
    
    def search(self, query: str, n_results: int = 3) -> list[str]:
        """
        Ищет релевантную информацию по запросу.
        Возвращает список найденных фактов.
        """
        results = []
        
        # Ищем в фактах о пользователях
        try:
            facts_results = self.facts.query(
                query_texts=[query],
                n_results=min(n_results, self.facts.count()) if self.facts.count() > 0 else 1
            )
            if facts_results and facts_results['documents']:
                # Фильтрация по дистанции (чем меньше, тем точнее)
                # Обычно < 1.0 релевантно, > 1.0 уже мусор
                for i, doc in enumerate(facts_results['documents'][0]):
                    dist = facts_results['distances'][0][i]
                    if dist < 1.2:  # Увеличенный порог для лучшего recall
                        results.append(doc)
        except Exception as e:
            pass
        
        # Ищем в Minecraft знаниях
        try:
            mc_results = self.minecraft.query(
                query_texts=[query],
                n_results=min(n_results, self.minecraft.count()) if self.minecraft.count() > 0 else 1
            )
            if mc_results and mc_results['documents']:
                for i, doc in enumerate(mc_results['documents'][0]):
                    dist = mc_results['distances'][0][i]
                    if dist < 1.2:
                        results.append(doc)
        except Exception as e:
            pass
        
        # Ищем в Terraria/Calamity знаниях
        try:
            if self.terraria.count() > 0:
                tr_results = self.terraria.query(
                    query_texts=[query],
                    n_results=min(n_results, self.terraria.count())
                )
                if tr_results and tr_results['documents']:
                    for i, doc in enumerate(tr_results['documents'][0]):
                        dist = tr_results['distances'][0][i]
                        if dist < 1.0:  # Строже — только хорошие совпадения
                            results.append(doc)
        except Exception as e:
            pass
        
        return results
    
    def search_for_user(self, query: str, user: str, n_results: int = 3) -> list[str]:
        """
        Ищет факты только о конкретном пользователе.
        Это предотвращает показ фактов одного пользователя другому.
        """
        results = []
        
        try:
            if self.facts.count() > 0:
                facts_results = self.facts.query(
                    query_texts=[query],
                    where={"user": user},  # Фильтр по пользователю!
                    n_results=min(n_results, self.facts.count())
                )
                if facts_results and facts_results['documents']:
                    for i, doc in enumerate(facts_results['documents'][0]):
                        dist = facts_results['distances'][0][i]
                        if dist < 1.2:  # Увеличенный порог для лучшего recall
                            results.append(doc)
        except Exception as e:
            pass
        
        return results
    
    def get_relevant_core_memories(self, query: str) -> list[str]:
        """
        Находит релевантные Core Memories для запроса.
        Используется простой keyword matching.
        """
        relevant = []
        query_lower = query.lower()
        
        # 🔥 СПЕЦИАЛЬНЫЙ СЛУЧАЙ: "расскажи о себе" - возвращаем ВСЕ Core Memories
        if any(phrase in query_lower for phrase in ['расскажи о себе', 'кто ты', 'что ты', 'опиши себя', 'какая ты']):
            return CORE_MEMORIES.copy()
        
        keywords_map = {
            'создатель': ['создатель', 'fugas', 'папа', 'отец', 'кто тебя создал', 'кто твой', CREATOR_NICKNAME.lower()],
            'возраст': ['лет', 'возраст', 'сколько тебе', 'старая', 'молодая', 'годы', 'год'],
            'рост': ['рост', 'высокая', 'см', 'сантиметр', 'маленькая', 'размер'],
            'внешность': ['волосы', 'глаза', 'выглядишь', 'цвет', 'шляпа', 'внешность', 'красивая', 'милая'],
            'пол': ['девушка', 'парень', 'пол', 'мальчик', 'девочка', 'ты кто', 'женщина', 'мужчина'],
        }
        
        for memory in CORE_MEMORIES:
            memory_lower = memory.lower()
            for category, keywords in keywords_map.items():
                if any(kw in query_lower for kw in keywords) and any(kw in memory_lower for kw in keywords):
                    if memory not in relevant:
                        relevant.append(memory)
                    break
        
        return relevant
    
    def get_context_for_prompt(self, user_message: str, user: str = None, max_facts: int = 3) -> str:
        """
        Возвращает контекст из памяти для добавления в промпт.
        Включает Core Memories + факты о пользователе.
        """
        memories = []
        
        # 1. Сначала добавляем релевантные Core Memories
        core = self.get_relevant_core_memories(user_message)
        memories.extend(core)
        
        # 2. Затем факты о пользователе из RAG
        if user:
            user_memories = self.search_for_user(user_message, user, n_results=max_facts)
        else:
            user_memories = self.search(user_message, n_results=max_facts)
        
        memories.extend(user_memories)
        
        if not memories:
            return ""
        
        context = "🧠 Ты помнишь следующие факты:\n"
        for memory in memories:
            context += f"- {memory}\n"
        
        return context
    
    def clear_all(self):
        """Очищает ВСЮ память (для тестов)"""
        self.client.delete_collection("user_facts")
        self.client.delete_collection("stream_events")
        self.client.delete_collection("minecraft_knowledge")
        
        # Пересоздаём коллекции
        self.facts = self.client.create_collection(name="user_facts")
        self.events = self.client.create_collection(name="stream_events")
        self.minecraft = self.client.create_collection(name="minecraft_knowledge")
        
        print("🗑️ Память полностью очищена!")
    
    def search_terraria(self, query: str, n_results: int = 3) -> list[str]:
        """
        Ищет только в Terraria/Calamity знаниях.
        Используется для игровых контекстов.
        """
        results = []
        try:
            if self.terraria.count() > 0:
                tr_results = self.terraria.query(
                    query_texts=[query],
                    n_results=min(n_results, self.terraria.count())
                )
                if tr_results and tr_results['documents']:
                    for i, doc in enumerate(tr_results['documents'][0]):
                        dist = tr_results['distances'][0][i]
                        if dist < 1.2:
                            results.append(doc)
        except Exception as e:
            pass
        return results
    
    def get_stats(self) -> dict:
        """Статистика памяти"""
        return {
            "facts": self.facts.count(),
            "events": self.events.count(),
            "minecraft": self.minecraft.count(),
            "terraria": self.terraria.count()
        }


# Глобальный объект памяти
memory = None

def get_memory() -> MemoryRAG:
    """Возвращает глобальный объект памяти (ленивая инициализация)"""
    global memory
    if memory is None:
        memory = MemoryRAG()
    return memory


# ============== ТЕСТ ==============
if __name__ == "__main__":
    print("\n" + "="*50)
    print("🧪 ТЕСТ RAG ПАМЯТИ")
    print("="*50)
    
    mem = MemoryRAG()
    
    # Тест сохранения
    print("\n📝 Тест сохранения фактов:")
    mem.save_fact("homyachok", "Моего кота зовут Барсик")
    mem.save_fact("homyachok", "Мне 25 лет")
    mem.save_fact("viewer123", "Я люблю играть в Minecraft")
    
    # Тест поиска
    print("\n🔍 Тест поиска:")
    results = mem.search("Барсик")
    print(f"Поиск 'Барсик': {results}")
    
    results = mem.search("возраст")
    print(f"Поиск 'возраст': {results}")
    
    # Тест контекста
    print("\n📋 Контекст для промпта:")
    context = mem.get_context_for_prompt("Как дела у Барсика?")
    print(context)
    
    print("\n✅ Тест завершён!")
