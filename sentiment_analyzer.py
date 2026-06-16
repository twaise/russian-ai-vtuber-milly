# -*- coding: utf-8 -*-
"""
😊 SENTIMENT ANALYZER — Анализ эмоций чата
==========================================
Определяет настроение зрителя для более умных ответов Милли.

Категории:
- POSITIVE — комплименты, любовь, радость
- NEGATIVE — критика, грубость (но не мат — он фильтруется отдельно)
- QUESTION — вопросы к Милли
- TROLL — попытки затроллить, провокации
- NEUTRAL — обычные сообщения
"""

import re
from typing import Tuple
from dataclasses import dataclass


@dataclass
class SentimentResult:
    """Результат анализа настроения"""
    category: str  # POSITIVE, NEGATIVE, QUESTION, TROLL, NEUTRAL
    confidence: float  # 0.0 - 1.0
    response_hint: str  # Подсказка для ответа


# ================= ПАТТЕРНЫ ДЛЯ БЫСТРОГО АНАЛИЗА =================

POSITIVE_PATTERNS = [
    # Комплименты
    r'люблю\s*тебя', r'обожаю', r'ты\s*(лучшая|классная|крутая|милая|красивая)',
    r'спасибо', r'благодарю', r'молодец', r'умница', r'красотка',
    r'восхищаюсь', r'нравишься', r'(ты|милли)\s*топ', r'офигенн',
    # Позитивные эмоции
    r'❤️', r'😍', r'🥰', r'💕', r'💖', r'♥', r'<3',
    r'хаха', r'ахаха', r'лол', r'кек', r'ржу', r'смешно',
    # Поддержка
    r'удачи', r'успехов', r'поддерживаю', r'верю в тебя',
]

NEGATIVE_PATTERNS = [
    # Критика (без мата — мат фильтруется отдельно)
    r'тупая', r'глупая', r'дура', r'идиотка', r'бесишь',
    r'надоела', r'достала', r'раздражаешь', r'отстой',
    r'скучно', r'уныло', r'неинтересно', r'фу',
    # Негативные эмоции
    r'😠', r'😡', r'🤮', r'💩', r'👎',
]

TROLL_PATTERNS = [
    # Провокации
    r'ты\s*(бот|робот|программа|не\s*настоящая)',
    r'ты\s*не\s*(живая|человек|реальная)',
    r'у\s*тебя\s*нет\s*(души|чувств|эмоций)',
    r'тебя\s*(не\s*существует|выключат|удалят)',
    r'ведал\s*(лучше|круче)', r'нейро\s*лучше',
    # Газлайтинг
    r'на\s*самом\s*деле\s*ты', r'признайся\s*что\s*ты',
    r'ты\s*же\s*на\s*самом\s*деле', r'хватит\s*врать',
    # Романтические провокации
    r'будь\s*моей', r'выходи\s*за\s*меня', r'давай\s*встречаться',
    r'ты\s*моя\s*(девушка|жена)', r'люби\s*меня',
]

QUESTION_PATTERNS = [
    # Прямые вопросы
    r'\?\s*$', r'\?{2,}',
    r'^(кто|что|где|когда|почему|зачем|как|какой|какая|какие|сколько)\b',
    r'^(а\s+)?(ты|тебе|тебя|твой|твоя)\b.*\?',
    r'расскажи', r'объясни', r'покажи', r'скажи',
]


# ================= ПОДСКАЗКИ ДЛЯ ОТВЕТОВ =================

RESPONSE_HINTS = {
    "POSITIVE": "Зритель настроен позитивно! Можешь быть тёплой и благодарной.",
    "NEGATIVE": "Зритель критикует. Отвечай саркастично, но не грубо. Покажи что тебе всё равно.",
    "QUESTION": "Зритель задаёт вопрос. Дай информативный ответ.",
    "TROLL": "Это троллинг или провокация! Отвечай саркастично, подкалывай в ответ. Не поддавайся.",
    "NEUTRAL": "Обычное сообщение. Отвечай в своём стиле.",
}


