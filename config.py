import os

# Загрузка .env если библиотека python-dotenv не установлена
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    if os.path.exists(".env"):
        with open(".env", "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    os.environ[key.strip()] = value.strip()

# ================= TWITCH НАСТРОЙКИ =================
TWITCH_TOKEN = os.getenv("TWITCH_TOKEN", "oauth:your_twitch_oauth_token_here")
TWITCH_CHANNEL = os.getenv("TWITCH_CHANNEL", "milly_ch4n")
TWITCH_BOT_NAME = os.getenv("TWITCH_BOT_NAME", "milly_ch4n")

# ================= МОДЕЛЬ (GEMMA 12B!) =================
ADAPTER_PATH = "./gemma_milly_lora/lora_adapters"  # ← Gemma Milly LoRA Q4
BASE_MODEL_NAME = "unsloth/gemma-3-12b-it-bnb-4bit"  # ← Gemma 3 12B (4-bit)
USE_4BIT = True  # ← 4-bit квантизация (быстрее, меньше VRAM)
USE_RAG_MEMORY = True  # ← ✅ ВКЛЮЧЕНО: RAG память (FastEmbed/ChromaDB)
DATASET_FILE = "conversation_logs.jsonl"

# ================= vLLM СЕРВЕР (WSL) =================
# LLM теперь работает через vLLM сервер в WSL (OpenAI-compatible API)
# Запуск: bash llm_server_gemma_base_nolora.sh
LLM_SERVER_URL = "http://localhost:8001/v1"  # vLLM OpenAI API
LLM_MODEL_NAME = "gemma-base"  # ← gemma-base для gptq_nolora, milly для gptq+LoRA
USE_VLLM = True  # True = vLLM сервер, False = локальная загрузка (старый режим)

# ================= ДИРЕКТОРИИ =================
AUDIO_TEMP_DIR = "./audio_temp"
SONGS_DIR = r"D:\songs\готовые песни"

os.makedirs(AUDIO_TEMP_DIR, exist_ok=True)


# ================= RVC НАСТРОЙКИ =================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
RVC_MODEL = os.path.join(SCRIPT_DIR, "4", "4_179e_10024s_best_epoch.pth")
RVC_INDEX = os.path.join(SCRIPT_DIR, "4", "4.index")

# ================= ПАРАМЕТРЫ РАБОТЫ =================
MAX_CONTEXT_MESSAGES = 0
MAX_PARALLEL_RVC = 3

# ================= РЕЖИМЫ РАБОТЫ =================
MODE_CHAT = "chat"
MODE_CONCERT = "concert"

# 🔇 РЕЖИМ "ТОЛЬКО ПО УПОМИНАНИЮ"
# Если True — Милли отвечает ТОЛЬКО когда её имя упомянуто в сообщении
# Никаких мыслей вслух, никаких продолжений темы — только прямые обращения
MENTION_ONLY_MODE = False  # Мысли включены
MENTION_KEYWORDS = ["милли", "milly", "мили", "@milly"]  # Ключевые слова для триггера
GROQ_ENABLED = True  # Включить/выключить использование Groq для анализа сообщений

# ================= BANNED WORDS (Twitch TOS only) =================
# ⚠️ Только слова запрещённые на Twitch! Мат (сука, блядь) — разрешён.
BANNED_KEYWORDS = [
    # Hate speech — расизм, ксенофобия
    'нигер', 'нигга', 'черномаз', 'жид', 'хохол', 'москаль', 'хач', 'чурка',
    # Гомофобия
    'пидор', 'пидар', 'педик', 'гомик',
    # Оскорбления по инвалидности
    'даун', 'аутист', 'шизик',
    # Explicit sex
    'изнасил', 'суицид', 'геноцид',
]

# ================= СОЗДАТЕЛЬ И МОДЕРАЦИЯ =================
# Ник создателя (тебя) - аккаунт с которого ты пишешь в чат
CREATOR_NICKNAME = "milly_ch4n"  # ← Аккаунт, с которого пишет создатель (fugas/папа)

# Игнорировать сообщения с @упоминаниями (чтобы не отвечать за других)
IGNORE_MENTIONS = True

# ================= TWITCH API (для EventSub - подписки/фолловеры) =================
TWITCH_CLIENT_ID = os.getenv("TWITCH_CLIENT_ID", "your_twitch_client_id_here")
TWITCH_CLIENT_SECRET = os.getenv("TWITCH_CLIENT_SECRET", "your_twitch_client_secret_here")
TWITCH_REDIRECT_URI = os.getenv("TWITCH_REDIRECT_URI", "http://localhost:3000/callback")

# ================= DONATIONALERTS API =================
DONATIONALERTS_APP_ID = os.getenv("DONATIONALERTS_APP_ID", "16938")
DONATIONALERTS_API_KEY = os.getenv("DONATIONALERTS_API_KEY", "your_donationalerts_api_key_here")
DONATIONALERTS_REDIRECT_URI = os.getenv("DONATIONALERTS_REDIRECT_URI", "http://localhost:3000/da_callback")