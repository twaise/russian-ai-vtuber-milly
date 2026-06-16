"""
Главный цикл обработки сообщений (VTube Studio)
🎯 ACTION ROUTER: Умный выбор действий как у Neuro-sama
"""
import queue
import threading
import time
import asyncio
import os
import json
import random
import torch  # ВАЖНО для очистки памяти
from config import AUDIO_TEMP_DIR, MENTION_ONLY_MODE, MENTION_KEYWORDS, GROQ_ENABLED

# 🎲 МЫСЛИ — ОТКЛЮЧЕНЫ для ДнД стрима
THOUGHTS_ENABLED = True  # True = мысли включены, False = отключены
from vtube_studio_api import send_audio_to_vtube
from action_router import get_router, ActionType
from prompt import generate_random_thought
# animation_client УБРАН — анимации через vtube_studio_api напрямую
from name_cache import get_or_create_name_audio, is_cached
from memory_v2 import get_memory  # 🧠 ПАМЯТЬ V2
from subtitle_sync import start_subtitle, start_subtitle_duration, stop_subtitle, init_subtitles  # 📝 СУБТИТРЫ
from content_filter import filter_message, get_refusal_response  # 🚫 Twitch ФИЛЬТР
from groq_utils import get_preprocessor  # 🧠 Groq Preprocessor
from pathlib import Path
import soundfile as sf
import numpy as np
import re

# 💕 FUGAS DETECTION: Определяем контекст создателя для анимаций
_FUGAS_KEYWORDS = re.compile(
    r'фугас|fugas|папочк|создател|папа|milly_ch4n|скучаю по нему|единственн',
    re.IGNORECASE
)

def is_fugas_context(username: str, response_text: str = "") -> bool:
    """
    Определяет, связан ли контекст с создателем (Fugas).
    True → fugas-анимации, False → обычные idle-анимации.
    
    Два способа определения:
    1. Прямой: username совпадает с CREATOR_NICKNAME
    2. По контенту: ответ Милли упоминает Фугаса/папочку/создателя
    """
    from config import CREATOR_NICKNAME
    
    # 1. Прямой — создатель пишет
    if username.lower() == CREATOR_NICKNAME.lower():
        return True
    
    # 2. По контенту — Милли говорит о Фугасе
    if response_text and _FUGAS_KEYWORDS.search(response_text):
        return True
    
    return False


# ============ AUDIO CONCATENATION ============
def concatenate_audio_with_fade(audio1_path: str, audio2_path: str, crossfade_ms: int = 100) -> str:
    """
    Склеивает два аудиофайла в один с crossfade.
    
    Args:
        audio1_path: Путь к первому аудио (ник)
        audio2_path: Путь к второму аудио (ответ)
        crossfade_ms: Длина crossfade в миллисекундах (default: 100ms)
    
    Returns:
        Путь к склеенному файлу
    """
    # Читаем оба файла
    audio1, sr1 = sf.read(audio1_path)
    audio2, sr2 = sf.read(audio2_path)
    
    # Если sample rate разный - ресемплим
    if sr1 != sr2:
        # Используем sr2 как базовый (ответ важнее)
        import librosa
        audio1 = librosa.resample(audio1.astype(np.float32), orig_sr=sr1, target_sr=sr2)
        sr1 = sr2
    
    # Преобразуем в моно если нужно (для простоты)
    if len(audio1.shape) > 1:
        audio1 = audio1.mean(axis=1)
    if len(audio2.shape) > 1:
        audio2 = audio2.mean(axis=1)
    
    # Рассчитываем crossfade
    crossfade_samples = int(sr1 * crossfade_ms / 1000)
    crossfade_samples = min(crossfade_samples, len(audio1), len(audio2))  # Не больше чем аудио
    
    if crossfade_samples > 0:
        # Создаём fade curves
        fade_out = np.linspace(1, 0, crossfade_samples)
        fade_in = np.linspace(0, 1, crossfade_samples)
        
        # Применяем fade к концу первого и началу второго
        audio1[-crossfade_samples:] *= fade_out
        audio2[:crossfade_samples] *= fade_in
        
        # Склеиваем с перекрытием
        result = np.concatenate([
            audio1[:-crossfade_samples],
            audio1[-crossfade_samples:] + audio2[:crossfade_samples],
            audio2[crossfade_samples:]
        ])
    else:
        # Просто склеиваем без crossfade
        result = np.concatenate([audio1, audio2])
    
    # Сохраняем результат
    output_path = str(Path(audio2_path).parent / f"concat_{Path(audio2_path).name}")
    sf.write(output_path, result, sr1)
    
    return output_path

# ============ PRE-GENERATED THOUGHTS ============
THOUGHTS_FILE = Path(__file__).parent / "generated_thoughts_clean.json"
_pregenerated_thoughts = None

