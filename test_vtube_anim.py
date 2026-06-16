"""
🎭 Тест анимаций VTube Studio (без LLM/TTS)
Просто проверяет подключение и крутит idle анимации
"""
import asyncio
import json
import websockets
import random
import time

VTUBE_PORT = 8010
TOKEN_FILE = "vtube_token.txt"

# Те же hotkey имена что в vtube_studio_api.py
TARGET_IDLE = ["idle1","idle2","idle3","idle4","idle5","idle6","idle7","idle8","idle9","idle10"]
TARGET_FUGAS = ["fugas1","fugas2"]
TARGET_SING = ["sing"]


async def main():
    uri = f"ws://localhost:{VTUBE_PORT}"
    print(f"🔌 Подключаюсь к VTube Studio: {uri}")
    
    ws = await websockets.connect(uri, ping_interval=20, ping_timeout=10)
    print("✅ Подключено!")
    
    # Авторизация
    # Пробуем загрузить токен
    token = None
    try:
        with open(TOKEN_FILE, 'r') as f:
            token = f.read().strip()
    except:
        pass
    
    if token:
        auth_req = {
            "apiName": "VTubeStudioPublicAPI", "apiVersion": "1.0",
            "requestID": "auth", "messageType": "AuthenticationRequest",
            "data": {"pluginName": "Milly AI", "pluginDeveloper": "fugas", "authenticationToken": token}
        }
        await ws.send(json.dumps(auth_req))
        res = json.loads(await ws.recv())
        if res.get("data", {}).get("authenticated"):
            print("✅ Авторизация с сохранённым токеном!")
        else:
            print("⚠️ Токен устарел, запрашиваю новый...")
            token = None
    
    if not token:
        token_req = {
            "apiName": "VTubeStudioPublicAPI", "apiVersion": "1.0",
            "requestID": "token", "messageType": "AuthenticationTokenRequest",
            "data": {"pluginName": "Milly AI", "pluginDeveloper": "fugas"}
        }
        await ws.send(json.dumps(token_req))
        res = json.loads(await ws.recv())
        token = res.get("data", {}).get("authenticationToken", "")
        if token:
            with open(TOKEN_FILE, 'w') as f:
                f.write(token)
            print("✅ Получен новый токен! Прими запрос в VTube Studio.")
            input("   Нажми Enter после принятия...")
            
            auth_req = {
                "apiName": "VTubeStudioPublicAPI", "apiVersion": "1.0",
                "requestID": "auth", "messageType": "AuthenticationRequest",
                "data": {"pluginName": "Milly AI", "pluginDeveloper": "fugas", "authenticationToken": token}
            }
            await ws.send(json.dumps(auth_req))
            res = json.loads(await ws.recv())
            if not res.get("data", {}).get("authenticated"):
                print("❌ Не удалось авторизоваться")
                return
            print("✅ Авторизовано!")
    
    # Сканируем hotkeys
    req = {
        "apiName": "VTubeStudioPublicAPI", "apiVersion": "1.0",
        "requestID": "get_hotkeys", "messageType": "HotkeysInCurrentModelRequest"
    }
    await ws.send(json.dumps(req))
    res = json.loads(await ws.recv())
    
    idle_ids = []
    fugas_ids = []
    sing_ids = []
    all_hotkeys = []
    
    if "data" in res and "availableHotkeys" in res["data"]:
        for item in res["data"]["availableHotkeys"]:
            name = item.get("name", "")
            hid = item.get("hotkeyID", "")
            all_hotkeys.append(name)
            
            if name in TARGET_IDLE:
                idle_ids.append((name, hid))
            elif name in TARGET_FUGAS:
                fugas_ids.append((name, hid))
            elif name in TARGET_SING:
                sing_ids.append((name, hid))
    
    print(f"\n📋 Все hotkeys в модели: {all_hotkeys}")
    print(f"🎭 idle:  {len(idle_ids)}  {[n for n,_ in idle_ids]}")
    print(f"💕 fugas: {len(fugas_ids)}  {[n for n,_ in fugas_ids]}")
    print(f"🎤 sing:  {len(sing_ids)}  {[n for n,_ in sing_ids]}")
    
    if not idle_ids:
        print("\n❌ НЕТ idle hotkeys! Убедись что в VTube Studio есть hotkeys с именами idle1-idle10")
        print(f"   Доступные hotkeys: {all_hotkeys}")
        return
    
    print(f"\n▶️ Запускаю цикл idle анимаций каждые 9.5с...")
    print("   Ctrl+C для выхода\n")
    
    count = 0
    while True:
        name, hid = random.choice(idle_ids)
        count += 1
        
        trigger_req = {
            "apiName": "VTubeStudioPublicAPI", "apiVersion": "1.0",
            "requestID": f"anim_{count}", "messageType": "HotkeyTriggerRequest",
            "data": {"hotkeyID": hid}
        }
        await ws.send(json.dumps(trigger_req))
        res = json.loads(await ws.recv())
        
        ok = res.get("messageType") == "HotkeyTriggerResponse"
        symbol = "✅" if ok else "❌"
        print(f"   {symbol} [{count}] {name} (id: {hid[:8]}...)")
        
        await asyncio.sleep(9.5)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Стоп")
