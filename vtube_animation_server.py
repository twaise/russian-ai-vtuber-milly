# -*- coding: utf-8 -*-
"""
🎭 VTube Studio Animation Server
================================
Отдельный сервер для анимаций Милли.
Получает эмоции и проигрывает соответствующие анимации.

Запуск:
    python vtube_animation_server.py

API:
    POST http://localhost:8002/emotion  {"emotion": "happy"}
    POST http://localhost:8002/idle     (переключить в idle)
    GET  http://localhost:8002/status
"""

import asyncio
import random
import time
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn
import threading
from config import CREATOR_NICKNAME

# ============ ANIMATION CONFIG ============
# Создай hotkeys в VTube Studio с такими именами:

ANIMATIONS = {
    # Idle анимации (когда молчит) - 10 штук
    "idle": ["idle1", "idle2", "idle3", "idle4", "idle5", "idle6", "idle7", "idle8", "idle9", "idle10"],
    
    # Фугас (когда создатель пишет)
    "fugas": ["fugas1", "fugas2"],
    
    # 🎤 Анимация пения/танца
    "sing": ["sing1"],
    
    # Эмоции → маппим на idle (пока нет отдельных hotkey)
    "happy": ["idle1", "idle2", "idle3"],
    "neutral": ["idle4", "idle5", "idle6"],
    "sad": ["idle7", "idle8"],
    "angry": ["idle9", "idle10"],
    "surprised": ["idle1", "idle3"],
}

# Длительности анимаций (секунды)
IDLE_DURATION = 10
EMOTION_DURATION = 10

# VTube Studio connection
ANIMATION_SERVER_PORT = 8002  # Наш сервер
VTUBE_WS_PORT = 8010  # VTube Studio API порт (не 8001 — занят LLM!)

app = FastAPI(title="Milly Animation Server")

# Global state
vtube_api = None
current_emotion = "idle"
idle_task = None
is_speaking = False
is_singing = False  # 🎤 Пауза idle при пении


class EmotionRequest(BaseModel):
    emotion: str
    duration: float = 0  # Если 0, используем EMOTION_DURATION


# ============ VTUBE STUDIO API ============
class VTubeAPI:
    def __init__(self):
        self.ws = None
        self.authenticated = False
        self.hotkey_ids = {}  # name -> id mapping
        
    async def connect(self):
        """Connect to VTube Studio"""
        import websockets
        try:
            self.ws = await websockets.connect(f"ws://localhost:{VTUBE_WS_PORT}")
            print("✅ Connected to VTube Studio")
            await self.authenticate()
            await self.scan_hotkeys()
            return True
        except Exception as e:
            print(f"❌ VTube Studio connection failed: {e}")
            return False
    
    async def authenticate(self):
        """Authenticate with VTube Studio"""
        import json
        
        # Request token
        auth_request = {
            "apiName": "VTubeStudioPublicAPI",
            "apiVersion": "1.0",
            "requestID": "auth_token",
            "messageType": "AuthenticationTokenRequest",
            "data": {
                "pluginName": "Milly Animation Server",
                "pluginDeveloper": CREATOR_NICKNAME
            }
        }
        
        await self.ws.send(json.dumps(auth_request))
        response = json.loads(await self.ws.recv())
        
        if "data" in response and "authenticationToken" in response["data"]:
            token = response["data"]["authenticationToken"]
            
            # Authenticate with token
            auth = {
                "apiName": "VTubeStudioPublicAPI",
                "apiVersion": "1.0",
                "requestID": "auth",
                "messageType": "AuthenticationRequest",
                "data": {
                    "pluginName": "Milly Animation Server",
                    "pluginDeveloper": CREATOR_NICKNAME,
                    "authenticationToken": token
                }
            }
            
            await self.ws.send(json.dumps(auth))
            response = json.loads(await self.ws.recv())
            
            if response.get("data", {}).get("authenticated"):
                self.authenticated = True
                print("✅ Authenticated with VTube Studio")
                return True
        
        print("⚠️ Authentication failed - accept plugin in VTube Studio!")
        return False
    
    async def scan_hotkeys(self):
        """Scan available hotkeys"""
        import json
        
        request = {
            "apiName": "VTubeStudioPublicAPI",
            "apiVersion": "1.0",
            "requestID": "hotkeys",
            "messageType": "HotkeysInCurrentModelRequest",
            "data": {}
        }
        
        await self.ws.send(json.dumps(request))
        response = json.loads(await self.ws.recv())
        
        if "data" in response and "availableHotkeys" in response["data"]:
            for hotkey in response["data"]["availableHotkeys"]:
                name = hotkey.get("name", "").lower()
                hid = hotkey.get("hotkeyID")
                self.hotkey_ids[name] = hid
            
            print(f"📋 Found {len(self.hotkey_ids)} hotkeys: {list(self.hotkey_ids.keys())}")
    
    async def trigger_hotkey(self, name: str):
        """Trigger a hotkey by name"""
        import json
        
        name_lower = name.lower()
        if name_lower not in self.hotkey_ids:
            print(f"⚠️ Hotkey '{name}' not found")
            return False
        
        request = {
            "apiName": "VTubeStudioPublicAPI",
            "apiVersion": "1.0",
            "requestID": f"trigger_{name}",
            "messageType": "HotkeyTriggerRequest",
            "data": {
                "hotkeyID": self.hotkey_ids[name_lower]
            }
        }
        
        await self.ws.send(json.dumps(request))
        response = json.loads(await self.ws.recv())
        
        success = response.get("messageType") == "HotkeyTriggerResponse"
        if success:
            print(f"🎭 Triggered: {name}")
        return success


