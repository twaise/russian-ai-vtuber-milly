"""
Загрузка и управление LLM моделью
=================================
Два режима:
1. USE_VLLM=True  → HTTP клиент к vLLM серверу в WSL (быстро, мало VRAM)
2. USE_VLLM=False → Локальная загрузка через transformers (старый режим)

vLLM сервер запускается в WSL отдельно.
"""
import os
import sys
import time

from config import USE_VLLM

# Windows UTF-8 fix
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def check_gpu():
    """Проверяем GPU (нужен для обоих режимов диагностики)"""
    try:
        import torch
        if torch.cuda.is_available():
            gpu_name = torch.cuda.get_device_name(0)
            vram_total = torch.cuda.get_device_properties(0).total_memory / 1024**3
            print(f"✅ GPU: {gpu_name} ({vram_total:.1f} GB)")
            return True
    except:
        pass
    print("⚠️ GPU info unavailable")
    return True  # Не блокируем запуск


# ==================== vLLM РЕЖИМ ====================
if USE_VLLM:
    from config import LLM_SERVER_URL, LLM_MODEL_NAME
    import requests

    print("🚀 LLM режим: vLLM сервер (WSL)")
    print(f"   URL: {LLM_SERVER_URL}")
    print(f"   Модель: {LLM_MODEL_NAME}")

    # Проверяем что сервер доступен
    def _check_vllm_server():
        try:
            resp = requests.get(f"{LLM_SERVER_URL}/models", timeout=3)
            if resp.status_code == 200:
                models = resp.json().get("data", [])
                model_names = [m["id"] for m in models]
                print(f"   ✅ vLLM сервер доступен! Модели: {model_names}")
                return True
        except requests.ConnectionError:
            pass
        print("   ⚠️ vLLM сервер не отвечает! Запустите в WSL:")
        print("      source ~/qwen_env/bin/activate")
        print("      bash /mnt/c/Users/Админ/PycharmProjects/alya_vtuber/llm_server_vllm.sh")
        return False

    _check_vllm_server()

    def generate_via_vllm(messages, max_tokens=150, min_tokens=0, temperature=0.7, top_p=0.95, repetition_penalty=1.0, frequency_penalty=0.5, presence_penalty=0.5):
        """
        Отправка запроса к vLLM OpenAI-совместимому серверу
        Включает RAG-память, обрезку контекста и fallback_system"""
        try:
            # 🔥 ЗАЩИТА: обрезаем историю + динамический max_tokens
            MODEL_CTX = 2048
            RESERVE = 200  # Резерв на ответ + спец.токены

            # 1) Обрезаем старые сообщения пока input не влезет
            while len(messages) > 2:
                input_chars = sum(len(m.get("content", "")) for m in messages)
                if input_chars // 2 + RESERVE < MODEL_CTX:
                    break
                # Удаляем ПАРУ (user+assistant) чтобы не ломать чередование
                if len(messages) > 3:
                    removed1 = messages.pop(1)
                    removed2 = messages.pop(1) if len(messages) > 2 else None
                    chars = len(removed1.get('content',''))
                    if removed2:
                        chars += len(removed2.get('content',''))
                    print(f"✂️ [LLM] Обрезал историю: -{chars} chars")
                else:
                    removed = messages.pop(1)
                    print(f"✂️ [LLM] Обрезал историю: -{len(removed.get('content',''))} chars")
            
            # 1.5) Гарантируем чередование ролей (user/assistant/user/...)
            fixed = [messages[0]]  # system prompt
            for msg in messages[1:]:
                if fixed[-1]["role"] == msg["role"]:
                    continue  # пропускаем дубль роли
                fixed.append(msg)
            # Последнее сообщение должно быть user
            if fixed[-1]["role"] != "user" and len(messages) > 1:
                fixed.append(messages[-1])
            messages = fixed

            # 2) Если ТОЛЬКО system + user всё ещё не влезает — обрезаем system prompt
            input_chars = sum(len(m.get("content", "")) for m in messages)
            if input_chars // 2 + RESERVE > MODEL_CTX and len(messages) >= 1:
                sys_msg = messages[0].get("content", "")
                
                # УМНАЯ ОБРЕЗКА (чтобы не отрезать правила)
                if "<memory>" in sys_msg:
                    base_prompt, memory_part = sys_msg.split("<memory>", 1)
                    # Высчитываем сколько символов можем оставить для памяти
                    allowed_mem_chars = 3400 - len(base_prompt)
                    if allowed_mem_chars < 0:
                        allowed_mem_chars = 0
                    
                    if len(memory_part) > allowed_mem_chars:
                        truncated_memory = memory_part[:allowed_mem_chars] + "... (обрезано)</memory>"
                        messages[0]["content"] = base_prompt + "<memory>" + truncated_memory
                        print(f"✂️ [LLM] RAG память обрезана до {allowed_mem_chars} chars (правила сохранены)")
                else:
                    # Если нет тега memory, обрезаем по старому, но лимит 3400
                    if len(sys_msg) > 3400:
                        messages[0]["content"] = sys_msg[:3400] + "\n...остальные правила действуют."
                        print(f"✂️ [LLM] System prompt обрезан: {len(sys_msg)} → 3400 chars")

            # 3) Динамический max_tokens
            input_chars = sum(len(m.get("content", "")) for m in messages)
            approx_input_tokens = input_chars // 2
            max_allowed = max(30, MODEL_CTX - approx_input_tokens - 30)
            max_tokens = min(max_tokens, max_allowed, 200)
            min_tokens = min(min_tokens, max(0, max_tokens - 5))
            if max_allowed < 80:
                print(f"⚠️ [LLM] context tight: input≈{approx_input_tokens}tok → max_tokens={max_tokens}")

            resp = requests.post(
                f"{LLM_SERVER_URL}/chat/completions",
                json={
                    "model": LLM_MODEL_NAME,
                    "messages": messages,
                    "max_tokens": max_tokens,
                    "min_tokens": max(0, min_tokens),
                    "temperature": temperature,
                    "top_p": top_p,
                    "repetition_penalty": repetition_penalty,
                    "frequency_penalty": frequency_penalty,
                    "presence_penalty": presence_penalty,
                    "stream": False,
                },
                timeout=120,
            )
            if resp.status_code != 200:
                print(f"❌ [LLM] vLLM error {resp.status_code}: {resp.text[:500]}", file=sys.stderr)
                resp.raise_for_status()
            data = resp.json()
            raw = data["choices"][0]["message"]["content"]
            
            # Debug: логируем если ответ подозрительно короткий
            if len(raw.strip()) < 10:
                print(f"⚠️ [LLM] Короткий сырой ответ: '{raw}'", file=sys.stderr)
            
            # Убираем thinking блоки если /no_think не сработал
            import re
            raw = re.sub(r'<think>.*?</think>', '', raw, flags=re.DOTALL)
            raw = re.sub(r'<\|im_start\|>think.*?<\|im_end\|>', '', raw, flags=re.DOTALL)
            
            return raw.strip()
        except requests.ConnectionError:
            print("❌ [LLM] vLLM сервер недоступен!", file=sys.stderr)
            return "Ой, что-то пошло не так... Попробуй ещё раз!"
        except Exception as e:
            print(f"❌ [LLM] Ошибка: {e}", file=sys.stderr)
            return "Хмм, произошла ошибка. Повтори позже."

    # Dummy tokenizer/model для обратной совместимости с main.py
    tokenizer = None
    model = None

    print("✅ LLM клиент готов (VRAM: 0 GB — модель на vLLM сервере)\n")


