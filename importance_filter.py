# -*- coding: utf-8 -*-
"""
🔍 IMPORTANCE FILTER - LLM фильтр важности
Решает ЧТО запоминать, а что игнорировать

Best practices 2025-2026:
- LLM-based importance scoring
- Rule-based pre-filtering (fast)
- Async processing (не блокирует)
"""
import re
from typing import Tuple, Optional
from dataclasses import dataclass

# ================= ТИПЫ ПАМЯТИ =================
@dataclass
class MemoryCandidate:
    """Кандидат на запоминание"""
    text: str
    user: str
    memory_type: str = "general"
    importance: float = 0.5
    topic: str = "общее"
    should_remember: bool = False


# ================= ПРАВИЛА (быстрая фильтрация) =================

# Минимальная длина для запоминания
MIN_LENGTH = 15

# Стоп-слова (игнорируем)
IGNORE_PATTERNS = [
    r'^привет+\s*$',
    r'^хай+\s*$',
    r'^прив+\s*$',
    r'^ку+\s*$',
    r'^хаха+\s*$',
    r'^лол+\s*$',
    r'^кек+\s*$',
    r'^\++\s*$',
    r'^-+\s*$',
    r'^\.+\s*$',
    r'^\?\?+\s*$',
    r'^ааа+\s*$',
    r'^эмоут\s*$',
    r'^emote\s*$',
]

# Ключевые слова для высокой важности
HIGH_IMPORTANCE_KEYWORDS = [
    # Личная информация
    'меня зовут', 'мне .* лет', 'я из ', 'живу в ', 'работаю ', 
    'учусь ', 'моя профессия', 'я программист', 'я студент',
    
    # Увлечения
    'люблю ', 'нравится ', 'обожаю ', 'мое хобби', 'увлекаюсь',
    'играю в ', 'смотрю ', 'читаю ', 'слушаю ',
    
    # Обещания
    'завтра ', 'на следующей неделе', 'обещаю', 'давай потом',
    'напомни', 'не забудь', 'запомни',
    
    # Важные события
    'день рождения', 'годовщина', 'свадьба', 'переехал',
    'новая работа', 'закончил ', 'начал ',
    
    # Эмоции
    'грустно', 'плохо себя чувствую', 'рад', 'счастлив',
]

# Ключевые слова для среднего уровня
MEDIUM_IMPORTANCE_KEYWORDS = [
    'сегодня', 'вчера', 'на работе', 'в школе', 'в универе',
    'мой друг', 'моя девушка', 'мой парень', 'родители',
    'кошка', 'собака', 'питомец',
]


