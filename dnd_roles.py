# -*- coding: utf-8 -*-
"""
🎲 ДнД Система ролей для зрителей
=================================
Зрители пишут !роль [класс] - [описание]
Стример одобряет или отклоняет
"""

import json
import os
from datetime import datetime

ROLES_FILE = "dnd_roles.json"
PENDING_FILE = "dnd_pending.json"

# Базовые классы ДнД (для подсказок)
DND_CLASSES = ["рыцарь", "маг", "клерик", "вор", "бард", "варвар", "лучник", "друид", "паладин", "монах"]


def load_json(filepath):
    """Загружает JSON файл"""
    if os.path.exists(filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def save_json(filepath, data):
    """Сохраняет JSON файл"""
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ==================== РОЛИ ====================

def get_role(username: str) -> dict | None:
    """Получает роль зрителя"""
    roles = load_json(ROLES_FILE)
    return roles.get(username.lower())


def set_role(username: str, role_class: str, description: str):
    """Устанавливает роль зрителю (после одобрения)"""
    roles = load_json(ROLES_FILE)
    roles[username.lower()] = {
        "class": role_class,
        "description": description,
        "approved_at": datetime.now().isoformat()
    }
    save_json(ROLES_FILE, roles)


def remove_role(username: str):
    """Удаляет роль зрителя"""
    roles = load_json(ROLES_FILE)
    if username.lower() in roles:
        del roles[username.lower()]
        save_json(ROLES_FILE, roles)
        return True
    return False


def get_all_roles() -> dict:
    """Возвращает все одобренные роли"""
    return load_json(ROLES_FILE)


def clear_all_roles():
    """Очищает все роли (новая сессия)"""
    save_json(ROLES_FILE, {})
    save_json(PENDING_FILE, {})


# ==================== ОЖИДАЮЩИЕ ОДОБРЕНИЯ ====================

def add_pending(username: str, role_class: str, description: str):
    """Добавляет роль в ожидание одобрения"""
    pending = load_json(PENDING_FILE)
    pending[username.lower()] = {
        "class": role_class,
        "description": description,
        "requested_at": datetime.now().isoformat()
    }
    save_json(PENDING_FILE, pending)


def get_pending() -> dict:
    """Возвращает все ожидающие роли"""
    return load_json(PENDING_FILE)


def approve_pending(username: str) -> bool:
    """Одобряет ожидающую роль"""
    pending = load_json(PENDING_FILE)
    username_lower = username.lower()
    
    if username_lower in pending:
        role_data = pending[username_lower]
        set_role(username, role_data["class"], role_data["description"])
        del pending[username_lower]
        save_json(PENDING_FILE, pending)
        return True
    return False


def reject_pending(username: str) -> bool:
    """Отклоняет ожидающую роль"""
    pending = load_json(PENDING_FILE)
    if username.lower() in pending:
        del pending[username.lower()]
        save_json(PENDING_FILE, pending)
        return True
    return False


# ==================== ПАРСИНГ КОМАНДЫ ====================

def parse_role_command(message: str) -> tuple[str, str] | None:
    """
    Парсит команду !роль
    Формат: !роль рыцарь - друг Милли
    Возвращает: (класс, описание) или None
    """
    msg = message.strip()
    
    # Проверяем начало команды
    prefixes = ["!роль ", "!role ", "!класс "]
    for prefix in prefixes:
        if msg.lower().startswith(prefix):
            msg = msg[len(prefix):]
            break
    else:
        return None
    
    # Разделяем на класс и описание
    if " - " in msg:
        parts = msg.split(" - ", 1)
        role_class = parts[0].strip().lower()
        description = parts[1].strip()
    elif "-" in msg:
        parts = msg.split("-", 1)
        role_class = parts[0].strip().lower()
        description = parts[1].strip()
    else:
        # Только класс, без описания
        role_class = msg.strip().lower()
        description = ""
    
    if not role_class:
        return None
    
    return (role_class, description)


# ==================== ПРОМПТ ДЛЯ МИЛЛИ ====================

def get_viewer_context(username: str) -> str:
    """
    Генерирует мини-промпт для зрителя.
    Добавляется к основному промпту когда зритель пишет.
    """
    role = get_role(username)
    
    if role:
        role_class = role["class"]
        description = role["description"]
        
        if description:
            return f"\n[ЗРИТЕЛЬ: {username} — {role_class} ({description})]"
        else:
            return f"\n[ЗРИТЕЛЬ: {username} — {role_class}]"
    
    return f"\n[ЗРИТЕЛЬ: {username} — простолюдин без роли]"


# ==================== КОНСОЛЬНЫЕ КОМАНДЫ ====================

def handle_console_command(command: str) -> str:
    """Обрабатывает команды из консоли стримера"""
    cmd = command.strip().lower()
    
    # Показать ожидающие
    if cmd in ["pending", "ожидание", "п"]:
        pending = get_pending()
        if not pending:
            return "📭 Нет ожидающих ролей"
        
        result = "📋 ОЖИДАЮТ ОДОБРЕНИЯ:\n"
        for username, data in pending.items():
            result += f"  • {username}: {data['class']}"
            if data['description']:
                result += f" - {data['description']}"
            result += "\n"
        return result
    
    # Одобрить
    if cmd.startswith("y ") or cmd.startswith("да "):
        username = cmd.split(" ", 1)[1]
        if approve_pending(username):
            role = get_role(username)
            return f"✅ Одобрено! {username} теперь {role['class']}"
        return f"❌ Не найдено в ожидании: {username}"
    
    # Отклонить
    if cmd.startswith("n ") or cmd.startswith("нет "):
        username = cmd.split(" ", 1)[1]
        if reject_pending(username):
            return f"❌ Отклонено: {username}"
        return f"❌ Не найдено в ожидании: {username}"
    
    # Показать все роли
    if cmd in ["roles", "роли", "р"]:
        roles = get_all_roles()
        if not roles:
            return "📭 Нет активных ролей"
        
        result = "🎲 АКТИВНЫЕ РОЛИ:\n"
        for username, data in roles.items():
            result += f"  • {username}: {data['class']}"
            if data['description']:
                result += f" - {data['description']}"
            result += "\n"
        return result
    
    # Очистить все
    if cmd in ["clear", "очистить"]:
        clear_all_roles()
        return "🔄 Все роли очищены!"
    
    return None  # Не команда


# ==================== ТЕСТ ====================

if __name__ == "__main__":
    print("=== Тест ДнД ролей ===\n")
    
    # Очистка
    clear_all_roles()
    
    # Тест парсинга
    tests = [
        "!роль рыцарь - друг Милли",
        "!роль маг",
        "!role вор - украл сердце Милли",
        "!класс бард - поёт песни",
    ]
    
    for test in tests:
        result = parse_role_command(test)
        print(f"'{test}' → {result}")
    
    print("\n--- Добавляем роли ---")
    add_pending("User1", "рыцарь", "лучший друг Милли")
    add_pending("User2", "маг", "конкурент")
    
    print(handle_console_command("pending"))
    
    print("\n--- Одобряем User1 ---")
    print(handle_console_command("y User1"))
    print(handle_console_command("n User2"))
    
    print("\n--- Финальные роли ---")
    print(handle_console_command("roles"))
    
    print("\n--- Контекст для промпта ---")
    print(get_viewer_context("User1"))
    print(get_viewer_context("RandomViewer"))
