# -*- coding: utf-8 -*-
"""
🎬 КОНСОЛЬ УПРАВЛЕНИЯ КЛИПАМИ
Использует файловую очередь для связи с main.py

Использование:
  python clip_console.py
"""
import sys
import os
import json
import dnd_roles
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

# 📂 Файл для межпроцессной очереди
PRIORITY_FILE = os.path.join(os.path.dirname(__file__), "priority_events.json")

# 🎵 Папка с песнями
SONGS_DIR = Path(os.path.dirname(__file__)) / "songs"
SONGS_DIR.mkdir(exist_ok=True)

EMOTIONS = {
    "1": "neutral",
    "2": "happy", 
    "3": "sad",
    "4": "angry",
    "5": "surprised",
    "6": "nervous"
}


def add_priority_event(event_data):
    """Добавляет событие в файловую очередь"""
    events = []
    if os.path.exists(PRIORITY_FILE):
        try:
            with open(PRIORITY_FILE, 'r', encoding='utf-8') as f:
                events = json.load(f)
        except:
            events = []
    
    events.append(event_data)
    
    with open(PRIORITY_FILE, 'w', encoding='utf-8') as f:
        json.dump(events, f, ensure_ascii=False)
    
    print(f"[PRIORITY] Event added: {event_data.get('type', 'unknown')}")


