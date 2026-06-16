# -*- coding: utf-8 -*-
"""
🔊 Тест: Non-Streaming vs Streaming (с буферизацией)
=====================================================
Исправленный стриминг:
- Предварительный буфер (2-3 чанка перед началом воспроизведения)
- Непрерывный sd.OutputStream (без пауз между чанками)
- Если буфер пуст — тишина (а не стоп)
"""
import requests
import time
import io
import struct
import sys
import threading
import collections

try:
    import sounddevice as sd
    import soundfile as sf
    import numpy as np
except ImportError:
    print("❌ Установи: pip install sounddevice soundfile numpy")
    sys.exit(1)

SERVER = "http://localhost:8001"

# ===== ВПИШИ СВОЮ ФРАЗУ СЮДА =====
TEXT = ("Знаете, сегодня я хочу рассказать вам одну очень интересную историю. "
       "Жила-была маленькая кибер-кицунэ по имени Милли, которая мечтала стать самой "
       "известной стримершей во всём интернете. Каждый день она просыпалась рано утром, "
       "чистила свои виртуальные хвостики и шла к компьютеру, чтобы поприветствовать своих "
       "любимых зрителей. Она говорила им добрые слова, рассказывала смешные шутки и играла "
       "с ними в разные игры. И вот однажды, в один прекрасный солнечный день, к ней пришёл "
       "её самый главный фанат — её создатель!")
# ==================================

PRE_BUFFER_CHUNKS = 3  # Накопить N чанков перед стартом воспроизведения

print("=" * 60)
print("🔊 ТЕСТ: Non-Streaming vs Streaming (буферизация)")
print(f"📝 Фраза: \"{TEXT}\"")
print("=" * 60)

# ============ 1. NON-STREAMING ============
print("\n🟦 [1/2] NON-STREAMING (полная генерация)...")
start = time.time()

r = requests.post(f"{SERVER}/tts", json={
    "text": TEXT,
    "emotion": "neutral",
}, timeout=120)

total_time_ns = time.time() - start

if r.status_code != 200:
    print(f"❌ Ошибка: {r.status_code} {r.text[:100]}")
    sys.exit(1)

data = r.json()
out_path = data.get("output_path", "")
dur = data.get("duration", 0)
gen = data.get("gen_time", 0)
rtf = data.get("rtf", 0)

print(f"   ✅ {dur:.1f}с аудио за {gen:.2f}с (RTF: {rtf:.3f})")
print(f"   ⏱️  Задержка до первого звука: {total_time_ns:.2f}с")

play_path = out_path
if play_path.startswith("/mnt/"):
    drive = play_path[5]
    rest = play_path[6:]
    play_path = f"{drive.upper()}:{rest}"

try:
    audio_data, samplerate = sf.read(play_path)
    print(f"   🔊 Воспроизведение...")
    sd.play(audio_data, samplerate)
    sd.wait()
    print(f"   ✅ Готово!")
except Exception as e:
    print(f"   ⚠️ {e}")

# ============ 2. STREAMING С БУФЕРОМ ============
print(f"\n🟩 [2/2] STREAMING (буфер {PRE_BUFFER_CHUNKS} чанков)...")

# Кольцевой буфер аудио сэмплов
audio_buffer = collections.deque()
buffer_lock = threading.Lock()
generation_done = threading.Event()
playback_started = threading.Event()
first_play_time = [None]

stream_stats = {
    "first_chunk_ms": None,
    "play_start_ms": None,
    "chunks": 0,
    "total_samples": 0,
    "sr": 24000,
    "underruns": 0,
}


def audio_callback(outdata, frames, time_info, status):
    """Callback для sd.OutputStream — вызывается аудио-драйвером"""
    with buffer_lock:
        available = len(audio_buffer)

    if available >= frames:
        # Есть данные — берём из буфера
        samples = []
        with buffer_lock:
            for _ in range(min(frames, len(audio_buffer))):
                samples.append(audio_buffer.popleft())
        arr = np.array(samples, dtype=np.float32)
        if len(arr) < frames:
            arr = np.concatenate([arr, np.zeros(frames - len(arr), dtype=np.float32)])
        outdata[:, 0] = arr

        if first_play_time[0] is None:
            first_play_time[0] = time.time()
    elif generation_done.is_set() and available == 0:
        # Генерация закончилась и буфер пуст — тишина (завершение)
        outdata[:, 0] = np.zeros(frames, dtype=np.float32)
        raise sd.CallbackStop()
    elif available > 0:
        # Что-то есть, но меньше frames
        samples = []
        with buffer_lock:
            while audio_buffer:
                samples.append(audio_buffer.popleft())
        arr = np.array(samples, dtype=np.float32)
        padded = np.zeros(frames, dtype=np.float32)
        padded[:len(arr)] = arr
        outdata[:, 0] = padded
    else:
        # Буфер пуст, но генерация ещё идёт — тишина (underrun)
        outdata[:, 0] = np.zeros(frames, dtype=np.float32)
        stream_stats["underruns"] += 1