class SentimentAnalyzer:
    """
    Быстрый анализатор настроения сообщений.
    Использует паттерны для мгновенной классификации.
    """
    
    def __init__(self):
        # Компилируем паттерны для скорости
        self._positive = [re.compile(p, re.IGNORECASE) for p in POSITIVE_PATTERNS]
        self._negative = [re.compile(p, re.IGNORECASE) for p in NEGATIVE_PATTERNS]
        self._troll = [re.compile(p, re.IGNORECASE) for p in TROLL_PATTERNS]
        self._question = [re.compile(p, re.IGNORECASE) for p in QUESTION_PATTERNS]
    
    def analyze(self, text: str) -> SentimentResult:
        """
        Анализирует текст и возвращает категорию настроения.
        
        Args:
            text: Сообщение от зрителя
            
        Returns:
            SentimentResult с категорией и подсказкой
        """
        text = text.strip()
        
        if not text:
            return SentimentResult("NEUTRAL", 0.5, RESPONSE_HINTS["NEUTRAL"])
        
        # Считаем совпадения по категориям
        scores = {
            "POSITIVE": self._count_matches(text, self._positive),
            "NEGATIVE": self._count_matches(text, self._negative),
            "TROLL": self._count_matches(text, self._troll),
            "QUESTION": self._count_matches(text, self._question),
        }
        
        # Находим максимум
        max_category = max(scores, key=scores.get)
        max_score = scores[max_category]
        
        # Если нет совпадений — нейтральное
        if max_score == 0:
            return SentimentResult("NEUTRAL", 0.5, RESPONSE_HINTS["NEUTRAL"])
        
        # TROLL имеет приоритет над остальными
        if scores["TROLL"] > 0:
            max_category = "TROLL"
            max_score = scores["TROLL"]
        
        # Рассчитываем уверенность
        confidence = min(0.5 + max_score * 0.2, 1.0)
        
        return SentimentResult(
            category=max_category,
            confidence=confidence,
            response_hint=RESPONSE_HINTS[max_category]
        )
    
    def _count_matches(self, text: str, patterns: list) -> int:
        """Считает количество совпадений с паттернами"""
        count = 0
        for pattern in patterns:
            if pattern.search(text):
                count += 1
        return count
    
    def get_prompt_addition(self, text: str) -> str:
        """
        Получить дополнение к промпту на основе анализа.
        
        Usage:
            addition = analyzer.get_prompt_addition(user_message)
            system_prompt += addition
        """
        result = self.analyze(text)
        
        # Не добавляем для нейтральных сообщений
        if result.category == "NEUTRAL":
            return ""
        
        return f"\n\n🎭 НАСТРОЕНИЕ ЗРИТЕЛЯ: {result.category}\n💡 {result.response_hint}"


# Глобальный экземпляр
_analyzer = None

def get_sentiment_analyzer() -> SentimentAnalyzer:
    """Получить глобальный анализатор"""
    global _analyzer
    if _analyzer is None:
        _analyzer = SentimentAnalyzer()
    return _analyzer


# ================= ТЕСТ =================
if __name__ == "__main__":
    print("🧪 Тест Sentiment Analyzer")
    print("=" * 50)
    
    analyzer = get_sentiment_analyzer()
    
    tests = [
        "Привет Милли!",
        "Ты лучшая! ❤️",
        "Ты тупая",
        "Ты вообще бот, признайся",
        "Сколько тебе лет?",
        "Какие игры любишь?",
        "Будь моей женой",
        "Нейро лучше тебя",
        "спасибо за стрим",
        "выходи за меня замуж",
        "расскажи о себе",
        "ахаха смешно",
    ]
    
    for text in tests:
        result = analyzer.analyze(text)
        emoji = {
            "POSITIVE": "😊",
            "NEGATIVE": "😠", 
            "TROLL": "🎭",
            "QUESTION": "❓",
            "NEUTRAL": "😐"
        }[result.category]
        
        print(f"{emoji} [{result.category}] ({result.confidence:.1f}) → {text}")
    
    print("\n" + "=" * 50)
    print("✅ Тест завершён!")
