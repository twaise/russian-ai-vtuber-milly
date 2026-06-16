# -*- coding: utf-8 -*-
"""
Twitch EventSub - слушаем события подписок
С РУЧНЫМ OAuth (более стабильный!)
"""
import asyncio
import threading
import aiohttp
from aiohttp import web
import webbrowser
import random
from twitchAPI.twitch import Twitch
from twitchAPI.type import AuthScope
from twitchAPI.eventsub.websocket import EventSubWebsocket
from twitchAPI.object.eventsub import ChannelSubscribeEvent
from config import (
    TWITCH_CLIENT_ID, TWITCH_CLIENT_SECRET, 
    TWITCH_CHANNEL, TWITCH_REDIRECT_URI
)

# ================= ФРАЗЫ МИЛЛИ =================
SUBSCRIBE_PHRASES = [
    "Оооо, {nickname} подписался! Спасибо, ты лучший!",
    "Ахх, {nickname}! Добро пожаловать в мою маленькую ведьмовскую семью!",
    "Уау, {nickname} теперь с нами! Это так мило, спасибо!",
    "Хехе, {nickname} решил остаться! Ты не пожалеешь, обещаю!",
    "{nickname}, спасибо за подписку! Теперь ты настоящая часть команды!",
    "Ого, {nickname}! Спасибо огромное за саб!",
]

# Глобальный callback
priority_event_callback = None


class TwitchEventSub:
    def __init__(self):
        self.twitch = None
        self.eventsub = None
        self.user_id = None
        self.running = False
        self.access_token = None
        
    async def setup_with_token(self, access_token: str, refresh_token: str = None):
        """Настройка с уже полученным токеном"""
        print("🔌 Подключение к Twitch EventSub...")
        
        try:
            self.access_token = access_token
            
            # Создаём клиент Twitch
            self.twitch = await Twitch(TWITCH_CLIENT_ID, TWITCH_CLIENT_SECRET)
            
            # Устанавливаем токен
            target_scopes = [
                AuthScope.CHANNEL_READ_SUBSCRIPTIONS,
                AuthScope.MODERATOR_READ_FOLLOWERS
            ]
            await self.twitch.set_user_authentication(access_token, target_scopes, refresh_token)
            
            # Получаем ID канала
            users = self.twitch.get_users(logins=[TWITCH_CHANNEL])
            async for user in users:
                self.user_id = user.id
                print(f"✅ Twitch авторизован! User ID: {self.user_id}")
                break
            
            if not self.user_id:
                print("❌ Не удалось получить User ID")
                return False
                
            # Запускаем EventSub через WebSocket
            self.eventsub = EventSubWebsocket(self.twitch)
            self.eventsub.start()
            
            # Подписываемся на события подписок
            await self.eventsub.listen_channel_subscribe(
                broadcaster_user_id=self.user_id,
                callback=self._on_subscribe
            )
            
            print("✅ EventSub подключен! Слушаем подписки...")
            self.running = True
            return True
            
        except Exception as e:
            print(f"❌ Ошибка Twitch EventSub: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    async def _on_subscribe(self, event: ChannelSubscribeEvent):
        """Обработка новой подписки"""
        nickname = event.event.user_name
        tier = event.event.tier
        
        tier_name = {"1000": "Tier 1", "2000": "Tier 2", "3000": "Tier 3"}.get(tier, "")
        
        phrase = random.choice(SUBSCRIBE_PHRASES).format(nickname=nickname)
        print(f"🎉 ПОДПИСКА: {nickname} ({tier_name})")
        
        if priority_event_callback:
            priority_event_callback({
                "type": "subscribe",
                "nickname": nickname,
                "tier": tier_name,
                "phrase": phrase
            })
    
    async def close(self):
        self.running = False
        if self.eventsub:
            await self.eventsub.stop()
        if self.twitch:
            await self.twitch.close()


# Глобальный объект
twitch_events = TwitchEventSub()


def set_priority_callback(callback):
    global priority_event_callback
    priority_event_callback = callback


async def start_oauth_flow():
    """
    РУЧНОЙ OAuth flow - более стабильный!
    """
    # Формируем URL авторизации
    scopes = "channel:read:subscriptions+moderator:read:followers"
    auth_url = (
        f"https://id.twitch.tv/oauth2/authorize"
        f"?client_id={TWITCH_CLIENT_ID}"
        f"&redirect_uri={TWITCH_REDIRECT_URI}"
        f"&response_type=code"
        f"&scope={scopes}"
    )
    
    access_token = None
    refresh_token = None
    
    async def handle_callback(request):
        nonlocal access_token, refresh_token
        code = request.query.get("code")
        error = request.query.get("error")
        
        if error:
            print(f"❌ Ошибка авторизации: {error}")
            return web.Response(text=f"Ошибка: {error}")
        
        if code:
            print(f"📥 Получен код авторизации!")
            
            # Обмениваем код на токен
            async with aiohttp.ClientSession() as session:
                data = {
                    "client_id": TWITCH_CLIENT_ID,
                    "client_secret": TWITCH_CLIENT_SECRET,
                    "code": code,
                    "grant_type": "authorization_code",
                    "redirect_uri": TWITCH_REDIRECT_URI
                }
                async with session.post(
                    "https://id.twitch.tv/oauth2/token",
                    data=data
                ) as resp:
                    if resp.status == 200:
                        token_data = await resp.json()
                        access_token = token_data.get("access_token")
                        refresh_token = token_data.get("refresh_token")
                        print(f"✅ Получен access_token!")
                        return web.Response(text="Авторизация успешна! Можете закрыть это окно.")
                    else:
                        error_text = await resp.text()
                        print(f"❌ Ошибка получения токена: {error_text}")
                        return web.Response(text=f"Ошибка: {error_text}")
        
        return web.Response(text="Ошибка: код не получен")
    
    # Создаём сервер
    app = web.Application()
    app.router.add_get("/callback", handle_callback)
    
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "localhost", 3000)
    await site.start()
    
    print("⏳ Сервер запущен на localhost:3000")
    print("🌐 Открываю браузер для авторизации Twitch...")
    
    # Даём серверу время запуститься
    await asyncio.sleep(1)
    
    # Открываем браузер
    webbrowser.open(auth_url)
    
    # Ждём токен
    for _ in range(180):  # 3 минуты
        if access_token:
            break
        await asyncio.sleep(1)
    
    await runner.cleanup()
    
    return access_token, refresh_token


