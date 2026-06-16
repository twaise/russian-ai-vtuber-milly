# -*- coding: utf-8 -*-
"""
🧠 MEMORY V2 - Продвинутая система памяти для Милли
Как у Neuro-sama: запоминает важное, игнорирует мусор

Архитектура (3 слоя):
1. CORE MEMORY - неизменяемые факты о Милли
2. EXPLICIT MEMORY - команды "запомни X"
3. IMPLICIT MEMORY - авто-детект важных фактов

Best practices 2026:
- Hierarchical memory (STM/LTM)
- Semantic chunking
- User-isolated memories
- Async processing
"""

import re
import time
import threading
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from pathlib import Path

import chromadb
from chromadb.config import Settings

# Groq для умной фильтрации памяти
import os
try:
    from groq import Groq
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    GROQ_AVAILABLE = True if GROQ_API_KEY else False
except ImportError:
    GROQ_AVAILABLE = False
    print("[MEMORY] Groq not available, using basic recall")

# ============== КОНФИГУРАЦИЯ ==============

MEMORY_DIR = Path(__file__).parent / "memory_data"
MEMORY_DIR.mkdir(exist_ok=True)

# Лимиты
MAX_MEMORIES_PER_USER = 100
MAX_TOTAL_MEMORIES = 2000
MIN_TEXT_LENGTH = 10

from config import CREATOR_NICKNAME

# ============== CORE MEMORY ==============
# Неизменяемые факты о Милли (всегда в контексте)

CORE_MEMORIES = [
    # Основное
    "Милли — AI-ведьмочка, виртуальная стримерша",
    f"Создатель Милли — {CREATOR_NICKNAME}, разработчик проекта",
    "Милли стримит на Twitch",
    
    # Характер
    "Милли — саркастичная, ироничная, но дружелюбная виртуальная ведьмочка",
    "Любит общаться с чатом и шутить",
    
    # Внешность
    "У Милли фиолетовые волосы и ведьмовская шляпа",
    "На лбу у Милли фиолетовая звезда с цветочным узором",
]

# ============== ПАТТЕРНЫ ДЕТЕКЦИИ ==============

# Явные команды запоминания
REMEMBER_COMMANDS = [
    r'запомни[\s:,]+(.+)',
    r'запиши[\s:,]+(.+)',
    r'сохрани[\s:,]+(.+)',
    r'не забудь[\s:,]+(.+)',
    r'помни[\s:,]+(что\s+)?(.+)',
]

# Паттерны для авто-детекта (IMPLICIT)
FACT_PATTERNS = [
    # Личная информация
    (r'меня зовут\s+(\S+)', 'fact', 'identity', 0.9),
    (r'мне\s+(\d+)\s+лет', 'fact', 'age', 0.9),
    (r'я из\s+(.+?)(?:\.|,|$)', 'fact', 'location', 0.8),
    (r'живу в\s+(.+?)(?:\.|,|$)', 'fact', 'location', 0.8),
    (r'работаю\s+(.+?)(?:\.|,|$)', 'fact', 'job', 0.8),
    (r'я\s+(программист|разработчик|дизайнер|студент|школьник)', 'fact', 'job', 0.8),
    
    # Питомцы
    (r'(у меня|есть)\s+(кошка|кот|собака|пёс|хомяк|попугай)', 'fact', 'pet', 0.85),
    (r'мо[йяеёю]\s+(кошк[ауи]|кот[аеу]|собак[ауе]|пс[аеу])\s+зовут\s+(\S+)', 'fact', 'pet', 0.9),
    (r'обожаю\s+(кошек|котов|собак|животных)', 'fact', 'preference', 0.7),
    
    # Увлечения  
    (r'люблю\s+(играть в\s+)?(.+?)(?:\.|,|$)', 'fact', 'hobby', 0.7),
    (r'обожаю\s+(.+?)(?:\.|,|$)', 'fact', 'hobby', 0.7),
    (r'увлекаюсь\s+(.+?)(?:\.|,|$)', 'fact', 'hobby', 0.8),
    (r'играю в\s+(.+?)(?:\.|,|$)', 'fact', 'game', 0.7),
    (r'смотрю\s+(аниме|сериалы|фильмы)', 'fact', 'hobby', 0.7),
    
    # Обещания и напоминания
    (r'завтра\s+(.+?)(?:\.|,|$)', 'promise', 'future', 0.6),
    (r'на следующей неделе\s+(.+)', 'promise', 'future', 0.6),
    (r'скоро\s+(покажу|расскажу|сделаю)', 'promise', 'future', 0.5),
    
    # События
    (r'(день рождения|др)\s+(через|у меня)', 'event', 'birthday', 0.9),
    (r'сегодня\s+(купил|нашёл|получил)\s+(.+)', 'event', 'purchase', 0.6),
]

