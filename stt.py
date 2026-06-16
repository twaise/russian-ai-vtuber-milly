"""
🎤 STT модуль - Push-to-Talk с Whisper
Нажми Mouse 4 — говори — отпусти — текст идёт в очередь Милли
"""

import os
import sys
import wave
import tempfile
import threading
import time
import queue

# Добавляем ffmpeg в PATH
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ffmpeg_path = os.path.join(SCRIPT_DIR, "ffmpeg", "bin")
if os.path.exists(ffmpeg_path) and ffmpeg_path not in os.environ["PATH"]:
    os.environ["PATH"] = ffmpeg_path + os.pathsep + os.environ["PATH"]

import pyaudio
from faster_whisper import WhisperModel
from pynput import mouse
from config import CREATOR_NICKNAME

# ================= НАСТРОЙКИ =================
WHISPER_MODEL = "base"  # tiny, base, small
SAMPLE_RATE = 16000
CHANNELS = 1
CHUNK = 1024
MOUSE_BUTTON = mouse.Button.x1  # Mouse 4 (боковая кнопка)
CREATOR_NAME = CREATOR_NICKNAME  # Твой ник когда говоришь из config.py
PTT_STATE_FILE = "ptt_state.json"  # Файл для PNGTuber виджета
# =============================================

import json

def save_ptt_state(is_speaking: bool):
    """Сохраняет состояние PTT для PNGTuber виджета"""
    try:
        with open(PTT_STATE_FILE, 'w') as f:
            json.dump({"speaking": is_speaking}, f)
    except:
        pass

class STTManager:
    def __init__(self, message_queue=None):
        """
        message_queue: очередь куда отправлять распознанный текст
        Формат: {"type": "voice", "user": "fugas", "text": "..."}
        """
        self.message_queue = message_queue
        self.model = None
        self.is_recording = False
        self.audio_frames = []
        self.audio_stream = None
        self.p = None
        self.listener = None
        self.running = False
        
    def load_model(self):
        """Загружаем Faster-Whisper модель (быстрее в 2-4 раза)"""
        print("⏳ Загрузка Faster-Whisper STT модели...")
        self.model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
        print(f"✅ Faster-Whisper '{WHISPER_MODEL}' загружен!")
        
    def start_recording(self):
        """Начинаем запись с микрофона"""
        if self.is_recording:
            return
        
        # 🎤 ПРЕРЫВАЕМ МИЛЛИ если она говорит!
        try:
            from vtube_studio_api import stop_milly_speaking
            stop_milly_speaking()
        except Exception as e:
            print(f"⚠️ Не удалось прервать TTS: {e}")
        
        # 🔥 АБСОЛЮТНЫЙ ПРИОРИТЕТ СОЗДАТЕЛЯ: прерываем LLM и очищаем ВСЕ очереди
        try:
            from processing import abort_current_generation, clear_all_queues
            abort_current_generation()
            clear_all_queues()
        except Exception as e:
            print(f"⚠️ Priority abort error: {e}")
        
        self.is_recording = True
        self.audio_frames = []
        
        # 🎨 Уведомляем PNGTuber виджет
        save_ptt_state(True)
        
        self.p = pyaudio.PyAudio()
        self.audio_stream = self.p.open(
            format=pyaudio.paInt16,
            channels=CHANNELS,
            rate=SAMPLE_RATE,
            input=True,
            frames_per_buffer=CHUNK
        )
        
        print("\n🔴 ЗАПИСЬ... (говори)")
        
        # Записываем в отдельном потоке
        def record():
            while self.is_recording:
                try:
                    data = self.audio_stream.read(CHUNK, exception_on_overflow=False)
                    self.audio_frames.append(data)
                except:
                    break
        
        threading.Thread(target=record, daemon=True).start()

    def stop_recording(self):
        """Останавливаем запись и распознаём"""
        if not self.is_recording:
            return
        
        self.is_recording = False
        save_ptt_state(False)  # 🎨 Уведомляем PNGTuber
        time.sleep(0.1)
        
        if self.audio_stream:
            self.audio_stream.stop_stream()
            self.audio_stream.close()
        if self.p:
            self.p.terminate()
        
        print("⏹️ Запись остановлена")
        
        if not self.audio_frames:
            print("⚠️ Ничего не записано")
            return
        
        # Распознаём в отдельном потоке чтобы не блокировать
        threading.Thread(target=self._transcribe, daemon=True).start()
    
    def _transcribe(self):
        """Распознаём записанный аудио"""
        # Сохраняем во временный файл
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            temp_path = f.name
        
        wf = wave.open(temp_path, 'wb')
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(b''.join(self.audio_frames))
        wf.close()
        
        # Распознаём (Faster-Whisper)
        print("🔄 Распознавание...")
        start_time = time.time()
        
        segments, info = self.model.transcribe(temp_path, language="ru")
        text = " ".join([segment.text for segment in segments]).strip()
        
        elapsed = time.time() - start_time
        print(f"✅ [{elapsed:.1f} сек] Распознано: \"{text}\"")
        
        # Удаляем временный файл
        try:
            os.remove(temp_path)
        except:
            pass
        
        # Отправляем в очередь если есть текст
        if text and self.message_queue:
            msg = {
                "type": "voice",
                "user": CREATOR_NAME,
                "text": text
            }
            self.message_queue.put(msg)
            print(f"📤 Отправлено в очередь: [{CREATOR_NAME}] {text}")
    
    def on_click(self, x, y, button, pressed):
        """Обработка нажатия мыши"""
        if button == MOUSE_BUTTON:
            if pressed:
                self.start_recording()
            else:
                self.stop_recording()
    
    def start(self):
        """Запускаем слушатель мыши"""
        if not self.model:
            self.load_model()
        
        self.running = True
        self.listener = mouse.Listener(on_click=self.on_click)
        self.listener.start()
        print("🎤 STT Push-to-Talk активен! (Mouse 4)")
    
    def stop(self):
        """Останавливаем"""
        self.running = False
        if self.listener:
            self.listener.stop()
        print("🎤 STT остановлен")


# Для теста без main.py
if __name__ == "__main__":
    print("\n" + "="*50)
    print("🎤 STT PUSH-TO-TALK TEST")
    print("="*50)
    print("\n📌 Нажми Mouse 4 чтобы говорить")
    print("📌 Ctrl+C для выхода\n")
    
    stt = STTManager()
    stt.load_model()
    stt.start()
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        stt.stop()
        print("\n👋 Выход...")
