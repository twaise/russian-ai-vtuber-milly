# -*- coding: utf-8 -*-
"""
VTube Animation Client
======================
Клиент для отправки эмоций на vtube_animation_server.py
"""

import requests
from typing import Optional

ANIMATION_SERVER_URL = "http://localhost:8002"


class AnimationClient:
    """Клиент для управления анимациями VTube Studio"""
    
    def __init__(self, server_url: str = ANIMATION_SERVER_URL):
        self.server_url = server_url
        self._connected = False
    
    def check_connection(self) -> bool:
        """Проверить подключение к серверу"""
        try:
            resp = requests.get(f"{self.server_url}/status", timeout=2)
            if resp.status_code == 200:
                self._connected = resp.json().get("connected", False)
                return self._connected
        except:
            pass
        self._connected = False
        return False
    
    def trigger_emotion(self, emotion: str, duration: float = 0) -> bool:
        """
        Отправить эмоцию на сервер анимаций
        
        Args:
            emotion: happy, sad, angry, neutral, surprised, thinking, shy, excited
            duration: длительность анимации (0 = по умолчанию)
        """
        try:
            resp = requests.post(
                f"{self.server_url}/emotion",
                json={"emotion": emotion, "duration": duration},
                timeout=5
            )
            self._warn_shown = False
            return resp.status_code == 200
        except requests.exceptions.ConnectionError:
            if not getattr(self, '_warn_shown', False):
                print(f"[Animation] ⚠️ Сервер анимаций недоступен (порт 8002) — пропускаю")
                self._warn_shown = True
            return False
        except Exception as e:
            print(f"[Animation] Error: {e}")
            return False
    
    def set_idle(self) -> bool:
        """Переключить в idle режим"""
        try:
            resp = requests.post(f"{self.server_url}/idle", timeout=2)
            return resp.status_code == 200
        except:
            return False


# Глобальный клиент
_animation_client: Optional[AnimationClient] = None


def get_animation_client() -> AnimationClient:
    """Получить экземпляр клиента"""
    global _animation_client
    if _animation_client is None:
        _animation_client = AnimationClient()
    return _animation_client


def trigger_animation(emotion: str, duration: float = 0) -> bool:
    """Быстрый вызов анимации"""
    client = get_animation_client()
    return client.trigger_emotion(emotion, duration)
