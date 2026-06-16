# -*- coding: utf-8 -*-
"""
🎙️ Динамический кэш аудио имён
==============================
1. Читает nicknames.json (обновляет на лету)
2. Для кастомных ников (smvad25 -> Вадя) генерирует 2 варианта и выбирает случайно
3. Для остальных читает ник как есть (на английском)

Использование:
    from name_cache import get_or_create_name_audio
    audio_path = get_or_create_name_audio("smvad25")
"""

import os
import json
import time
import random
import requests
from pathlib import Path

# Папка для кэша
CACHE_DIR = Path(__file__).parent / "name_audio_cache"
CACHE_DIR.mkdir(exist_ok=True)

# Файл с никами
NICKNAMES_FILE = Path(__file__).parent / "nicknames.json"

# TTS сервер
TTS_URL = "http://localhost:8000/tts"

# Кэш в памяти
_nicknames_cache = {}
_last_file_mtime = 0

def load_nicknames():
    """Загружает ники из файла, если он изменился"""
    global _nicknames_cache, _last_file_mtime
    
    if not NICKNAMES_FILE.exists():
        return {}
        
    try:
        mtime = os.path.getmtime(NICKNAMES_FILE)
        if mtime > _last_file_mtime:
            with open(NICKNAMES_FILE, 'r', encoding='utf-8') as f:
                _nicknames_cache = json.load(f)
            _last_file_mtime = mtime
            print(f"📋 [NameCache] Ники обновлены! Загружено: {len(_nicknames_cache)}")
    except Exception as e:
        print(f"⚠️ [NameCache] Ошибка чтения nicknames.json: {e}")
        
    return _nicknames_cache

def generate_tts(text: str, filename: str) -> str | None:
    """Генерирует и сохраняет TTS"""
    file_path = CACHE_DIR / filename
    
    if file_path.exists():
        return str(file_path)
        
    print(f"🎙️ Генерирую имя: '{text}' -> {filename}", flush=True)
    
    try:
        response = requests.post(
            TTS_URL,
            json={
                "text": text,
                "emotion": "neutral",
                "output_path": str(file_path),
                "custom_instruction": (
                    "Speak this name clearly, briefly and professionally. "
                    "Neutral tone. No acting, no breath, no extra sounds. "
                    "Just pronounce the word efficiently."
                ),
                "pad_silence": 0.3  # Пауза 0.3 сек в конце для плавности
            },
            timeout=60
        )
        
        if response.status_code == 200:
            return str(file_path)
        else:
            print(f"❌ TTS Error: {response.text}")
            return None
    except Exception as e:
        print(f"❌ TTS Exception: {e}")
        return None

def get_cached_name_audio(username: str) -> str | None:
    """
    Возвращает путь к ГОТОВОМУ аудио файлу имени.
    НЕ генерирует ничего! Только берёт из кэша.
    
    - Если есть в nicknames.json -> выбирает рандомно из готовых вариантов
    - Если нет готовых файлов -> возвращает None
    """
    nicknames = load_nicknames()
    username_lower = username.lower()
    
    # 1. КАСТОМНЫЙ НИК (есть в nicknames.json)
    if username_lower in nicknames:
        # Ищем готовые варианты
        variants = []
        for i in range(1, 3):
            filepath = CACHE_DIR / f"{username_lower}_custom_{i}.wav"
            if filepath.exists():
                variants.append(str(filepath))
        
        if variants:
            return random.choice(variants)
    
    # 2. ДЕФОЛТНЫЙ НИК
    default_path = CACHE_DIR / f"{username_lower}_default.wav"
    if default_path.exists():
        return str(default_path)
    
    # Нет готового файла - возвращаем None (не генерируем!)
    return None


# Для обратной совместимости (старое имя)
def get_or_create_name_audio(username: str, groq_name: str = None) -> str | None:
    """
    Возвращает путь к аудио файлу имени.
    1. Сначала ищет готовый кэш
    2. Если нет - генерирует TTS (читает ник на английском)
    """
    # Сначала пробуем кэш
    cached = get_cached_name_audio(username)
    if cached:
        return cached
    
    # Fallback: генерируем TTS для неизвестного ника (читаем на английском)
    username_lower = username.lower()
    filename = f"{username_lower}_default.wav"
    return generate_tts(username, filename)

def is_cached(username: str) -> bool:
    """Проверяет, есть ли аудио для этого ника"""
    # 1. Если кастомный ник - считаем что есть (так как генерируется на лету)
    nicknames = load_nicknames()
    if username.lower() in nicknames:
        return True
        
    # 2. Иначе проверяем дефолтный файл
    filename = f"{username.lower()}_default.wav"
    return (CACHE_DIR / filename).exists()

# ================= ТЕСТ =================
if __name__ == "__main__":
    print("🎙️ Name Audio Cache Test")
    print(f"📁 Файл: {NICKNAMES_FILE}")
    
    # Запиши 'testuser': 'Тестович' в nicknames.json перед запуском для теста
    print("\n🎧 Пробуем smvad25 (нужен 'Вадя')...")
    res1 = get_or_create_name_audio("smvad25")
    print(f"   -> {res1}")
    
    print("\n🎧 Пробуем smvad25 ещё раз (м.б. другой вариант)...")
    res2 = get_or_create_name_audio("smvad25")
    print(f"   -> {res2}")
    
    print("\n🎧 Пробуем unknown_user (дефолт)...")
    res3 = get_or_create_name_audio("unknown_user")
    print(f"   -> {res3}")