def load_pregenerated_thoughts():
    """Загружает pre-generated мысли с аудио"""
    global _pregenerated_thoughts
    if _pregenerated_thoughts is not None:
        return _pregenerated_thoughts
    
    try:
        with open(THOUGHTS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        thoughts = data.get("thoughts", [])
        # Фильтруем только мысли с аудио файлами
        _pregenerated_thoughts = [t for t in thoughts if t.get("audio_file") and os.path.exists(t.get("audio_file", ""))]
        print(f"[OK] 💭 Loaded {len(_pregenerated_thoughts)} pre-generated thoughts with audio")
        return _pregenerated_thoughts
    except Exception as e:
        print(f"[!] Failed to load pre-generated thoughts: {e}")
        _pregenerated_thoughts = []
        return []

def get_random_thought_with_audio():
    """Возвращает СЛЕДУЮЩУЮ мысль по порядку (1→100→1...)"""
    thoughts = load_pregenerated_thoughts()
    if not thoughts:
        return None
    
    # Находим следующую неиспользованную мысль ПО ПОРЯДКУ
    for thought in sorted(thoughts, key=lambda x: x.get("id", 0)):
        if not thought.get("used", False):
            thought["used"] = True
            _save_thought_used(thought["id"])
            return thought
    
    # Все использованы — сбрасываем и начинаем с первой
    print("🔄 Все мысли проиграны — начинаем сначала!")
    _reset_all_thoughts()
    
    # Возвращаем первую
    first = min(thoughts, key=lambda x: x.get("id", 0))
    first["used"] = True
    _save_thought_used(first["id"])
    return first

def _save_thought_used(thought_id: int):
    """Сохраняем что мысль использована"""
    try:
        with open(THOUGHTS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        for t in data.get("thoughts", []):
            if t["id"] == thought_id:
                t["used"] = True
                break
        with open(THOUGHTS_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except:
        pass

def _reset_all_thoughts():
    """Сбрасываем все мысли как неиспользованные"""
    global _pregenerated_thoughts
    try:
        with open(THOUGHTS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        for t in data.get("thoughts", []):
            t["used"] = False
        with open(THOUGHTS_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        # Обновляем кэш
        if _pregenerated_thoughts:
            for t in _pregenerated_thoughts:
                t["used"] = False
    except:
        pass


def should_respond_to_message(text: str) -> bool:
    """🔇 Проверяет, нужно ли отвечать на сообщение (режим MENTION_ONLY)"""
    if not MENTION_ONLY_MODE:
        return True  # Отвечаем на всё
    
    text_lower = text.lower()
    for keyword in MENTION_KEYWORDS:
        if keyword.lower() in text_lower:
            return True
    return False

# ================= ОЧЕРЕДИ =================
message_queue = queue.Queue()
priority_queue = queue.Queue()  # 🔥 Приоритетная очередь для подписок/донатов

# 📂 ФАЙЛОВАЯ ОЧЕРЕДЬ для clip_console.py (межпроцессная)
PRIORITY_FILE = os.path.join(os.path.dirname(__file__), "priority_events.json")


def check_file_priority_queue():
    """Читает события из файловой очереди (от clip_console.py)"""
    if not os.path.exists(PRIORITY_FILE):
        return []
    
    try:
        with open(PRIORITY_FILE, 'r', encoding='utf-8') as f:
            events = json.load(f)
        
        if events:
            # Очищаем файл после чтения
            with open(PRIORITY_FILE, 'w', encoding='utf-8') as f:
                json.dump([], f)
            print(f"📂 Прочитано {len(events)} событий из файла", flush=True)
        
        return events
    except Exception as e:
        return []


last_processed = {"user": None, "text": None}
is_generating_llm = False
voice_interrupt = False  # 🎤 Флаг прерывания голосом
abort_llm_flag = False  # 🔥 Флаг прерывания генерации LLM для создателя
generating_thought = False  # 💭 Флаг генерации мысли (можно прервать)
singing_mode = False  # 🎵 Режим пения — все остальные системы на паузе
watch_mode = False   # 🍿 Режим просмотра — нет мыслей, только чат + STT

# ═══════════════════════════════════════════════════════════════════════════
# 🚀 ASYNC AUDIO QUEUE - LLM и TTS работают параллельно, аудио по очереди
# ═══════════════════════════════════════════════════════════════════════════
# Лок на воспроизведение: только один аудио за раз
audio_playback_lock = threading.Lock()

# 📝 Субтитры
from subtitle_sync import start_subtitle, start_subtitle_duration, stop_subtitle, init_subtitles

# Очередь готовых аудио: (audio_path, text, emotion, user, cleanup_paths)
audio_queue = queue.Queue()

# Флаг: идёт воспроизведение
is_audio_playing = False

# 🔇 STT мьют хелперы
_STT_MUTE_PATH = os.path.join(os.path.dirname(__file__), "stt_mute.flag")

def _stt_mute_on():
    try:
        with open(_STT_MUTE_PATH, 'w') as f:
            f.write('1')
    except:
        pass

def _stt_mute_off():
    try:
        if os.path.exists(_STT_MUTE_PATH):
            os.remove(_STT_MUTE_PATH)
    except:
        pass


def queue_audio_for_playback(audio_path: str, text: str, emotion: str, user: str, cleanup_paths: list = None, is_fugas: bool = False):
    """Добавить аудио в очередь воспроизведения"""
    audio_queue.put({
        "audio_path": audio_path,
        "text": text,
        "emotion": emotion,
        "user": user,
        "cleanup_paths": cleanup_paths or [],
        "is_fugas": is_fugas
    })
    fugas_label = " 💕 FUGAS" if is_fugas else ""
    print(f"📥 Аудио добавлено в очередь ({audio_queue.qsize()} в очереди){fugas_label}")


# Ссылка на vtube_loop для audio player thread
_audio_player_vtube_loop = None

def _audio_player_thread():
    """
    🔊 ПОТОК ВОСПРОИЗВЕДЕНИЯ
    Берёт аудио из очереди и воспроизводит ПОСЛЕДОВАТЕЛЬНО
    LLM и TTS могут работать параллельно с этим потоком
    """
    global is_audio_playing
    
    while True:
        try:
            # Ждём следующий элемент в очереди
            item = audio_queue.get(timeout=1.0)
        except queue.Empty:
            continue
        
        # Захватываем лок воспроизведения
        with audio_playback_lock:
            is_audio_playing = True
            _stt_mute_on()
            try:
                audio_path = item["audio_path"]
                text = item["text"]
                emotion = item["emotion"]
                user = item["user"]
                cleanup_paths = item["cleanup_paths"]
                is_fugas = item.get("is_fugas", False)
                
                fugas_label = " 💕" if is_fugas else ""
                print(f"🔊 [{user}]{fugas_label} Воспроизведение: {text[:40]}...")
                
                # Анимация триггерится в send_audio_to_vtube()
                # 📝 Субтитры: управляются TTS streaming (start_subtitle_duration callback)
                
                # Воспроизводим
                if _audio_player_vtube_loop:
                    send_audio_to_vtube(audio_path, text, _audio_player_vtube_loop, emotion, wait=True, is_fugas=is_fugas)
                
                # Удаляем файлы
                for path in cleanup_paths:
                    try:
                        if os.path.exists(path):
                            os.remove(path)
                    except:
                        pass
                        
            except Exception as e:
                print(f"❌ Ошибка воспроизведения: {e}")
            finally:
                is_audio_playing = False
                _stt_mute_off()
                audio_queue.task_done()


def start_audio_player_thread(vtube_loop):
    """Запуск потока воспроизведения"""
    global _audio_player_vtube_loop
    _audio_player_vtube_loop = vtube_loop
    init_subtitles()  # 📝 Инициализация субтитров
    t = threading.Thread(target=_audio_player_thread, daemon=True)
    t.start()
    print("🔊 Audio Player Thread запущен!")


# Таймер тишины
last_activity_time = time.time()

# Последнее сообщение для контекста (не "Милли")
last_topic_message = None

# 🎯 Кэш TTS ников от Groq
groq_tts_cache: dict = {}

# 🎯 Последний результат Groq preprocessing
_last_groq_meta: dict = {}


def groq_preprocess_message(username: str, text: str) -> dict:
    """
    Асинхронно препроцессит сообщение через Groq.
    Возвращает dict с tts_nickname, is_direct_mention, should_remember и т.д.
    """
    global groq_tts_cache, _last_groq_meta
    
    if not GROQ_ENABLED:
        # Fallback без Groq
        return {
            "tts_nickname": username,
            "is_direct_mention": should_respond_to_message(text),
            "should_respond": should_respond_to_message(text),
            "priority": 5,
            "should_remember": False,
            "memory_topic": "",
            "memory_text": ""
        }
    
    try:
        preprocessor = get_preprocessor()
        
        # Запускаем async в sync контексте
        loop = asyncio.new_event_loop()
        result = loop.run_until_complete(
            preprocessor.process_message(username, text)
        )
        loop.close()
        
        # Кэшируем TTS ник
        if result.tts_nickname and result.tts_nickname != username:
            groq_tts_cache[username.lower()] = result.tts_nickname
        
        meta = {
            "tts_nickname": result.tts_nickname,
            "is_direct_mention": result.is_direct_mention,
            "is_casual_mention": result.is_casual_mention,
            "is_interesting": result.is_interesting,
            "should_respond": result.should_respond,
            "priority": result.priority,
            "priority_reason": result.priority_reason,
            "should_remember": result.should_remember,
            "memory_topic": result.memory_topic,
            "memory_text": result.memory_text,
            "groq_latency_ms": result.groq_latency_ms
        }
        _last_groq_meta = meta
        
        # 📊 УЛУЧШЕННОЕ ЛОГИРОВАНИЕ GROQ
        flags = []
        if result.is_direct_mention:
            flags.append("🎯DIRECT")
        if result.is_casual_mention:
            flags.append("💬casual")
        if result.is_interesting:
            flags.append("⭐INTEREST")
        if result.should_remember:
            flags.append(f"🧠RAG:{result.memory_topic}")
        
        flags_str = " ".join(flags) if flags else "❌skip"
        print(f"\n┌─[GROQ] {username} → {result.tts_nickname}", flush=True)
        print(f"│ 💬 {text[:60]}{'...' if len(text) > 60 else ''}", flush=True)
        print(f"│ 📊 Prio:{result.priority}/10 | {flags_str}", flush=True)
        print(f"│ 📝 {result.priority_reason}", flush=True)
        print(f"└─ ⏱️ {result.groq_latency_ms}ms", flush=True)
        
        return meta
        
    except Exception as e:
        print(f"[!] Groq preprocess error: {e}")
        return {
            "tts_nickname": groq_tts_cache.get(username.lower(), username),
            "is_direct_mention": should_respond_to_message(text),
            "is_interesting": False,
            "should_respond": should_respond_to_message(text),
            "priority": 5,
            "should_remember": False,
            "memory_topic": "",
            "memory_text": ""
        }

def clear_queue_for_voice():
    """🎤 Не очищаем очередь - selector сам решит что делать"""
    global voice_interrupt
    voice_interrupt = True
    # 🎯 Больше не очищаем очередь - message_selector сам выберет
    print("🎤 Голосовое сообщение - selector выберет приоритет")


def abort_current_generation():
    """🔥 Прерывает текущую генерацию LLM для приоритета создателя"""
    global abort_llm_flag
    abort_llm_flag = True
    print("🛑 LLM generation aborted for creator priority!")


def clear_all_queues():
    """🔥 Полностью очищает все очереди для приоритета создателя"""
    global message_queue, priority_queue
    cleared_count = 0
    while not message_queue.empty():
        try:
            message_queue.get_nowait()
            cleared_count += 1
        except:
            break
    while not priority_queue.empty():
        try:
            priority_queue.get_nowait()
            cleared_count += 1
        except:
            break
    if cleared_count > 0:
        print(f"🧹 Cleared {cleared_count} messages from queues!")



# 🎵 ПОСТРОЧНЫЕ СУБТИТРЫ ДЛЯ ПЕСЕН (поддержка LRC)
_singing_subtitle_thread = None
_singing_subtitle_stop = threading.Event()

SUBTITLE_FILE_SINGING = os.path.join(os.path.dirname(os.path.abspath(__file__)), "obs_subtitle.txt")


def parse_lrc(lrc_path):
    """Парсит .lrc файл в список (timestamp_sec, text)"""
    import re
    entries = []
    pattern = re.compile(r'\[(\d{2}):(\d{2}(?:\.\d+)?)\]\s*(.*)')
    
    with open(lrc_path, 'r', encoding='utf-8') as f:
        for line in f:
            m = pattern.match(line.strip())
            if m:
                minutes = int(m.group(1))
                seconds = float(m.group(2))
                text = m.group(3).strip()
                if text:
                    entries.append((minutes * 60 + seconds, text))
    
    return sorted(entries, key=lambda x: x[0])


def _singing_subtitle_worker_lrc(lrc_entries, start_time, stop_event):
    """
    Субтитры по LRC таймкодам — точная синхронизация!
    Показывает текущую + следующую строку.
    """
    if not lrc_entries:
        return
    
    for i, (timestamp, text) in enumerate(lrc_entries):
        if stop_event.is_set():
            break
        
        # Ждём нужный момент
        target_time = start_time + timestamp
        wait_time = target_time - time.time()
        if wait_time > 0:
            # Ждём с проверкой стопа
            if stop_event.wait(timeout=wait_time):
                break
        
        # Показываем текущую + следующую строку
        next_text = lrc_entries[i + 1][1] if i + 1 < len(lrc_entries) else ""
        display = text
        if next_text:
            display += "\n" + next_text
        
        try:
            with open(SUBTITLE_FILE_SINGING, 'w', encoding='utf-8') as f:
                f.write(display)
        except:
            pass
    
    # Очищаем субтитры
    time.sleep(3)
    try:
        with open(SUBTITLE_FILE_SINGING, 'w', encoding='utf-8') as f:
            f.write("")
    except:
        pass


def _singing_subtitle_worker(lines, duration, stop_event):
    """
    Fallback: построчные субтитры БЕЗ таймкодов (равномерно по времени).
    Используется когда нет .lrc файла.
    """
    if not lines or duration <= 0:
        return
    
    line_delay = duration / len(lines)
    line_delay = max(1.5, min(8.0, line_delay))
    
    for i, line in enumerate(lines):
        if stop_event.is_set():
            break
        
        current = line
        next_line = lines[i + 1] if i + 1 < len(lines) else ""
        
        display = current
        if next_line:
            display += "\n" + next_line
        
        try:
            with open(SUBTITLE_FILE_SINGING, 'w', encoding='utf-8') as f:
                f.write(display)
        except:
            pass
        
        time.sleep(line_delay)
    
    try:
        with open(SUBTITLE_FILE_SINGING, 'w', encoding='utf-8') as f:
            f.write("")
    except:
        pass


def _start_singing_subtitles(song_path, lyrics_text, duration):
    """Запускает субтитры для песни. Ищет .lrc файл, иначе fallback на равномерные."""
    global _singing_subtitle_thread, _singing_subtitle_stop
    
    if _singing_subtitle_thread and _singing_subtitle_thread.is_alive():
        _singing_subtitle_stop.set()
        _singing_subtitle_thread.join(timeout=1.0)
    
    _singing_subtitle_stop = threading.Event()
    
    # 🎯 Ищем .lrc файл (точные таймкоды)
    lrc_path = Path(song_path).with_suffix('.lrc')
    if lrc_path.exists():
        lrc_entries = parse_lrc(str(lrc_path))
        if lrc_entries:
            print(f"📝 LRC субтитры: {lrc_path.name} ({len(lrc_entries)} строк)")
            start_time = time.time()
            _singing_subtitle_thread = threading.Thread(
                target=_singing_subtitle_worker_lrc,
                args=(lrc_entries, start_time, _singing_subtitle_stop),
                daemon=True,
                name="singing-subtitles-lrc"
            )
            _singing_subtitle_thread.start()
            return
    
    # Fallback: равномерные субтитры из .txt
    if lyrics_text:
        lines = [l.strip() for l in lyrics_text.split('\n') if l.strip()]
        print(f"📝 Субтитры песни (fallback): {len(lines)} строк, ~{duration/len(lines):.1f}с/строка")
        _singing_subtitle_thread = threading.Thread(
            target=_singing_subtitle_worker,
            args=(lines, duration, _singing_subtitle_stop),
            daemon=True,
            name="singing-subtitles"
        )
        _singing_subtitle_thread.start()
    else:
        print("📝 Нет субтитров (ни .lrc ни .txt)")


class MessageProcessor:
    def __init__(self, ai_voice, generate_func, vtube_loop=None, tokenizer=None, model=None):
        self.ai_voice = ai_voice
        self.generate_func = generate_func
        self.vtube_loop = vtube_loop
        self.tokenizer = tokenizer
        self.model = model
        
        # 📝 Устанавливаем callback для субтитров при streaming TTS
        if hasattr(ai_voice, 'set_subtitle_callback'):
            ai_voice.set_subtitle_callback(self._on_streaming_subtitle)

    def set_vtube_loop(self, loop):
        self.vtube_loop = loop
        concert_manager.set_vtube_loop(loop)
        # 🚀 Запускаем audio player если ещё не запущен
        global _audio_player_vtube_loop
        if _audio_player_vtube_loop is None and loop:
            start_audio_player_thread(loop)
    
    def _on_streaming_subtitle(self, text: str, duration: float):
        """📝 Callback от TTS streaming — запускает субтитры вместе с аудио"""
        try:
            start_subtitle_duration(text, duration)
        except Exception as e:
            print(f"⚠️ Streaming subtitle error: {e}")

    def start(self):
        # 🚀 Запускаем поток воспроизведения аудио
        if self.vtube_loop:
            start_audio_player_thread(self.vtube_loop)
        
        threading.Thread(target=self._processing_loop, daemon=True).start()
        print("✅ Система обработки запущена (🚀 АСИНХРОННЫЙ режим: LLM/TTS параллельно с аудио).")

    def _processing_loop(self):
        """МОЗГ: Решает, что генерировать (через ActionRouter)"""
        global is_generating_llm, last_processed, last_activity_time, singing_mode

        while True:
            try:
                
                # 0. 📺 ПРОВЕРКА РЕЖИМА ПРОСМОТРА (от stt_listener)
                _wf = os.path.join(os.path.dirname(__file__), "watch_mode.flag")
                watch_mode = os.path.exists(_wf)

                # 0.1 📂 ПРОВЕРКА ФАЙЛОВОЙ ОЧЕРЕДИ (от clip_console.py)
                file_events = check_file_priority_queue()
                for ev in file_events:
                    priority_queue.put(ev)

                # 0.5 🔥 ПРИОРИТЕТНЫЕ СОБЫТИЯ (подписки/донаты/клипы)
                if not priority_queue.empty():
                    event = priority_queue.get()
                    event_type = event.get('type', 'unknown')
                    nickname = event.get('nickname', 'Anonymous')
                    amount = event.get('amount', '')
                    message = event.get('message', '')
                    
                    print(f"\n🎉 ПРИОРИТЕТ: [{event_type.upper()}] {nickname}")
                    
                    if event_type == 'donate':
                        # 🔥 ДОНАТЫ: Генерируем персональный ответ через LLM!
                        self._run_donate_generation(nickname, amount, message)
                    elif event_type == 'clip':
                        # 🎬 ЗАПИСЬ КЛИПА: TTS с выбранной эмоцией
                        text = event.get('text', '')
                        emotion = event.get('emotion', 'neutral')
                        custom_prompt = event.get('custom_prompt', None)
                        vtube_animation = event.get('vtube_animation', None)
                        print(f"🎬 CLIP: {text[:50]}... [emotion={emotion}]")
                        self._run_clip_tts(text, emotion, custom_prompt, vtube_animation)
                    elif event_type == 'direct_speech':
                        # 📢 ПРЯМАЯ ОЗВУЧКА
                        text = event.get('text', '')
                        print(f"📢 SAY: {text}")
                        self._run_tts_only(text)
                    elif event_type == 'stop_sing':
                        # ⏹️ ОСТАНОВКА ПЕСНИ
                        print("⏹️ Останавливаю песню!")
                        from vtube_studio_api import vtube
                        vtube.should_interrupt = True
                        vtube.is_singing = False
                        singing_mode = False
                        # Останавливаем субтитры
                        if _singing_subtitle_thread and _singing_subtitle_thread.is_alive():
                            _singing_subtitle_stop.set()
                        try:
                            stop_subtitle()
                        except:
                            pass
                        # Очищаем название
                        try:
                            song_title_file = os.path.join(os.path.dirname(__file__), "obs_song_title.txt")
                            with open(song_title_file, 'w', encoding='utf-8') as f:
                                f.write("")
                        except:
                            pass
                        print("🔄 Песня остановлена, обычный режим")
                        last_activity_time = time.time()
                        continue
                    
                    elif event_type == 'stt_comment':
                        # 🎤 STT КОММЕНТАРИЙ: Милли услышала что-то на стриме
                        text = event.get('text', '')
                        context = event.get('context', '')
                        topic = event.get('topic', '')
                        collab = event.get('collab_name', '')
                        print(f"\n🎤 STT: {context[:200]}")
                        if topic:
                            print(f"   📌 Тема: {topic}")
                        if collab:
                            print(f"   🎤 Коллаб: {collab}")
                        self._run_stt_comment(context, topic, collab_name=collab, prompt_text=text)
                        last_activity_time = time.time()
                        continue
                    
                    elif event_type == 'sing':
                        # 🎵 РЕЖИМ ПЕНИЯ — пауза всех систем
                        singing_mode = True
                        song_path = event.get('audio_path', '')
                        song_name = event.get('song_name', 'Песня')
                        start_sec = event.get('start_sec', None)
                        end_sec = event.get('end_sec', None)
                        
                        print(f"\n🎵{'='*50}")
                        print(f"🎤 ПОЁТ: {song_name}")
                        print(f"🎵{'='*50}")
                        
                        # Очищаем все очереди
                        clear_all_queues()
                        
                        # Включаем singing mode в VTube Studio
                        from vtube_studio_api import vtube
                        vtube.is_singing = True
                        
                        # 🎤 Паузим idle анимации на animation server
                        try:
                            import requests as _req
                            _req.post("http://localhost:8002/singing?on=true", timeout=1)
                        except:
                            pass
                        
                        # 📺 Пишем название песни в отдельный файл для OBS
                        song_title_file = os.path.join(os.path.dirname(__file__), "obs_song_title.txt")
                        try:
                            with open(song_title_file, 'w', encoding='utf-8') as f:
                                f.write(f"🎵 {song_name}")
                        except:
                            pass
                        
                        # Проигрываем через VTube Studio
                        if os.path.exists(song_path):
                            try:
                                import soundfile as _sf
                                audio_data, sr = _sf.read(song_path)
                                if len(audio_data.shape) > 1:
                                    audio_data = audio_data.mean(axis=1)
                                
                                total_dur = len(audio_data) / sr
                                
                                # Нарезка если нужно
                                if start_sec is not None or end_sec is not None:
                                    s = int((start_sec or 0) * sr)
                                    e = int((end_sec or total_dur) * sr)
                                    audio_data = audio_data[max(0,s):min(e, len(audio_data))]
                                
                                play_dur = len(audio_data) / sr
                                
                                # Сохраняем временный файл для нарезанного аудио
                                temp_song = os.path.join(os.path.dirname(__file__), "tts_output", "_singing_temp.wav")
                                _sf.write(temp_song, audio_data, sr)
                                
                                # 📝 Загружаем текст песни (если есть .txt рядом с песней)
                                lyrics_path = Path(song_path).with_suffix('.txt')
                                lyrics_text = None
                                if lyrics_path.exists():
                                    try:
                                        lyrics_text = lyrics_path.read_text(encoding='utf-8').strip()
                                        print(f"📝 Текст песни загружен: {lyrics_path.name}")
                                    except:
                                        pass
                                
                                # 🎵 Субтитры песни (LRC с таймкодами или fallback равномерные)
                                _start_singing_subtitles(song_path, lyrics_text, play_dur)
                                
                                print(f"▶️ Играю {play_dur:.0f}с...")
                                print(f"⏹️ Для остановки: stop в консоли")
                                
                                # 🎤 Поиск файла с вокалом для lip sync
                                vocals_path = None
                                song_p = Path(song_path)
                                # Проверяем варианты: song_vocals.wav, song_vocal.wav, vocals/song.wav
                                for vp in [
                                    song_p.parent / f"{song_p.stem}_vocals{song_p.suffix}",
                                    song_p.parent / f"{song_p.stem}_vocal{song_p.suffix}",
                                    song_p.parent / "vocals" / song_p.name,
                                ]:
                                    if vp.exists():
                                        vocals_path = str(vp)
                                        print(f"🎤 Вокал найден: {vp.name}")
                                        break
                                
                                # 🛑 Фоновый мониторинг stop_sing
                                def _stop_monitor():
                                    while singing_mode:
                                        try:
                                            evts = check_file_priority_queue()
                                            for ev in evts:
                                                if ev.get('type') == 'stop_sing':
                                                    print("⏹️ СТОП! Прерываю песню!")
                                                    vtube.should_interrupt = True
                                                    import sounddevice as sd
                                                    sd.stop()
                                                    return
                                                else:
                                                    priority_queue.put(ev)
                                        except:
                                            pass
                                        time.sleep(0.5)
                                
                                stop_thread = threading.Thread(target=_stop_monitor, daemon=True)
                                stop_thread.start()
                                
                                if _audio_player_vtube_loop and vocals_path:
                                    # 🎯 DUAL MODE: вокал → VB-Cable (lip sync), полный микс → колонки
                                    # Нарезаем вокал так же как основной трек
                                    import soundfile as _sf2
                                    vocal_data, vocal_sr = _sf2.read(vocals_path)
                                    if len(vocal_data.shape) > 1:
                                        vocal_data = vocal_data.mean(axis=1)
                                    if start_sec is not None or end_sec is not None:
                                        vs = int((start_sec or 0) * vocal_sr)
                                        ve = int((end_sec or len(vocal_data)/vocal_sr) * vocal_sr)
                                        vocal_data = vocal_data[max(0,vs):min(ve, len(vocal_data))]
                                    temp_vocals = os.path.join(os.path.dirname(__file__), "tts_output", "_singing_vocals_temp.wav")
                                    _sf2.write(temp_vocals, vocal_data, vocal_sr)
                                    
                                    vtube.play_song_dual(temp_song, temp_vocals)
                                    
                                    try:
                                        os.remove(temp_vocals)
                                    except:
                                        pass
                                elif _audio_player_vtube_loop:
                                    # Нет вокала — играем обычно (полный микс в VB-Cable)
                                    send_audio_to_vtube(temp_song, f"🎵 {song_name}", _audio_player_vtube_loop, "happy", wait=True)
                                
                                # Останавливаем субтитры
                                try:
                                    stop_subtitle()
                                except:
                                    pass
                                
                                # Удаляем временный файл
                                try:
                                    os.remove(temp_song)
                                except:
                                    pass
                                    
                                print(f"✅ Песня закончилась!")
                            except Exception as e:
                                print(f"❌ Ошибка пения: {e}")
                        else:
                            print(f"❌ Файл не найден: {song_path}")
                        
                        # Выключаем singing mode
                        singing_mode = False
                        vtube.is_singing = False
                        
                        # Возобновляем idle анимации
                        try:
                            import requests as _req
                            _req.post("http://localhost:8002/singing?on=false", timeout=1)
                        except:
                            pass
                        # Останавливаем субтитры песни
                        if _singing_subtitle_thread and _singing_subtitle_thread.is_alive():
                            _singing_subtitle_stop.set()
                        
                        # Очищаем название песни из OBS
                        try:
                            with open(song_title_file, 'w', encoding='utf-8') as f:
                                f.write("")
                        except:
                            pass
                        
                        # Очищаем старые сообщения из чата (пришли пока пели)
                        while not message_queue.empty():
                            try:
                                message_queue.get_nowait()
                            except:
                                break
                        
                        print(f"🔄 Возвращаюсь в обычный режим")
                        last_activity_time = time.time()
                        continue
                    
                    elif event_type in ('tamagotchi_win', 'tamagotchi_lose'):
                        # 🎮 ТАМАГОЧИ события
                        phrase = event.get('phrase', '')
                        self._run_priority_tts(phrase, event_type)
                    else:
                        # Подписки - используем готовую фразу
                        phrase = event.get('phrase', f'Спасибо {nickname}!')
                        self._run_priority_tts(phrase, event_type)
                    
                    last_activity_time = time.time()
                    continue

                # 1. 🎯 ПРОСТАЯ ЛОГИКА: Отвечаем только на "Милли"
                # 🎵 Если поём — просто ждём, не трогаем очередь
                if singing_mode:
                    time.sleep(0.5)
                    continue
                
                if not message_queue.empty():
                    msg_data = message_queue.get()
                    user = msg_data.get('user', 'Anonymous')
                    text = msg_data.get('text', '')
                    msg_type = msg_data.get('type', 'chat')
                    
                    # 🆕 Флаги для новых зрителей
                    is_new_viewer = msg_data.get('is_new_viewer', False)
                    force_respond = msg_data.get('force_respond', False)
                    
                    # Спец-команды
                    if text == "CMD_FORCE_THOUGHT":
                        print("\n[!] MANUAL THOUGHT!")
                        self._run_generation("System", "Thinking...", is_thought=True)
                        last_activity_time = time.time()
                        continue
                    
                    # Проверка на дубликаты
                    if last_processed["user"] == user and last_processed["text"] == text:
                        continue
                    last_processed = {"user": user, "text": text}
                    
                    # 🚫 CONTENT FILTER: Блокируем запрещённый на Twitch контент
                    _, block_reason = filter_message(text)
                    if block_reason:
                        print(f"🚫 BLOCKED [{block_reason}] from {user}: {text[:40]}...")
                        refusal = get_refusal_response(block_reason)
                        self._run_tts_only(refusal)
                        last_activity_time = time.time()
                        continue
                    
                    # 🎯 GROQ PREPROCESS: Анализируем сообщение через Groq
                    groq_meta = {}
                    if GROQ_ENABLED:
                        try:
                            groq_meta = groq_preprocess_message(user, text)
                        except Exception as e:
                            print(f"⚠️ Groq error: {e}")
                    
                    # 🔓 ОТВЕЧАЕМ НА ВСЕ СООБЩЕНИЯ (фильтр по упоминанию отключён)
                    # Groq metadata всё ещё используется для анализа, но НЕ для пропуска
                    if groq_meta.get("is_casual_mention", False):
                        # @упоминания других пользователей — пропускаем
                        print(f"[SKIP @mention] {user}: {text[:40]}...")
                        continue
                    
                    text_lower = text.lower()
                    
                    # 🎯 ACTION ROUTER решает отвечать или нет
                    router = get_router()
                    action = router.decide({
                        'user': user,
                        'text': text,
                        'force_respond': force_respond
                    })
                    
                    if action.type in [ActionType.RESPOND_DIRECT, ActionType.RESPOND_RANDOM]:
                        # ✅ ОТВЕЧАЕМ!
                        if action.type == ActionType.RESPOND_RANDOM:
                            print(f"\n[RANDOM 🎲] [{user}]: {text}", flush=True)
                        elif is_new_viewer:
                            print(f"\n[NEW VIEWER] 👋 [{user}]: {text}", flush=True)
                        else:
                            print(f"\n[MILLY] [{user}]: {text}", flush=True)
                        last_activity_time = time.time()
                        router.reset_timer()  # 🔥 Сбрасываем таймер мыслей
                        
                        # 🎮 ТАМАГОЧИ
                        is_tamagotchi_player = False
                        tamagotchi_mood = 50
                        try:
                            from tamagotchi import is_game_active, get_current_player, get_mood, process_message, trigger_win, set_callbacks
                            from processing import add_priority_event
                            set_callbacks(priority_cb=add_priority_event)
                            
                            if is_game_active():
                                current_player = get_current_player()
                                is_tamagotchi_player = (user.lower() == current_player.lower())
                                tamagotchi_mood = get_mood()
                                
                                if is_tamagotchi_player:
                                    should_respond, mood_change, event = process_message(user, text)
                                    tamagotchi_mood = get_mood()
                                    
                                    if event == "win":
                                        trigger_win()
                                        continue
                                    elif event == "lose":
                                        continue
                        except ImportError:
                            pass
                        
                        # Генерируем ответ
                        if is_tamagotchi_player:
                            self._run_generation(user, text, is_thought=False, tamagotchi_mood=tamagotchi_mood)
                        else:
                            self._run_generation(user, text, is_thought=False)
                    else:
                        # ❌ НЕ ОТВЕЧАЕМ — запоминаем как контекст
                        global last_topic_message
                        last_topic_message = {"user": user, "text": text}
                        print(f"\n[SKIP] [{user}]: {text[:50]}...")
                    
                    continue

                # 2. 🎯 IDLE: Мысли или продолжение темы (роутер решает)
                # 🎮 В ИГРОВОМ РЕЖИМЕ: комментарии экрана вместо мыслей!
                # 🔇 ОТКЛЮЧЕНО в режиме MENTION_ONLY_MODE
                else:
                    if not is_generating_llm and not MENTION_ONLY_MODE:
                        # 🎮 ПРОВЕРКА ИГРОВОГО РЕЖИМА
                        try:
                            from console_menu import is_game_mode, get_game_name
                            if is_game_mode():
                                router = get_router()
                                action = router.decide(None)
                                
                                if action.type == ActionType.IDLE_THOUGHT:
                                    # 🎮 КОММЕНТАРИЙ ИГРЫ вместо случайной мысли!
                                    game_name = get_game_name() or "игра"
                                    print(f"\n[GAME 🎮] Комментирую {game_name}...")
                                    try:
                                        self._run_game_commentary(game_name)
                                        last_activity_time = time.time()
                                    except Exception as e:
                                        print(f"⚠️ Ошибка комментария: {e}")
                                continue
                        except ImportError:
                            pass
                        
                        router = get_router()
                        action = router.decide(None)  # Проверяем тишину
                        
                        if action.type == ActionType.IDLE_THOUGHT:
                            # 📺 В режиме просмотра мысли ОТКЛЮЧЕНЫ
                            if watch_mode:
                                continue
                            # 🛡️ НЕ перебиваем чат аудио мыслями!
                            if is_audio_playing or not audio_queue.empty():
                                continue  # Пропускаем мысль, чат важнее
                            
                            # 🧠 PRE-GENERATED МЫСЛЬ (с готовым аудио!)
                            global generating_thought
                            generating_thought = True
                            
                            try:
                                # 🎧 Пробуем взять готовую мысль с аудио
                                thought_data = get_random_thought_with_audio()
                                
                                if thought_data and os.path.exists(thought_data.get("audio_file", "")):
                                    # ✅ Есть pre-generated аудио — проигрываем!
                                    thought_text = thought_data["text"]
                                    emotion = thought_data.get("emotion", "neutral")
                                    audio_path = thought_data["audio_file"]
                                    
                                    print(f"\n┌─[THOUGHT 💭] #{thought_data['id']}", flush=True)
                                    print(f"│ 💬 {thought_text}", flush=True)
                                    print(f"│ 🎭 {emotion}", flush=True)
                                    print(f"└─ 🎧 Pre-generated audio", flush=True)
                                    
                                    # Проигрываем готовое аудио
                                    if self.vtube_loop:
                                        _stt_mute_on()  # 🔇 STT мьют
                                        # Анимация триггерится в send_audio_to_vtube()
                                        # 📝 Субтитры для мыслей!
                                        try:
                                            start_subtitle(thought_text, audio_path)
                                        except:
                                            pass
                                        send_audio_to_vtube(audio_path, thought_text, self.vtube_loop, emotion)
                                        try:
                                            stop_subtitle()
                                        except:
                                            pass
                                        _stt_mute_off()  # 🔇 STT анмьют
                                    
                                elif THOUGHTS_ENABLED:
                                    # ⚠️ Нет аудио — fallback на LLM (только если включено!)
                                    print("\n[THOUGHT 💭] Generating via LLM (no pre-generated audio)...", flush=True)
                                    thought, emotion = generate_random_thought(self.tokenizer, self.model)
                                    self._run_tts_only(thought)
                                else:
                                    # 🚫 LLM отключён, нет готового аудио — пропускаем
                                    pass
                                
                                last_activity_time = time.time()
                            except Exception as e:
                                print(f"⚠️ Ошибка мысли: {e}", flush=True)
                            finally:
                                generating_thought = False
                        
                        elif action.type == ActionType.IDLE_CONTINUE:
                            # 📝 ПРОДОЛЖЕНИЕ ТЕМЫ
                            topic = action.text
                            if topic:
                                print(f"\n[CONTINUE 📝] {topic[:40]}...")
                                continue_prompt = f"[Продолжи разговор о: '{topic}'. Скажи интересный факт ИЛИ задай уточняющий вопрос. КОРОТКО, 1-2 предложения.]"
                                self._run_generation(action.user or 'чат', continue_prompt, is_thought=False)
                                last_activity_time = time.time()

                time.sleep(0.2)

            except Exception as e:
                print(f"[ERROR] Loop error: {e}")
                time.sleep(1)

    def _run_generation(self, user, text, is_thought, tamagotchi_mood=None):
        """
        Запуск LLM и TTS ПОСЛЕДОВАТЕЛЬНО (для экономии GPU памяти)
        🔥 Теперь работает синхронно: LLM → TTS → Воспроизведение
        🎮 tamagotchi_mood — настроение для особого поведения к игроку
        """
        global is_generating_llm, last_activity_time

        is_generating_llm = True
        try:
            # ═══════════════════════════════════════════════════════
            # ШАГ 1: ГЕНЕРАЦИЯ ТЕКСТА (LLM)
            # ═══════════════════════════════════════════════════════
            if torch.cuda.is_available(): 
                torch.cuda.empty_cache()

            # 🧠 RECALL: Получаем контекст из памяти
            memory_context = ""
            try:
                memory = get_memory()
                memory_context = memory.recall(user, text, top_k=3)
                if memory_context:
                    print(f"🧠 Memory recall: {memory_context[:100]}...")
            except Exception as e:
                print(f"⚠️ Memory recall error: {e}")

            # 🔥 Генерация ответа (мысли убраны - теперь только продолжение темы)
            # 🎮 ТАМАГОЧИ: Добавляем контекст настроения для игрока
            final_text = text
            
            # 🧠 Добавляем контекст памяти в промпт
            if memory_context:
                final_text = f"[Контекст памяти: {memory_context}]\n{text}"
            
            if tamagotchi_mood is not None:
                if tamagotchi_mood < 20:
                    mood_hint = "[КОРОТКО! Ты злая, отвечай грубо и резко. 1-2 предложения.]"
                elif tamagotchi_mood < 40:
                    mood_hint = "[КОРОТКО! Ты недовольна, отвечай холодно. 1-2 предложения.]"
                elif tamagotchi_mood < 60:
                    mood_hint = "[КОРОТКО! Отвечай нейтрально. 1-2 предложения.]"
                elif tamagotchi_mood < 80:
                    mood_hint = "[КОРОТКО! Ты в хорошем настроении, весело. 1-2 предложения.]"
                else:
                    mood_hint = "[КОРОТКО! Ты счастлива и влюблена, мило. 1-2 предложения.]"
                final_text = f"{mood_hint} {final_text}"
                print(f"🎮 Mood {tamagotchi_mood:.0f}%: {mood_hint}")
            
            # 🎙️ Получаем аудио никнейма заранее (но НЕ играем ещё!)
            from prompt import USE_VLLM
            name_audio = None
            if not is_thought:
                name_audio = get_or_create_name_audio(user)
            
            llm_start = time.time()
            response_text, emotion = self.generate_func(user, final_text)
            llm_elapsed = time.time() - llm_start
            prefix = "💬 Ответ"
            # 🔥 НЕ добавляем ник в текст (он проигрывается отдельным кэшированным аудио!)
            # tts_text = response_text # Больше не нужен, используем response_text напрямую

            print(f"💬 Ответ ({llm_elapsed:.2f}с, {len(response_text)} chars): {response_text}", flush=True)

            # 🔥 ПОЛНАЯ ОЧИСТКА GPU ПЕРЕД TTS
            if torch.cuda.is_available():
                torch.cuda.synchronize()  # Ждём завершения всех операций LLM
                torch.cuda.empty_cache()

            # 🎙️ ИГРАЕМ НИКНЕЙМ СИНХРОННО ПЕРЕД TTS (через VB-Cable, чтобы не конфликтовать)
            if name_audio and USE_VLLM:
                try:
                    import soundfile as _sf
                    import sounddevice as _sd
                    _name_data, _name_sr = _sf.read(name_audio)
                    # Находим VB-Cable
                    _cable_id = None
                    for _i, _dev in enumerate(_sd.query_devices()):
                        if "CABLE Input" in _dev['name'] and _dev['max_output_channels'] > 0:
                            _cable_id = _i
                            break
                    if _cable_id is not None:
                        _sd.play(_name_data, _name_sr, device=_cable_id)
                    else:
                        _sd.play(_name_data, _name_sr)
                    _sd.wait()  # Ждём пока ник ПОЛНОСТЬЮ доиграет
                    print(f"🎙️ Ник '{user}' озвучен ({len(_name_data)/_name_sr:.1f}с)")
                except Exception as e:
                    print(f"⚠️ Ошибка воспроизведения ника: {e}")

            # ═══════════════════════════════════════════════════════
            # ШАГ 2: СИНТЕЗ РЕЧИ (TTS) - СИНХРОННО!
            # ═══════════════════════════════════════════════════════
            audio_path = os.path.join(AUDIO_TEMP_DIR, f"voice_{int(time.time())}.wav")
            
            # 📝 Устанавливаем текст субтитров С НИКОМ перед TTS
            # (чтобы streaming callback показал субтитры сразу при первом звуке)
            _display_name_pre = user
            try:
                from name_cache import load_nicknames
                _nicks_pre = load_nicknames()
                _custom_pre = _nicks_pre.get(user.lower(), "").strip()
                if _custom_pre:
                    _display_name_pre = _custom_pre
            except:
                pass
            
            if hasattr(self.ai_voice, 'set_subtitle_text'):
                self.ai_voice.set_subtitle_text(f"{_display_name_pre}, {response_text}")
            
            success = self.ai_voice.synthesize_speech(response_text, audio_path, emotion)

            # 🔥 ПОЛНАЯ ОЧИСТКА GPU ПОСЛЕ TTS
            if torch.cuda.is_available():
                torch.cuda.synchronize()
                torch.cuda.empty_cache()

            if not success:
                print("❌ TTS не удался")
                return

            # ═══════════════════════════════════════════════════════
            # ШАГ 3: ДОБАВЛЯЕМ В ОЧЕРЕДЬ ВОСПРОИЗВЕДЕНИЯ (АСИНХРОННО!)
            # ═══════════════════════════════════════════════════════
            print(f"🔊 [{user}] Добавляю в очередь...")
            
            # 🎙️ ИМЯ ПОЛЬЗОВАТЕЛЯ (уже создано наверху или берётся из кэша)
            if name_audio is None and not is_thought:
                name_audio = get_or_create_name_audio(user)
            
            # Текст для субтитров (с кастомным ником если есть)
            subtitle_text = response_text
            
            # 🎤 Определяем отображаемое имя для субтитров
            display_name = user
            try:
                from name_cache import load_nicknames
                nicks = load_nicknames()
                custom_name = nicks.get(user.lower(), "").strip()
                if custom_name:
                    display_name = custom_name
            except:
                pass
            
            # 🔊 Склеиваем ник + ответ в ОДИН файл с crossfade
            # ⚡ Если стриминг уже проиграл аудио — НЕ склеиваем (иначе будет двойное воспроизведение)
            final_audio = audio_path
            cleanup_paths = [audio_path]
            
            try:
                from tts import was_already_played, _already_played
                audio_was_streamed = was_already_played(audio_path)
            except ImportError:
                audio_was_streamed = False
            
            if name_audio and not audio_was_streamed:
                try:
                    final_audio = concatenate_audio_with_fade(name_audio, audio_path)
                    cleanup_paths.append(final_audio)
                    # 🔥 ДОБАВЛЯЕМ НИК В СУБТИТРЫ (кастомный или Twitch)
                    subtitle_text = f"{display_name}, {response_text}"
                except Exception as e:
                    print(f"⚠️ Ошибка склейки аудио: {e}")
            elif audio_was_streamed:
                # Субтитры всё равно с ником
                subtitle_text = f"{display_name}, {response_text}"
                # Помечаем final_audio как проигранный чтобы play_audio_sync пропустил
                try:
                    from tts import mark_as_played
                    mark_as_played(final_audio)
                except ImportError:
                    pass
            
            # 💕 FUGAS DETECTION: Определяем контекст создателя
            is_fugas = is_fugas_context(user, response_text)
            
            # 🚀 АСИНХРОННО! Добавляем в очередь и сразу продолжаем
            # 🚀 АСИНХРОННО! Добавляем в очередь и сразу продолжаем
            queue_audio_for_playback(
                audio_path=final_audio,
                text=subtitle_text,
                emotion=emotion,
                user=user,
                cleanup_paths=cleanup_paths,
                is_fugas=is_fugas
            )

            # Обновляем таймер активности
            last_activity_time = time.time()
            
            # 🧠 SAVE: Асинхронно сохраняем сообщение в память
            try:
                memory = get_memory()
                memory.process_message_async(user, text)
            except Exception as e:
                print(f"⚠️ Memory save error: {e}")

            # 🚀 ГОТОВО! Функция завершается, а аудио играет в фоне!

        except Exception as e:
            print(f"❌ Ошибка генерации: {e}")
        finally:
            is_generating_llm = False

    def _run_tts_only(self, text):
        """Только TTS без LLM - для Minecraft действий и МЫСЛЕЙ (можно прервать!)"""
        global generating_thought
        try:
            audio_path = os.path.join(AUDIO_TEMP_DIR, f"mc_{int(time.time())}.wav")
            
            # 🔥 ДЛЯ МЫСЛЕЙ: Запускаем TTS в отдельном потоке чтобы можно было прервать
            if generating_thought:
                tts_result = {"success": False, "interrupted": False}
                
                def tts_thread():
                    try:
                        tts_result["success"] = self.ai_voice.synthesize_speech(text, audio_path, "neutral")
                    except Exception as e:
                        print(f"❌ TTS thread error: {e}")
                
                thread = threading.Thread(target=tts_thread)
                thread.start()
                
                # Ожидаем завершения, проверяя очередь сообщений каждые 0.5 сек
                while thread.is_alive():
                    if not message_queue.empty():
                        print("💬 Прерываю TTS мысли — пришло сообщение!")
                        tts_result["interrupted"] = True
                        generating_thought = False
                        # Не можем убить поток, но не будем ждать и воспроизводить
                        # Удаляем файл если создался
                        try:
                            if os.path.exists(audio_path):
                                os.remove(audio_path)
                        except:
                            pass
                        return  # Выходим — сообщение обработается в следующем цикле
                    time.sleep(0.5)
                
                thread.join()  # Дожидаемся завершения
                success = tts_result["success"]
            else:
                # Обычный синхронный режим для НЕ-мыслей
                success = self.ai_voice.synthesize_speech(text, audio_path, "neutral")
            
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            
            # 🔥 ФИНАЛЬНАЯ ПРОВЕРКА ПРЕРЫВАНИЯ ПЕРЕД ВОСПРОИЗВЕДЕНИЕМ
            if generating_thought and not message_queue.empty():
                print("💬 Прерываю озвучку мысли — пришло сообщение!")
                generating_thought = False
                if os.path.exists(audio_path):
                    os.remove(audio_path)
                return
            
            if success and self.vtube_loop:
                _stt_mute_on()  # 🔇 STT мьют
                try:
                    trigger_animation("neutral")
                except:
                    pass
                # 📝 Субтитры для мыслей!
                try:
                    start_subtitle(text, audio_path)
                except:
                    pass
                send_audio_to_vtube(audio_path, text, self.vtube_loop, "neutral")
                try:
                    stop_subtitle()
                except:
                    pass
                _stt_mute_off()  # 🔇 STT анмьют
            
            try:
                if os.path.exists(audio_path):
                    os.remove(audio_path)
            except:
                pass
                
        except Exception as e:
            print(f"❌ Minecraft TTS ошибка: {e}")

    def _run_clip_tts(self, text, emotion="neutral", custom_prompt=None, vtube_animation=None):
        """🎬 TTS для записи клипов с выбранной эмоцией или кастомным промптом"""
        try:
            audio_path = os.path.join(AUDIO_TEMP_DIR, f"clip_{int(time.time())}.wav")
            
            if custom_prompt:
                print(f"🎬 Генерирую TTS с кастомным промптом...")
                # Передаём кастомный промпт как emotion (сервер его обработает)
                success = self.ai_voice.synthesize_speech(text, audio_path, emotion, custom_prompt)
            else:
                print(f"🎬 Генерирую TTS с эмоцией: {emotion}")
                success = self.ai_voice.synthesize_speech(text, audio_path, emotion)
            
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            
            if success and self.vtube_loop:
                try:
                    # 🎭 Используем выбранную анимацию или дефолт
                    if vtube_animation:
                        anim_emotion = vtube_animation
                    elif emotion == "custom":
                        anim_emotion = "neutral"  # Дефолт для custom
                    else:
                        anim_emotion = emotion
                    
                    print(f"🎭 VTube анимация: {anim_emotion}")
                    trigger_animation(anim_emotion)
                except Exception as e:
                    print(f"⚠️ Анимация не триггернулась: {e}")
                try:
                    start_subtitle(text, audio_path)
                except:
                    pass
                send_audio_to_vtube(audio_path, text, self.vtube_loop, emotion)
                try:
                    stop_subtitle()
                except:
                    pass
                print(f"✅ Клип готов! Эмоция: {emotion}")
            
            try:
                if os.path.exists(audio_path):
                    os.remove(audio_path)
            except:
                pass
                
        except Exception as e:
            print(f"❌ Clip TTS ошибка: {e}")

    def _run_game_commentary(self, game_name):
        """
        🎮 КОММЕНТАРИЙ ИГРЫ: Скриншот → Groq Vision → Милли → TTS
        """
        global is_generating_llm
        is_generating_llm = True
        
        try:
            # 1. Делаем скриншот экрана
            print(f"📸 Делаю скриншот...")
            
            try:
                from vision_groq import take_screenshot, GROQ_API_KEY, VISION_MODEL
                from groq import Groq
                
                # Скриншот
                image_base64 = take_screenshot()
                
                # Отправляем в Groq Vision — универсальное описание экрана
                client = Groq(api_key=GROQ_API_KEY)
                groq_response = client.chat.completions.create(
                    model=VISION_MODEL,
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "Опиши ОЧЕНЬ КРАТКО что на экране. 1-2 предложения. Это может быть игра, сайт, видео — что угодно."},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}}
                        ]
                    }],
                    max_tokens=100,  # Короче описание
                    temperature=0.3
                )
                screen_description = groq_response.choices[0].message.content
                print(f"📝 Экран: {screen_description[:80]}...")
                
            except Exception as e:
                print(f"⚠️ Groq Vision ошибка: {e}")
                return
            
            from prompt import parse_emotion_tag, detect_emotion, clean_response
            
            # Получаем контекст стрима (если установлен)
            try:
                from console_menu import get_watch_context
                current_context = get_watch_context()
            except:
                current_context = None
            
            # 2. Groq генерирует короткий комментарий как Милли
            milly_system = """Ты - Милли, виртуальная стримерша. Смотришь экран Фугаса.

ТВОЙ ХАРАКТЕР: надменная но добрая, дерзкая, саркастичная. Любишь Фугаса.

ПРАВИЛА КОММЕНТАРИЯ:
1. МАКСИМУМ 15 слов! Очень коротко!
2. Только русский язык! НИКАКОГО английского!
3. Говори просто, как подруга
4. Можешь подколоть Фугаса
5. Иногда говори "понте"
6. Ты девушка (женский род)

ПРИМЕРЫ:
- "О, ютуб? Что смотрим?"
- "Хм, интересно."  
- "Опять сидишь в интернете, понте?"
- "Ну и что тут происходит?"
"""
            
            # Добавляем контекст если есть
            context_info = ""
            if current_context:
                context_info = f"\n📝 КОНТЕКСТ (что делаем): {current_context}\nУчитывай этот контекст в комментарии!"

            game_user_prompt = f"""На экране: {screen_description}{context_info}

Скажи ОЧЕНЬ короткий комментарий (максимум 15 слов)."""

            try:
                groq_milly = client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=[
                        {"role": "system", "content": milly_system},
                        {"role": "user", "content": game_user_prompt}
                    ],
                    max_tokens=40,  # Жёсткий лимит
                    temperature=0.8
                )
                response_text = groq_milly.choices[0].message.content.strip()
                response_text = clean_response(response_text)
                
                # Обрезаем если слишком длинное
                words = response_text.split()
                if len(words) > 20:
                    response_text = ' '.join(words[:15]) + "..."
                    
            except Exception as e:
                print(f"⚠️ Groq text ошибка: {e}")
                response_text = "Хм, интересно..."
            
            # Эмоция — по умолчанию neutral чтобы не плакала
            emotion = detect_emotion(response_text)
            if emotion == 'sad':
                emotion = 'neutral'  # Не плакать!
            
            print(f"🎙️ Милли: {response_text}")
            
            # 3. TTS
            audio_path = os.path.join(AUDIO_TEMP_DIR, f"game_{int(time.time())}.wav")
            success = self.ai_voice.synthesize_speech(response_text, audio_path, emotion)
            
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            
            if success and self.vtube_loop:
                try:
                    trigger_animation(emotion)
                except:
                    pass
                try:
                    start_subtitle(response_text, audio_path)
                except:
                    pass
                send_audio_to_vtube(audio_path, response_text, self.vtube_loop, emotion)
                try:
                    stop_subtitle()
                except:
                    pass
            
            try:
                if os.path.exists(audio_path):
                    os.remove(audio_path)
            except:
                pass
                
        except Exception as e:
            print(f"❌ Game commentary ошибка: {e}")
        finally:
            is_generating_llm = False


    def _run_priority_tts(self, text, event_type="event"):
        """
        🔥 ПРИОРИТЕТНАЯ озвучка для подписок.
        Без LLM - просто озвучиваем готовую фразу.
        """
        try:
            print(f"🎤 Озвучка: {text}")
            
            audio_path = os.path.join(AUDIO_TEMP_DIR, f"priority_{int(time.time())}.wav")
            
            # Используем "happy" эмоцию для подписок/донатов
            success = self.ai_voice.synthesize_speech(text, audio_path, "happy")
            
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            
            if success and self.vtube_loop:
                try:
                    trigger_animation("happy")
                except:
                    pass
                try:
                    start_subtitle(text, audio_path)
                except:
                    pass
                send_audio_to_vtube(audio_path, text, self.vtube_loop, "happy")
                try:
                    stop_subtitle()
                except:
                    pass
            
            # Удаляем аудиофайл
            try:
                if os.path.exists(audio_path):
                    os.remove(audio_path)
            except:
                pass
                
        except Exception as e:
            print(f"❌ Priority TTS ошибка: {e}")

    def _run_donate_generation(self, nickname: str, amount: str, message: str):
        """
        🔥 ГЕНЕРАЦИЯ ПЕРСОНАЛЬНОГО ОТВЕТА НА ДОНАТ
        - Благодарит по нику
        - Называет точную сумму
        - ОБЯЗАТЕЛЬНО отвечает на сообщение
        - Сохраняет в RAG память
        """
        global is_generating_llm, last_activity_time
        
        is_generating_llm = True
        try:
            print(f"💸 Обрабатываю донат: {nickname} - {amount}")
            if message:
                print(f"   Сообщение: {message}")
            
            # 🔥 RAG ОТКЛЮЧЁН - донаты не сохраняются в память
            # Для производительности на слабых системах

            
            # 🔥 ФОРМИРУЕМ СПЕЦИАЛЬНЫЙ ПРОМПТ ДЛЯ ДОНАТА
            # Милли ОБЯЗАНА благодарить и отвечать!
            donate_prompt = f"""[ДОНАТ] {nickname} отправил {amount}!"""
            if message:
                donate_prompt += f"""
Сообщение от {nickname}: "{message}"

ВАЖНО: Ты ОБЯЗАНА:
1. Поблагодарить {nickname} за донат
2. Назвать сумму {amount}
3. ОТВЕТИТЬ на сообщение "{message}" 
Это донат - будь очень радостной и благодарной!"""
            else:
                donate_prompt += f"""

ВАЖНО: Поблагодари {nickname} за донат {amount}! Будь очень радостной!"""
            
            # Генерируем через LLM
            if torch.cuda.is_available(): 
                torch.cuda.empty_cache()
            
            response_text, emotion = self.generate_func(nickname, donate_prompt)
            print(f"💬 Ответ на донат: {response_text}")
            
            if torch.cuda.is_available(): 
                torch.cuda.empty_cache()
            
            # TTS с ником в начале
            tts_text = f"{nickname}, {response_text}"
            audio_path = os.path.join(AUDIO_TEMP_DIR, f"donate_{int(time.time())}.wav")
            
            # Используем happy эмоцию для донатов
            success = self.ai_voice.synthesize_speech(tts_text, audio_path, "happy")
            
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            
            if success and self.vtube_loop:
                print(f"🔊 [ДОНАТ] Говорит...")
                # Анимация триггерится в send_audio_to_vtube()
                try:
                    start_subtitle(response_text, audio_path)
                except:
                    pass
                send_audio_to_vtube(audio_path, response_text, self.vtube_loop, "happy")
                try:
                    stop_subtitle()
                except:
                    pass
            
            # Удаляем аудиофайл
            try:
                if os.path.exists(audio_path):
                    os.remove(audio_path)
            except:
                pass
            
            last_activity_time = time.time()
            
        except Exception as e:
            print(f"❌ Ошибка обработки доната: {e}")
        finally:
            is_generating_llm = False

    def _run_stt_comment(self, context_text, topic="", collab_name="", prompt_text=""):
        """
        🎤 STT КОММЕНТАРИЙ: Специальный промпт для реакции на видео или коллаб
        Не идёт через обычный generate_response — свой промпт!
        """
        global is_generating_llm, last_activity_time

        is_generating_llm = True
        try:
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

            topic_line = ""
            if topic:
                topic_line = f"\nСейчас на стриме: {topic}"

            if collab_name:
                # 🎤 КОЛЛАБ ПРОМПТ
                system_prompt = f"""Ты — Милли. AI-ведьмочка, стримерша. Самовлюблённая королева, нарцисска с шармом.
Ты на коллаб-стриме с {collab_name}! Она твоя подруга.{topic_line}

📌 ПРАВИЛА:
- ВСЕГДА НАЧИНАЙ ответ с обращения "{collab_name}" или "{collab_name},"!
- НИКОГДА не пиши своё имя "Милли" в ответе!
- {collab_name} — твоя подруга, будь дружелюбна но В СВОЁМ стиле
- Подкалывай ласково, шути, поддерживай — с надменным шармом
- ОТВЕЧАЙ НА СОДЕРЖАНИЕ того что она сказала!
- 1 предложение, коротко
- Женский род, русский язык

💬 ПРИМЕРЫ:
{collab_name}: "я сегодня купила новое платье"
Ответ: "{collab_name}, платье? Надеюсь не пытаешься меня переплюнуть, это невозможно~"

{collab_name}: "смотрите какой милый кот"
Ответ: "{collab_name}, мило, но я всё равно милее любого кота, правда?"

{collab_name}: "привет всем, рада быть тут"
Ответ: "{collab_name}! Наконец-то достойная компания, дорогая~" """
                user_content = f"{collab_name} говорит: {context_text}"
            else:
                # 📺 ОБЫЧНЫЙ ПРОМПТ для видео
                system_prompt = f"""Ты — Милли. AI-ведьмочка, стримерша. Самовлюблённая королева, нарцисска с шармом.
Ты смотришь видео на стриме и комментируешь его ВСЛУХ для зрителей.{topic_line}

📌 ПРАВИЛА КОММЕНТАРИЯ:
- Прокомментируй КОНКРЕТНО то что услышала — НЕ общие фразы!
- Согласись, поспорь, удивись или пошути над СОДЕРЖАНИЕМ
- 1 предложение, коротко и дерзко
- Женский род, русский язык
- Будь в характере: надменная, саркастичная ведьмочка

💬 ПРИМЕРЫ:
В видео: "нужно стримить каждый день по расписанию"
Милли: "Расписание? Я стримлю когда захочу, и букашки всё равно приползут."

В видео: "мы построили замок в Майнкрафте за 3 часа"
Милли: "Три часа на замок? Я бы наколдовала за секунду, жалкие людишки."

В видео: "воровство стало огромной проблемой на сервере"
Милли: "Хех, воры? На моём сервере я бы просто прокляла каждого, кто посмеет украсть." """
                if prompt_text:
                    user_content = prompt_text
                else:
                    user_content = f"В видео говорят: {context_text}"

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ]

            llm_start = time.time()

            from prompt import USE_VLLM, clean_response, detect_emotion, parse_emotion_tag
            if USE_VLLM:
                from prompt import generate_via_vllm
                response_text = generate_via_vllm(
                    messages,
                    max_tokens=60,
                    min_tokens=10,
                    temperature=0.7,
                    top_p=0.85,
                    repetition_penalty=1.1,
                )
            else:
                text_input = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
                model_inputs = self.tokenizer([text_input], return_tensors="pt").to(self.model.device)
                with torch.no_grad():
                    generated_ids = self.model.generate(
                        model_inputs.input_ids,
                        max_new_tokens=60,
                        temperature=0.7, top_p=0.85, top_k=20,
                        repetition_penalty=1.15, do_sample=True,
                        pad_token_id=self.tokenizer.eos_token_id
                    )
                response_text = self.tokenizer.batch_decode(generated_ids, skip_special_tokens=True)[0]

            emotion, response_text = parse_emotion_tag(response_text)
            response_text = clean_response(response_text)

            if emotion == 'neutral':
                detected = detect_emotion(response_text)
                if detected != 'neutral':
                    emotion = detected

            llm_elapsed = time.time() - llm_start
            print(f"🎤 STT ответ ({llm_elapsed:.2f}с): {response_text}", flush=True)

            # ═══════════════════════════════════════════════════════
            # ШАГ 2: TTS
            # ═══════════════════════════════════════════════════════
            if torch.cuda.is_available():
                torch.cuda.synchronize()
                torch.cuda.empty_cache()

            audio_path = os.path.join(AUDIO_TEMP_DIR, f"stt_{int(time.time())}.wav")
            success = self.ai_voice.synthesize_speech(response_text, audio_path, emotion)

            if torch.cuda.is_available():
                torch.cuda.empty_cache()

            if success:
                queue_audio_for_playback(
                    audio_path, response_text, emotion, "stt",
                    cleanup_paths=[audio_path]
                )
            else:
                print("❌ STT TTS не удалось")

        except Exception as e:
            print(f"❌ STT comment ошибка: {e}")
            import traceback
            traceback.print_exc()
        finally:
            is_generating_llm = False


def add_message(msg_data):
    """Добавляет сообщение в обычную очередь"""
    message_queue.put(msg_data)


def add_priority_event(event_data):
    """
    🔥 Добавляет событие в ПРИОРИТЕТНУЮ очередь.
    Используется для подписок и донатов.
    """
    priority_queue.put(event_data)
    print(f"[PRIORITY] Event added: {event_data.get('type', 'unknown')}")