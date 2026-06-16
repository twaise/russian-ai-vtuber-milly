import asyncio
import json
import websockets
import websockets.exceptions
import threading
import random
import os
import sounddevice as sd
import soundfile as sf
import functools


class VTubeStudioAPI:
    def __init__(self, port=8001):
        self.uri = f"ws://localhost:{port}"
        self.websocket = None
        self.connected = False
        self.auth_token = None
        self.cable_device_id = self.find_cable_device()

        # 1. СПИСОК IDLE АНИМАЦИЙ (рандомные позы)
        self.target_anim_names = [
            "idle1", "idle2", "idle3", "idle4", "idle5",
            "idle6", "idle7", "idle8", "idle9", "idle10"
        ]
        self.found_anim_ids = []

        # 1.1 FUGAS АНИМАЦИИ (когда речь о создателе / общается с ним)
        self.target_fugas_names = ["fugas1", "fugas2"]
        self.found_fugas_ids = []

        # 1.2 SINGING АНИМАЦИЯ (зацикленная ~40с)
        self.target_singing_names = ["sing"]
        self.found_singing_ids = []

        # 2. МАППИНГ ЭМОЦИЙ → idle/fugas (просто сохраняем текущую эмоцию)
        self.current_emotion = "neutral"

        # 3. ФЛАГ ДЛЯ РЕЧИ
        self.is_speaking = False
        self.should_interrupt = False  # 🎤 Флаг прерывания
        self.is_singing = False  # 🎵 Флаг пения
        
        # 3.1 FUGAS MODE (для анимаций во время разговора с/про Фугаса)
        self.is_fugas_context = False

        # 4. RECONNECT ЛОГИКА
        self.reconnect_attempts = 0
        self.max_reconnect_attempts = 10
        self.reconnect_delay = 3  # секунды

    def find_cable_device(self):
        try:
            devices = sd.query_devices()
            for i, device in enumerate(devices):
                if "CABLE Input" in device['name'] and device['max_output_channels'] > 0:
                    print(f"🎧 CABLE Input найден: device {i}")
                    return i
            print("⚠️ CABLE Input НЕ найден! Звук пойдёт в устройство по умолчанию.")
            return None
        except Exception as e:
            print(f"⚠️ Ошибка поиска CABLE: {e}")
            return None

    async def connect(self):
        try:
            print(f"🔌 Подключение к {self.uri}...")
            self.websocket = await websockets.connect(
                self.uri,
                ping_interval=20,  # Пинг каждые 20 сек чтобы соединение не умирало
                ping_timeout=10,
                close_timeout=10
            )
            print("✅ Соединение установлено. Авторизация...")

            if not await self.authenticate():
                return False

            self.connected = True
            self.reconnect_attempts = 0  # Сбросить счётчик после успешного подключения

            # Ищем кнопки движений и эмоций
            await self.scan_anim_hotkeys()

            # Запускаем "Жизнь" (чередование Q и Anim)
            asyncio.create_task(self.start_life_cycle())
            
            # Запускаем мониторинг соединения
            asyncio.create_task(self.connection_monitor())

            return True
        except Exception as e:
            print(f"❌ Ошибка подключения VTube: {e}")
            return False
    
    def _ws_is_alive(self):
        """Проверяет жив ли websocket (совместимо с websockets v10-v14+)"""
        ws = self.websocket
        if ws is None:
            return False
        # websockets v14+ (ClientConnection) — используем state
        if hasattr(ws, 'state'):
            try:
                from websockets.frames import CloseCode
                # state — это State enum: CONNECTING, OPEN, CLOSING, CLOSED
                return str(ws.state).upper() in ('OPEN', 'STATE.OPEN')
            except ImportError:
                pass
            return 'OPEN' in str(ws.state).upper()
        # websockets v10-v13 — старый API
        if hasattr(ws, 'closed'):
            return not ws.closed
        if hasattr(ws, 'open'):
            return ws.open
        # Фоллбэк — считаем живым
        return True
    
    async def connection_monitor(self):
        """Мониторит соединение и переподключается если отвалилось"""
        while True:
            await asyncio.sleep(5)  # Проверяем каждые 5 сек
            
            if not self.connected:
                break
            
            try:
                # Проверяем что websocket ещё жив
                if self.websocket is None or not self._ws_is_alive():
                    await self.reconnect()
            except Exception as e:
                # Тихо переподключаемся без спама в консоль
                await self.reconnect()
    
    async def reconnect(self):
        """Переподключение с сохранением токена"""
        if self.reconnect_attempts >= self.max_reconnect_attempts:
            print(f"❌ Превышено макс. попыток ({self.max_reconnect_attempts}). Сдаюсь.")
            self.connected = False
            return False
        
        self.reconnect_attempts += 1
        # Тихое переподключение
        
        await asyncio.sleep(self.reconnect_delay)
        
        try:
            self.websocket = await websockets.connect(
                self.uri,
                ping_interval=20,
                ping_timeout=10,
                close_timeout=10
            )
            
            # Используем СОХРАНЁННЫЙ токен (не нужно заново разрешать!)
            if self.auth_token:
                login_req = {
                    "apiName": "VTubeStudioPublicAPI",
                    "apiVersion": "1.0",
                    "requestID": "reconnect_login",
                    "messageType": "AuthenticationRequest",
                    "data": {"pluginName": "Milly_Final_v3", "pluginDeveloper": "MillyDev",
                             "authenticationToken": self.auth_token}
                }
                await self.websocket.send(json.dumps(login_req))
                res = await self.websocket.recv()
                if json.loads(res).get("data", {}).get("authenticated"):
                    self.reconnect_attempts = 0
                    await self.scan_anim_hotkeys()
                    # 🔥 Перезапускаем жизненный цикл после reconnect!
                    asyncio.create_task(self.start_life_cycle())
                    # print("✅ Переподключение успешно! Жизненный цикл перезапущен.")
                    return True
            
            print("❌ Переподключение не удалось")
            return False
            
        except Exception as e:
            print(f"⚠️ Ошибка при переподключении: {e}")
            return False

    async def authenticate(self):
        try:
            auth_req = {
                "apiName": "VTubeStudioPublicAPI",
                "apiVersion": "1.0",
                "requestID": "auth_req",
                "messageType": "AuthenticationTokenRequest",
                "data": {"pluginName": "Milly_Final_v3", "pluginDeveloper": "MillyDev"}
            }
            await self.websocket.send(json.dumps(auth_req))
            res = await self.websocket.recv()
            data = json.loads(res)
            self.auth_token = data.get("data", {}).get("authenticationToken")

            if not self.auth_token:
                print("❌ Нет токена! (Нажми Allow в VTube Studio)")
                return False

            login_req = {
                "apiName": "VTubeStudioPublicAPI",
                "apiVersion": "1.0",
                "requestID": "login_req",
                "messageType": "AuthenticationRequest",
                "data": {"pluginName": "Milly_Final_v3", "pluginDeveloper": "MillyDev",
                         "authenticationToken": self.auth_token}
            }
            await self.websocket.send(json.dumps(login_req))
            res = await self.websocket.recv()
            return json.loads(res).get("data", {}).get("authenticated")
        except Exception as e:
            print(f"Ошибка авторизации: {e}")
            return False

    async def scan_anim_hotkeys(self):
        # Логи отключены для чистоты консоли
        try:
            req = {
                "apiName": "VTubeStudioPublicAPI", "apiVersion": "1.0",
                "requestID": "get_hotkeys", "messageType": "HotkeysInCurrentModelRequest"
            }
            await self.websocket.send(json.dumps(req))
            res = await self.websocket.recv()
            data = json.loads(res)

            self.found_anim_ids = []
            self.found_fugas_ids = []
            self.found_singing_ids = []

            if "data" in data and "availableHotkeys" in data["data"]:
                for item in data["data"]["availableHotkeys"]:
                    name = item.get("name", "")
                    hotkey_id = item.get("hotkeyID", "")

                    if name in self.target_anim_names:
                        self.found_anim_ids.append(hotkey_id)
                    elif name in self.target_fugas_names:
                        self.found_fugas_ids.append(hotkey_id)
                    elif name in self.target_singing_names:
                        self.found_singing_ids.append(hotkey_id)
            
            print(f"   🎭 Найдено: idle={len(self.found_anim_ids)}, fugas={len(self.found_fugas_ids)}, singing={len(self.found_singing_ids)}")
            
        except Exception as e:
            print(f"⚠️ Ошибка сканирования кнопок: {e}")

    async def trigger_hotkey(self, hotkey_id):
        if not self.websocket:
            return
        try:
            # 🔥 Проверяем что WS ещё жив перед отправкой
            if not self._ws_is_alive():
                print("⚠️ WS закрыт, запускаю reconnect...")
                await self.reconnect()
                return
            req = {
                "apiName": "VTubeStudioPublicAPI", "apiVersion": "1.0",
                "requestID": f"trig_{hotkey_id}", "messageType": "HotkeyTriggerRequest",
                "data": {"hotkeyID": hotkey_id}
            }
            await self.websocket.send(json.dumps(req))
            await self.websocket.recv()  # Читаем ответ чтобы не засорять буфер
        except websockets.exceptions.ConnectionClosed:
            print("⚠️ WS отвалился при trigger_hotkey, reconnect...")
            await self.reconnect()
        except Exception as e:
            print(f"⚠️ trigger_hotkey error: {e}")
    
    async def trigger_emotion(self, emotion: str):
        """Запускает анимацию по эмоции — рандомный idle или fugas"""
        emotion = emotion.lower().strip()
        self.current_emotion = emotion
        
        # Если fugas контекст — fugas анимация
        if self.is_fugas_context and self.found_fugas_ids:
            fugas_id = random.choice(self.found_fugas_ids)
            await self.trigger_hotkey(fugas_id)
            return True
        
        # Иначе рандомный idle
        if self.found_anim_ids:
            anim_id = random.choice(self.found_anim_ids)
            await self.trigger_hotkey(anim_id)
            return True
        
        return False
    
    async def trigger_fugas_anim(self):
        """Запускает fugas-анимацию (когда разговор с/про создателя)"""
        if self.found_fugas_ids:
            fugas_id = random.choice(self.found_fugas_ids)
            await self.trigger_hotkey(fugas_id)
            return True
        # Fallback на обычный idle если fugas анимации не найдены
        if self.found_anim_ids:
            anim_id = random.choice(self.found_anim_ids)
            await self.trigger_hotkey(anim_id)
        return False

    async def trigger_expression(self, filename, active=True):
        # Не используется
        pass

    async def set_random_expression(self):
        # Не используется
        pass

    async def start_life_cycle(self):
        """ГЛАВНЫЙ ЦИКЛ — рандомные idle анимации каждые 9.5 сек"""
        await asyncio.sleep(2)
        print("🎭 Life cycle запущен! Idle анимации каждые 9.5с")

        while self.connected:
            if not self._ws_is_alive():
                print("⚠️ WS не жив в life_cycle, жду...")
                await asyncio.sleep(5)
                continue

            try:
                # Рандомный idle (или fugas если контекст)
                if self.is_fugas_context and self.found_fugas_ids:
                    anim_id = random.choice(self.found_fugas_ids)
                elif self.found_anim_ids:
                    anim_id = random.choice(self.found_anim_ids)
                else:
                    anim_id = None
                
                if anim_id:
                    await self.trigger_hotkey(anim_id)

                await asyncio.sleep(9.5)  # idle анимации 10с → запуск каждые 9.5с

            except websockets.exceptions.ConnectionClosed:
                print("⚠️ WS отвалился в life_cycle, жду reconnect...")
                await asyncio.sleep(5)
            except Exception as e:
                print(f"⚠️ Ошибка в цикле анимаций: {e}")
                await asyncio.sleep(2)

    def play_audio_sync(self, audio_path):
        """Воспроизводит аудио синхронно (с поддержкой прерывания)"""
        self.should_interrupt = False  # Сброс флага от предыдущих прерываний
        try:
            if not os.path.exists(audio_path):
                return

            # ⚡ Если файл уже проигран через TTS streaming — пропускаем
            try:
                from tts import was_already_played, _already_played
                if was_already_played(audio_path):
                    norm_path = os.path.normcase(os.path.abspath(audio_path))
                    _already_played.discard(norm_path)
                    return
            except ImportError:
                pass

            data, fs = sf.read(audio_path)

            if self.cable_device_id is not None:
                sd.play(data, fs, device=self.cable_device_id)
            else:
                sd.play(data, fs)

            # Ждём с проверкой прерывания каждые 100мс
            while sd.get_stream().active:
                if self.should_interrupt:
                    sd.stop()  # Прерываем!
                    print("⏹️ TTS прервано!")
                    break
                sd.sleep(100)
            
            self.should_interrupt = False

        except Exception as e:
            print(f"Ошибка воспроизведения аудио: {e}")

    def play_song_dual(self, full_song_path, vocals_path=None):
        """🎵 Воспроизведение песни с танцевальной анимацией:
        - Песня → VB-Cable (OBS и VTube слышат)
        - Анимация sing → VTube Studio (Милли танцует)
        - Idle анимации паузятся на время песни
        
        Args:
            full_song_path: Путь к песне
            vocals_path: Не используется (оставлен для совместимости)
        """
        self.should_interrupt = False
        try:
            if not os.path.exists(full_song_path):
                print(f"❌ Файл не найден: {full_song_path}")
                return
            
            data, fs = sf.read(full_song_path)
            if len(data.shape) > 1:
                data = data.mean(axis=1)
            
            duration = len(data) / fs
            print(f"🎵 Играю песню: {os.path.basename(full_song_path)} ({duration:.0f}с)")
            
            # 🎤 Включаем режим пения в animation server (паузит idle + запускает анимацию)
            try:
                import requests as _req
                _req.post("http://localhost:8002/singing?on=true", timeout=2)
                _req.post("http://localhost:8002/emotion", 
                          json={"emotion": "sing", "duration": duration}, timeout=2)
                print("💃 Анимация пения запущена")
            except Exception:
                pass  # animation server может быть не запущен
            
            # Играем через VB-Cable
            if self.cable_device_id is not None:
                sd.play(data, fs, device=self.cable_device_id)
            else:
                sd.play(data, fs)
            
            # Ждём завершения
            while sd.get_stream().active:
                if self.should_interrupt:
                    sd.stop()
                    print("⏹️ Песня прервана!")
                    break
                sd.sleep(100)
            
            # 🎤 Выключаем режим пения
            try:
                import requests as _req
                _req.post("http://localhost:8002/singing?on=false", timeout=2)
                _req.post("http://localhost:8002/idle", timeout=2)
                print("💃 Анимация пения остановлена")
            except Exception:
                pass
            
            self.should_interrupt = False
            
        except Exception as e:
            print(f"❌ Ошибка воспроизведения песни: {e}")
            import traceback
            traceback.print_exc()
    
    def stop_speaking(self):
        """🎤 Прерывает текущее воспроизведение"""
        if self.is_speaking:
            self.should_interrupt = True
            try:
                sd.stop()
            except:
                pass
            # Также прерываем TTS streaming
            try:
                from tts import ImprovedAIVoice
                # Прерываем через глобальный флаг
            except:
                pass
            print("🔇 Милли замолчала (прервано голосом)")

    async def speak(self, audio_path, text, is_nickname=False):
        """Воспроизводит речь БЕЗ блокировки цикла анимаций
        
        Args:
            is_nickname: Если True - не выводит "Говорю:" в лог
        """
        if not self.connected:
            return

        try:
            if not is_nickname:
                print(f"🔊 Говорю: {text[:50]}...", flush=True)

            self.is_speaking = True

            loop = asyncio.get_running_loop()
            
            # Запускаем воспроизведение в отдельном потоке
            audio_future = loop.run_in_executor(None, self.play_audio_sync, audio_path)
            
            # Пока играет аудио — повторяем анимацию
            while not audio_future.done():
                if self.is_singing and self.found_singing_ids:
                    # 🎵 Пение — зацикленная анимация каждые 35с
                    singing_id = self.found_singing_ids[0]
                    await self.trigger_hotkey(singing_id)
                    await asyncio.sleep(35)
                elif self.is_fugas_context:
                    # Fugas анимации во время речи о создателе
                    await self.trigger_fugas_anim()
                    await asyncio.sleep(8)
                elif self.current_emotion and self.current_emotion != "neutral":
                    await self.trigger_emotion(self.current_emotion)
                    await asyncio.sleep(8)
                else:
                    await asyncio.sleep(8)
            
            # Ждём завершения аудио
            await audio_future

            self.is_speaking = False
            self.is_fugas_context = False  # Сбрасываем после речи

        except Exception as e:
            print(f"Ошибка speak: {e}")
            self.is_speaking = False

    async def close(self):
        self.connected = False
        if self.websocket:
            await self.websocket.close()


