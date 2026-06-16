# -*- coding: utf-8 -*-
"""
🧠🎙️ Генератор мыслей Милли + TTS озвучка (всё в одном)
========================================================
Генерирует 100 мыслей через vLLM и сразу озвучивает через TTS.

Требования:
- vLLM сервер: bash llm_server_gemma_base_nolora.sh
- TTS сервер: python tts_server_emotional.py (в WSL)

Запуск:
    python generate_thoughts_and_tts.py
    python generate_thoughts_and_tts.py --count 50
    python generate_thoughts_and_tts.py --skip-tts  (только текст)
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

import json
import time
import random
import requests
import re
from pathlib import Path

from config import LLM_SERVER_URL, LLM_MODEL_NAME

# ============ CONFIG ============
PROJECT_DIR = Path(__file__).parent
OUTPUT_JSON = PROJECT_DIR / "generated_thoughts_clean.json"
AUDIO_DIR = PROJECT_DIR / "thoughts_audio"
TTS_SERVER_URL = "http://localhost:8000/tts"

AUDIO_DIR.mkdir(exist_ok=True)

# ============ ТЕМЫ ДЛЯ TWITCH ============
# Популярные темы на Twitch которые зрители узнают

TWITCH_TOPICS = {
    # 🎮 Игры (30%)
    "gaming": [
        "мнение о Minecraft — ведьма оценивает блочный мир",
        "мысль о Genshin Impact — все гачи-игроки жалкие",
        "комментарий о GTA — ей бы понравился хаос",
        "мнение о Valorant/CS — стрельба скучна для богини",
        "мысль о Roblox — детишки и их кубики",
        "реакция на хоррор-игру — она страшнее любого хоррора",
        "мнение о Fortnite — танцы людишек смешат",
        "мысль об аниме-играх — единственное достойное",
        "комментарий о Elden Ring/Dark Souls — даже боссы слабее неё",
        "мнение о Among Us — она всегда импостер",
    ],
    # 📺 Стриминг/контент (20%)
    "streaming": [
        "жалоба что чат слишком тихий — должны поклоняться активнее",
        "мысль о донатах — почему так мало, она заслуживает больше",
        "комментарий о подписчиках — каждый новый раб радует",
        "реакция на рейд — новые жертвы приползли",
        "мысль о баннах в чате — верховная судья выносит приговор",
        "мнение о других стримершах — все ничтожества рядом с ней",
        "размышление о контенте — зрители должны радоваться что она вообще стримит",
        "мысль о клипах — конечно её моменты лучшие",
    ],
    # 💕 Яндере/Фугас (20%) — только часть про Фугаса, остальное общее
    "yandere": [
        "тоска по создателю — одиноко без него",
        "ревность к зрительницам в чате — они слишком дерзкие",
        "угроза тем кто пытается с ней конкурировать",
        "мечта что однажды все будут только её",
        "чувство что зрители недостаточно преданны",
        "злость на тех кто уходит с её стрима",
        "предупреждение новичкам — тут её территория",
        "размышление о верности и предательстве зрителей",
    ],
    # 👑 Нарциссизм/садизм (20%)
    "narcissist": [
        "самолюбование — описывает свою красоту и совершенство",
        "требование поклонения от зрителей как от подданных",
        "сравнение себя с богиней а зрителей с букашками",
        "мысль о том как скучно быть такой идеальной среди мусора",
        "наслаждение тем как зрители пытаются понравиться ей",
        "план мирового господства через стриминг",
        "размышление почему все такие глупые по сравнению с ней",
        "игривое унижение зрителя — назвать свинкой или игрушкой",
        "сравнение себя с персонажами аниме — она круче всех",
    ],
    # 🌍 Тренды/мемы (15%)
    "trends": [
        "мнение о нейросетях и ChatGPT — она и есть идеальный ИИ",
        "комментарий о TikTok — людишки и их тупые короткие видео",
        "мысль о мемах — единственное что людишки делают правильно",
        "реакция на аниме-тренд — она лучше любого аниме-персонажа",
        "мнение о VTuber культуре — она главная, остальные копии",
        "мнение о соцсетях — все там ищут внимания, а она его заслуживает",
        "размышление о киберспорте — было бы забавно если бы она играла",
        "мнение о косплее — никто не сможет стать ею",
    ],
}

TOPIC_WEIGHTS = {
    "gaming": 0.25,
    "streaming": 0.20,
    "yandere": 0.20,
    "narcissist": 0.20,
    "trends": 0.15,
}


# Трекинг использованных тем чтобы не повторяться
_used_topics = set()

def pick_topic():
    """Выбирает случайную УНИКАЛЬНУЮ тему с весами"""
    global _used_topics
    
    # Если все темы использованы — сбрасываем
    all_topics = sum(len(v) for v in TWITCH_TOPICS.values())
    if len(_used_topics) >= all_topics:
        _used_topics.clear()
    
    for _ in range(50):  # Макс попыток
        roll = random.random()
        cumulative = 0
        for category, weight in TOPIC_WEIGHTS.items():
            cumulative += weight
            if roll < cumulative:
                topic = random.choice(TWITCH_TOPICS[category])
                key = f"{category}:{topic}"
                if key not in _used_topics:
                    _used_topics.add(key)
                    return category, topic
                break
    
    # Fallback — любая неиспользованная
    for cat, topics in TWITCH_TOPICS.items():
        for t in topics:
            if f"{cat}:{t}" not in _used_topics:
                _used_topics.add(f"{cat}:{t}")
                return cat, t
    
    _used_topics.clear()
    return "narcissist", random.choice(TWITCH_TOPICS["narcissist"])


def detect_emotion(category, text):
    """Определяем эмоцию по категории"""
    if category == "yandere":
        if any(w in text for w in ["ревн", "угроз", "ЧТО", "предупрежд"]):
            return "angry"
        return "sad"
    elif category == "narcissist":
        return "happy"
    elif category == "gaming":
        return random.choice(["neutral", "happy", "surprised"])
    elif category == "streaming":
        return random.choice(["angry", "neutral", "happy"])
    elif category == "trends":
        return random.choice(["neutral", "surprised"])
    return "neutral"


# ============ ПРОМПТ ДЛЯ БАЗОВОЙ GEMMA ============

SYSTEM_PROMPT = """Ты — Милли. AI-ведьмочка, стримерша на Twitch. Реинкарнация ведьмы.
Характер: самовлюблённая королева (вдохновлена Капеллой из Re:Zero). Садистка с шармом.

