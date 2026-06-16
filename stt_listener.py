# -*- coding: utf-8 -*-
"""
🎤 STT Listener — Милли слушает звук с ПК
==========================================
Захватывает системный звук (WASAPI loopback через soundcard),
распознаёт речь через faster-whisper, и рандомно реагирует.

Запуск:
    pip install faster-whisper soundcard
    python stt_listener.py

Логи:
    - Все распознанные фразы
    - Обнаружение тишины / конца фразы
    - Содержимое чанков
    - Что выбрано для реакции
"""

import os
import sys
import time
import json
import warnings
import wave
import random
import re
import numpy as np
import soundcard as sc
try:
    import noisereduce as nr
    HAS_NOISEREDUCE = True
except ImportError:
    HAS_NOISEREDUCE = False
from datetime import datetime
from faster_whisper import WhisperModel

# 🔇 Путь к файлу-флагу, который создаётся при проигрывании аудио
_STT_MUTE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stt_mute.flag")


# Убираем спам от soundcard
os.environ["PYTHONWARNINGS"] = "ignore"
warnings.filterwarnings("ignore")

# ============ НАСТРОЙКИ ============

# STT модель
WHISPER_MODEL = "large-v3-turbo"  # turbo = large-v3 точность, medium скорость (~3GB VRAM int8)
WHISPER_DEVICE = "cuda"      # cuda или cpu
WHISPER_COMPUTE = "int8"     # int8 = меньше VRAM

# Аудио захват
SAMPLE_RATE = 16000          # Whisper требует 16kHz

# VAD / пауза
SILENCE_THRESHOLD = 1.1      # секунд тишины = конец фразы
RMS_THRESHOLD = 0.003        # порог громкости для детекции речи
MIN_SPEECH_DURATION = 0.5    # минимум секунд речи для обработки
MAX_CHUNK_DURATION = 12.0    # макс секунд одного чанка (принудительная нарезка)

# Контекст
CONTEXT_WINDOW = 5           # хранить N последних фраз
REACTION_CHANCE = 0.40       # 40% шанс реагировать
COOLDOWN_SECONDS = 15        # секунд между реакциями
WAKE_WORD = "милли"          # 100% реакция (для loopback режима)

# Wake words для Режима Создателя (fuzzy matching — STT часто коверкает имена)
# ВАЖНО: проверяется только НАЧАЛО фразы! Порядок важен — длинные сначала.
WAKE_WORDS_CREATOR = [
    # Точные
    "милли", "мили",
    # STT коверкает имена — добавляем все варианты
    "миллион",  # "Милли" → "Миллион" (частая ошибка!)
    "милиа",   # "Милли" → "Милиа"
    "миллии", "мильи", "мильли",
    "милая", "мия", "милю", "милей", "миля",
    "мири", "мели", "мелли", "мэли", "мэлли",
    "мил", "милл",
    "оля", "аля",
    "мине", "мину", "или",
    # Украинские варианты (STT иногда переключается)
    "міллі", "мілі", "мілля",
    # Английские варианты
    "milly", "mili", "mill", "mil", "mely", "meely", "milli", "melly",
    "million",  # "Milly" → "Million"
]

# Интеграция с processing.py
PRIORITY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "priority_events.json")

# ============ ГЛОБАЛЬНЫЕ ============

context_buffer = []  # последние N фраз
last_reaction_time = 0
whisper_model = None
is_running = True
current_topic = ""  # тема стрима (задаётся через консоль)
_post_mute_time = [0]  # [0] чтобы мутабельный без global
collab_name = ""  # имя собеседника в коллабе (пусто = обычный режим)
_saved_chance = 0.40  # сохранённый шанс до коллаба
_saved_cooldown = 15  # сохранённый кулдаун до коллаба
denoise_enabled = True  # 🔇 Шумоподавление вкл по умолчанию


# ============ УТИЛИТЫ ============

def log(emoji, msg):
    """Красивый лог с временем"""
    ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    print(f"[{ts}] {emoji} {msg}", flush=True)


def compute_rms(audio_chunk):
    """Вычисляет RMS (громкость). Для многоканального звука берет среднее."""
    if len(audio_chunk.shape) > 1:
        # Если пришло стерео/многоканал, считаем RMS для каждого канала и берем макс.
        channel_rms = [np.sqrt(np.mean(ch.astype(np.float32) ** 2)) for ch in audio_chunk.T]
        return max(channel_rms)
    return np.sqrt(np.mean(audio_chunk.astype(np.float32) ** 2))


