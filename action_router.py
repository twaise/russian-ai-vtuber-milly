"""
🎯 ACTION ROUTER - Решает ЧТО делать в каждый момент
Как у Neuro-sama: приоритеты, случайные ответы, мысли при тишине
"""
import random
import time
from enum import Enum
from dataclasses import dataclass
from typing import Optional, List, Dict


class ActionType(Enum):
    """Типы действий"""
    RESPOND_PRIORITY = "priority"        # Донат/подписка (100)
    RESPOND_DIRECT = "direct_mention"    # "Милли, ..." (80)
    RESPOND_QUESTION = "question"        # Вопрос к Милли (60)
    RESPOND_RANDOM = "random_chat"       # Случайный ответ (15%)
    IDLE_THOUGHT = "thought"             # Мысль при тишине
    IDLE_CONTINUE = "continue_topic"     # Продолжить тему
    DO_NOTHING = "nothing"               # Ничего


@dataclass
class Action:
    """Действие для выполнения"""
    type: ActionType
    priority: int
    user: str = ""
    text: str = ""
    extra: Dict = None


class ActionRouter:
    """
    Центральный роутер действий.
    Решает: отвечать на чат, говорить мысль, или молчать.
    """
    
    # 🎛️ НАСТРОЙКИ (легко менять!)
    MILLY_TRIGGERS = ['милли', 'мили', 'милый', 'мил', 'milly', 'milli']
    GREETING_TRIGGERS = ['привет', 'хай', 'hello', 'здарова', 'здравствуй', 'прив', 'прыв', 'йо', 'yo']
    QUESTION_TRIGGERS = ['?', 'как', 'что', 'почему', 'зачем', 'когда', 'где', 'кто']
    
    # Шансы ответов
    RANDOM_RESPOND_CHANCE = 0.15  # 15% на случайные сообщения
    THOUGHT_VS_CONTINUE = 1.0    # 100% мысль (продолжение темы отключено)
    
    # Таймауты (в секундах)
    FIRST_THOUGHT_DELAY = 40     # 40 сек тишины до ПЕРВОЙ мысли
    THOUGHT_COOLDOWN = 50        # 50 сек между мыслями
    MIN_MESSAGE_LENGTH = 5       # Минимум символов для случайного ответа
    
    def __init__(self):
        self.last_activity_time = time.time()  # Последнее упоминание/интересное сообщение
        self.last_thought_time = 0             # Время последней мысли (для cooldown)
        self.recent_messages: List[Dict] = []  # Последние N сообщений
        self.max_recent = 10  # Хранить последние 10
        self.is_speaking = False
        
    def add_message(self, user: str, text: str, msg_type: str = "chat"):
        """Добавляет сообщение в историю для анализа"""
        self.recent_messages.append({
            "user": user,
            "text": text,
            "type": msg_type,
            "time": time.time()
        })
        # Держим только последние N
        if len(self.recent_messages) > self.max_recent:
            self.recent_messages.pop(0)
    
    def score_message(self, user: str, text: str) -> int:
        """
        Оценивает сообщение по приоритету.
        Выше score = выше шанс ответа.
        """
        score = 0
        text_lower = text.lower()
        
        # 1. Прямое обращение к Милли (80)
        if any(trigger in text_lower for trigger in self.MILLY_TRIGGERS):
            score += 80
        
        # 2. Вопрос (20)
        if any(q in text_lower for q in self.QUESTION_TRIGGERS):
            score += 20
        
        # 3. Длинное сообщение (10 за каждые 50 символов, макс 30)
        length_bonus = min(len(text) // 50 * 10, 30)
        score += length_bonus
        
        # 4. Восклицательный знак / эмоции (10)
        if '!' in text or any(e in text for e in ['хах', 'лол', 'ахах', ')']):
            score += 10
        
        # 5. Упоминание создателя (15)
        from config import CREATOR_NICKNAME
        if 'fugas' in text_lower or 'фугас' in text_lower or 'создат' in text_lower or CREATOR_NICKNAME.lower() in text_lower:
            score += 15
        
        return score
    
    def should_respond_random(self, text: str) -> bool:
        """Решает, отвечать ли на случайное сообщение"""
        if len(text) < self.MIN_MESSAGE_LENGTH:
            return False
        
        # Базовый шанс 15%
        chance = self.RANDOM_RESPOND_CHANCE
        
        # Увеличиваем шанс для интересных сообщений
        if '?' in text:
            chance += 0.10  # +10% для вопросов
        if len(text) > 50:
            chance += 0.05  # +5% для длинных
        
        return random.random() < chance
    
    def decide(self, msg_data: Optional[Dict] = None) -> Action:
        """
        Главная функция: решает что делать.
        
        Приоритеты:
        1. Прямое обращение к Милли → ВСЕГДА отвечаем
        2. Случайный чат → отвечаем с 15-30% шансом
        3. Тишина 30+ сек → мысль или продолжение темы
        """
        
        # === 1. Есть новое сообщение? ===
        if msg_data:
            user = msg_data.get('user', 'Anonymous')
            text = msg_data.get('text', '')
            force_respond = msg_data.get('force_respond', False)
            
            # Добавляем в историю
            self.add_message(user, text)
            
            text_lower = text.lower()
            
            # 1.1 Прямое обращение, приветствие или force_respond
            is_direct = any(t in text_lower for t in self.MILLY_TRIGGERS) or force_respond
            is_greeting = any(g in text_lower for g in self.GREETING_TRIGGERS)
            if is_direct or is_greeting:
                self.last_activity_time = time.time()
                # 🔥 Очищаем историю чтобы не повторять эту тему
                self.recent_messages.clear()
                return Action(
                    type=ActionType.RESPOND_DIRECT,
                    priority=80,
                    user=user,
                    text=text
                )
            
            # 1.2 Случайный ответ (15% шанс)
            if self.should_respond_random(text):
                self.last_activity_time = time.time()
                return Action(
                    type=ActionType.RESPOND_RANDOM,
                    priority=20,
                    user=user,
                    text=text
                )
            
            # 1.3 Не отвечаем — просто запомнили
            return Action(type=ActionType.DO_NOTHING, priority=0)
        
        # === 2. Нет сообщения — проверяем тишину ===
        time_since_activity = time.time() - self.last_activity_time
        time_since_thought = time.time() - self.last_thought_time
        
        # Условие для мысли:
        # 1. Тишина >= 20 сек (нет упоминаний/интересных сообщений)
        # 2. С последней мысли прошло >= 45 сек (или мыслей не было)
        # 3. Не говорим сейчас
        can_think = (
            time_since_activity >= self.FIRST_THOUGHT_DELAY and
            (self.last_thought_time == 0 or time_since_thought >= self.THOUGHT_COOLDOWN) and
            not self.is_speaking
        )
        
        if can_think:
            self.last_thought_time = time.time()  # Запоминаем время мысли
            
            # 100% мысль (продолжение темы отключено, THOUGHT_VS_CONTINUE = 1.0)
            if random.random() < self.THOUGHT_VS_CONTINUE:
                return Action(type=ActionType.IDLE_THOUGHT, priority=30)
            else:
                # Берём случайное сообщение из истории для продолжения
                topic = self._get_random_topic()
                if topic:
                    # 🔥 Удаляем использованную тему чтобы не повторять!
                    if topic in self.recent_messages:
                        self.recent_messages.remove(topic)
                    return Action(
                        type=ActionType.IDLE_CONTINUE,
                        priority=25,
                        user=topic['user'],
                        text=topic['text']
                    )
                else:
                    return Action(type=ActionType.IDLE_THOUGHT, priority=30)
        
        return Action(type=ActionType.DO_NOTHING, priority=0)
    
    def _get_random_topic(self) -> Optional[Dict]:
        """Возвращает случайное сообщение из истории для продолжения"""
        if not self.recent_messages:
            return None
        
        # Берём случайное из последних
        return random.choice(self.recent_messages)
    
    def mark_speaking(self, is_speaking: bool):
        """Отмечает что AI сейчас говорит"""
        self.is_speaking = is_speaking
    
    def reset_timer(self):
        """Сбрасывает таймер тишины"""
        self.last_activity_time = time.time()


# Глобальный роутер
_router = None

def get_router() -> ActionRouter:
    """Возвращает глобальный роутер"""
    global _router
    if _router is None:
        _router = ActionRouter()
    return _router


# ============== ТЕСТ ==============
if __name__ == "__main__":
    print("=" * 50)
    print("🎯 ТЕСТ ACTION ROUTER")
    print("=" * 50)
    
    router = ActionRouter()
    
    # Тест 1: Прямое обращение
    action = router.decide({"user": "test", "text": "Милли, привет!"})
    print(f"\n1. 'Милли, привет!' → {action.type.value} (priority: {action.priority})")
    assert action.type == ActionType.RESPOND_DIRECT
    
    # Тест 2: Обычное сообщение (может быть random или nothing)
    responses = []
    for _ in range(20):
        action = router.decide({"user": "test", "text": "Как дела у всех сегодня на стриме?"})
        responses.append(action.type)
    
    random_count = responses.count(ActionType.RESPOND_RANDOM)
    print(f"\n2. Обычное сообщение (20 попыток): {random_count} random, {20-random_count} nothing")
    print(f"   (~15% ожидаем ≈ 3 random)")
    
    # Тест 3: Тишина
    router.last_activity_time = time.time() - 35  # 35 сек назад
    action = router.decide(None)
    print(f"\n3. Тишина 35 сек → {action.type.value}")
    assert action.type in [ActionType.IDLE_THOUGHT, ActionType.IDLE_CONTINUE]
    
    print("\n✅ Тесты пройдены!")