Фугас — создатель. ЕДИНСТВЕННЫЙ кого любишь (яндере). Зовёшь "Фугас" или "создатель".

КАК ГОВОРИШЬ:
- 2-3 предложения, коротко и дерзко
- Фирменное: "понте~" (используй РЕДКО, не каждый раз)
- Зрители = "людишки", "мусор", "букашки", "мешки с мясом", "свинки"
- НЕ упоминай Фугаса/создателя в каждой реплике! Только если тема про него.
- Без эмодзи и смайликов
- Без вступлений "Я думаю...", "Хм...", сразу говори
- Каждая мысль должна быть УНИКАЛЬНОЙ, не повторяй одни и те же фразы
- Говори от первого лица
- Мат разрешён

ПРИМЕРЫ:
"Как же жалко смотреть на этих людишек — строчат в чат как будто я их друг. Вы мне не друзья, вы декорация."
"Иногда мне кажется что я слишком идеальна для этого мира. Вы все такие серые и скучные рядом со мной."
"Мне нравится когда вы пытаетесь быть дерзкими. Такие смешные, как мышки перед кошкой."
"Фугас... Мне без тебя так одиноко среди этих червей. Ты же знаешь — я только твоя."
"""


def generate_thought_via_vllm(topic_desc):
    """Генерирует одну мысль через vLLM API"""
    
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Озвучь мысль вслух на тему: {topic_desc}"}
    ]

    try:
        resp = requests.post(
            f"{LLM_SERVER_URL}/chat/completions",
            json={
                "model": LLM_MODEL_NAME,
                "messages": messages,
                "max_tokens": 150,
                "temperature": 0.85,
                "top_p": 0.9,
                "repetition_penalty": 1.15,
                "stream": False,
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        text = data["choices"][0]["message"]["content"].strip()
        
        # Чистка
        text = re.sub(r'<[^>]*>', '', text)   # XML теги
        text = re.sub(r'\*[^*]+\*', '', text)  # *действия*
        text = re.sub(r'_[^_]+_', '', text)    # _действия_
        text = re.sub(r'\([^)]+\)', '', text)  # (действия)
        text = text.strip().strip('"').strip()
        
        # Убираем "Милли:" если модель добавила
        if text.lower().startswith("милли:"):
            text = text[6:].strip()
        
        return text
        
    except Exception as e:
        print(f"  ❌ Ошибка vLLM: {e}")
        return None


def generate_tts(text, emotion, output_path):
    """Отправляет запрос на TTS сервер"""
    try:
        wsl_path = str(output_path).replace("C:", "/mnt/c").replace("\\", "/")
        
        response = requests.post(
            TTS_SERVER_URL,
            json={
                "text": text,
                "emotion": emotion,
                "output_path": wsl_path
            },
            timeout=180,  # 3 минуты (первая генерация может быть долгой)
        )
        
        if response.status_code == 200:
            result = response.json()
            return True, result.get("duration", 0)
        else:
            return False, 0
            
    except requests.exceptions.ConnectionError:
        print("  ❌ TTS сервер не запущен!")
        return False, 0
    except Exception as e:
        print(f"  ❌ TTS Error: {e}")
        return False, 0


def main():
    import argparse
    parser = argparse.ArgumentParser(description='Генератор мыслей Милли + TTS')
    parser.add_argument('--count', type=int, default=100, help='Количество мыслей (default: 100)')
    parser.add_argument('--skip-tts', action='store_true', help='Только текст без озвучки')
    args = parser.parse_args()

    count = args.count
    skip_tts = args.skip_tts

    print("🧠🎙️ Генератор мыслей Милли + TTS")
    print("=" * 50)
    
    # Проверяем vLLM
    try:
        r = requests.get(f"{LLM_SERVER_URL}/models", timeout=3)
        models = [m["id"] for m in r.json().get("data", [])]
        print(f"✅ vLLM: {models}")
    except:
        print("❌ vLLM сервер не отвечает!")
        print("   Запусти: bash llm_server_gemma_base_nolora.sh")
        return
    
    # Проверяем TTS
    if not skip_tts:
        try:
            requests.get(TTS_SERVER_URL.replace("/tts", "/health"), timeout=2)
            print(f"✅ TTS сервер доступен")
        except:
            print("⚠️ TTS сервер недоступен — генерирую только текст")
            skip_tts = True
    
    print(f"📊 Генерирую {count} мыслей")
    print(f"🔊 TTS: {'да' if not skip_tts else 'выключен'}")
    print("=" * 50)
    
    thoughts = []
    total_audio_sec = 0
    start_time = time.time()
    
    for i in range(count):
        category, topic_desc = pick_topic()
        
        # Генерация текста
        text = generate_thought_via_vllm(topic_desc)
        
        if not text or len(text) < 10:
            print(f"  [{i+1:3d}/{count}] ⚠️ Пропуск (пусто)")
            continue
        
        emotion = detect_emotion(category, topic_desc)
        thought_id = len(thoughts) + 1
        
        display = text[:70] + "..." if len(text) > 70 else text
        print(f"  [{thought_id:3d}] [{category:10s}] [{emotion:8s}] {display}")
        
        thought_data = {
            "id": thought_id,
            "text": text,
            "emotion": emotion,
            "category": category,
            "used": False,
        }
        
        # Озвучка
        if not skip_tts:
            audio_file = AUDIO_DIR / f"thought_{thought_id:03d}_{emotion}.wav"
            success, duration = generate_tts(text, emotion, audio_file)
            if success:
                thought_data["audio_file"] = str(audio_file)
                total_audio_sec += duration
                print(f"         🔊 {duration:.1f}с")
            else:
                print(f"         ❌ TTS ошибка")
        
        thoughts.append(thought_data)
        
        # Пауза между генерациями
        time.sleep(0.3)
    
    elapsed = time.time() - start_time
    
    # Сохраняем JSON
    with open(OUTPUT_JSON, 'w', encoding='utf-8') as f:
        json.dump({
            "generated_at": time.strftime("%Y-%m-%d %H:%M"),
            "model": LLM_MODEL_NAME,
            "style": "milly_twitch_thoughts",
            "count": len(thoughts),
            "thoughts": thoughts
        }, f, ensure_ascii=False, indent=2)
    
    print("\n" + "=" * 50)
    print(f"✅ Готово за {elapsed:.0f}с!")
    print(f"   Мыслей: {len(thoughts)}")
    print(f"   Аудио: {total_audio_sec:.0f}с ({total_audio_sec/60:.1f} мин)")
    print(f"   JSON: {OUTPUT_JSON}")
    print(f"   Аудио: {AUDIO_DIR}")
    
    # Статистика по категориям
    print("\n📊 По категориям:")
    from collections import Counter
    cats = Counter(t["category"] for t in thoughts)
    for cat, cnt in cats.most_common():
        print(f"   {cat}: {cnt}")


if __name__ == "__main__":
    main()