# ==================== ЛОКАЛЬНЫЙ РЕЖИМ (СТАРЫЙ) ====================
else:
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
    from peft import PeftModel
    from config import ADAPTER_PATH, BASE_MODEL_NAME, USE_4BIT

    os.environ['HF_HUB_DISABLE_SYMLINKS_WARNING'] = '1'
    CACHE_DIR = os.path.expanduser("~/.cache/huggingface/hub")
    os.environ['HF_HOME'] = os.path.expanduser("~/.cache/huggingface")
    os.environ['TRANSFORMERS_CACHE'] = CACHE_DIR
    os.environ['HUGGINGFACE_HUB_CACHE'] = CACHE_DIR

    def load_model():
        """Загружает Qwen3-14B с 4-bit квантизацией + оптимизации скорости"""
        print("\n⏳ Загружаем модель...")
        print(f"📦 Модель: {BASE_MODEL_NAME}")
        print(f"🔗 Адаптер: {ADAPTER_PATH}")
        print(f"⚡ Режим: {'4-bit NF4' if USE_4BIT else '8-bit'}")

        torch.backends.cudnn.benchmark = True
        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.allow_tf32 = True

        tokenizer = AutoTokenizer.from_pretrained(
            BASE_MODEL_NAME, trust_remote_code=True, cache_dir=CACHE_DIR)
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token

        if USE_4BIT:
            bnb_config = BitsAndBytesConfig(
                load_in_4bit=True, bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=torch.bfloat16,
                bnb_4bit_use_double_quant=True,
            )
            torch_dtype = torch.bfloat16
        else:
            bnb_config = BitsAndBytesConfig(
                load_in_8bit=True, llm_int8_threshold=6.0)
            torch_dtype = torch.float16

        base_model = AutoModelForCausalLM.from_pretrained(
            BASE_MODEL_NAME, quantization_config=bnb_config,
            device_map="auto", torch_dtype=torch_dtype,
            trust_remote_code=True, cache_dir=CACHE_DIR,
        )
        vram_used = torch.cuda.memory_allocated() / 1024**3
        print(f"✅ Базовая модель загружена (VRAM: {vram_used:.1f} GB)")

        if os.path.exists(ADAPTER_PATH):
            try:
                model = PeftModel.from_pretrained(
                    base_model, ADAPTER_PATH, torch_dtype=torch_dtype)
                print("✅ LoRA адаптер подключен!")
            except Exception as e:
                print(f"❌ Ошибка LoRA: {e}")
                model = base_model
        else:
            print(f"⚠️ LoRA не найден: {ADAPTER_PATH}")
            model = base_model

        model.eval()
        try:
            model = torch.compile(model, mode="reduce-overhead", fullgraph=False)
            print("✅ torch.compile успешно!")
        except:
            pass

        print(f"\n✅ Модель готова! (VRAM: {torch.cuda.memory_allocated()/1024**3:.1f} GB)\n")
        return tokenizer, model

    check_gpu()
    tokenizer, model = load_model()

    # Dummy для совместимости
    generate_via_vllm = None