# Игнорируем (мусор)
IGNORE_PATTERNS = [
    r'^(привет|хай|прив|ку|здарова|йоу)!*\s*$',
    r'^(пока|бб|бай|удачи)!*\s*$',
    r'^(да|нет|ок|окей|норм|понял|ясно|угу|ага)\s*$',
    r'^(хаха|лол|кек|ахах|хех|ржу)+\s*$',
    r'^[а-яa-z]{1,5}\s*$',  # Слишком короткое
    r'^\++\s*$',
    r'^-+\s*$',
    r'^\.\.\.\s*$',
    r'^\?+\s*$',
    r'^!+\s*$',
    r'^(милли|milly)[,!?\s]*$',  # Просто позывной
]


class MemoryV2:
    """
    Продвинутая система памяти.
    Три слоя: Core, Explicit, Implicit.
    """
    
    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = str(MEMORY_DIR)
        
        self.db_path = db_path
        self._client = None
        self._collection = None
        self._initialized = False
        self._lock = threading.Lock()
        self._groq_client = None
        
        # Инициализируем Groq если доступен
        if GROQ_AVAILABLE:
            try:
                self._groq_client = Groq(api_key=GROQ_API_KEY)
            except:
                pass
        
        # Компилируем регулярки
        self._remember_patterns = [re.compile(p, re.IGNORECASE) for p in REMEMBER_COMMANDS]
        self._fact_patterns = [(re.compile(p, re.IGNORECASE), t, topic, imp) 
                               for p, t, topic, imp in FACT_PATTERNS]
        self._ignore_patterns = [re.compile(p, re.IGNORECASE) for p in IGNORE_PATTERNS]
    
    def init(self) -> bool:
        """Инициализация ChromaDB"""
        if self._initialized:
            return True
        
        try:
            self._client = chromadb.PersistentClient(
                path=self.db_path,
                settings=Settings(anonymized_telemetry=False)
            )
            
            self._collection = self._client.get_or_create_collection(
                name="milly_memory_v2",
                metadata={"hnsw:space": "cosine"}
            )
            
            self._initialized = True
            count = self._collection.count()
            print(f"[MEMORY] ✅ Initialized! {count} memories loaded")
            return True
            
        except Exception as e:
            print(f"[MEMORY] ❌ Init error: {e}")
            return False
    
    def _ensure_init(self):
        if not self._initialized:
            self.init()
    
    # ==================== EXPLICIT MEMORY ====================
    
    def _check_remember_command(self, text: str) -> Optional[str]:
        """
        Проверяет, есть ли команда "запомни X".
        Возвращает текст для запоминания или None.
        """
        for pattern in self._remember_patterns:
            match = pattern.search(text)
            if match:
                # Берём последнюю группу (сам факт)
                groups = match.groups()
                fact = groups[-1] if groups else None
                if fact and len(fact.strip()) > 3:
                    return fact.strip()
        return None
    
    # ==================== IMPLICIT MEMORY ====================
    
    def _should_ignore(self, text: str) -> bool:
        """Проверяет, нужно ли игнорировать сообщение"""
        text_clean = text.strip()
        
        # Слишком короткое
        if len(text_clean) < MIN_TEXT_LENGTH:
            return True
        
        # Проверяем паттерны игнора
        for pattern in self._ignore_patterns:
            if pattern.match(text_clean):
                return True
        
        return False
    
    def _extract_facts(self, user: str, text: str) -> List[Dict]:
        """
        Извлекает факты из сообщения.
        Возвращает список словарей с информацией о фактах.
        """
        facts = []
        text_lower = text.lower()
        
        for pattern, mem_type, topic, importance in self._fact_patterns:
            match = pattern.search(text_lower)
            if match:
                # Формируем текст факта
                groups = [g for g in match.groups() if g]
                if groups:
                    fact_text = f"{user}: {text.strip()}"
                    facts.append({
                        "text": fact_text,
                        "user": user,
                        "type": mem_type,
                        "topic": topic,
                        "importance": importance
                    })
                    break  # Один факт на сообщение
        
        return facts
    
    # ==================== MAIN API ====================
    
    def process_message(self, user: str, text: str) -> bool:
        """
        Обрабатывает сообщение и решает, запоминать ли.
        Вызывать для каждого сообщения в чате.
        
        Returns:
            True если что-то запомнено
        """
        self._ensure_init()
        
        if not text or not user:
            return False
        
        text = text.strip()
        
        # 1. Проверяем явную команду "запомни"
        explicit_fact = self._check_remember_command(text)
        if explicit_fact:
            return self._save_memory(
                text=f"{user}: {explicit_fact}",
                user=user,
                mem_type="explicit",
                topic="command",
                importance=1.0
            )
        
        # 2. Проверяем, стоит ли игнорировать
        if self._should_ignore(text):
            return False
        
        # 3. Пытаемся извлечь implicit факты
        facts = self._extract_facts(user, text)
        if facts:
            for fact in facts:
                self._save_memory(**fact)
            return True
        
        return False
    
    def process_message_async(self, user: str, text: str):
        """Асинхронная обработка (не блокирует)"""
        thread = threading.Thread(
            target=self.process_message,
            args=(user, text),
            daemon=True
        )
        thread.start()
    
    def _save_memory(self, text: str, user: str, mem_type: str = "general",
                     topic: str = "general", importance: float = 0.5) -> bool:
        """Сохраняет память в ChromaDB"""
        self._ensure_init()
        
        with self._lock:
            try:
                # Проверяем дубликаты
                if self._is_duplicate(text, user):
                    print(f"[MEMORY] ⏭️ Duplicate skipped: {text[:50]}...")
                    return False
                
                # Генерируем ID
                mem_id = f"{user}_{int(time.time()*1000)}"
                
                # Метаданные
                metadata = {
                    "user": user,
                    "type": mem_type,
                    "topic": topic,
                    "importance": importance,
                    "timestamp": datetime.now().isoformat(),
                    "access_count": 0
                }
                
                # Сохраняем
                self._collection.add(
                    documents=[text],
                    metadatas=[metadata],
                    ids=[mem_id]
                )
                
                print(f"[MEMORY] 💾 Saved [{mem_type}]: {text[:60]}...")
                
                # Очистка если слишком много
                self._cleanup_if_needed(user)
                
                return True
                
            except Exception as e:
                print(f"[MEMORY] ❌ Save error: {e}")
                return False
    
    def _is_duplicate(self, text: str, user: str) -> bool:
        """Проверяет, есть ли уже такой факт"""
        try:
            results = self._collection.query(
                query_texts=[text],
                n_results=1,
                where={"user": user}
            )
            
            if results and results['distances']:
                # Если расстояние очень маленькое — дубликат
                if results['distances'][0] and results['distances'][0][0] < 0.1:
                    return True
            
            return False
        except:
            return False
    
    def _cleanup_if_needed(self, user: str):
        """Удаляет старые воспоминания если лимит превышен"""
        try:
            # Получаем все воспоминания юзера
            results = self._collection.get(
                where={"user": user}
            )
            
            if len(results['ids']) > MAX_MEMORIES_PER_USER:
                # Сортируем по важности и времени, удаляем старые неважные
                to_delete = len(results['ids']) - MAX_MEMORIES_PER_USER
                
                # Собираем данные для сортировки
                memories = []
                for i, mem_id in enumerate(results['ids']):
                    meta = results['metadatas'][i]
                    memories.append({
                        "id": mem_id,
                        "importance": meta.get('importance', 0.5),
                        "timestamp": meta.get('timestamp', ''),
                        "access_count": meta.get('access_count', 0)
                    })
                
                # Сортируем: низкая важность + старые + мало обращений
                memories.sort(key=lambda x: (
                    x['importance'],
                    x['access_count'],
                    x['timestamp']
                ))
                
                # Удаляем
                ids_to_delete = [m['id'] for m in memories[:to_delete]]
                self._collection.delete(ids=ids_to_delete)
                print(f"[MEMORY] 🗑️ Cleaned up {to_delete} old memories for {user}")
                
        except Exception as e:
            print(f"[MEMORY] Cleanup error: {e}")
    
    # ==================== RECALL ====================
    
    def recall(self, user: str, query: str, top_k: int = 3) -> str:
        """
        Вспоминает релевантную информацию для контекста.
        SMART: Использует Groq для проверки релевантности.
        
        Returns:
            Форматированная строка для добавления в промпт
        """
        self._ensure_init()
        
        # 1. Проверяем нужна ли память для этого запроса
        if not self._needs_memory(query):
            return ""
        
        memories = []
        
        # 2. Core memories (всегда релевантны если про Милли)
        core = self._get_relevant_core(query)
        if core:
            memories.append(f"[О Милли] {'; '.join(core)}")
        
        # 3. User-specific memories с фильтрацией
        user_memories = self._search_user_memories(user, query, top_k * 2)  # Берём больше
        
        # 4. Фильтруем через Groq (только релевантные)
        if user_memories and self._groq_client:
            filtered = self._filter_relevant_memories(query, user_memories)
            for mem in filtered[:top_k]:  # Ограничиваем
                memories.append(f"[Помню] {mem}")
        else:
            # Fallback без Groq
            for mem in user_memories[:top_k]:
                memories.append(f"[Помню] {mem}")
        
        if not memories:
            return ""
        
        return "\n".join(memories)
    
    def _needs_memory(self, query: str) -> bool:
        """
        Проверяет, нужна ли память для этого запроса.
        Простые приветствия не требуют памяти.
        """
        query_lower = query.lower().strip()
        
        # Сообщения где память НЕ нужна
        no_memory_patterns = [
            r'^привет!*$', r'^хай!*$', r'^прив!*$',
            r'^как дела\??$', r'^что делаешь\??$',
            r'^ку!*$', r'^здарова!*$',
            r'^пока!*$', r'^бб!*$',
        ]
        
        for pattern in no_memory_patterns:
            if re.match(pattern, query_lower):
                return False
        
        return True
    
    def _filter_relevant_memories(self, query: str, memories: List[str]) -> List[str]:
        """
        Фильтрует воспоминания через Groq — оставляет только релевантные.
        """
        if not self._groq_client or not memories:
            return memories
        
        try:
            # Формируем запрос к Groq
            memories_text = "\n".join([f"{i+1}. {m}" for i, m in enumerate(memories)])
            
            prompt = f"""Сообщение пользователя: "{query}"

Воспоминания о пользователе:
{memories_text}

Какие воспоминания РЕЛЕВАНТНЫ для ответа на это сообщение?
Ответь ТОЛЬКО номерами через запятую. Если ничего не релевантно — ответь "0".

Пример: если сообщение про кошек и есть воспоминание про кошку — релевантно.
Если сообщение "привет" а воспоминание про работу — НЕ релевантно."""
            
            response = self._groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": "Отвечай ТОЛЬКО номерами через запятую или 0."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=50,
                temperature=0.1
            )
            
            result = response.choices[0].message.content.strip()
            
            # Парсим номера
            if result == "0" or not result:
                print(f"[MEMORY] Groq: no relevant memories")
                return []
            
            numbers = [int(n.strip()) for n in result.split(",") if n.strip().isdigit()]
            relevant = [memories[n-1] for n in numbers if 0 < n <= len(memories)]
            
            print(f"[MEMORY] Groq filtered: {len(memories)} -> {len(relevant)}")
            return relevant
            
        except Exception as e:
            print(f"[MEMORY] Groq filter error: {e}")
            return memories[:2]  # Fallback — первые 2
    
    def _get_relevant_core(self, query: str) -> List[str]:
        """Находит релевантные Core Memories"""
        query_lower = query.lower()
        relevant = []
        
        # Простой keyword matching
        keywords = {
            "создатель": [f"Создатель Милли — {CREATOR_NICKNAME}, разработчик проекта"],
            "фугас": [f"Создатель Милли — {CREATOR_NICKNAME}, разработчик проекта"],
            "fugas": [f"Создатель Милли — {CREATOR_NICKNAME}, разработчик проекта"],
            "кто ты": ["Милли — AI-ведьмочка, виртуальная стримерша"],
            "характер": ["Милли — саркастичная, ироничная, но дружелюбная виртуальная ведьмочка"],
            "внешность": ["У Милли фиолетовые волосы и ведьмовская шляпа"],
        }
        
        for keyword, facts in keywords.items():
            if keyword in query_lower:
                relevant.extend(facts)
        
        return list(set(relevant))[:2]  # Макс 2 core факта
    
    def _search_user_memories(self, user: str, query: str, top_k: int) -> List[str]:
        """Ищет воспоминания о конкретном юзере"""
        try:
            results = self._collection.query(
                query_texts=[query],
                n_results=top_k,
                where={"user": user}
            )
            
            memories = []
            if results and results['documents'] and results['documents'][0]:
                for i, doc in enumerate(results['documents'][0]):
                    # Увеличиваем счётчик обращений
                    if results['ids'] and results['ids'][0]:
                        self._increment_access(results['ids'][0][i])
                    memories.append(doc)
            
            return memories
            
        except Exception as e:
            print(f"[MEMORY] Search error: {e}")
            return []
    
    def _increment_access(self, mem_id: str):
        """Увеличивает счётчик обращений к памяти"""
        try:
            result = self._collection.get(ids=[mem_id])
            if result and result['metadatas']:
                meta = result['metadatas'][0]
                meta['access_count'] = meta.get('access_count', 0) + 1
                self._collection.update(
                    ids=[mem_id],
                    metadatas=[meta]
                )
        except:
            pass
    
    # ==================== UTILITIES ====================
    
    def get_user_memories(self, user: str, limit: int = 10) -> List[Dict]:
        """Получает все воспоминания о юзере"""
        self._ensure_init()
        
        try:
            results = self._collection.get(
                where={"user": user},
                limit=limit
            )
            
            memories = []
            if results and results['documents']:
                for i, doc in enumerate(results['documents']):
                    meta = results['metadatas'][i] if results['metadatas'] else {}
                    memories.append({
                        "text": doc,
                        "type": meta.get('type', 'general'),
                        "importance": meta.get('importance', 0.5),
                        "topic": meta.get('topic', 'general')
                    })
            
            return memories
            
        except Exception as e:
            print(f"[MEMORY] Get error: {e}")
            return []
    
    def forget_user(self, user: str) -> int:
        """Удаляет все воспоминания о юзере"""
        self._ensure_init()
        
        try:
            results = self._collection.get(where={"user": user})
            if results and results['ids']:
                count = len(results['ids'])
                self._collection.delete(ids=results['ids'])
                print(f"[MEMORY] 🗑️ Forgot {count} memories about {user}")
                return count
            return 0
        except Exception as e:
            print(f"[MEMORY] Forget error: {e}")
            return 0
    
    def get_stats(self) -> Dict:
        """Статистика памяти"""
        self._ensure_init()
        
        try:
            total = self._collection.count()
            return {
                "total_memories": total,
                "max_per_user": MAX_MEMORIES_PER_USER,
                "max_total": MAX_TOTAL_MEMORIES
            }
        except:
            return {"error": "failed to get stats"}
    
    def clear_all(self):
        """Очищает ВСЮ память (осторожно!)"""
        self._ensure_init()
        
        try:
            self._client.delete_collection("milly_memory_v2")
            self._collection = self._client.get_or_create_collection(
                name="milly_memory_v2",
                metadata={"hnsw:space": "cosine"}
            )
            print("[MEMORY] 🗑️ All memories cleared!")
        except Exception as e:
            print(f"[MEMORY] Clear error: {e}")


