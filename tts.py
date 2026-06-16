# -*- coding: utf-8 -*-
"""
TTS клиент — вызывает Emotional TTS Server
===========================================
Поддерживает streaming: воспроизводит чанки по мере генерации через VB-Cable.
"""
import os
import io
import time
import struct
import threading
import collections
import requests
import numpy as np
import sounddevice as sd
import soundfile as sf
from pathlib import Path


# ==========================================
# 🎛️ НАСТРОЙКИ
# ==========================================
TTS_SERVER_URL = "http://localhost:8000"
PROJECT_DIR = Path(__file__).parent
OUTPUT_DIR = PROJECT_DIR / "tts_output"
OUTPUT_DIR.mkdir(exist_ok=True)

PRE_BUFFER_CHUNKS = 2  # Накопить N чанков перед стартом

# Set of normalized paths
_already_played = set()

def mark_as_played(output_path: str):
    """Помечаем трек как отыгранный в стриминге"""
    global _already_played
    norm_path = os.path.normcase(os.path.abspath(output_path))
    _already_played.add(norm_path)
    
def was_already_played(output_path: str) -> bool:
    """Проверяет играл ли стриминг этот трек"""
    global _already_played
    norm_path = os.path.normcase(os.path.abspath(output_path))
    return norm_path in _already_played


def _find_cable_device():
    """Находит VB-Cable Input"""
    try:
        devices = sd.query_devices()
        for i, device in enumerate(devices):
            if "CABLE Input" in device['name'] and device['max_output_channels'] > 0:
                return i
    except:
        pass
    return None


