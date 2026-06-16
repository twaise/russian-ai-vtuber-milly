# -*- coding: utf-8 -*-
"""
🎮 ТАМАГОЧИ МИНИ-ИГРА v2.1
УЛУЧШЕННЫЙ БАЛАНС:
- Медленное падение (2% в минуту)
- Увеличенные награды
- Детектор повторов
- Контекст настроения
"""
import json
import time
import threading
import os
from collections import deque

# Файл состояния для HTML виджета
STATE_FILE = "tamagotchi_state.json"

# Глобальное состояние игры
game_state = {
    "active": False,
    "player": None,
    "mood": 50,  # 0-100
    "last_message_time": 0,
    "win": False,
    "lose": False,
    "message_history": [],  # Последние сообщения для повторов
    "boredom": 0,  # Скука от повторов (0-100)
    "trust": 50,  # Доверие (влияет на эффект комплиментов)
}

# Callback для озвучки
tts_callback = None
priority_callback = None

# История для детекта повторов
message_history = deque(maxlen=10)


def save_state():
    """Сохраняет состояние для HTML виджета"""
    state_to_save = {
        "active": game_state["active"],
        "player": game_state["player"],
        "mood": game_state["mood"],
        "win": game_state["win"],
        "lose": game_state["lose"],
        "boredom": game_state.get("boredom", 0),
        "trust": game_state.get("trust", 50),
    }
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state_to_save, f, ensure_ascii=False)


def start_game(player_nick: str):
    """Запускает игру с выбранным игроком"""
    global game_state, message_history
    
    message_history.clear()
    
    game_state = {
        "active": True,
        "player": player_nick,
        "mood": 50,
        "last_message_time": time.time(),
        "win": False,
        "lose": False,
        "boredom": 0,
        "trust": 50,
        "compliment_streak": 0,  # Счётчик комплиментов подряд
        "last_compliment_time": 0,  # Для кулдауна
        "last_love_time": 0,  # Кулдаун на "люблю"
    }
    save_state()
    
    # Запускаем таймер падения настроения
    threading.Thread(target=_decay_loop, daemon=True).start()
    
    print(f"🎮 ТАМАГОЧИ v2: Игра началась! Игрок: {player_nick}")
    return f"Хм, {player_nick}... Ну давай, попробуй поднять мне настроение. Посмотрим на что ты способен!"


def stop_game():
    """Останавливает игру"""
    global game_state
    game_state["active"] = False
    save_state()
    print("🎮 ТАМАГОЧИ: Игра остановлена")


def is_game_active():
    return game_state["active"]


def get_current_player():
    return game_state["player"]


def get_mood():
    return game_state["mood"]


def _decay_loop():
    """
    Фоновый цикл — настроение падает ОЧЕНЬ МЕДЛЕННО
    2% в минуту = ~0.33% каждые 10 секунд
    """
    while game_state["active"]:
        time.sleep(10)  # Проверка каждые 10 секунд
        
        if not game_state["active"]:
            break
        
        time_since_msg = time.time() - game_state["last_message_time"]
        
        # 🔥 Падение 2% в минуту, только если молчит > 30 сек
        if time_since_msg > 30:  # Было 20
            decay = 0.33  # 🔥 Было 0.67 (~2% вместо 4%)
            
            # Если долго молчит — падает чуть быстрее
            if time_since_msg > 90:  # Было 60
                decay = 0.5  # Было 1.0
            if time_since_msg > 180:  # Было 120
                decay = 0.8  # Было 1.5
            
            game_state["mood"] = max(0, game_state["mood"] - decay)
            
            # Доверие тоже немного падает
            if game_state["trust"] > 20:
                game_state["trust"] = max(20, game_state["trust"] - 0.5)
            
            save_state()
            
            # Проверка проигрыша
            if game_state["mood"] <= 0:
                _trigger_lose()
                break


def process_message(user: str, message: str) -> tuple:
    """
    Обрабатывает сообщение в режиме игры.
    Возвращает (should_respond, mood_change, special_event)
    """
    global message_history
    
    if not game_state["active"]:
        return True, 0, None
    
    # Только активный игрок влияет на игру
    if user.lower() != game_state["player"].lower():
        return True, 0, None  # Отвечаем всем, но только игрок влияет
    
    # Обновляем время последнего сообщения
    game_state["last_message_time"] = time.time()
    
    # 🔥 АНАЛИЗ С УЧЁТОМ КОНТЕКСТА
    mood_change, details = _analyze_message_smart(message)
    
    # Применяем изменение
    old_mood = game_state["mood"]
    game_state["mood"] = max(0, min(100, game_state["mood"] + mood_change))
    save_state()
    
    # Детальный лог
    if details:
        print(f"   📊 {details}")
    
    # Проверка победы/проигрыша
    if game_state["mood"] >= 100:
        return True, mood_change, "win"
    elif game_state["mood"] <= 0:
        return True, mood_change, "lose"
    
    return True, mood_change, None