# ============ IDLE LOOP ============
async def idle_loop():
    """Background loop for idle animations"""
    global current_emotion, is_speaking, is_singing, vtube_api
    
    while True:
        if not is_speaking and not is_singing and vtube_api and vtube_api.authenticated:
            # Pick random idle animation
            idle_anims = ANIMATIONS.get("idle", [])
            if idle_anims:
                anim = random.choice(idle_anims)
                await vtube_api.trigger_hotkey(anim)
        
        await asyncio.sleep(IDLE_DURATION)


# ============ API ENDPOINTS ============
@app.on_event("startup")
async def startup_event():
    global vtube_api, idle_task
    
    vtube_api = VTubeAPI()
    success = await vtube_api.connect()
    
    if success:
        # Start idle loop
        idle_task = asyncio.create_task(idle_loop())
        print("🎭 Idle loop started")
    else:
        print("⚠️ Running without VTube Studio connection")


@app.post("/emotion")
async def set_emotion(request: EmotionRequest):
    """Trigger emotion animation"""
    global current_emotion, is_speaking, vtube_api
    
    emotion = request.emotion.lower()
    duration = request.duration or EMOTION_DURATION
    
    if not vtube_api or not vtube_api.authenticated:
        return {"status": "error", "message": "VTube Studio not connected"}
    
    # Get animations for this emotion
    anims = ANIMATIONS.get(emotion, ANIMATIONS.get("neutral", []))
    
    if not anims:
        return {"status": "error", "message": f"No animations for {emotion}"}
    
    # Mark as speaking (stops idle loop)
    is_speaking = True
    current_emotion = emotion
    
    # Pick random animation from emotion set
    anim = random.choice(anims)
    await vtube_api.trigger_hotkey(anim)
    
    # Schedule return to idle
    async def return_to_idle():
        await asyncio.sleep(duration)
        global is_speaking
        is_speaking = False
    
    asyncio.create_task(return_to_idle())
    
    return {
        "status": "ok",
        "emotion": emotion,
        "animation": anim,
        "duration": duration
    }


@app.post("/idle")
async def set_idle():
    """Switch to idle mode"""
    global is_speaking, current_emotion
    is_speaking = False
    current_emotion = "idle"
    return {"status": "ok", "mode": "idle"}


@app.post("/singing")
async def set_singing(on: bool = True):
    """🎤 Вкл/выкл режим пения (паузит idle анимации)"""
    global is_singing
    is_singing = on
    print(f"🎤 Singing mode: {'ON' if on else 'OFF'}")
    return {"status": "ok", "singing": on}


@app.get("/status")
async def get_status():
    """Get current status"""
    return {
        "current_emotion": current_emotion,
        "is_speaking": is_speaking,
        "connected": vtube_api.authenticated if vtube_api else False,
        "available_hotkeys": list(vtube_api.hotkey_ids.keys()) if vtube_api else []
    }


@app.get("/animations")
async def get_animations():
    """Get required animation names"""
    all_anims = []
    for emotion, anims in ANIMATIONS.items():
        all_anims.extend(anims)
    return {
        "animations": ANIMATIONS,
        "required_hotkeys": all_anims
    }


if __name__ == "__main__":
    print("🎭 Starting VTube Animation Server...")
    print(f"📍 API: http://localhost:8002")
    print(f"📖 Docs: http://localhost:8002/docs")
    print()
    print("📋 Создай hotkeys в VTube Studio:")
    for emotion, anims in ANIMATIONS.items():
        print(f"   {emotion}: {', '.join(anims)}")
    print()
    uvicorn.run(app, host="0.0.0.0", port=8002)