def main():
    print("\n" + "=" * 50)
    print("🎬 КОНСОЛЬ УПРАВЛЕНИЯ КЛИПАМИ")
    print("=" * 50)
    print("\nКоманды:")
    print("  clip - 🎬 Запись клипа")
    print("  say <текст> - 📢 Быстрая озвучка")
    print("  sing - 🎤 Режим пения (lip sync)")
    print("  stop - ⏹️ Остановить песню")
    print("  nick <user> <name> - 🎙️ Назначить ник")
    print("  donate - 💸 Тест доната")
    print("  ")
    print("  🎲 ДНД РОЛИ:")
    print("  pending - 📋 Ожидающие одобрения")
    print("  y <user> - ✅ Одобрить роль")
    print("  n <user> - ❌ Отклонить роль")
    print("  roles - 📜 Все активные роли")
    print("  clear - 🔄 Очистить роли")
    print("  ")
    print("  0 - Выход")
    
    while True:
        try:
            cmd = input("\n>> ").strip().lower()
            
            if cmd == "0" or cmd == "exit":
                print("👋 Выход")
                break
                
            elif cmd == "clip":
                print("\n🎬 ЗАПИСЬ КЛИПА")
                print("-" * 30)
                print("TTS Эмоции:")
                print("  1=neutral, 2=happy, 3=sad")
                print("  4=angry, 5=surprised, 6=nervous")
                print("  7=custom (свой промпт)")
                
                choice = input("🎭 TTS эмоция (1-7, Enter=neutral): ").strip() or "1"
                
                custom_prompt = None
                if choice == "7":
                    print("\n📝 КАСТОМНЫЙ ПРОМПТ ДЛЯ TTS")
                    print("   Пиши на английском как должен звучать голос")
                    print("   Пример: Bratty, demanding, pouty princess voice")
                    custom_prompt = input("💬 Промпт: ").strip()
                    emotion = "custom"
                else:
                    emotion = EMOTIONS.get(choice, "neutral")
                
                # Выбор анимации VTube Studio
                print("\n🎭 АНИМАЦИЯ VTUBE STUDIO:")
                print("  1=neutral, 2=happy, 3=sad, 4=angry, 5=surprised")
                print("  Enter = та же что TTS")
                anim_choice = input("🎬 Анимация (1-5, Enter=auto): ").strip()
                
                if anim_choice:
                    vtube_animation = EMOTIONS.get(anim_choice, emotion if emotion != "custom" else "neutral")
                else:
                    vtube_animation = emotion if emotion != "custom" else "neutral"
                
                text = input("\n💬 Текст: ").strip()
                
                if text:
                    print(f"\n🎬 Записываю...")
                    print(f"   TTS эмоция: {emotion}")
                    if custom_prompt:
                        print(f"   TTS промпт: {custom_prompt[:40]}...")
                    print(f"   VTube анимация: {vtube_animation}")
                    print(f"   Текст: {text[:50]}...")
                    
                    event = {
                        "type": "clip",
                        "text": text,
                        "emotion": emotion,
                        "vtube_animation": vtube_animation
                    }
                    if custom_prompt:
                        event["custom_prompt"] = custom_prompt
                    
                    add_priority_event(event)
                    print("✅ Отправлено! Жди озвучку в основном окне...")
                else:
                    print("❌ Текст не указан")
                    
            elif cmd.startswith("say "):
                text = cmd[4:].strip()
                if text:
                    print(f"📢 Отправляю: {text}")
                    add_priority_event({
                        "type": "direct_speech",
                        "text": text
                    })
                    print("✅ Отправлено!")
                else:
                    print("❌ Укажи текст")
            
            elif cmd == "stop":
                print("⏹️ Останавливаю песню...")
                add_priority_event({"type": "stop_sing"})
                print("✅ Отправлено!")
            
            elif cmd == "sing":
                print("\n🎤 РЕЖИМ ПЕНИЯ")
                print("-" * 30)
                
                # Красивые названия
                SONG_NAMES = {
                    "Вахтеры": "Бумбокс — Вахтёрам",
                    "Ветер с моря": "Натали — Ветер с моря",
                    "Зимний Сон": "Алсу — Зимний сон",
                    "люби меня люби": "Люби меня люби",
                    "Солдат": "5'nizza — Солдат",
                    "Солнце": "Ани Лорак — Солнце",
                }
                
                # Вокалы (для lip sync — только голос, без музыки)
                CLIPS = r"C:\clips"
                VOCAL_FILES = {
                    "Вахтеры": os.path.join(CLIPS, "1_Бумбокс_Вахтерам_cover_by_etreamoi_Vocals_output.wav"),
                    "Ветер с моря": os.path.join(CLIPS, "9_Natali_-_Veter_S_Morya_Dul_9759184_Vocals_output.wav"),
                    "Зимний Сон": os.path.join(CLIPS, "2_Alsu_-_Zimnijj_son_48384419_Vocals_output.wav"),
                    "люби меня люби": os.path.join(CLIPS, "4_Люби_меня_люби_кавер_в_исполнении_Vocals_output.wav"),
                    "Солдат": os.path.join(CLIPS, "3_5nizza_-_Солдат_cover_by_etreamoi_e_Vocals_output.wav"),
                    "Солнце": os.path.join(CLIPS, "3_Ani_Lorak_-_Solnce_64498678_Vocals_output.wav"),
                }
                
                # Показываем доступные песни (фильтруем вокалы и RVC выходы)
                all_audio = list(SONGS_DIR.glob("*.wav")) + list(SONGS_DIR.glob("*.mp3"))
                songs = [s for s in all_audio 
                         if not any(x in s.stem for x in ["_vocals", "_vocal", "_Vocals", "_output", "_No_Reverb"])]
                if songs:
                    print("\n📂 Доступные песни:")
                    for i, s in enumerate(songs, 1):
                        display = SONG_NAMES.get(s.stem, s.stem)
                        # Показываем есть ли вокал
                        has_vocal = (s.parent / f"{s.stem}_vocals{s.suffix}").exists()
                        vocal_icon = " 🎤" if has_vocal else ""
                        print(f"  {i}. {display}{vocal_icon}")
                    print(f"  0. Указать свой путь")
                    
                    choice = input("\n🎵 Выбери песню: ").strip()
                    
                    if choice == "0":
                        song_path = input("📁 Путь к файлу: ").strip().strip('"')
                    elif choice.isdigit() and 1 <= int(choice) <= len(songs):
                        song_path = str(songs[int(choice) - 1])
                    else:
                        print("❌ Неверный выбор")
                        continue
                else:
                    print(f"\n📂 Папка songs/ пуста. Положи туда WAV файлы.")
                    print(f"   Путь: {SONGS_DIR.resolve()}")
                    song_path = input("\n📁 Или введи путь к файлу: ").strip().strip('"')
                
                if not os.path.exists(song_path):
                    print(f"❌ Файл не найден: {song_path}")
                    continue
                
                song_name = SONG_NAMES.get(Path(song_path).stem, Path(song_path).stem)
                
                # Время
                start_str = input("⏱️ Начало (сек, Enter=с начала): ").strip()
                end_str = input("⏱️ Конец (сек, Enter=до конца): ").strip()
                
                start_sec = float(start_str) if start_str else None
                end_sec = float(end_str) if end_str else None
                
                time_info = ""
                if start_sec:
                    time_info += f" с {start_sec:.0f}с"
                if end_sec:
                    time_info += f" до {end_sec:.0f}с"
                
                print(f"\n🎵 Запускаю: {song_name}{time_info}")
                print(f"⚠️ Чат будет на паузе пока играет песня!")
                
                # 🎤 Автопоиск вокала для lip sync
                song_p = Path(song_path)
                vocals_path = ""
                for vp in [
                    song_p.parent / f"{song_p.stem}_vocals{song_p.suffix}",
                    song_p.parent / f"{song_p.stem}_vocal{song_p.suffix}",
                    song_p.parent / "vocals" / song_p.name,
                ]:
                    if vp.exists():
                        vocals_path = str(vp)
                        print(f"🎤 Lip sync: только вокал ({vp.name})")
                        break
                if not vocals_path:
                    print(f"⚠️ Вокал не найден, lip sync на весь файл")
                
                add_priority_event({
                    "type": "sing",
                    "audio_path": os.path.abspath(song_path),
                    "vocals_path": vocals_path,
                    "song_name": song_name,
                    "start_sec": start_sec,
                    "end_sec": end_sec
                })
                print("✅ Отправлено! Песня начнётся в основном окне.")
                    
            elif cmd == "donate":
                print("\n💸 ТЕСТОВЫЙ ДОНАТ")
                nick = input("👤 Ник (Enter='картошка'): ").strip() or "картошка"
                amount = input("💰 Сумма (Enter='400 RUB'): ").strip() or "400 RUB"
                msg = input("💬 Сообщение: ").strip() or "Тестовый донат"
                
                add_priority_event({
                    "type": "donate",
                    "nickname": nick,
                    "amount": amount,
                    "message": msg
                })
                print("✅ Донат отправлен!")
                
            elif cmd.startswith("nick "):
                # Пример: nick angrylove Стас
                parts = cmd[5:].strip().split(' ', 1)
                
                if len(parts) != 2:
                    print("❌ Формат: nick <username> <custom_name>")
                    print("   Пример: nick angrylove Стас")
                    continue
                    
                username, custom_name = parts
                username = username.lower()
                
                print(f"\n🎙️ ГЕНЕРАЦИЯ НИКА: {username} -> {custom_name}")
                print(f"⚠️ TTS BUSY (Генерирую 2 варианта...)")
                
                # 1. Обновляем nicknames.json
                nicknames_file = os.path.join(os.path.dirname(__file__), "nicknames.json")
                try:
                    if os.path.exists(nicknames_file):
                        with open(nicknames_file, 'r', encoding='utf-8') as f:
                            data = json.load(f)
                    else:
                        data = {}
                    
                    data[username] = custom_name
                    
                    with open(nicknames_file, 'w', encoding='utf-8') as f:
                        json.dump(data, f, ensure_ascii=False, indent=2)
                    print(f"✅ Записано в nicknames.json")
                    
                except Exception as e:
                    print(f"❌ Ошибка json: {e}")
                    continue
                
                # 2. Генерируем 2 аудио файла через TTS API
                import requests
                cache_dir = os.path.join(os.path.dirname(__file__), "name_audio_cache")
                os.makedirs(cache_dir, exist_ok=True)
                
                tts_url = "http://localhost:8000/tts"
                
                for i in range(1, 3):
                    filename = f"{username}_custom_{i}.wav"
                    file_path = os.path.join(cache_dir, filename)
                    print(f"   ⏳ Генерирую вариант {i}: {filename}...", end="", flush=True)
                    
                    try:
                        resp = requests.post(tts_url, json={
                            "text": custom_name,
                            "emotion": "neutral", 
                            "output_path": file_path,
                            "custom_instruction": (
                                "Speak this name clearly, briefly and professionally. "
                                "Neutral tone. No acting, no breath, no extra sounds. "
                                "Just pronounce the word efficiently."
                            ),
                            "pad_silence": 0.3
                        }, timeout=30)
                        
                        if resp.status_code == 200:
                            print(" OK")
                        else:
                            print(f" FAIL ({resp.status_code})")
                    except Exception as e:
                        print(f" ERROR: {e}")
                
                print(f"✅ TTS FREE (Готово!)")

            # ==================== ДНД РОЛИ ====================
            elif cmd in ["pending", "ожидание", "п"]:
                print(dnd_roles.handle_console_command("pending"))
            
            elif cmd.startswith("y ") or cmd.startswith("да "):
                print(dnd_roles.handle_console_command(cmd))
            
            elif cmd.startswith("n ") or cmd.startswith("нет "):
                print(dnd_roles.handle_console_command(cmd))
            
            elif cmd in ["roles", "роли", "р"]:
                print(dnd_roles.handle_console_command("roles"))
            
            elif cmd in ["clear", "очистить"]:
                confirm = input("⚠️ Очистить все роли? (y/n): ").strip().lower()
                if confirm == "y":
                    print(dnd_roles.handle_console_command("clear"))
                else:
                    print("❌ Отменено")
            
            else:
                print("❓ Неизвестная команда")
                
        except KeyboardInterrupt:
            print("\n👋 Выход")
            break
        except Exception as e:
            print(f"❌ Ошибка: {e}")


if __name__ == "__main__":
    main()
