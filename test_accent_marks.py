# -*- coding: utf-8 -*-
"""
🧪 ТЕСТ УДАРЕНИЙ — Qwen3-TTS
=============================
Проверяем все способы указания ударений:
1. Без маркировки (контроль)
2. Unicode acute accent (U+0301): мороже́ное
3. Буква с акцентом (precomposed): моро́женое  
4. КАПС на ударную: морОженое
5. + перед ударной: мор+оженое
6. Удвоение гласной (намеренно НЕПРАВИЛЬНО): школааа, молокооо
7. Намеренно НЕПРАВИЛЬНОЕ ударение через разные методы

Запуск:
    1. Убедись что TTS сервер запущен (python tts_server_emotional.py в WSL)
    2. python test_accent_marks.py

Результат: WAV файлы в папке accent_test/ — слушай и сравнивай!
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

import os
import time
import requests
from pathlib import Path

TTS_SERVER_URL = "http://localhost:8000/tts"
OUTPUT_DIR = Path(__file__).parent / "accent_test"
OUTPUT_DIR.mkdir(exist_ok=True)

# ============================================================
# ТЕСТОВЫЕ ФРАЗЫ
# ============================================================
# Формат: (filename, text, description)

TESTS = [
    # ═══════════════ ГРУППА 1: "молоко" (правильно: молокО) ═══════════════
    ("01_moloko_plain",        "Я хочу молоко.",                   "Без маркировки"),
    ("02_moloko_acute",        "Я хочу молоко\u0301.",             "Unicode acute (U+0301) на О"),
    ("03_moloko_precomposed",  "Я хочу молоко́.",                  "Precomposed acute на о́"),
    ("04_moloko_caps",         "Я хочу молокО.",                   "КАПС на ударную О"),
    ("05_moloko_plus",         "Я хочу молок+о.",                  "+ перед ударной"),
    # Намеренно НЕПРАВИЛЬНО (ударение на первый слог):
    ("06_moloko_wrong_caps",   "Я хочу мОлоко.",                   "НЕПРАВ: КАПС на М+О"),
    ("07_moloko_wrong_acute",  "Я хочу мо\u0301локо.",             "НЕПРАВ: acute на первый О"),
    ("08_moloko_doubled",      "Я хочу мооолоко.",                 "НЕПРАВ: удвоение первой О"),

    # ═══════════════ ГРУППА 2: "замок" (омограф!) ═══════════════
    # зА́мок = castle, замО́к = lock
    ("09_zamok_plain",         "Это старый замок.",                 "Без маркировки (castle?)"),
    ("10_zamok_castle_caps",   "Это старый зАмок.",                "КАПС: зАмок (castle)"),
    ("11_zamok_lock_caps",     "Это старый замОк.",                "КАПС: замОк (lock)"),
    ("12_zamok_castle_acute",  "Это старый за\u0301мок.",          "Acute: за́мок (castle)"),
    ("13_zamok_lock_acute",    "Это старый замо\u0301к.",          "Acute: замо́к (lock)"),

    # ═══════════════ ГРУППА 3: "мороженое" (правильно: морОженое) ═══════════════
    ("14_ice_plain",           "Дай мне мороженое.",               "Без маркировки"),
    ("15_ice_caps",            "Дай мне морОженое.",               "КАПС: морОженое"),
    ("16_ice_acute",           "Дай мне моро\u0301женое.",         "Acute: моро́женое"),
    ("17_ice_wrong_caps",      "Дай мне мороженОе.",               "НЕПРАВ: мороженОе"),
    ("18_ice_wrong_double",    "Дай мне мороженооое.",             "НЕПРАВ: удвоение О в конце"),

    # ═══════════════ ГРУППА 4: "школа" (правильно: шкОла) ═══════════════
    ("19_school_plain",        "Я иду в школу.",                   "Без маркировки"),
    ("20_school_caps",         "Я иду в шкОлу.",                   "КАПС: шкОлу"),
    ("21_school_wrong_caps",   "Я иду в школУ.",                   "НЕПРАВ: школУ"),
    ("22_school_wrong_double", "Я иду в школууу.",                 "НЕПРАВ: школууу"),
    ("23_school_acute",        "Я иду в шко\u0301лу.",             "Acute: шко́лу"),

    # ═══════════════ ГРУППА 5: длинная фраза (несколько ударений) ═══════════════
    ("24_phrase_plain",        "Красивая девушка купила молоко в магазине около замка.", "Без маркировки"),
    ("25_phrase_caps",         "КрасИвая дЕвушка купИла молокО в магазИне Около зАмка.", "Все КАПС"),
    ("26_phrase_acute",        "Краси\u0301вая де\u0301вушка купи\u0301ла молоко\u0301 в магази\u0301не о\u0301коло за\u0301мка.", "Все acute"),
    
    # ═══════════════ ГРУППА 6: стресс-тест удлинения ═══════════════
    ("27_stretch_aaa",         "Привеееет, как делааа?",           "Удлинение: привеееет"),
    ("28_stretch_ooo",         "Молокооо такое вкуснооое.",        "Удлинение: молокооо"),
    ("29_stretch_eee",         "Нееет, я не хочууу.",              "Удлинение: нееет, хочууу"),
]


def generate_tts(text: str, output_path: str) -> dict:
    """Отправляет запрос на TTS сервер"""
    try:
        resp = requests.post(
            TTS_SERVER_URL,
            json={
                "text": text,
                "emotion": "neutral",
                "output_path": str(output_path),
            },
            timeout=120,
        )
        if resp.status_code == 200:
            return resp.json()
        else:
            print(f"  ❌ HTTP {resp.status_code}: {resp.text[:100]}")
            return None
    except requests.ConnectionError:
        print("  ❌ TTS сервер не запущен!")
        return None
    except Exception as e:
        print(f"  ❌ Ошибка: {e}")
        return None


def main():
    print("🧪 ТЕСТ УДАРЕНИЙ — Qwen3-TTS")
    print("=" * 60)
    
    # Проверяем сервер
    try:
        r = requests.get("http://localhost:8000/health", timeout=3)
        info = r.json()
        print(f"✅ TTS сервер: {info.get('model', '?')}")
        print(f"   Speaker: {info.get('speaker', '?')}")
    except:
        print("❌ TTS сервер не отвечает!")
        print("   Запусти: python tts_server_emotional.py")
        return
    
    print(f"\n📂 Результаты: {OUTPUT_DIR.resolve()}")
    print(f"📊 Тестов: {len(TESTS)}")
    print("=" * 60)
    
    results = []
    
    for i, (filename, text, desc) in enumerate(TESTS, 1):
        out_path = OUTPUT_DIR / f"{filename}.wav"
        
        # Показываем Unicode codepoints для отладки
        has_special = any(ord(c) > 127 and ord(c) != ord('а') and not ('а' <= c <= 'я') and not ('А' <= c <= 'Я') and c not in 'ёЁ' for c in text)
        
        print(f"\n[{i:2d}/{len(TESTS)}] {desc}")
        print(f"  📝 {text}")
        if has_special:
            special_chars = [(c, hex(ord(c))) for c in text if ord(c) > 0x400 and ord(c) not in range(0x410, 0x450) and ord(c) != 0x451 and ord(c) != 0x401]
            if special_chars:
                print(f"  🔤 Special: {special_chars}")
        
        start = time.time()
        result = generate_tts(text, str(out_path))
        elapsed = time.time() - start
        
        if result:
            dur = result.get('duration', 0)
            rtf = result.get('rtf', 0)
            print(f"  ✅ {dur:.1f}с аудио за {elapsed:.1f}с (RTF: {rtf:.2f})")
            results.append((filename, desc, dur, elapsed, "OK"))
        else:
            print(f"  ❌ Ошибка")
            results.append((filename, desc, 0, elapsed, "FAIL"))
        
        time.sleep(0.2)  # Небольшая пауза между запросами
    
    # Итог
    print("\n" + "=" * 60)
    print("📊 ИТОГ")
    print("=" * 60)
    
    ok = sum(1 for r in results if r[4] == "OK")
    print(f"✅ Успешно: {ok}/{len(results)}")
    print(f"\n📂 Файлы в: {OUTPUT_DIR.resolve()}")
    print(f"\n🎧 СЛУШАЙ И СРАВНИВАЙ:")
    print(f"   Группа 1: молоко — файлы 01-08")
    print(f"   Группа 2: замок (омограф) — файлы 09-13")
    print(f"   Группа 3: мороженое — файлы 14-18")
    print(f"   Группа 4: школа — файлы 19-23")
    print(f"   Группа 5: длинная фраза — файлы 24-26")
    print(f"   Группа 6: удлинение гласных — файлы 27-29")
    
    print(f"\n💡 Ищи разницу между:")
    print(f"   • plain vs КАПС vs acute — какой метод меняет ударение?")
    print(f"   • правильное vs НЕПРАВ — слушается ли модель?")
    print(f"   • замОк vs зАмок — различает ли омографы?")


if __name__ == "__main__":
    main()
