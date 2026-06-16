# -*- coding: utf-8 -*-
"""
🚀 Qwen3-TTS Server (faster-qwen3-tts + CUDA Graphs + Streaming)
==================================================================
TTS сервер через andimarafioti/faster-qwen3-tts.
CUDA Graph capture → RTF ~0.36 на RTX 3090.
Streaming: POST /tts/stream → chunked WAV (первый чанк ~160мс).

Установка:
    pip install faster-qwen3-tts

Запуск:
    python tts_server_emotional.py

API:
    POST /tts       — полная генерация, сохраняет WAV
    POST /tts/stream — стриминг, отдаёт чанки по мере генерации
    GET  /emotions  — список эмоций
    GET  /health    — статус сервера

Тест:
    python test_tts_client.py
"""

import os
import sys
import io
import time
import torch
import numpy as np
import soundfile as sf
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import uvicorn

os.environ["TOKENIZERS_PARALLELISM"] = "false"
torch.set_float32_matmul_precision('high')

# ============ PATHS ============
PROJECT_DIR = Path(__file__).parent.resolve()
OUTPUT_DIR = PROJECT_DIR / "tts_output"
OUTPUT_DIR.mkdir(exist_ok=True)

# ============ MODEL SETTINGS ============
MODEL_NAME = "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"
SPEAKER = "Ono_anna"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# ============ STREAMING SETTINGS ============
CHUNK_SIZE = 7  # 7 шагов ≈ 583мс на чанк (быстрее первый звук)

# ============ VOICE INSTRUCTION ============
# Один промпт для ВСЕГО — голос Присциллы Барьель (Капелла) из Re:Zero
# Сэйю: Юкари Тамура — высокий, надменный, королевский тон
VOICE_INSTRUCTION = (
    "Haughty young anime princess. High-pitched, melodic, regal. "
    "Speaks as royalty addressing servants — effortlessly superior, condescending. "
    "Sweet surface hiding cruel amusement. Slow, deliberate, savoring each word. "
    "Spoiled, bratty inflections. Smug smile audible in every syllable."
)

# Все эмоции → один и тот же промпт
EMOTION_INSTRUCTIONS = {k: VOICE_INSTRUCTION for k in ["happy", "sad", "angry", "surprised", "neutral", "nervous"]}

# ============ STATS ============
stats = {"requests": 0, "stream_requests": 0, "total_audio_sec": 0.0, "total_gen_sec": 0.0}

app = FastAPI(title="Milly TTS Server (faster-qwen3-tts + CUDA Graphs)")

# Global model
model = None


def get_gpu_stats():
    """GPU статистика через nvidia-smi"""
    if not torch.cuda.is_available():
        return None
    try:
        import subprocess
        result = subprocess.run(
            ['nvidia-smi', '--query-gpu=temperature.gpu,utilization.gpu,memory.used,memory.total',
             '--format=csv,noheader,nounits'],
            capture_output=True, text=True, timeout=2
        )
        if result.returncode == 0:
            parts = result.stdout.strip().split(', ')
            if len(parts) >= 4:
                return {
                    'temp': int(parts[0]),
                    'util': int(parts[1]),
                    'vram_used': int(parts[2]),
                    'vram_total': int(parts[3]),
                }
    except Exception:
        pass
    return {
        'temp': -1, 'util': -1,
        'vram_used': int(torch.cuda.memory_allocated() / 1024**2),
        'vram_total': int(torch.cuda.get_device_properties(0).total_mem / 1024**2),
    }


def sanitize_text(text: str) -> str:
    """Фикс битого Unicode из WSL терминала"""
    text = str(text).strip()
    try:
        text = text.encode('utf-8', errors='surrogateescape').decode('utf-8', errors='replace')
    except Exception:
        text = text.encode('ascii', errors='ignore').decode('ascii')
    text = text.replace('\ufffd', '')
    if not text:
        raise ValueError("Пустой текст после санитизации")
    return text


class TTSRequest(BaseModel):
    text: str
    emotion: str = "neutral"
    output_path: str = ""
    custom_instruction: Optional[str] = None
    pad_silence: float = 0.0
    streaming: bool = False


