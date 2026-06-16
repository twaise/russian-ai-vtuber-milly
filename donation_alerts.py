# -*- coding: utf-8 -*-
"""
DonationAlerts интеграция - POLLING ВЕРСИЯ (более стабильная)
Опрашивает REST API каждые 5 секунд
"""
import asyncio
import threading
import aiohttp
import json
import os
import random
from datetime import datetime
from config import DONATIONALERTS_APP_ID, DONATIONALERTS_API_KEY

# ================= ФРАЗЫ МИЛЛИ ДЛЯ ДОНАТОВ =================
DONATE_PHRASES = [
    "Ого, {nickname} закинул {amount}! Ты просто космос, спасибо!",
    "{nickname}, ты что?! {amount}?! Я в шоке, спасибо огромное!",
    "Аааа! {nickname} с {amount}! Ты сделал мой день, спасибо!",
]

# Глобальный callback
priority_event_callback = None


class DonationAlertsPoller:
    """
    Получает донаты через REST API polling.
    Более стабильный, чем WebSocket!
    """
    
    def __init__(self):
        self.running = False
        self.access_token = None
        self.last_donation_id = None  # Запоминаем последний донат
        self.poll_interval = 5  # секунд
        
    async def start_polling(self, access_token: str):
        """Запускает polling донатов"""
        self.access_token = access_token
        self.running = True
        
        # Получаем последний донат чтобы не дублировать старые
        await self._get_last_donation_id()
        
        # 📊 Синхронизируем прогресс-бар с историей донатов
        await self._sync_initial_donations()
        
        print(f"✅ DonationAlerts Polling запущен! Проверка каждые {self.poll_interval} сек...")
        
        while self.running:
            try:
                await self._check_new_donations()
                await asyncio.sleep(self.poll_interval)
            except Exception as e:
                print(f"⚠️ Ошибка polling: {e}")
                await asyncio.sleep(10)  # Подождём подольше при ошибке
    
    async def _get_last_donation_id(self):
        """Получает ID последнего доната"""
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {self.access_token}"}
            async with session.get(
                "https://www.donationalerts.com/api/v1/alerts/donations",
                headers=headers,
                params={"page": 1}
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    donations = data.get("data", [])
                    if donations:
                        self.last_donation_id = donations[0].get("id")
                        print(f"📌 Последний донат ID: {self.last_donation_id}")
                else:
                    print(f"⚠️ Не удалось получить донаты: {resp.status}")
    
    async def _sync_initial_donations(self):
        """📊 Подтягивает ВСЕ прошлые донаты из API и обновляет donate_progress.json"""
        progress_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "donate_progress.json")
        
        try:
            total_amount = 0
            all_donations = []
            page = 1
            
            async with aiohttp.ClientSession() as session:
                headers = {"Authorization": f"Bearer {self.access_token}"}
                
                while True:
                    async with session.get(
                        "https://www.donationalerts.com/api/v1/alerts/donations",
                        headers=headers,
                        params={"page": page}
                    ) as resp:
                        if resp.status != 200:
                            print(f"⚠️ Sync: ошибка страницы {page}: {resp.status}")
                            break
                        
                        data = await resp.json()
                        donations = data.get("data", [])
                        
                        if not donations:
                            break
                        
                        for d in donations:
                            try:
                                amt = float(d.get("amount", 0))
                                currency = d.get("currency", "RUB")
                                nickname = d.get("username") or d.get("name", "Аноним")
                                
                                # Считаем только RUB (или конвертируем если нужно)
                                if currency == "RUB":
                                    total_amount += amt
                                    all_donations.append({
                                        "nickname": nickname,
                                        "amount": amt,
                                        "currency": currency,
                                        "timestamp": d.get("created_at", "")
                                    })
                            except (ValueError, TypeError):
                                pass
                        
                        # Проверяем есть ли следующая страница
                        meta = data.get("meta", {})
                        last_page = meta.get("last_page", 1)
                        if page >= last_page:
                            break
                        page += 1
            
            # Обновляем donate_progress.json
            progress_data = {
                "goal_name": "Новый мозг для Госпожи \ud83e\udde0",
                "goal_description": "Видеокарта чтобы Милли думала быстрее",
                "goal_amount": 5000,
                "current_amount": 0,
                "currency": "₽",
                "donations": []
            }
            
            if os.path.exists(progress_file):
                with open(progress_file, 'r', encoding='utf-8') as f:
                    progress_data = json.load(f)
            
            progress_data["current_amount"] = total_amount
            progress_data["donations"] = list(reversed(all_donations))  # Старые первыми
            
            with open(progress_file, 'w', encoding='utf-8') as f:
                json.dump(progress_data, f, ensure_ascii=False, indent=4)
            
            print(f"📊 Синхронизация: {total_amount:.0f} ₽ из {len(all_donations)} донатов (страниц: {page})")
            
        except Exception as e:
            print(f"⚠️ Ошибка синхронизации донатов: {e}")
    
    async def _check_new_donations(self):
        """Проверяет новые донаты"""
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {self.access_token}"}
            async with session.get(
                "https://www.donationalerts.com/api/v1/alerts/donations",
                headers=headers,
                params={"page": 1}
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    donations = data.get("data", [])
                    
                    # Ищем новые донаты
                    new_donations = []
                    for donation in donations:
                        if self.last_donation_id is None:
                            break  # Первый запуск - не обрабатываем старые
                        if donation["id"] == self.last_donation_id:
                            break  # Дошли до уже обработанного
                        new_donations.append(donation)
                    
                    # Обрабатываем новые (в обратном порядке - старые первыми)
                    for donation in reversed(new_donations):
                        await self._process_donation(donation)
                        self.last_donation_id = donation["id"]
                        
                elif resp.status == 401:
                    print("❌ Токен истёк! Нужна переавторизация.")
                    self.running = False
    
    async def _process_donation(self, donation: dict):
        """Обрабатывает новый донат"""
        nickname = donation.get("username") or donation.get("name", "Аноним")
        amount = donation.get("amount", 0)
        currency = donation.get("currency", "RUB")
        message = donation.get("message", "") or ""
        
        amount_str = f"{amount} {currency}"
        
        print(f"\n💸 НОВЫЙ ДОНАТ!")
        print(f"   От: {nickname}")
        print(f"   Сумма: {amount_str}")
        if message:
            print(f"   Сообщение: {message}")
        
        # 📊 Обновляем прогресс-бар доната
        _update_donate_progress(nickname, amount, currency)
        
        # Отправляем в приоритетную очередь
        if priority_event_callback:
            priority_event_callback({
                "type": "donate",
                "nickname": nickname,
                "amount": amount_str,
                "message": message,
            })
    
    def stop(self):
        self.running = False


def _update_donate_progress(nickname: str, amount, currency: str):
    """📊 Обновляет donate_progress.json при каждом донате"""
    progress_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "donate_progress.json")
    
    try:
        # Парсим сумму (может быть float или string)
        try:
            amount_num = float(amount)
        except (ValueError, TypeError):
            amount_num = 0
        
        if amount_num <= 0:
            return
        
        # Читаем текущий прогресс
        data = {
            "goal_name": "Цель",
            "goal_description": "",
            "goal_amount": 5000,
            "current_amount": 0,
            "currency": "₽",
            "donations": []
        }
        
        if os.path.exists(progress_file):
            with open(progress_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
        
        # Добавляем донат
        data["current_amount"] = data.get("current_amount", 0) + amount_num
        data.setdefault("donations", []).append({
            "nickname": nickname,
            "amount": amount_num,
            "currency": currency,
            "timestamp": datetime.now().isoformat()
        })
        
        # Сохраняем
        with open(progress_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
        
        print(f"📊 Прогресс: {data['current_amount']}/{data['goal_amount']} {data['currency']}")
        
    except Exception as e:
        print(f"⚠️ Ошибка обновления прогресса: {e}")


# Глобальный объект
donation_poller = DonationAlertsPoller()


def set_priority_callback(callback):
    """Устанавливает callback для событий"""
    global priority_event_callback
    priority_event_callback = callback


async def start_oauth_flow():
    """
    Запуск OAuth авторизации для DonationAlerts.
    """
    import webbrowser
    from aiohttp import web
    
    auth_url = (
        f"https://www.donationalerts.com/oauth/authorize"
        f"?client_id={DONATIONALERTS_APP_ID}"
        f"&redirect_uri=http://localhost:3000/da_callback"
        f"&response_type=code"
        f"&scope=oauth-donation-subscribe oauth-donation-index oauth-user-show"
    )
    
    print("🌐 Открываю браузер для авторизации DonationAlerts...")
    webbrowser.open(auth_url)
    
    access_token = None
    
    async def handle_callback(request):
        nonlocal access_token
        code = request.query.get("code")
        
        if code:
            async with aiohttp.ClientSession() as session:
                data = {
                    "grant_type": "authorization_code",
                    "client_id": DONATIONALERTS_APP_ID,
                    "client_secret": DONATIONALERTS_API_KEY,
                    "redirect_uri": "http://localhost:3000/da_callback",
                    "code": code
                }
                async with session.post(
                    "https://www.donationalerts.com/oauth/token",
                    data=data
                ) as resp:
                    if resp.status == 200:
                        token_data = await resp.json()
                        access_token = token_data.get("access_token")
                        print(f"✅ Получен access_token!")
                        return web.Response(text="Авторизация успешна! Можете закрыть это окно.")
                    else:
                        error = await resp.text()
                        print(f"❌ Ошибка получения токена: {error}")
                        return web.Response(text=f"Ошибка: {error}")
        
        return web.Response(text="Ошибка: код не получен")
    
    app = web.Application()
    app.router.add_get("/da_callback", handle_callback)
    
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "localhost", 3000)
    await site.start()
    
    print("⏳ Ожидаю авторизацию... (сервер на localhost:3000)")
    
    for _ in range(120):
        if access_token:
            break
        await asyncio.sleep(1)
    
    await runner.cleanup()
    
    return access_token


def _run_async_loop(loop):
    asyncio.set_event_loop(loop)
    loop.run_forever()


def init_donation_alerts():
    """Инициализация DonationAlerts с polling"""
    loop = asyncio.new_event_loop()
    
    t = threading.Thread(target=_run_async_loop, args=(loop,), daemon=True)
    t.start()
    
    # Запускаем OAuth
    future = asyncio.run_coroutine_threadsafe(start_oauth_flow(), loop)
    
    try:
        access_token = future.result(timeout=180)
        
        if access_token:
            # Запускаем polling
            asyncio.run_coroutine_threadsafe(
                donation_poller.start_polling(access_token),
                loop
            )
            return True, loop
        else:
            print("❌ Не удалось получить токен DonationAlerts")
            return False, None
            
    except Exception as e:
        print(f"❌ Ошибка DonationAlerts: {e}")
        return False, None


# ============== ТЕСТ ==============
if __name__ == "__main__":
    def test_callback(event):
        print(f"📥 Событие: {event}")
    
    set_priority_callback(test_callback)
    success, loop = init_donation_alerts()
    
    if success:
        print("\n✅ DonationAlerts Polling работает!")
        print("Жду донаты... (отправь реальный донат для теста)")
        
        try:
            while True:
                pass
        except KeyboardInterrupt:
            print("Выход...")