class ImportanceFilter:
    """
    Фильтр важности для определения что запоминать.
    Использует правила + опционально LLM.
    """
    
    def __init__(self, use_llm: bool = False, llm_model=None, tokenizer=None):
        """
        Args:
            use_llm: Использовать LLM для оценки (медленнее, но точнее)
            llm_model: Модель для LLM оценки
            tokenizer: Токенизатор для LLM
        """
        self.use_llm = use_llm
        self.model = llm_model
        self.tokenizer = tokenizer
        
        # Компилируем регулярки
        self._ignore_patterns = [re.compile(p, re.IGNORECASE) for p in IGNORE_PATTERNS]
        self._high_patterns = [re.compile(p, re.IGNORECASE) for p in HIGH_IMPORTANCE_KEYWORDS]
        self._medium_patterns = [re.compile(p, re.IGNORECASE) for p in MEDIUM_IMPORTANCE_KEYWORDS]
    
    def _quick_filter(self, text: str) -> Tuple[bool, float]:
        """
        Быстрая фильтрация по правилам.
        Returns: (should_continue, base_importance)
        """
        # Слишком короткое
        if len(text) < MIN_LENGTH:
            return False, 0.0
        
        # Проверяем стоп-паттерны
        text_lower = text.lower().strip()
        for pattern in self._ignore_patterns:
            if pattern.match(text_lower):
                return False, 0.0
        
        return True, 0.3  # Базовая важность
    
    def _rule_based_importance(self, text: str) -> Tuple[float, str, str]:
        """
        Определение важности по правилам.
        Returns: (importance, memory_type, topic)
        """
        importance = 0.3
        memory_type = "general"
        topic = "общее"
        
        text_lower = text.lower()
        
        # Проверяем высокую важность
        for pattern in self._high_patterns:
            if pattern.search(text_lower):
                importance = max(importance, 0.8)
                
                # Определяем тип
                if any(kw in text_lower for kw in ['меня зовут', 'мне ', 'я из', 'живу', 'работаю']):
                    memory_type = "fact"
                    topic = "личное"
                elif any(kw in text_lower for kw in ['люблю', 'нравится', 'обожаю', 'хобби']):
                    memory_type = "fact"
                    topic = "увлечения"
                elif any(kw in text_lower for kw in ['завтра', 'неделе', 'обещаю', 'напомни', 'запомни']):
                    memory_type = "promise"
                    topic = "обещания"
                elif any(kw in text_lower for kw in ['день рождения', 'годовщина', 'переехал']):
                    memory_type = "event"
                    topic = "события"
                
                break
        
        # Проверяем среднюю важность
        if importance < 0.5:
            for pattern in self._medium_patterns:
                if pattern.search(text_lower):
                    importance = max(importance, 0.5)
                    memory_type = "context"
                    break
        
        return importance, memory_type, topic
    
    def _llm_evaluate(self, text: str, user: str) -> Tuple[float, str, str]:
        """
        LLM оценка важности (опционально).
        Более точная но медленнее.
        """
        if not self.use_llm or self.model is None:
            return 0.5, "general", "общее"
        
        # TODO: Реализовать LLM оценку
        # Пока возвращаем rule-based
        return self._rule_based_importance(text)
    
    def evaluate(self, text: str, user: str) -> MemoryCandidate:
        """
        Оценить сообщение на важность.
        
        Args:
            text: Текст сообщения
            user: Имя пользователя
            
        Returns:
            MemoryCandidate с результатами оценки
        """
        candidate = MemoryCandidate(text=text, user=user)
        
        # 1. Быстрая фильтрация
        should_continue, base_importance = self._quick_filter(text)
        if not should_continue:
            candidate.should_remember = False
            candidate.importance = 0.0
            return candidate
        
        # 2. Rule-based оценка
        importance, memory_type, topic = self._rule_based_importance(text)
        
        # 3. LLM оценка (если включена)
        if self.use_llm and importance < 0.7:
            llm_importance, llm_type, llm_topic = self._llm_evaluate(text, user)
            # Комбинируем
            importance = max(importance, llm_importance)
            if llm_importance > importance:
                memory_type = llm_type
                topic = llm_topic
        
        # 4. Заполняем кандидата
        candidate.importance = importance
        candidate.memory_type = memory_type
        candidate.topic = topic
        candidate.should_remember = importance >= 0.4  # Порог запоминания
        
        return candidate


# Глобальный фильтр
_importance_filter = None

def get_importance_filter(use_llm: bool = False) -> ImportanceFilter:
    """Получить глобальный фильтр"""
    global _importance_filter
    if _importance_filter is None:
        _importance_filter = ImportanceFilter(use_llm=use_llm)
    return _importance_filter


# ================= ТЕСТ =================
if __name__ == "__main__":
    print("🧪 Тест Importance Filter")
    print("=" * 50)
    
    filter = get_importance_filter()
    
    # Тестовые сообщения
    tests = [
        ("smvad25", "привет"),  # Должно игнорироваться
        ("smvad25", "хахаха"),  # Должно игнорироваться
        ("smvad25", "Я программист из Москвы, работаю в IT"),  # Высокая важность
        ("smvad25", "Люблю играть в Dota 2 и смотреть аниме"),  # Высокая важность
        ("smvad25", "Завтра покажу свой проект"),  # Обещание
        ("smvad25", "У меня день рождения через неделю"),  # Событие
        ("smvad25", "Сегодня на работе было скучно"),  # Средняя
        ("e1sendrache_", "Первый раз на стриме, интересно тут"),  # Средняя
    ]
    
    for user, text in tests:
        result = filter.evaluate(text, user)
        status = "✅ ЗАПОМНИТЬ" if result.should_remember else "❌ Игнорировать"
        print(f"\n{status}")
        print(f"  User: {user}")
        print(f"  Text: {text[:50]}...")
        print(f"  Importance: {result.importance:.2f}")
        print(f"  Type: {result.memory_type}")
        print(f"  Topic: {result.topic}")
    
    print("\n" + "=" * 50)
    print("✅ Тест завершён!")