def normalize_audio(audio_data):
    """Нормализует аудио до пикового уровня 0.9 (для тихих микрофонов вроде Parsec)"""
    peak = np.max(np.abs(audio_data))
    if peak > 0.001:
        return audio_data * (0.9 / peak)
    return audio_data


def denoise_audio(audio_data, sr=SAMPLE_RATE):
    """Убирает фоновый шум из аудио через noisereduce (RNN-based)"""
    if not HAS_NOISEREDUCE or not denoise_enabled:
        return audio_data
    try:
        cleaned = nr.reduce_noise(
            y=audio_data,
            sr=sr,
            stationary=True,      # быстрый режим для постоянных шумов (вентили, гул)
            prop_decrease=0.8,    # убираем 80% шума, сохраняем голос
            n_fft=512,            # маленький FFT для быстрой обработки
        )
        return cleaned.astype(np.float32)
    except Exception as e:
        log("⚠️", f"Ошибка шумоподавления: {e}")
        return audio_data


def contains_wake_word(text):
    """Проверяет начинается ли текст с wake word (только НАЧАЛО фразы!)"""
    text_lower = text.lower().strip()
    # Убираем пунктуацию в начале (иногда STT добавляет тире, кавычки итд)
    text_lower = text_lower.lstrip('- \"\'—–«».,!?')
    for w in WAKE_WORDS_CREATOR:
        if text_lower.startswith(w):
            return True
    return False


def extract_after_wake_word(text):
    """Извлекает текст ПОСЛЕ wake word (только если wake word в НАЧАЛЕ)"""
    text_lower = text.lower().strip()
    text_stripped = text.strip()
    # Убираем пунктуацию в начале
    leading_junk = 0
    for ch in text_stripped:
        if ch in '- \"\'—–«».,!?':
            leading_junk += 1
        else:
            break
    text_clean = text_stripped[leading_junk:]
    text_clean_lower = text_clean.lower()
    
    for w in WAKE_WORDS_CREATOR:
        if text_clean_lower.startswith(w):
            after = text_clean[len(w):].strip(" ,!.?")
            return after
    return ""


# ============ STT ОБРАБОТКА ============

def init_whisper():
    """Загружает модель faster-whisper"""
    global whisper_model

    log("🧠", f"Загрузка faster-whisper ({WHISPER_MODEL}, {WHISPER_COMPUTE})...")

    try:
        from faster_whisper import WhisperModel
        whisper_model = WhisperModel(
            WHISPER_MODEL,
            device=WHISPER_DEVICE,
            compute_type=WHISPER_COMPUTE,
        )
        log("✅", f"Модель загружена! ({WHISPER_DEVICE}, {WHISPER_COMPUTE})")
        return True
    except Exception as e:
        log("❌", f"Ошибка загрузки whisper: {e}")
        log("💡", "pip install faster-whisper")
        return False


def transcribe(audio_data):
    """Распознаёт аудио через faster-whisper"""
    if whisper_model is None:
        return ""

    try:
        # log("🧠", f"Whisper transcribing {len(audio_data)} samples...")
        segments, info = whisper_model.transcribe(
            audio_data,
            beam_size=5,
            language="ru",
            task="transcribe"
        )
        
        text_parts = []
        for segment in segments:
            text_parts.append(segment.text)
        
        text = " ".join(text_parts).strip()
        text_lower = text.lower()
        
        # --- ФИЛЬТР ВОЗВРАТНОГО МУСОРА (Whisper Hallucinations) ---
        GARBAGE_PHRASES = [
            "спасибо за внимание",
            "субтитры сделаны",
            "субтитры создавал",
            "редактор субтитров",
            "продолжение следует",
            "смотреть до конца",
            "подписывайтесь на канал",
            "ставь лайк",
            "нажмите на колокольчик",
            "игорь негода",
            "с вами был",
            "до скорых встреч",
            "до новых встреч",
            "перевод",
            "озвучка",
        ]
        
        is_garbage = False
        for phrase in GARBAGE_PHRASES:
            if phrase in text_lower:
                is_garbage = True
                break
                
        # Игнорируем слишком короткий текст без букв (буквы + цифры)
        import re
        if not re.search('[a-zA-Zа-яА-ЯёЁ0-9]', text):
            is_garbage = True
            
        # Игнорируем если очень короткое 1-2 символа
        letters_only = re.sub(r'[^a-zA-Zа-яА-ЯёЁ0-9]', '', text)
        if len(letters_only) < 3:
            is_garbage = True

        if is_garbage:
            # log("👂", f"[МУСОР ОТФИЛЬТРОВАН]: {text}")
            return ""

        if text:
            # log("👂", f"Whisper распознал: {text}")
            pass
            
        return text
    except Exception as e:
        log("❌", f"Ошибка STT: {e}")
        return ""