start = time.time()
chunks_received = 0

try:
    r = requests.post(f"{SERVER}/tts/stream", json={
        "text": TEXT,
        "emotion": "neutral",
    }, timeout=120, stream=True)

    if r.status_code != 200:
        print(f"❌ Ошибка: {r.status_code}")
        sys.exit(1)

    buffer_bytes = b""
    expected_size = None
    output_stream = None

    for raw_chunk in r.iter_content(chunk_size=4096):
        buffer_bytes += raw_chunk

        while True:
            if expected_size is None:
                if len(buffer_bytes) >= 4:
                    expected_size = struct.unpack('<I', buffer_bytes[:4])[0]
                    buffer_bytes = buffer_bytes[4:]
                else:
                    break

            if expected_size is not None and len(buffer_bytes) >= expected_size:
                wav_bytes = buffer_bytes[:expected_size]
                buffer_bytes = buffer_bytes[expected_size:]
                expected_size = None

                buf = io.BytesIO(wav_bytes)
                audio_chunk, sr = sf.read(buf)
                audio_chunk = audio_chunk.astype(np.float32)

                # Моно
                if audio_chunk.ndim > 1:
                    audio_chunk = audio_chunk[:, 0]

                chunks_received += 1
                stream_stats["chunks"] = chunks_received
                stream_stats["total_samples"] += len(audio_chunk)
                stream_stats["sr"] = sr

                if stream_stats["first_chunk_ms"] is None:
                    stream_stats["first_chunk_ms"] = (time.time() - start) * 1000
                    print(f"   📦 Первый чанк получен: {stream_stats['first_chunk_ms']:.0f}мс")

                # Добавляем сэмплы в буфер
                with buffer_lock:
                    audio_buffer.extend(audio_chunk.tolist())

                # Запускаем воспроизведение после PRE_BUFFER_CHUNKS
                if chunks_received == PRE_BUFFER_CHUNKS and output_stream is None:
                    stream_stats["play_start_ms"] = (time.time() - start) * 1000
                    print(f"   🔊 Старт воспроизведения (буфер: {PRE_BUFFER_CHUNKS} чанков): {stream_stats['play_start_ms']:.0f}мс")
                    output_stream = sd.OutputStream(
                        samplerate=sr,
                        channels=1,
                        dtype='float32',
                        callback=audio_callback,
                        blocksize=1024,
                    )
                    output_stream.start()
            else:
                break

    # Если получили < PRE_BUFFER_CHUNKS чанков, запускаем с тем что есть
    if output_stream is None and chunks_received > 0:
        stream_stats["play_start_ms"] = (time.time() - start) * 1000
        print(f"   🔊 Старт воспроизведения (буфер: {chunks_received} чанков): {stream_stats['play_start_ms']:.0f}мс")
        output_stream = sd.OutputStream(
            samplerate=sr,
            channels=1,
            dtype='float32',
            callback=audio_callback,
            blocksize=1024,
        )
        output_stream.start()

    generation_done.set()

    # Ждём пока доиграет
    if output_stream:
        # Ждём пока буфер опустеет
        while True:
            with buffer_lock:
                remaining = len(audio_buffer)
            if remaining == 0:
                break
            time.sleep(0.1)
        time.sleep(0.5)  # Добавляем чуть-чуть для flush
        output_stream.stop()
        output_stream.close()

    total_time_stream = time.time() - start
    total_dur = stream_stats["total_samples"] / stream_stats["sr"]

    print(f"\n   ✅ Streaming завершён!")
    print(f"   📊 {stream_stats['chunks']} чанков | {total_dur:.1f}с аудио")
    print(f"   ⚡ TTFA (получен): {stream_stats['first_chunk_ms']:.0f}мс")
    print(f"   🔊 TTFA (звук): {stream_stats['play_start_ms']:.0f}мс")
    print(f"   ⏱️  Общее время: {total_time_stream:.2f}с")
    if stream_stats["underruns"] > 0:
        print(f"   ⚠️  Underruns (буфер пуст): {stream_stats['underruns']}")

except Exception as e:
    print(f"   ❌ Ошибка: {e}")
    import traceback
    traceback.print_exc()
    generation_done.set()

# ============ СРАВНЕНИЕ ============
print("\n" + "=" * 60)
print("📊 СРАВНЕНИЕ")
print("=" * 60)
print(f"   Non-streaming: звук через {total_time_ns:.1f}с")
if stream_stats.get("play_start_ms"):
    ps = stream_stats["play_start_ms"]
    print(f"   Streaming:      звук через {ps:.0f}мс ({ps/1000:.1f}с)")
    speedup = total_time_ns / (ps / 1000)
    print(f"   ⚡ Стриминг начинает играть в {speedup:.1f}x раз быстрее!")
    if stream_stats["underruns"] > 0:
        print(f"   💡 Было {stream_stats['underruns']} underruns. Увеличь PRE_BUFFER_CHUNKS если заикается.")
    else:
        print(f"   ✅ Без заиканий!")