vtube = VTubeStudioAPI(port=8010)


def _start_background_loop(loop):
    """Функция для запуска цикла в отдельном потоке"""
    asyncio.set_event_loop(loop)
    loop.run_forever()


def init_vtube_studio():
    """Запускает VTube Studio в вечном фоновом потоке"""
    loop = asyncio.new_event_loop()

    t = threading.Thread(target=_start_background_loop, args=(loop,), daemon=True)
    t.start()

    future = asyncio.run_coroutine_threadsafe(vtube.connect(), loop)
    success = future.result()

    return success, loop


def send_audio_to_vtube(audio_path, text, loop, emotion="neutral", wait=True, is_nickname=False, is_fugas=False):
    """Отправляет аудио в VTube Studio с эмоцией!
    
    Args:
        wait: Если True - ждёт завершения аудио (блокирует). Если False - запускает асинхронно.
        is_nickname: Если True - не печатает "Говорю:" (для ников)
        is_fugas: Если True - играет fugas-анимации вместо обычных
    """
    if not vtube.connected:
        return False

    try:
        # Устанавливаем fugas контекст
        vtube.is_fugas_context = is_fugas
        
        if is_fugas:
            # Fugas анимация
            asyncio.run_coroutine_threadsafe(
                vtube.trigger_fugas_anim(),
                loop
            ).result(timeout=5)
        elif emotion and emotion != "neutral":
            # Обычная эмоция
            asyncio.run_coroutine_threadsafe(
                vtube.trigger_emotion(emotion),
                loop
            ).result(timeout=5)
        
        # Потом говорим
        future = asyncio.run_coroutine_threadsafe(
            vtube.speak(audio_path, text, is_nickname=is_nickname),
            loop
        )

        if wait:
            # Для песен нужен больший таймаут (до 10 минут)
            timeout = 600 if vtube.is_singing else 60
            future.result(timeout=timeout)  # Ждём завершения
        # Иначе просто запустили асинхронно и продолжаем

        return True

    except Exception as e:
        print(f"Ошибка отправки аудио: {e}")
        return False


def parse_emotion_from_text(text: str) -> tuple:
    """
    Парсит эмоцию из текста LLM.
    Возвращает (emotion, clean_text)
    
    Примеры:
        "[happy] Привет!" -> ("happy", "Привет!")
        "Просто текст" -> ("neutral", "Просто текст")
    """
    import re
    match = re.match(r'\[(\w+)\]\s*(.*)', text, re.DOTALL)
    if match:
        emotion = match.group(1).lower()
        clean_text = match.group(2).strip()
        return emotion, clean_text
    return "neutral", text


def stop_milly_speaking():
    """🎤 Прерывает Милли когда создатель начинает говорить"""
    vtube.stop_speaking()