def _run_async_loop(loop):
    asyncio.set_event_loop(loop)
    loop.run_forever()


def init_twitch_eventsub():
    """Инициализация с ручным OAuth"""
    loop = asyncio.new_event_loop()
    
    t = threading.Thread(target=_run_async_loop, args=(loop,), daemon=True)
    t.start()
    
    # Запускаем OAuth
    future = asyncio.run_coroutine_threadsafe(start_oauth_flow(), loop)
    
    try:
        access_token, refresh_token = future.result(timeout=200)
        
        if access_token:
            # Настраиваем EventSub
            setup_future = asyncio.run_coroutine_threadsafe(
                twitch_events.setup_with_token(access_token, refresh_token),
                loop
            )
            success = setup_future.result(timeout=30)
            return success, loop
        else:
            print("❌ Не удалось получить токен Twitch")
            return False, None
            
    except Exception as e:
        print(f"❌ Ошибка инициализации Twitch EventSub: {e}")
        import traceback
        traceback.print_exc()
        return False, None


# ============== ТЕСТ ==============
if __name__ == "__main__":
    def test_callback(event):
        print(f"📥 Событие: {event}")
    
    set_priority_callback(test_callback)
    success, loop = init_twitch_eventsub()
    
    if success:
        print("\n✅ Twitch EventSub работает! Ожидаем подписки...")
        print("Подпишись на канал с другого аккаунта для теста")
        
        try:
            while True:
                pass
        except KeyboardInterrupt:
            print("Выход...")