# ============ РЕАКЦИЯ ============

def should_react(text):
    """Решает, реагировать ли на фразу"""
    global last_reaction_time

    now = time.time()

    # Проверяем кулдаун
    if now - last_reaction_time < COOLDOWN_SECONDS:
        remaining = COOLDOWN_SECONDS - (now - last_reaction_time)
        log("⏳", f"Кулдаун: {remaining:.0f}с осталось")
        return False, "cooldown"

    text_lower = text.lower()

    # Wake word = 100% (\b = граница слова, чтобы "миллион" не срабатывал)
    if re.search(r'\b' + re.escape(WAKE_WORD) + r'\b', text_lower):
        last_reaction_time = now
        return True, "wake_word"

    # Рандомный шанс
    roll = random.random()
    if roll < REACTION_CHANCE:
        last_reaction_time = now
        return True, f"random ({roll:.2f} < {REACTION_CHANCE})"

    return False, f"skip ({roll:.2f} >= {REACTION_CHANCE})"


def react_to_context():
    """Формирует контекст для реакции"""
    if not context_buffer:
        return None

    log("💬", "=== КОНТЕКСТ ДЛЯ РЕАКЦИИ ===")
    for i, phrase in enumerate(context_buffer[-CONTEXT_WINDOW:]):
        log("📝", f"  [{i+1}] {phrase}")
    log("💬", "=============================")

    return "\n".join(context_buffer[-CONTEXT_WINDOW:])


def send_to_processing(context_text, is_wake_word=False):
    """Отправляет STT реакцию в processing.py через файловую очередь"""
    topic_hint = ""
    if current_topic:
        topic_hint = f"\nТема стрима: {current_topic}"

    if is_wake_word:
        prompt = f"[К тебе обратились! Ответь коротко, 1 предложение.]{topic_hint}\nУслышано: {context_text}"
    else:
        prompt = (f"[Ты смотришь видео на стриме. Прокомментируй ИМЕННО то что услышала — "
                  f"согласись, поспорь или пошути над этим. "
                  f"1 предложение, коротко.]{topic_hint}\n"
                  f"В видео говорят: {context_text}")

    event = {
        "type": "stt_comment",
        "text": prompt,
        "context": context_text,
        "topic": current_topic,
        "collab_name": collab_name,
    }

    # Пишем в файловую очередь (как clip_console.py)
    events = []
    if os.path.exists(PRIORITY_FILE):
        try:
            with open(PRIORITY_FILE, 'r', encoding='utf-8') as f:
                events = json.load(f)
        except:
            events = []

    events.append(event)
    with open(PRIORITY_FILE, 'w', encoding='utf-8') as f:
        json.dump(events, f, ensure_ascii=False)

    log("📤", f"Отправлено в processing.py!")


def send_creator_message(text):
    """Отправляет речь создателя как высший приоритет"""
    prompt = (f"[Твой создатель ФУГАС (которого ты обожаешь) "
              f"только что сказал тебе голосом! "
              f"Ответь ему в своём стиле — нежно и с заботой. 1 предложение.]\n"
              f"ФУГАС ГОВОРИТ: {text}")
    event = {
        "type": "stt_comment",
        "text": prompt,
        "context": text,
        "topic": current_topic,
        "collab_name": collab_name,
    }
    
    events = []
    if os.path.exists(PRIORITY_FILE):
        try:
            with open(PRIORITY_FILE, 'r', encoding='utf-8') as f:
                events = json.load(f)
        except:
            events = []
            
    events.append(event)
    with open(PRIORITY_FILE, 'w', encoding='utf-8') as f:
        json.dump(events, f, ensure_ascii=False)
    log("📤", f"[Voice] Голосовое сообщение Создателя отправлено Милли!")

