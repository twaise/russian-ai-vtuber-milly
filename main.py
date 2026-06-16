"""
ГЛАВНЫЙ ФАЙЛ ЗАПУСКА (VTube Studio версия)
🧹 ОЧИЩЕННАЯ ВЕРСИЯ: без minesweeper, tamagotchi, музыки
Запустите: python main.py
"""
import os
import sys

# 🔥 ПОЛНОСТЬЮ ОТКЛЮЧАЕМ БУФЕРИЗАЦИЮ НА WINDOWS
os.environ['PYTHONUNBUFFERED'] = '1'
sys.stdout.reconfigure(line_buffering=True)
sys.stderr.reconfigure(line_buffering=True)

import time

from model import tokenizer, model
from tts import init_tts
from prompt import generate_response
from processing import MessageProcessor, add_message, add_priority_event
from twitch_bot import AlyaTwitchBot
from console_menu import start_menu
from vtube_studio_api import init_vtube_studio
print("=" * 60)
print("🎮 AI VTUBER - VTUBE STUDIO ВЕРСИЯ")
print("=" * 60)

# 1. Инициализация VTube Studio
print("\n⏳ Подключение к VTube Studio...")
print("💡 Убедись, что VTube Studio запущен и API включен!")
vtube_success, vtube_loop = init_vtube_studio()
if not vtube_success:
    print("\n❌ Не удалось подключиться к VTube Studio!")
    exit(1)

# 2. Инициализация TTS (XTTS)
print("\n⏳ Загрузка TTS системы (XTTS)...")
ai_voice = init_tts(None, None, speed_factor=1.1)

# 3. Создаём функцию для генерации
def generate_alya_response(username, text):
    return generate_response(username, text, tokenizer, model)

# 4. Запускаем систему обработки
print("\n⏳ Запуск системы обработки...")
processor = MessageProcessor(
    ai_voice,
    generate_alya_response,
    vtube_loop=vtube_loop,
    tokenizer=tokenizer,
    model=model
)
processor.start()

# 5. 🎤 STT PUSH-TO-TALK (твой голос)
print("\n⏳ Инициализация STT (Speech-to-Text)...")
try:
    from stt import STTManager
    from processing import message_queue
    
    stt_manager = STTManager(message_queue=message_queue)
    stt_manager.load_model()
    stt_manager.start()
    print("✅ STT Push-to-Talk активен! (Mouse 4)")
except Exception as e:
    print(f"⚠️ STT не загружен: {e}")

# 6. 💸 DONATIONALERTS ИНТЕГРАЦИЯ
print("\n⏳ Подключение к DonationAlerts...")
try:
    from donation_alerts import init_donation_alerts, set_priority_callback
    
    # Подключаем callback для отправки донатов в приоритетную очередь
    set_priority_callback(add_priority_event)
    
    da_success, da_loop = init_donation_alerts()
    if da_success:
        print("✅ DonationAlerts подключен! Донаты будут обрабатываться автоматически.")
    else:
        print("⚠️ DonationAlerts не подключен - донаты не будут обрабатываться")
except Exception as e:
    print(f"⚠️ DonationAlerts ошибка: {e}")

# 7. Консольное меню ОТКЛЮЧЕНО - input() блокирует stdout на Windows!
# Используй Twitch чат для команд: !say, !donate и т.д.
print("\n⚠️ Консольное меню отключено (блокирует логи на Windows)")
print("   Управляй через Twitch чат: !say <текст>, !donate и т.д.")
# start_menu()
time.sleep(0.5)
sys.stdout.flush()

# 8. Запускаем Twitch бота (ОСНОВНОЙ ПОТОК - держит программу живой!)
print("\n⏳ Подключение к Twitch...", flush=True)
try:
    print("   [DEBUG] Создаю TwitchBot...", flush=True)
    bot = AlyaTwitchBot(message_callback=add_message)
    print("   [DEBUG] TwitchBot создан!", flush=True)

    print("\n" + "=" * 60)
    print("✅ ВСЕ СИСТЕМЫ ЗАПУЩЕНЫ!")
    print("=" * 60)
    print("\n💡 НАСТРОЙКА VTUBE STUDIO:")
    print("   1. Проверь файлы эмоций в папке модели")
    print("   2. Настрой параметр рта (Mouth Open) -> VoiceVolume")
    print("\n💡 Используйте консольное меню для управления")
    print("💡 Бот читает чат Twitch автоматически\n", flush=True)

    # Twitch бот в ОСНОВНОМ потоке — держит программу живой!
    bot.run()

except KeyboardInterrupt:
    print("\n👋 Завершение работы...")
except Exception as e:
    print(f"\n❌ Ошибка запуска: {e}")