def _analyze_message_smart(message: str) -> tuple:
    """
    УМНЫЙ анализ сообщения с учётом:
    - Текущего настроения
    - Повторов
    - Доверия
    - Контекста
    
    Возвращает (change, details_string)
    """
    global message_history
    
    msg = message.lower().strip()
    change = 0
    details = []
    
    current_mood = game_state["mood"]
    trust = game_state.get("trust", 50)
    boredom = game_state.get("boredom", 0)
    
    # ========== ПРОВЕРКА НА ПОВТОРЫ ==========
    is_repeat = False
    repeat_count = 0
    
    for prev_msg in message_history:
        # Проверяем на похожесть (одинаковые или очень похожие)
        if msg == prev_msg or _similarity(msg, prev_msg) > 0.7:
            repeat_count += 1
            is_repeat = True
    
    message_history.append(msg)
    
    if is_repeat:
        game_state["boredom"] = min(100, boredom + 15)
        details.append(f"Повтор! Скука +15")
    else:
        # Скука уменьшается при разнообразии
        game_state["boredom"] = max(0, boredom - 5)
    
    # ========== БАЗОВЫЙ АНАЛИЗ СЛОВ ==========
    
    # ❤️ СИЛЬНЫЕ КОМПЛИМЕНТЫ / ПРИЗНАНИЯ
    love_words = ["люблю тебя", "обожаю тебя", "ты моя любовь", "влюблён в тебя"]
    strong_compliments = ["ты лучшая", "ты прекрасна", "ты красивая", "ты милая", "ты классная"]
    
    # 💚 ОБЫЧНЫЕ ПОЗИТИВНЫЕ
    positive = ["молодец", "умница", "круто", "классно", "отлично", "спасибо", "хорошо", "😊", "👍", "❤️"]
    
    # 👋 ПРИВЕТСТВИЯ
    greetings = ["привет", "здравствуй", "хай", "приветик", "добрый день", "добрый вечер"]
    
    # ❓ ВОПРОСЫ / ВНИМАНИЕ
    questions = ["как дела", "как ты", "что делаешь", "расскажи", "почему"]
    
    # 😠 НЕГАТИВНЫЕ
    negative = ["плохо", "скучно", "надоело", "отстой", "фу", "пока", "уходи", "замолчи"]
    
    # 🔥 ОСКОРБЛЕНИЯ
    insults = ["тупая", "глупая", "дура", "идиотка", "ненавижу", "умри"]
    
    # ========== ЗАЩИТА ОТ СПАМА ==========
    compliment_streak = game_state.get("compliment_streak", 0)
    last_love_time = game_state.get("last_love_time", 0)
    now = time.time()
    
    has_compliment = False
    has_love = False
    
    # ========== РАСЧЁТ С КОНТЕКСТОМ ==========
    
    # 1. Признания в любви (с кулдауном 30 сек!)
    for word in love_words:
        if word in msg:
            has_love = True
            has_compliment = True
            
            # Кулдаун 30 секунд на "люблю"
            if now - last_love_time < 30:
                change -= 3
                details.append("Слишком часто! (-30 сек)")
                continue
            
            game_state["last_love_time"] = now
            
            # Эффект зависит от настроения и доверия!
            if current_mood < 30:
                change -= 5
                details.append("Не верю! (плохое настроение)")
                game_state["trust"] = max(10, trust - 10)
            elif current_mood < 50:
                change += 5
                details.append("Хм, ну ладно...")
            elif trust > 60:
                change += 20  # Было 15
                game_state["trust"] = min(100, trust + 5)
                details.append("Ты правда так думаешь? ❤️")
            else:
                change += 12  # Было 8
                details.append("Может быть...")
    
    # 2. Сильные комплименты
    for word in strong_compliments:
        if word in msg:
            has_compliment = True
            if is_repeat:
                change += 2
                details.append("Опять повторяешь...")
            elif current_mood < 30:
                change += 2
                details.append("Не льсти мне.")
            else:
                effectiveness = (trust / 100) * 15  # Было 10
                change += int(effectiveness)
                details.append(f"Комплимент [{int(effectiveness)}]")
    
    # 3. Обычные позитивные
    for word in positive:
        if word in msg:
            if is_repeat:
                change += 3  # 🔥 Было 2
            else:
                change += 8  # 🔥 Было 6
    
    # 4. Приветствия 
    for word in greetings:
        if word in msg:
            change += 6  # 🔥 Было 4
    
    # 5. Вопросы = внимание
    for q in questions:
        if q in msg:
            change += 7  # 🔥 Было 5
            game_state["trust"] = min(100, trust + 3)  # 🔥 Было 2
            details.append("Интересуешься мной!")
    
    # 6. Негативные
    for word in negative:
        if word in msg:
            change -= 8
            game_state["trust"] = max(10, trust - 5)
    
    # 7. Оскорбления
    for word in insults:
        if word in msg:
            change -= 20
            game_state["trust"] = max(0, trust - 15)
            details.append("Это больно...")
    
    # ========== МОДИФИКАТОРЫ ==========
    
    # Длинные сообщения = внимание
    if len(message) > 100:
        change += 3
        details.append("Длинное сообщение!")
    elif len(message) > 50:
        change += 2
    
    # Скука снижает эффект позитива
    if game_state["boredom"] > 50 and change > 0:
        change = int(change * 0.5)
        details.append("Скучно... (эффект -50%)")
    
    # ========== ЗАЩИТА ОТ СПАМА КОМПЛИМЕНТОВ ==========
    if has_compliment:
        game_state["compliment_streak"] = compliment_streak + 1
        
        # 3+ комплимента подряд = скептицизм
        if game_state["compliment_streak"] >= 3:
            penalty = (game_state["compliment_streak"] - 2) * 3
            change = max(1, change - penalty)
            details.append(f"Слишком льстишь! (-{penalty})")
    else:
        # Сброс счётчика если не комплимент
        game_state["compliment_streak"] = 0
    
    # Если ничего не нашли — минимальный плюс за общение
    if change == 0:
        change = 1
        details.append("Обычное общение")
    
    return change, " | ".join(details) if details else None