def update_creator_tablet(text):
    """Сохраняет текст в JSON для HTML виджета в OBS"""
    try:
        tablet_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "creator_speech.json")
        with open(tablet_file, 'w', encoding='utf-8') as f:
            json.dump({"text": text, "timestamp": time.time()}, f, ensure_ascii=False)
    except Exception as e:
        log("⚠️", f"Ошибка записи виджета: {e}")

# ============ ГЛАВНЫЙ ЦИКЛ (soundcard WASAPI loopback) ============

def listening_loop_soundcard(speaker):
    """Захват через soundcard с loopback=True — слышит ВСЁ на ПК"""
    import soundcard as sc
    global is_running

    log("🎤", "Начинаю слушать (soundcard WASAPI loopback)...")
    log("🔊", f"Устройство: {speaker.name}")
    log("📊", f"Пауза: {SILENCE_THRESHOLD}с | Шанс: {REACTION_CHANCE*100:.0f}% | "
            f"Кулдаун: {COOLDOWN_SECONDS}с | Wake: '{WAKE_WORD}'")

    block_duration = 0.1  # 100мс блоки
    block_samples = int(SAMPLE_RATE * block_duration)

    # Состояние
    speech_buffer = []
    silence_duration = 0
    is_speaking = False
    speech_start_time = 0
    chunk_id = 0

    try:
        # Получаем loopback микрофон от speaker
        loopback_mic = sc.get_microphone(
            id=str(speaker.name),
            include_loopback=True,
        )
        log("✅", f"Loopback микрофон: {loopback_mic.name}")

        with loopback_mic.recorder(
            samplerate=SAMPLE_RATE,
            channels=1,
        ) as recorder:
            log("✅", "Loopback запущен! Слушаю весь звук ПК...")
            print()

            while is_running:
                # Записываем блок
                data = recorder.record(numframes=block_samples)
                mono = data.flatten().astype(np.float32)

                # 🔇 Проверяем: Милли сейчас говорит?
                mute_flag = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stt_mute.flag")
                is_muted = os.path.exists(mute_flag)
                
                if is_muted:
                    if is_speaking:
                        is_speaking = False
                        speech_buffer = []
                        silence_duration = 0
                    _post_mute_time[0] = time.time()
                    continue
                
                # После мьюта ждём 1с чтобы буфер очистился
                if time.time() - _post_mute_time[0] < 1.0:
                    if is_speaking:
                        is_speaking = False
                        speech_buffer = []
                        silence_duration = 0
                    continue

                # VAD по RMS
                rms = compute_rms(mono)
                has_speech = rms > RMS_THRESHOLD

                if has_speech:
                    if not is_speaking:
                        is_speaking = True
                        speech_start_time = time.time()
                        speech_buffer = []
                        log("🟢", f"Речь обнаружена! (RMS: {rms:.5f})")

                    # Принудительная нарезка по MAX_CHUNK_DURATION
                    current_speech_dur = time.time() - speech_start_time
                    if current_speech_dur >= MAX_CHUNK_DURATION:
                        log("✂️", f"Принудительная нарезка: {current_speech_dur:.1f}с >= {MAX_CHUNK_DURATION}с")
                        # Обрабатываем накопленное
                        full_audio = np.concatenate(speech_buffer)
                        chunk_id += 1
                        audio_duration = len(full_audio) / SAMPLE_RATE
                        log("📦", f"Чанк #{chunk_id}: {audio_duration:.1f}с, "
                                f"{len(full_audio)} сэмплов")
                        full_audio = denoise_audio(full_audio)
                        log("🧠", f"Распознаю чанк #{chunk_id}...")
                        t0 = time.time()
                        text = transcribe(full_audio)
                        stt_time = time.time() - t0
                        if text:
                            log("📝", f"Чанк #{chunk_id} [{stt_time:.1f}с]: \"{text}\"")
                            context_buffer.append(text)
                            if len(context_buffer) > CONTEXT_WINDOW * 2:
                                context_buffer[:] = context_buffer[-CONTEXT_WINDOW:]
                            react, reason = should_react(text)
                            if react:
                                log("🎯", f"РЕАКЦИЯ! ({reason})")
                                log("🔥", f">>> Милли ответит на:")
                                log("🔥", f"    \"{text[-200:]}\"")
                                send_to_processing(text, is_wake_word=(reason == "wake_word"))
                            else:
                                log("💤", f"Пропуск ({reason})")
                        else:
                            log("🔇", f"Чанк #{chunk_id}: пусто (шум/музыка)")
                        # Начинаем новый чанк БЕЗ сброса is_speaking
                        speech_buffer = []
                        speech_start_time = time.time()
                        continue

                    speech_buffer.append(mono)
                    silence_duration = 0

                else:
                    if is_speaking:
                        # 🔥 ПРОВЕРКА НА MUTE В ПРОЦЕССЕ РЕЧИ (если Милли перебила)
                        if os.path.exists(_STT_MUTE_PATH):
                            log("🔇", "Милли говорит (Mute Flag) - прерывание записи")
                            is_speaking = False
                            speech_buffer = []
                            silence_duration = 0
                            continue
                            
                        silence_duration += block_duration
                        speech_buffer.append(mono)  # добавляем хвост тишины


                        if silence_duration >= SILENCE_THRESHOLD:
                            # КОНЕЦ ФРАЗЫ!
                            speech_duration = time.time() - speech_start_time
                            chunk_id += 1

                            log("🔴", f"Тишина {silence_duration:.1f}с → "
                                    f"Конец фразы (длительность: {speech_duration:.1f}с)")

                            if speech_duration < MIN_SPEECH_DURATION:
                                log("⏭️", f"Слишком короткая ({speech_duration:.1f}с), пропуск")
                                is_speaking = False
                                speech_buffer = []
                                silence_duration = 0
                                continue

                            # Собираем аудио
                            full_audio = np.concatenate(speech_buffer)
                            audio_duration = len(full_audio) / SAMPLE_RATE

                            log("📦", f"Чанк #{chunk_id}: {audio_duration:.1f}с, "
                                    f"{len(full_audio)} сэмплов")

                            # STT
                            full_audio = denoise_audio(full_audio)
                            log("🧠", f"Распознаю чанк #{chunk_id}...")
                            t0 = time.time()
                            text = transcribe(full_audio)
                            stt_time = time.time() - t0

                            if text:
                                log("📝", f"Чанк #{chunk_id} [{stt_time:.1f}с]: \"{text}\"")

                                context_buffer.append(text)
                                if len(context_buffer) > CONTEXT_WINDOW * 2:
                                    context_buffer[:] = context_buffer[-CONTEXT_WINDOW:]

                                react, reason = should_react(text)

                                if react:
                                    log("🎯", f"РЕАКЦИЯ! ({reason})")
                                    log("🔥", f">>> Милли ответит на:")
                                    log("🔥", f"    \"{text[-200:]}\"")
                                    send_to_processing(text, is_wake_word=(reason == "wake_word"))
                                else:
                                    log("💤", f"Пропуск ({reason})")
                            else:
                                log("🔇", f"Чанк #{chunk_id}: пусто (шум/музыка)")

                            # Сброс
                            is_speaking = False
                            speech_buffer = []
                            silence_duration = 0
                            continue

                        speech_buffer.append(mono)
                        silence_duration = 0

    except KeyboardInterrupt:
        log("🛑", "Остановлено")
    except Exception as e:
        log("❌", f"Ошибка: {e}")
        import traceback
        traceback.print_exc()


    except KeyboardInterrupt:
        log("🛑", "Остановлено")
    except Exception as e:
        log("❌", f"Ошибка: {e}")
        import traceback
        traceback.print_exc()