def load_model():
    """Загрузка через faster-qwen3-tts (CUDA Graphs)"""
    global model

    print(f"⏳ Загрузка {MODEL_NAME} через faster-qwen3-tts...", file=sys.stderr)
    start = time.time()

    from faster_qwen3_tts import FasterQwen3TTS

    model = FasterQwen3TTS.from_pretrained(MODEL_NAME)

    vram = torch.cuda.max_memory_allocated() / 1024**3
    print(f"✅ Модель загружена | VRAM: {vram:.2f} ГБ | Время: {time.time()-start:.1f}с", file=sys.stderr)

    # Прогрев (CUDA Graph capture при первом вызове)
    print("🔥 Прогрев (CUDA Graph capture)...", file=sys.stderr)
    warmup_texts = [
        "Тест один два три четыре пять.",
        "Привет, как дела? Второй прогрев.",
        "Третий тестовый запуск для полного прогрева.",
    ]
    for i, wt in enumerate(warmup_texts, 1):
        print(f"   Прогрев {i}/{len(warmup_texts)}...", file=sys.stderr)
        model.generate_custom_voice(
            text=wt,
            language="Russian",
            speaker=SPEAKER,
            instruct=VOICE_INSTRUCTION,
        )

    vram_final = torch.cuda.max_memory_allocated() / 1024**3
    print(f"✅ Прогрев завершён | VRAM пик: {vram_final:.2f} ГБ", file=sys.stderr)
    print(f"🚀 Сервер готов! /tts (batch) + /tts/stream (streaming)", file=sys.stderr)


def generate_with_emotion(text: str, emotion: str, output_path: str,
                          custom_instruction: Optional[str] = None, pad_silence: float = 0.0):
    """Генерация (полная, не streaming)"""
    global model, stats

    print(f"\n🎭 [{emotion.upper()}] 📝 {text[:60]}{'...' if len(text) > 60 else ''}", file=sys.stderr)

    gpu_before = get_gpu_stats()
    if gpu_before:
        print(f"   GPU: {gpu_before['temp']}°C | {gpu_before['util']}% | {gpu_before['vram_used']}MB", file=sys.stderr)

    torch.cuda.synchronize()
    start = time.time()

    text = sanitize_text(text)

    # Определяем instruction по эмоции
    instruction = custom_instruction or EMOTION_INSTRUCTIONS.get(emotion, VOICE_INSTRUCTION)
    print(f"   🎭 Instruct: {instruction[:60]}...", file=sys.stderr)

    wavs, sr = model.generate_custom_voice(
        text=text,
        language="Russian",
        speaker=SPEAKER,
        instruct=instruction,
    )

    torch.cuda.synchronize()
    gen_time = time.time() - start

    audio = np.array(wavs[0]).squeeze().astype(np.float32)

    max_val = np.abs(audio).max()
    if max_val > 1.0:
        audio = audio / max_val

    fade_samples = int(sr * 0.015)
    if len(audio) > fade_samples * 2:
        audio[:fade_samples] *= np.linspace(0, 1, fade_samples)
        audio[-fade_samples:] *= np.linspace(1, 0, fade_samples)

    if pad_silence > 0:
        audio = np.concatenate((audio, np.zeros(int(sr * pad_silence), dtype=np.float32)))

    sf.write(output_path, audio, sr)

    duration = len(audio) / sr
    rtf = gen_time / duration if duration > 0 else 0
    vram_peak = torch.cuda.max_memory_allocated() / 1024**3

    stats["requests"] += 1
    stats["total_audio_sec"] += duration
    stats["total_gen_sec"] += gen_time

    gpu_after = get_gpu_stats()
    vram_str = f" | VRAM: {gpu_after['vram_used']}MB" if gpu_after else ""
    print(f"   ✅ {duration:.1f}с аудио за {gen_time:.1f}с | RTF: {rtf:.2f} | VRAM: {vram_peak:.2f} ГБ{vram_str}", file=sys.stderr)

    return {
        "duration": round(duration, 2),
        "gen_time": round(gen_time, 2),
        "rtf": round(rtf, 2),
        "vram_peak_gb": round(vram_peak, 2),
        "emotion": emotion,
        "output_path": output_path,
    }


def stream_generate_custom_voice(text: str):
    """
    Streaming генерация через faster-qwen3-tts.
    Пробует streaming API, если нет — fallback на полную генерацию.
    Yields: (chunk: np.ndarray, sample_rate: int)
    """
    global model

    text = sanitize_text(text)

    # Пробуем streaming API
    stream_method = None
    for method_name in ['generate_custom_voice_streaming', 'stream_generate_custom_voice']:
        if hasattr(model, method_name):
            stream_method = getattr(model, method_name)
            break

    if stream_method:
        for result in stream_method(
            text=text,
            language="Russian",
            speaker=SPEAKER,
            instruct=VOICE_INSTRUCTION,
            chunk_size=CHUNK_SIZE,
        ):
            # result может быть (audio, sr) или (audio, sr, timing)
            if isinstance(result, tuple) and len(result) >= 2:
                yield result[0], result[1]
            else:
                yield result, 24000
    else:
        # Fallback: генерируем целиком и отдаём одним чанком
        print("   ⚠️ Streaming API не найден, fallback на полную генерацию", file=sys.stderr)
        wavs, sr = model.generate_custom_voice(
            text=text,
            language="Russian",
            speaker=SPEAKER,
            instruct=VOICE_INSTRUCTION,
        )
        audio = np.array(wavs[0]).squeeze().astype(np.float32)
        yield audio, sr


