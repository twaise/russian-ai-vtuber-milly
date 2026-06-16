# -*- coding: utf-8 -*-
"""
🏋️ Бенчмарк: faster-qwen3-tts vs rekuenkdr
Отправляет несколько фраз на сервер и замеряет скорость.
"""
import requests
import time
import json

SERVER = "http://localhost:8001"

test_phrases = [
    "Привет, как дела?",
    "Это тестовая фраза для замера скорости генерации речи.",
    "Я Милли, и я самая красивая кибер-кицунэ во всей вселенной! Ты что, сомневаешься?",
    "Сегодня мы будем играть в Террарию, и я уверена, что всё пройдёт просто замечательно!",
    "Один два три четыре пять, вышел зайчик погулять.",
]

print("=" * 60)
print("🏋️  БЕНЧМАРК: faster-qwen3-tts (CUDA Graphs)")
print(f"🔗 Сервер: {SERVER}")
print("=" * 60)

# Проверяем health
try:
    r = requests.get(f"{SERVER}/health", timeout=5)
    health = r.json()
    print(f"📦 Модель: {health['model']}")
    print(f"🎭 Спикер: {health['speaker']}")
    print(f"⚡ Бэкенд: {health['backend']}")
    if health.get('gpu'):
        gpu = health['gpu']
        print(f"🖥️  GPU: {gpu.get('vram_used', '?')}MB / {gpu.get('vram_total', '?')}MB | {gpu.get('temp', '?')}°C")
    print()
except Exception as e:
    print(f"❌ Сервер недоступен: {e}")
    exit(1)

results = []

for i, text in enumerate(test_phrases, 1):
    print(f"[{i}/{len(test_phrases)}] 📝 \"{text[:50]}{'...' if len(text) > 50 else ''}\"")
    
    start = time.time()
    try:
        r = requests.post(f"{SERVER}/tts", json={
            "text": text,
            "emotion": "neutral",
        }, timeout=120)
        elapsed = time.time() - start
        
        if r.status_code == 200:
            data = r.json()
            dur = data.get("duration", 0)
            gen = data.get("gen_time", 0)
            rtf_old = data.get("rtf", 0)
            rtf_new = data.get("rtf_speedup", 0)
            
            results.append({
                "text": text[:40],
                "audio_sec": dur,
                "gen_sec": gen,
                "rtf_old": rtf_old,
                "rtf_new": rtf_new,
            })
            
            print(f"   ✅ {dur:.1f}с аудио за {gen:.2f}с")
            print(f"   📊 RTF: {rtf_old:.3f} (старый) | {rtf_new:.1f}x (новый)")
            print()
        else:
            print(f"   ❌ HTTP {r.status_code}: {r.text[:100]}")
            print()
    except Exception as e:
        print(f"   ❌ Ошибка: {e}")
        print()

# Итоги
if results:
    print("=" * 60)
    print("📊 ИТОГИ БЕНЧМАРКА")
    print("=" * 60)
    
    total_audio = sum(r["audio_sec"] for r in results)
    total_gen = sum(r["gen_sec"] for r in results)
    avg_rtf_old = total_gen / total_audio if total_audio > 0 else 0
    avg_rtf_new = total_audio / total_gen if total_gen > 0 else 0
    
    print(f"🎵 Всего аудио: {total_audio:.1f}с")
    print(f"⏱️  Всего генерация: {total_gen:.1f}с")
    print(f"📊 Средний RTF: {avg_rtf_old:.3f} (старый) | {avg_rtf_new:.1f}x (новый)")
    print()
    print(f"📋 Для сравнения с rekuenkdr (RTF ~0.5):")
    if avg_rtf_old < 0.5:
        speedup = 0.5 / avg_rtf_old
        print(f"   🏆 faster-qwen3-tts БЫСТРЕЕ в {speedup:.1f}x раз!")
    elif avg_rtf_old > 0.5:
        slowdown = avg_rtf_old / 0.5
        print(f"   ⚠️  faster-qwen3-tts МЕДЛЕННЕЕ в {slowdown:.1f}x раз")
    else:
        print(f"   🟰 Одинаковая скорость")
    
    # Health после теста
    try:
        r = requests.get(f"{SERVER}/health", timeout=5)
        health = r.json()
        if health.get('gpu'):
            gpu = health['gpu']
            print(f"\n🖥️  GPU после теста: {gpu.get('vram_used', '?')}MB | {gpu.get('temp', '?')}°C")
    except:
        pass