# ============== ГЛОБАЛЬНЫЙ ЭКЗЕМПЛЯР ==============

_memory_v2 = None

def get_memory() -> MemoryV2:
    """Получить глобальный экземпляр памяти"""
    global _memory_v2
    if _memory_v2 is None:
        _memory_v2 = MemoryV2()
        _memory_v2.init()
    return _memory_v2


# ============== ТЕСТ ==============

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("🧪 ТЕСТ MEMORY V2")
    print("=" * 60)
    
    mem = MemoryV2()
    mem.init()
    
    # Тест explicit
    print("\n📝 Тест EXPLICIT (команды):")
    tests_explicit = [
        ("smvad25", "Милли, запомни мой пароль 12345678"),
        ("smvad25", "запиши: мой любимый цвет - синий"),
        ("e1sen", "не забудь что я программист"),
    ]
    for user, text in tests_explicit:
        result = mem.process_message(user, text)
        print(f"  {'✅' if result else '❌'} {user}: {text[:40]}...")
    
    # Тест implicit
    print("\n🔍 Тест IMPLICIT (авто-детект):")
    tests_implicit = [
        ("smvad25", "Меня зовут Саша, мне 25 лет"),
        ("smvad25", "У меня есть кошка, зовут Барсик"),
        ("smvad25", "Обожаю играть в Dota 2"),
        ("e1sen", "Я из Москвы, работаю программистом"),
    ]
    for user, text in tests_implicit:
        result = mem.process_message(user, text)
        print(f"  {'✅' if result else '❌'} {user}: {text[:40]}...")
    
    # Тест ignore
    print("\n🚫 Тест IGNORE (мусор):")
    tests_ignore = [
        ("random", "привет"),
        ("random", "хахаха"),
        ("random", "ок"),
        ("random", "милли"),
    ]
    for user, text in tests_ignore:
        result = mem.process_message(user, text)
        print(f"  {'❌ saved!' if result else '✅ ignored'} {user}: {text}")
    
    # Тест recall
    print("\n🔎 Тест RECALL:")
    context = mem.recall("smvad25", "Как дела?")
    print(f"  Context for smvad25:\n{context}")
    
    # Статистика
    print("\n📊 Статистика:")
    stats = mem.get_stats()
    print(f"  {stats}")
    
    print("\n" + "=" * 60)
    print("✅ Тест завершён!")