@app.on_event("startup")
async def startup_event():
    load_model()


@app.post("/tts")
async def tts_endpoint(request: TTSRequest):
    try:
        out_path = request.output_path
        if out_path and ":" in out_path and "\\" in out_path:
            drive, rest = out_path.split(":", 1)
            out_path = f"/mnt/{drive.lower()}{rest.replace(chr(92), '/')}"
        elif not out_path:
            out_path = str(OUTPUT_DIR / f"tts_{int(time.time()*1000)}.wav")

        result = generate_with_emotion(
            request.text, request.emotion, out_path,
            request.custom_instruction, request.pad_silence
        )
        return {"status": "ok", **result}

    except Exception as e:
        import traceback
        print(f"❌ Error: {e}", file=sys.stderr)
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/tts/stream")
async def tts_stream_endpoint(request: TTSRequest):
    """
    Streaming TTS — отдаёт WAV чанки по мере генерации.
    Каждый чанк — полноценный WAV файл (можно сразу воспроизвести).
    Формат: [4 bytes: chunk_size_le][wav_bytes] повторяясь
    """
    try:
        text = sanitize_text(request.text)

        def generate_chunks():
            start = time.time()
            chunk_count = 0
            total_samples = 0
            first_chunk_time = None

            for chunk, sr in stream_generate_custom_voice(text):
                chunk_count += 1
                total_samples += len(chunk)

                if first_chunk_time is None:
                    first_chunk_time = time.time() - start

                # Конвертируем чанк в WAV bytes
                buf = io.BytesIO()
                sf.write(buf, chunk.astype(np.float32), sr, format='WAV')
                wav_bytes = buf.getvalue()

                # Отправляем размер + данные
                yield len(wav_bytes).to_bytes(4, 'little')
                yield wav_bytes

            # Финальная статистика в лог
            gen_time = time.time() - start
            duration = total_samples / sr if sr > 0 else 0
            rtf = gen_time / duration if duration > 0 else 0

            stats["stream_requests"] += 1
            stats["total_audio_sec"] += duration
            stats["total_gen_sec"] += gen_time

            ttfa_str = f"{first_chunk_time*1000:.0f}мс" if first_chunk_time else "N/A"
            print(f"   🔊 Stream: {chunk_count} чанков | {duration:.1f}с аудио за {gen_time:.1f}с | "
                  f"RTF: {rtf:.2f} | TTFA: {ttfa_str}", file=sys.stderr)

        print(f"\n🔊 [STREAM] 📝 {text[:60]}{'...' if len(text) > 60 else ''}", file=sys.stderr)

        return StreamingResponse(
            generate_chunks(),
            media_type="application/octet-stream",
            headers={
                "X-TTS-Speaker": SPEAKER,
                "X-TTS-Model": MODEL_NAME,
                "X-TTS-Backend": "faster-qwen3-tts (CUDA Graphs)",
            }
        )

    except Exception as e:
        import traceback
        print(f"❌ Stream Error: {e}", file=sys.stderr)
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/emotions")
async def get_emotions():
    return {
        "emotions": list(EMOTION_INSTRUCTIONS.keys()),
        "default": "neutral",
        "note": "1.7B CustomVoice + instruct промпт",
    }


@app.get("/health")
async def health():
    gpu = get_gpu_stats()
    avg_rtf = stats["total_gen_sec"] / stats["total_audio_sec"] if stats["total_audio_sec"] > 0 else 0
    return {
        "status": "ok",
        "model": MODEL_NAME,
        "speaker": SPEAKER,
        "backend": "faster-qwen3-tts (CUDA Graphs)",
        "streaming": True,
        "avg_rtf": round(avg_rtf, 3),
        "stats": stats,
        "gpu": gpu,
    }


if __name__ == "__main__":
    print("🚀 Starting TTS Server (faster-qwen3-tts + CUDA Graphs)...", file=sys.stderr)
    print(f"📍 Project: {PROJECT_DIR}", file=sys.stderr)
    print(f"🔗 API: http://0.0.0.0:8000/tts (batch) | /tts/stream (streaming)", file=sys.stderr)
    print(f"📖 Docs: http://0.0.0.0:8000/docs", file=sys.stderr)
    print(f"🎭 Speaker: {SPEAKER} | Backend: CUDA Graphs | RTF ~0.36", file=sys.stderr)
    uvicorn.run(app, host="0.0.0.0", port=8000)