def listening_loop_creator_mic(mic):
    """
    Захват с микрофона создателя — ДВУХФАЗНАЯ система:
    Фаза 1: Пассивное прослушивание → ловим wake word (Милли/Мили/Милая...)
    Фаза 2: Запись полной фразы → отправляем Милли
    """
    global is_running

    log("🎤", f"Режим [Голосовая активация] запущен! Микрофон: {mic.name}")
    log("📊", "Калибрую шумы микрофона (2 сек тишины)...")

    block_duration = 0.1  # 100мс блоки
    block_samples = int(SAMPLE_RATE * block_duration)

    # === Авто-калибровка: замеряем фоновый шум 2 секунды ===
    noise_samples = []
    try:
        with mic.recorder(samplerate=SAMPLE_RATE, channels=1) as cal_rec:
            for _ in range(20):  # 20 блоков * 0.1с = 2 секунды
                data = cal_rec.record(numframes=block_samples)
                mono = data.flatten().astype(np.float32)
                noise_samples.append(compute_rms(mono))
    except Exception as e:
        log("⚠️", f"Ошибка калибровки: {e}")
        noise_samples = [0.003]

    noise_floor = max(noise_samples) if noise_samples else 0.003
    
    # Если шум экстремальный (например 0.4 как у юзера), мы не можем его просто игнорировать.
    # Используем адаптивный порог: шум + дельта
    if noise_floor > 0.6:
        log("⚠️", f"КРИТИЧЕСКИЙ ШУМ ({noise_floor:.5f})!")
        log("⚠️", "Микрофон может быть неисправен или выбран не тот канал.")
        noise_floor = 0.6 # Все же ставим предел здравого смысла

    # Порог речи: шум * 1.5 (минимум +0.02)
    mic_threshold = noise_floor * 1.5 + 0.015
    if mic_threshold < 0.005: mic_threshold = 0.005
    
    log("✅", f"Фоновый шум: {noise_floor:.5f} → Порог речи: {mic_threshold:.5f} (с запасом 50%)")
    log("🔑", f"Wake words: {', '.join(WAKE_WORDS_CREATOR[:6])}...")
    log("💡", "Скажи 'Милли' + фраза. Она услышит и ответит!")
    print()

    # === Состояние системы ===
    PHASE_LISTENING = 1   # Пассивное прослушивание (ищем wake word)
    PHASE_RECORDING = 2   # Запись полной фразы (после wake word)

    phase = PHASE_LISTENING
    speech_buffer = []
    silence_duration = 0
    is_speaking = False
    speech_start_time = 0
    _post_mute_time_local = [0.0]
    last_rms_print = time.time()
    no_signal_start = time.time()

    # Для Фазы 2: текст, который уже был распознан вместе с wake word
    wake_word_tail = ""

    log("🎤", f"Запуск записи с {mic.name}...")
    log("📊", "Монитор RMS запущен. Если цифры не меняются - звука нет.")

    _first_block = True
    
    try:
        # Принудительно открываем как моно для простоты
        log("☢️", "ЯДЕРНЫЙ РЕЖИМ: Вся логика порогов отключена.")
        log("☢️", "Просто записываю по 3 секунды и сразу расшифровываю.")
        log("📁", "Аудио сохраняется в 'last_rec.wav' — послушай его, если будет тишина.")

        with mic.recorder(samplerate=SAMPLE_RATE, channels=1) as recorder:
            while is_running:
                # 🔇 Если Милли говорит — пропускаем запись (не пишем мусор)
                if os.path.exists(_STT_MUTE_PATH):
                    # Читаем и выбрасываем данные чтобы буфер не копился
                    recorder.record(numframes=SAMPLE_RATE * 1)
                    time.sleep(0.2)
                    continue
                
                log("🎙️", "Запись (3 сек)... Поговори сейчас!")
                
                # Записываем ровно 3 секунды (48000 фреймов при 16кГц)
                data = recorder.record(numframes=SAMPLE_RATE * 3)
                
                # 🔇 Если Милли начала говорить ВО ВРЕМЯ записи — выбрасываем
                if os.path.exists(_STT_MUTE_PATH):
                    log("🔇", "Милли говорит — запись выброшена")
                    continue
                
                mono = data.flatten().astype(np.float32)
                rms = compute_rms(mono)
                
                log("📊", f"RMS записи: {rms:.5f}")
                
                # Сохраняем в WAV для проверки юзером
                try:
                    with wave.open("last_rec.wav", "wb") as wf:
                        wf.setnchannels(1)
                        wf.setsampwidth(2) # 16-bit
                        wf.setframerate(SAMPLE_RATE)
                        # Конвертируем float32 [-1, 1] в int16
                        wf.writeframes((mono * 32767).astype(np.int16).tobytes())
                except Exception as we:
                    log("❌", f"Не удалось сохранить WAV: {we}")

                # Шумоподавление + транскрибирование
                mono = denoise_audio(mono)
                text = transcribe(mono)
                if text:
                    # Фильтр "мусора" (галлюцинации Whisper при тишине)
                    garbage_keywords = [
                        "продолжение следует", "субтитров", "корректор", 
                        "сухиашвили", "синецкая", "спасибо за просмотр",
                        "подписывайтесь", "v.suh", "редактор а.", "на ирон"
                    ]
                    is_garbage = any(k in text.lower() for k in garbage_keywords)
                    
                    if not is_garbage:
                        log("👂", f"УСЛЫШАЛА: {text}")
                        # ПЛАНШЕТ: Показываем всё (слово в слово), что не мусор
                        update_creator_tablet(text)
                        
                        # Проверка на китсуне/милли (для ответа ИИ)
                        if contains_wake_word(text):
                            log("✨", "WAKE WORD ХИТ!")
                            phrase = extract_after_wake_word(text)
                            
                            # Отправляем в обработку (только если есть имя)
                            send_creator_message(phrase if phrase else "Слушаю...")
                            
                            with open("stt_output.txt", "w", encoding="utf-8") as f:
                                f.write(f"CREATOR: {phrase if phrase else 'Слушаю...'}")
                    else:
                        log("🗑️", f"Игнорирую мусор: {text}")
                else:
                    log("⏳", "Whisper ничего не распознал (тишина или шум)")

    except KeyboardInterrupt:
        log("🛑", "Остановлено")
    except Exception as e:
        log("❌", f"Ошибка микрофона: {e}")