def _similarity(s1: str, s2: str) -> float:
    """Простая проверка схожести строк"""
    if s1 == s2:
        return 1.0
    
    # Проверяем общие слова
    words1 = set(s1.split())
    words2 = set(s2.split())
    
    if not words1 or not words2:
        return 0.0
    
    common = len(words1 & words2)
    total = len(words1 | words2)
    
    return common / total if total > 0 else 0.0


def _trigger_lose():
    """Проигрыш — настроение упало до 0"""
    global game_state
    game_state["lose"] = True
    game_state["active"] = False
    save_state()
    
    player = game_state["player"]
    print(f"💔 ТАМАГОЧИ: {player} проиграл!")
    
    if priority_callback:
        priority_callback({
            "type": "tamagotchi_lose",
            "nickname": player,
            "phrase": f"Всё! Хватит! {player}, ты меня окончательно достал! Ненавижу тебя! Уходи!"
        })


def trigger_win():
    """Победа — настроение достигло 100%"""
    global game_state
    game_state["win"] = True
    game_state["active"] = False
    save_state()
    
    player = game_state["player"]
    print(f"🎉 ТАМАГОЧИ: {player} победил!")
    
    if priority_callback:
        priority_callback({
            "type": "tamagotchi_win",
            "nickname": player,
            "phrase": f"{player}! Ты победил! Ты сделал меня такой счастливой! Я тебя люблю, {player}!"
        })


def set_callbacks(tts_cb=None, priority_cb=None):
    """Устанавливает callbacks"""
    global tts_callback, priority_callback
    tts_callback = tts_cb
    priority_callback = priority_cb


# ========== КОНСОЛЬНЫЕ КОМАНДЫ ==========
def cmd_start_tamagotchi(player_nick: str):
    """Консольная команда старта"""
    return start_game(player_nick)

def cmd_stop_tamagotchi():
    """Консольная команда остановки"""
    stop_game()
    return "Игра остановлена!"

def cmd_status():
    """Статус игры"""
    if not game_state["active"]:
        return "Игра не активна"
    return f"Игрок: {game_state['player']} | Настроение: {game_state['mood']}% | Доверие: {game_state.get('trust', 50)}%"