class ImprovedAIVoice:
    """TTS через HTTP к WSL серверу с эмоциями + streaming"""
    
    def __init__(self, speed_factor=1.0):
        self.speed_factor = speed_factor
        self._loaded = False
        self.server_url = TTS_SERVER_URL
        self._streaming_supported = True
        self._cable_device_id = _find_cable_device()
        self._interrupt_flag = False
        self._current_stream_id = None  # Для отслеживания активного потока генерации
        self._active_stream = None  # Текущий OutputStream
        self._subtitle_callback = None  # 📝 Callback для субтитров при streaming
        self._subtitle_text = None  # Текст для субтитров (с ником)
    
    def load(self) -> bool:
        """Проверяет что сервер доступен"""
        try:
            resp = requests.get(f"{self.server_url}/health", timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                print(f"[TTS] Server OK: {data.get('model', 'unknown')}")
                print(f"[TTS] Speaker: {data.get('speaker', 'unknown')}")
                self._streaming_supported = data.get('streaming', True)
                if self._streaming_supported:
                    print(f"[TTS] ⚡ Streaming: ON (VB-Cable: {'✅' if self._cable_device_id else '❌'})")
                self._loaded = True
                return True
        except requests.exceptions.ConnectionError:
            print("[TTS] ⚠️ Server not running!")
            print("[TTS] Запусти в WSL:")
            print("      source ~/qwen_env/bin/activate")
            print("      python /mnt/c/Users/Админ/PycharmProjects/alya_vtuber/tts_server_emotional.py")
        except Exception as e:
            print(f"[TTS] Error: {e}")
        
        self._loaded = False
        return False
    
    def set_subtitle_callback(self, fn):
        """Устанавливает callback для субтитров при streaming.
        fn(text, duration) — вызывается когда начинается воспроизведение."""
        self._subtitle_callback = fn
    
    def set_subtitle_text(self, text: str):
        """Устанавливает текст субтитров (с ником) для следующего streaming вызова."""
        self._subtitle_text = text
    
    def interrupt(self):
        """Прерывает текущее воспроизведение"""
        self._interrupt_flag = True
        # Останавливаем активный поток
        if self._active_stream:
            try:
                self._active_stream.stop()
                self._active_stream.close()
            except:
                pass
            self._active_stream = None
        try:
            sd.stop()
        except:
            pass
    
    def synthesize_speech(self, text: str, output_path: str, emotion: str = 'neutral', custom_instruction: str = None) -> bool:
        """
        Синтез речи. Автоматически использует streaming если доступен.
        Играет аудио через VB-Cable прямо во время генерации.
        Сохраняет WAV в output_path.
        """
        if not self._loaded:
            if not self.load():
                print("[TTS] Server unavailable, skipping")
                return False
        
        output_path = str(output_path)
        if output_path.endswith('.mp3'):
            output_path = output_path[:-4] + '.wav'
        output_path = str(Path(output_path).resolve())
        
        # ⚡ Останавливаем предыдущее воспроизведение
        if self._active_stream:
            try:
                self._active_stream.stop()
                self._active_stream.close()
            except:
                pass
            self._active_stream = None
        try:
            sd.stop()
        except:
            pass
        self._interrupt_flag = False
        self._current_stream_id = object()  # Уникальный ID текущего стрима
        current_id = self._current_stream_id
        
        # Пробуем streaming
        if self._streaming_supported and not custom_instruction:
            result = self._synthesize_streaming(text, output_path, emotion, current_id)
            if result:
                return True
            # Fallback на обычный метод
        
        return self._synthesize_batch(text, output_path, emotion, custom_instruction)
    
    def _synthesize_batch(self, text, output_path, emotion, custom_instruction=None):
        """Обычная генерация (non-streaming)"""
        try:
            if custom_instruction:
                print(f"[TTS] 🎭 CUSTOM: {text[:50]}...", flush=True)
            else:
                print(f"[TTS] 🎭 {emotion.upper()}: {text[:50]}...", flush=True)
            start = time.time()
            
            request_data = {"text": text, "emotion": emotion, "output_path": output_path}
            if custom_instruction:
                request_data["custom_instruction"] = custom_instruction
            
            resp = requests.post(f"{self.server_url}/tts", json=request_data, timeout=120)
            
            if resp.status_code != 200:
                print(f"[TTS] Server error: {resp.text}")
                return False
            
            result = resp.json()
            time.sleep(0.05)
            
            if not Path(output_path).exists():
                print(f"[TTS] File not created: {output_path}")
                return False
            
            elapsed = time.time() - start
            print(f"[TTS] ✅ Batch: {result.get('duration',0):.1f}с за {elapsed:.1f}с "
                  f"(RTF: {result.get('rtf',0):.2f})", flush=True)
            return True
            
        except requests.exceptions.Timeout:
            print("[TTS] Timeout!")
            return False
        except requests.exceptions.ConnectionError:
            print("[TTS] Server disconnected")
            self._loaded = False
            return False
        except Exception as e:
            print(f"[TTS] Error: {e}")
            return False
    
    def _synthesize_streaming(self, text, output_path, emotion, stream_id):
        """Streaming: генерирует + играет через VB-Cable одновременно"""
        try:
            print(f"[TTS] ⚡ STREAM {emotion.upper()}: {text[:50]}...", flush=True)
            start = time.time()
            
            r = requests.post(
                f"{self.server_url}/tts/stream",
                json={"text": text, "emotion": emotion},
                timeout=120, stream=True
            )
            
            if r.status_code != 200:
                print(f"[TTS] Stream error {r.status_code}, fallback to batch")
                self._streaming_supported = False
                return False
            
            # Буфер для непрерывного воспроизведения
            audio_buffer = collections.deque()
            buffer_lock = threading.Lock()
            generation_done = threading.Event()
            all_chunks = []
            sr_final = 24000
            chunks_received = 0
            first_chunk_time = None
            output_stream = None
            interrupted = False
            
            def audio_callback(outdata, frames, time_info, status):
                nonlocal interrupted
                
                if self._interrupt_flag or self._current_stream_id != stream_id:
                    outdata[:, 0] = np.zeros(frames, dtype=np.float32)
                    interrupted = True
                    raise sd.CallbackStop()
                
                with buffer_lock:
                    available = len(audio_buffer)
                
                if available >= frames:
                    samples = []
                    with buffer_lock:
                        for _ in range(min(frames, len(audio_buffer))):
                            samples.append(audio_buffer.popleft())
                    arr = np.array(samples, dtype=np.float32)
                    if len(arr) < frames:
                        arr = np.concatenate([arr, np.zeros(frames - len(arr), dtype=np.float32)])
                    outdata[:, 0] = arr
                elif generation_done.is_set() and available == 0:
                    outdata[:, 0] = np.zeros(frames, dtype=np.float32)
                    raise sd.CallbackStop()
                elif available > 0:
                    samples = []
                    with buffer_lock:
                        while audio_buffer:
                            samples.append(audio_buffer.popleft())
                    arr = np.array(samples, dtype=np.float32)
                    padded = np.zeros(frames, dtype=np.float32)
                    padded[:len(arr)] = arr
                    outdata[:, 0] = padded
                else:
                    outdata[:, 0] = np.zeros(frames, dtype=np.float32)
            
            # Парсим HTTP чанки
            buffer_bytes = b""
            expected_size = None
            
            for raw_chunk in r.iter_content(chunk_size=4096):
                if self._interrupt_flag or self._current_stream_id != stream_id:
                    interrupted = True
                    break
                
                buffer_bytes += raw_chunk
                
                while True:
                    if expected_size is None:
                        if len(buffer_bytes) >= 4:
                            expected_size = struct.unpack('<I', buffer_bytes[:4])[0]
                            buffer_bytes = buffer_bytes[4:]
                        else:
                            break
                    
                    if expected_size is not None and len(buffer_bytes) >= expected_size:
                        wav_bytes = buffer_bytes[:expected_size]
                        buffer_bytes = buffer_bytes[expected_size:]
                        expected_size = None
                        
                        buf = io.BytesIO(wav_bytes)
                        audio_chunk, sr = sf.read(buf)
                        audio_chunk = audio_chunk.astype(np.float32)
                        if audio_chunk.ndim > 1:
                            audio_chunk = audio_chunk[:, 0]
                        
                        chunks_received += 1
                        sr_final = sr
                        all_chunks.append(audio_chunk)
                        
                        if first_chunk_time is None:
                            first_chunk_time = time.time() - start
                            print(f"[TTS] ⚡ Первый звук: {first_chunk_time*1000:.0f}мс", flush=True)
                        
                        with buffer_lock:
                            audio_buffer.extend(audio_chunk.tolist())
                        
                        # Запускаем воспроизведение после PRE_BUFFER_CHUNKS
                        if chunks_received == PRE_BUFFER_CHUNKS and output_stream is None:
                            device_kwargs = {}
                            if self._cable_device_id is not None:
                                device_kwargs['device'] = self._cable_device_id
                            
                            output_stream = sd.OutputStream(
                                samplerate=sr, channels=1, dtype='float32',
                                callback=audio_callback, blocksize=1024,
                                **device_kwargs,
                            )
                            self._active_stream = output_stream
                            output_stream.start()
                            
                            # 📝 СУБТИТРЫ: ~0.09с/символ (среднее по 23 семплам TTS)
                            if self._subtitle_callback:
                                est_duration = max(2.0, len(text) * 0.09)
                                sub_text = self._subtitle_text or text
                                try:
                                    self._subtitle_callback(sub_text, est_duration)
                                except Exception as e:
                                    print(f"⚠️ Subtitle callback error: {e}")
                                self._subtitle_text = None
                    else:
                        break
            
            # Если мало чанков — стартуем
            if output_stream is None and chunks_received > 0 and not interrupted:
                device_kwargs = {}
                if self._cable_device_id is not None:
                    device_kwargs['device'] = self._cable_device_id
                output_stream = sd.OutputStream(
                    samplerate=sr_final, channels=1, dtype='float32',
                    callback=audio_callback, blocksize=1024, **device_kwargs,
                )
                self._active_stream = output_stream
                output_stream.start()
            
            generation_done.set()
            
            # Ждём пока доиграет
            if output_stream and not interrupted:
                while True:
                    with buffer_lock:
                        remaining = len(audio_buffer)
                    if remaining == 0:
                        break
                    if self._interrupt_flag:
                        interrupted = True
                        break
                    time.sleep(0.05)
                time.sleep(0.2)
                output_stream.stop()
                output_stream.close()
                self._active_stream = None
            elif output_stream:
                output_stream.stop()
                output_stream.close()
                self._active_stream = None
            
            # Сохраняем полное аудио
            if all_chunks:
                full_audio = np.concatenate(all_chunks)
                sf.write(output_path, full_audio, sr_final)
                
                # Помечаем как уже проигранный (resolved path для консистентности)
                _already_played.add(str(Path(output_path).resolve()))
                
                duration = len(full_audio) / sr_final
                elapsed = time.time() - start
                ttfa = first_chunk_time * 1000 if first_chunk_time else 0
                
                tag = "⏹️" if interrupted else "✅"
                print(f"[TTS] {tag} Stream: {duration:.1f}с | TTFA: {ttfa:.0f}мс | "
                      f"{chunks_received} чанков | {elapsed:.1f}с total", flush=True)
                return True
            
            return False
            
        except Exception as e:
            print(f"[TTS] Stream error: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def get_available_emotions(self) -> list:
        """Получить список доступных эмоций"""
        try:
            resp = requests.get(f"{self.server_url}/emotions", timeout=5)
            if resp.status_code == 200:
                return resp.json().get('emotions', ['neutral'])
        except:
            pass
        return ['neutral', 'happy', 'sad', 'angry', 'surprised']


# ================= ИНИЦИАЛИЗАЦИЯ =================
def init_tts(rvc_model=None, rvc_index=None, speed_factor=1.0):
    """Инициализация TTS"""
    voice = ImprovedAIVoice(speed_factor=speed_factor)
    
    if voice.load():
        emotions = voice.get_available_emotions()
        print(f"[TTS] 🎭 Emotions: {emotions}")
        print(f"[TTS] Ready!\n")
    else:
        print("[TTS] ⚠️ Server not available - will retry on first request")
        print()
    
    return voice