# ============ MAIN ============

def main():
    global is_running

    print("=" * 60)
    print("🎤 STT LISTENER — Слух для Милли")
    print("=" * 60)
    print()
    print("Выбери режим работы:")
    print("  [1] Обычный (Слушать звук ПК, ролики, ютуб)")
    print("  [2] Планшет Создателя (Слушать твой реальный микрофон)")
    print()
    
    mode_input = input("Режим (1 или 2) [Enter = 1]: ").strip()
    
    try:
        import soundcard as sc
    except ImportError:
        log("❌", "Библиотека soundcard не установлена!")
        log("💡", "pip install soundcard")
        sys.exit(1)
        
    if mode_input == "2":
        # === РЕЖИМ 2: МИКРОФОН СОЗДАТЕЛЯ ===
        mics = sc.all_microphones(include_loopback=False)
        log("🎤", "Твои реальные микрофоны:")
        for i, m in enumerate(mics):
            default = " ⭐" if m == sc.default_microphone() else ""
            print(f"   [{i}] {m.name}{default}")
        print()
        
        default_mic = sc.default_microphone()
        log("❓", f"Использовать [{default_mic.name}]? (Enter=да, или номер):")
        user_input = input("   >>> ").strip()
        if user_input:
            try:
                idx = int(user_input)
                default_mic = mics[idx]
                log("✅", f"Выбрано: {default_mic.name}")
            except:
                pass
                
        if not init_whisper(): sys.exit(1)
        print()
        # Запускаем консоль ПОСЛЕ всех input()
        import threading
        threading.Thread(target=console_input_thread, daemon=True).start()
        try:
            listening_loop_creator_mic(default_mic)
        except KeyboardInterrupt:
            is_running = False
            log("🛑", "Выход...")
    else:
        # === РЕЖИМ 1: LOOPBACK ПК ===
        speakers = sc.all_speakers()
        log("🔊", "Устройства вывода (для loopback захвата):")
        for i, s in enumerate(speakers):
            default = " ⭐" if s == sc.default_speaker() else ""
            print(f"   [{i}] {s.name}{default}")
        print()

        default_speaker = sc.default_speaker()
        log("✅", f"Буду слушать всё системное аудио через: {default_speaker.name}")
        
        log("❓", f"Использовать [{default_speaker.name}]? (Enter=да, или номер устройства):")
        user_input = input("   >>> ").strip()
        if user_input:
            try:
                idx = int(user_input)
                default_speaker = speakers[idx]
                log("✅", f"Выбрано: {default_speaker.name}")
            except:
                pass
        print()

        if not init_whisper(): sys.exit(1)
        print()
        # Запускаем консоль ПОСЛЕ всех input()
        import threading
        threading.Thread(target=console_input_thread, daemon=True).start()
        try:
            listening_loop_soundcard(default_speaker)
        except KeyboardInterrupt:
            is_running = False
            log("🛑", "Выход...")


