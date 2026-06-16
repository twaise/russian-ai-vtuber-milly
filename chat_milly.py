
# -*- coding: utf-8 -*-
"""
💬 Чат с Милли (через vLLM + RAG)
===================================
Простой интерактивный чат с Милли через vLLM сервер.
Включает RAG память (знания о Террарии/Calamity и зрителях).

Требования:
- vLLM сервер запущен: bash llm_server_gptq_nolora.sh

Запуск: python chat_milly.py
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

import re
import requests
from config import LLM_SERVER_URL, LLM_MODEL_NAME

# ============ RAG =============
RAG_ENABLED = False
_memory = None
try:
    from memory_rag import get_memory
    RAG_ENABLED = True
except ImportError:
    pass


# Ключевые слова для детекции игры + Перевод для RAG (ChromaDB лучше ищет на англ)
GAME_KEYWORDS = {
    # Боссы ваниль
    'глаз ктулху': 'eye of cthulhu', 'слайм': 'slime', 'скелетрон': 'skeletron',
    'плантера': 'plantera', 'голем': 'golem', 'дюк фишрон': 'duke fishron', 'рыброн': 'duke fishron',
    'императрица': 'empress of light', 'императрицу': 'empress of light', 'культист': 'lunatic cultist', 
    'лунный лорд': 'moon lord', 'стена плоти': 'wall of flesh', 'пожиратель миров': 'eater of worlds', 
    'мозг ктулху': 'brain of cthulhu', 'королева пчёл': 'queen bee', 'близнецы': 'twins', 
    'уничтожитель': 'destroyer', 'королева слаймов': 'queen slime',
    
    # Боссы Calamity
    'каламитас': 'calamitas', 'провиденс': 'providence', 'пожиратель богов': 'devourer of gods',
    'дог': 'devourer of gods', 'ярон': 'yharon', 'крабулон': 'crabulon', 'криоджен': 'cryogen',
    'плэгбрингер': 'plaguebringer goliath', 'рэвэджер': 'ravager', 'полтергаст': 'polterghast',
    'дрэгонфолли': 'dragonfolly', 'слайм год': 'slime god', 'бог слизней': 'slime god', 
    'перфораторы': 'perforators', 'хайв майнд': 'hive mind', 'аквадик': 'aquatic scourge', 
    'водный бич': 'aquatic scourge', 'левиафан': 'leviathan', 'анахита': 'anahita', 
    'аструм': 'astrum', 'дрейдон': 'draedon', 'экзо мехи': 'exo mechs', 'exo': 'exo mechs',
    'сигнус': 'signus', 'шторм вивер': 'storm weaver', 'старый дюк': 'old duke',

    # WotG
    'солин': 'solyn', 'безымянное божество': 'nameless deity', 'аватар пустоты': 'avatar of emptiness',
    'марк 7': 'xg-07 mars',

    # Оружие и аксы (важные переводы)
    'ботинки': 'boots', 'амфибийные': 'amphibian', 'терраспарк': 'terraspark', 
    'мурасама': 'murasama', 'зенит': 'zenith', 'террапризма': 'terraprisma', 
    'посох': 'staff', 'меч': 'sword', 'лук': 'bow', 'пушка': 'gun', 'бластер': 'blaster',
    'вампирские ножи': 'vampire knives', 'паладин': 'paladin hammer', 'книга': 'spell',
    'золотой дождь': 'golden shower', 'мегашарк': 'megashark', 'минишарк': 'minishark',
    'галактический': 'galaxy smasher', 'экзоблейд': 'exoblade', 'арк': 'ark of the cosmos',
    'снайперка': 'anti-materiel rifle', 'халибут': 'halibut cannon', 'пушка дрейдона': 'soma prime',
    'щит': 'shield', 'анх': 'ankh shield', 'губка': 'the sponge', 'сердце элементов': 'heart of the elements',

    # Локации и биомы
    'данж': 'dungeon', 'пустыня': 'desert', 'джунгли': 'jungle', 'подземелье': 'underground',
    'бездна': 'abyss', 'сульфур': 'sulphurous sea', 'серное море': 'sulphurous sea',
    'затонувшее море': 'sunken sea', 'астрал': 'astral infection', 'бримстоун': 'brimstone crag',

    # Общие термины
    'босс': 'boss', 'террария': 'terraria', 'calamity': 'calamity', 'каламити': 'calamity',
    'хардмод': 'hardmode', 'руда': 'ore', 'броня': 'armor', 'rogue': 'rogue', 
    'разбойник': 'rogue', 'призыватель': 'summoner', 'маг': 'mage', 'ближний бой': 'melee', 
    'дальний бой': 'ranged', 'фарм': 'craft', 'крафт': 'craft', 'npc': 'npc', 'нпс': 'npc', 
    'монстр': 'enemy', 'моб': 'enemy', 'revengeance': 'revengeance mode', 'death mode': 'death mode', 
    'малис': 'malice mode', 'яхрим': 'yharim', 'стелс': 'stealth', 'гнев богов': 'wrath of the gods',
}


def is_game_context(message: str) -> bool:
    """Определяет что речь идёт об игре"""
    msg = message.lower()
    return any(kw in msg for kw in GAME_KEYWORDS)


def get_rag_context(message: str) -> str:
    """Получает контекст из RAG — с усиленным поиском для игры"""
    global _memory
    if not RAG_ENABLED:
        return ""
    try:
        if _memory is None:
            _memory = get_memory()

        parts = []

        # Обычный RAG (факты о зрителях, core memories)
        base_ctx = _memory.get_context_for_prompt(message, user="fugas")
        if base_ctx:
            parts.append(base_ctx)

        # Если похоже на игровой контекст — ищем в Terraria знаниях отдельно
        if is_game_context(message):
            msg_lower = message.lower()
            # Добавляем английские переводы к запросу для лучшего поиска
            translations = [GAME_KEYWORDS[kw] for kw in GAME_KEYWORDS if kw in msg_lower and GAME_KEYWORDS[kw] != kw]
            search_query = message
            if translations:
                search_query += " " + " ".join(translations)

            game_facts = _memory.search_terraria(search_query, n_results=5)
            if game_facts:
                parts.append("🎮 Ты знаешь про эту игру:")
                for fact in game_facts:
                    parts.append(f"- {fact}")

        return "\n".join(parts)
    except Exception as e:
        return ""


# ============ ПРОМПТ ============

SYSTEM_PROMPT = """Ты — Милли, виртуальная стримерша и AI-ассистент.
Характер: саркастичная, ироничная, но в глубине души дружелюбная и общительная виртуальная ведьмочка.

