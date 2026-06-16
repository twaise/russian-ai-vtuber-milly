# -*- coding: utf-8 -*-
"""
📝 Синхронизированные субтитры для стрима
🔥 Neuro-sama стиль: по словам, скользящее окно

OBS настройка:
1. Добавь Browser Source
2. URL: http://localhost:8081/subtitle_widget.html
3. Ширина: 800, Высота: 120
4. Прозрачный фон ✅
"""
import os
import json
import time
import wave
import threading
from pathlib import Path

# Путь к файлу субтитров (виджет читает его)
SUBTITLE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "obs_subtitle.txt")

# Настройки отображения
MAX_WORDS_ON_SCREEN = 6     # Макс слов на экране (скользящее окно)
FADE_OUT_DELAY = 1.0         # Задержка перед очисткой (сек)

# Текущий поток субтитров (для прерывания)
_current_subtitle_thread = None
_subtitle_stop_event = threading.Event()


def get_wav_duration(audio_path: str) -> float:
    """Получает длительность WAV файла в секундах"""
    try:
        with wave.open(audio_path, 'rb') as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            return frames / rate
    except Exception as e:
        print(f"⚠️ Не удалось получить длительность {audio_path}: {e}")
        return 3.0  # fallback


def _write_subtitle(text: str):
    """Записывает текст субтитров в файл (виджет читает)"""
    try:
        with open(SUBTITLE_FILE, 'w', encoding='utf-8') as f:
            f.write(text)
    except Exception as e:
        print(f"⚠️ Ошибка записи субтитров: {e}")


def _clear_subtitle():
    """Очищает субтитры"""
    try:
        with open(SUBTITLE_FILE, 'w', encoding='utf-8') as f:
            f.write("")
    except:
        pass


def _subtitle_sliding_window_thread(text: str, duration: float, stop_event: threading.Event):
    """
    🔥 Neuro-sama стиль: слова появляются по одному, скользящее окно.
    На экране максимум MAX_WORDS_ON_SCREEN слов.
    Когда появляется новое слово, старое убирается.
    """
    if not text or duration <= 0:
        return
    
    # Убираем лишние пробелы
    text = text.strip()
    
    # Разбиваем на слова
    words = text.split()
    if not words:
        return
    
    # Время на слово (на базе реальной длительности аудио)
    word_delay = duration / len(words)
    # Минимум 80мс чтобы не мелькало, но БЕЗ верхнего лимита — 
    # иначе субтитры убегают вперёд когда TTS растягивает слова
    word_delay = max(0.08, word_delay)
    
    # Скользящее окно
    for i, word in enumerate(words):
        if stop_event.is_set():
            _clear_subtitle()
            return
        
        # Берём последние MAX_WORDS_ON_SCREEN слов (включая текущее)
        start_idx = max(0, i - MAX_WORDS_ON_SCREEN + 1)
        visible_words = words[start_idx:i + 1]
        
        # Записываем видимые слова
        _write_subtitle(" ".join(visible_words))
        
        time.sleep(word_delay)
    
    # Показываем последние слова ещё немного
    if not stop_event.is_set():
        time.sleep(FADE_OUT_DELAY)
    
    _clear_subtitle()


def start_subtitle(text: str, audio_path: str):
    """
    Запускает субтитры синхронно с аудио.
    Вызывать ПЕРЕД началом воспроизведения аудио.
    
    Args:
        text: Текст для отображения
        audio_path: Путь к WAV файлу (для определения длительности)
    """
    global _current_subtitle_thread, _subtitle_stop_event
    
    # Останавливаем предыдущие субтитры
    stop_subtitle()
    
    # Получаем длительность
    duration = get_wav_duration(audio_path)
    
    # Создаём новый stop event
    _subtitle_stop_event = threading.Event()
    
    # Запускаем поток
    _current_subtitle_thread = threading.Thread(
        target=_subtitle_sliding_window_thread,
        args=(text, duration, _subtitle_stop_event),
        daemon=True,
        name="subtitle-sync"
    )
    _current_subtitle_thread.start()
    
    print(f"📝 Субтитры: {text[:50]}... ({duration:.1f}с)")


def start_subtitle_duration(text: str, duration: float):
    """
    Запускает субтитры по длительности (для streaming TTS).
    Не требует аудио файл — использует переданную длительность напрямую.
    """
    global _current_subtitle_thread, _subtitle_stop_event
    
    if not text or duration <= 0:
        return
    
    # Останавливаем предыдущие субтитры
    stop_subtitle()
    
    # Создаём новый stop event
    _subtitle_stop_event = threading.Event()
    
    # Запускаем поток
    _current_subtitle_thread = threading.Thread(
        target=_subtitle_sliding_window_thread,
        args=(text, duration, _subtitle_stop_event),
        daemon=True,
        name="subtitle-sync-stream"
    )
    _current_subtitle_thread.start()
    
    print(f"📝 Субтитры (stream): {text[:50]}... ({duration:.1f}с)")


def stop_subtitle():
    """Останавливает текущие субтитры"""
    global _current_subtitle_thread, _subtitle_stop_event
    
    if _current_subtitle_thread and _current_subtitle_thread.is_alive():
        _subtitle_stop_event.set()
        _current_subtitle_thread.join(timeout=1.0)
    
    _clear_subtitle()


def init_subtitles():
    """Инициализация: создаём файл субтитров если нет"""
    try:
        Path(SUBTITLE_FILE).parent.mkdir(parents=True, exist_ok=True)
        _clear_subtitle()
        print(f"📝 Субтитры: файл {SUBTITLE_FILE} готов")
        print(f"   → OBS: Browser Source → http://localhost:8081/subtitle_widget.html")
        print(f"   → Ширина: 800, Высота: 120, Прозрачный фон ✅")
    except Exception as e:
        print(f"⚠️ Ошибка инициализации субтитров: {e}")
