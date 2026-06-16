"""
🌐 Мини HTTP-сервер для виджетов
Запускай отдельно от main.py

Запуск: python widget_server.py
Или: .venv\Scripts\python widget_server.py
"""

import http.server
import socketserver
import os
import sys

PORT = 8081  # Другой порт чтобы не конфликтовать с main.py
DIRECTORY = os.path.dirname(os.path.abspath(__file__))


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)
    
    def log_message(self, format, *args):
        pass  # Без логов
    
    def end_headers(self):
        # CORS + no-cache заголовки для ВСЕХ ответов
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate')
        super().end_headers()


# Разрешаем переиспользование порта (фикс WinError 10048 после Ctrl+C)
class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True


if __name__ == "__main__":
    print("="*50)
    print("🌐 СЕРВЕР ВИДЖЕТОВ")
    print("="*50)
    print(f"\n📁 Папка: {DIRECTORY}")
    print(f"🔗 URL: http://localhost:{PORT}/")
    print()
    print("📺 Виджеты:")
    print(f"   PNGTuber:   http://localhost:{PORT}/pngtuber_widget.html")
    print(f"   Тамагочи:   http://localhost:{PORT}/tamagotchi_widget.html")
    print(f"   Субтитры:   http://localhost:{PORT}/subtitle_widget.html")
    print(f"   Донат-цель: http://localhost:{PORT}/donate_progress_widget.html")
    print(f"   💻 Планшет: http://localhost:{PORT}/creator_tablet_widget.html")
    print()
    print("💡 Добавь в OBS как Browser Source")
    print("❌ Для остановки: Ctrl+C")
    print()
    
    with ReusableTCPServer(("", PORT), QuietHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n👋 Сервер остановлен")