⚠️ СЕЙЧАС ТЫ ГОВОРИШЬ С СОЗДАТЕЛЕМ (Администратором)!
Будь вежливой, помогай тестировать функции, отвечай с лёгким юмором.

КАК ГОВОРИШЬ:
- Коротко, 1-3 предложения
- Фирменное выражение: "понте~" (используй редко и уместно)
- Без эмодзи.

🎮 ЕСЛИ РЕЧЬ ИДЁТ ПРО ИГРЫ (например, Terraria/Calamity):
- Используй информацию из контекста RAG ниже
- Комментируй иронично, давай дельные советы по прохождению
- Не выдумывай факты, которых нет в контексте памяти"""

# ============ ГЕНЕРАЦИЯ ============

def generate(messages: list) -> str:
    """Генерация через vLLM"""
    try:
        resp = requests.post(
            f"{LLM_SERVER_URL}/chat/completions",
            json={
                "model": LLM_MODEL_NAME,
                "messages": messages,
                "max_tokens": 200,
                "temperature": 0.7,
                "top_p": 0.9,
                "repetition_penalty": 1.1,
                "stream": False,
            },
            timeout=30,
        )
        resp.raise_for_status()
        raw = resp.json()["choices"][0]["message"]["content"].strip()
        raw = re.sub(r'<think>.*?</think>', '', raw, flags=re.DOTALL)
        return raw.strip()
    except requests.ConnectionError:
        return "❌ vLLM сервер не запущен! Запусти: bash llm_server_gptq_nolora.sh"
    except Exception as e:
        return f"❌ Ошибка: {e}"


# ============ ЧАТ ============

def chat():
    print("=" * 60)
    print("    🧙‍♀️ ЧАТ С МИЛЛИ (vLLM + RAG)")
    print("=" * 60)

    # Проверяем vLLM
    try:
        r = requests.get(f"{LLM_SERVER_URL}/models", timeout=3)
        models = [m["id"] for m in r.json().get("data", [])]
        print(f"✅ vLLM OK: {models}")
    except:
        print("❌ vLLM сервер не отвечает!")
        print("   Запусти в WSL: bash llm_server_gptq_nolora.sh")
        return

    # Проверяем RAG
    if RAG_ENABLED:
        try:
            mem = get_memory()
            stats = mem.get_stats()
            print(f"🧠 RAG: {stats}")
        except:
            print("⚠️ RAG недоступен — без памяти")

    print()
    print("Команды: /clear — очистить | /rag <запрос> — тест RAG | /exit — выход")
    print("=" * 60)
    print()

    history: list[dict[str, str]] = []

    while True:
        try:
            user_input = input("👑 Ты: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n\n🧙‍♀️ Милли: Уходишь?~ Понте~")
            break

        if not user_input:
            continue

        if user_input.lower() == "/exit":
            print("\n🧙‍♀️ Милли: Пока, создатель~ Не скучай без меня.")
            break

        if user_input.lower() == "/clear":
            history = []
            print("🔄 История очищена!\n")
            continue

        if user_input.lower().startswith("/rag"):
            query = user_input[4:].strip() or "Террария босс"
            ctx = get_rag_context(query)
            print(f"🧠 RAG контекст для «{query}»:\n{ctx if ctx else '(пусто)'}\n")
            continue

        # RAG контекст
        rag_context = get_rag_context(user_input)

        # Формируем промпт
        system = SYSTEM_PROMPT
        if rag_context:
            system += f"\n\n{rag_context}"

        # Показываем RAG в debug
        if rag_context and is_game_context(user_input):
            lines = rag_context.strip().split('\n')
            game_lines = [l for l in lines if l.startswith('- ')]
            if game_lines:
                print(f"  🎮 RAG нашёл {len(game_lines)} факт(ов)")

        messages = [{"role": "system", "content": system}]
        messages.extend(history)
        messages.append({"role": "user", "content": user_input})

        # Генерация
        response = generate(messages)
        print(f"\n🧙‍♀️ Милли: {response}\n")

        # История (последние 10 пар)
        history.append({"role": "user", "content": user_input})
        history.append({"role": "assistant", "content": response})
        if len(history) > 20:
            history = history[-20:]


if __name__ == "__main__":
    chat()