def console_input_thread():
    """Поток для команд в консоли"""
    global current_topic, REACTION_CHANCE, COOLDOWN_SECONDS, is_running, collab_name, _saved_chance, _saved_cooldown, denoise_enabled
    
    while is_running:
        try:
            cmd = input().strip()
            if not cmd:
                continue
            
            parts = cmd.split(" ", 1)
            command = parts[0].lower()
            
            if command == "topic":
                if len(parts) > 1:
                    current_topic = parts[1]
                    log("🎬", f"Тема: {current_topic}")
                else:
                    current_topic = ""
                    log("🎬", "Тема сброшена")
            
            elif command == "watch":
                # Режим просмотра — вкл/выкл мыслей
                wf = os.path.join(os.path.dirname(os.path.abspath(__file__)), "watch_mode.flag")
                if os.path.exists(wf):
                    os.remove(wf)
                    log("🍿", "Режим просмотра ВЫКЛ — мысли включены")
                else:
                    with open(wf, 'w') as f:
                        f.write('1')
                    log("🍿", "Режим просмотра ВКЛ — мысли отключены")
            
            elif command == "collab":
                # Режим коллаба — отвечает на всё
                if collab_name:
                    # Выключаем коллаб
                    collab_name = ""
                    REACTION_CHANCE = _saved_chance
                    COOLDOWN_SECONDS = _saved_cooldown
                    log("👋", f"Коллаб ВЫКЛ. Шанс: {REACTION_CHANCE*100:.0f}%, CD: {COOLDOWN_SECONDS}с")
                else:
                    # Включаем коллаб
                    name = parts[1].strip() if len(parts) > 1 else "Нелли"
                    collab_name = name
                    _saved_chance = REACTION_CHANCE
                    _saved_cooldown = COOLDOWN_SECONDS
                    REACTION_CHANCE = 1.0  # 100% реакция
                    COOLDOWN_SECONDS = 5   # короткий CD
                    # Авто-watch mode
                    wf = os.path.join(os.path.dirname(os.path.abspath(__file__)), "watch_mode.flag")
                    if not os.path.exists(wf):
                        with open(wf, 'w') as f:
                            f.write('1')
                    log("🎤", f"КОЛЛАБ ВКЛ: {name}! 100% реакция, CD=5с, мысли OFF")
            
            elif command == "chance":
                if len(parts) > 1:
                    REACTION_CHANCE = float(parts[1]) / 100
                    log("🎲", f"Шанс реакции: {REACTION_CHANCE*100:.0f}%")
            
            elif command == "cd":
                if len(parts) > 1:
                    COOLDOWN_SECONDS = int(parts[1])
                    log("⏱️", f"Кулдаун: {COOLDOWN_SECONDS}с")
            
            elif command == "denoise":
                denoise_enabled = not denoise_enabled
                state = "ВКЛ ✅" if denoise_enabled else "ВЫКЛ ❌"
                log("🔇", f"Шумоподавление: {state}")
                if not HAS_NOISEREDUCE:
                    log("⚠️", "noisereduce не установлен! pip install noisereduce")
            
            elif command == "help":
                print("═" * 40)
                print("🎮 КОМАНДЫ STT:")
                print("  collab <имя>    — коллаб режим (100% ответ)")
                print("  collab          — выключить коллаб")
                print("  watch           — вкл/выкл режим просмотра")
                print("  topic <тема>    — задать тему стрима")
                print("  topic           — сбросить тему")
                print("  chance <N>      — шанс реакции (%)")
                print("  cd <N>          — кулдаун (сек)")
                print("  denoise         — вкл/выкл шумоподавление")
                print("  quit            — выход")
                print("═" * 40)
            
            elif command in ("quit", "exit", "q"):
                is_running = False
                break
            
            else:
                log("❓", f"Неизвестная команда: {command} (набери help)")
        
        except EOFError:
            break
        except Exception as e:
            log("⚠️", f"Ошибка консоли: {e}")


if __name__ == "__main__":
    import threading
    # ВАЖНО: сначала main() читает режим и настройки,
    # потом запускаем консоль (чтобы не перехватывала ввод)
    main()
