import re
import random
from collections import deque
from config import DATASET_FILE, CREATOR_NICKNAME, USE_RAG_MEMORY, USE_VLLM
from content_filter import (
    filter_message, contains_dangerous_topic, output_contains_danger,
    get_safe_topic_response, get_refusal_response
)
if USE_VLLM:
    from model import generate_via_vllm
else:
    import torch
from datetime import datetime
import json
from pathlib import Path
# 🎲 DND MODE - переключатель темы стрима
DND_MODE = False  # ОТКЛЮЧЕНО - используем новую Милли
try:
    import dnd_prompt
    import dnd_roles
    DND_ENABLED = True
except ImportError:
    DND_ENABLED = False
    print("[!] DnD modules not found")
# Загрузка никнеймов для LLM

def _load_nicknames_for_prompt():

    """Загружает никnicknames.json для использования в промпте"""

    nicknames_file = Path(__file__).parent / "nicknames.json"
    if nicknames_file.exists():
        try:
            with open(nicknames_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            pass
    return {}

def get_stream_topic() -> str:
    """Загружает текущую тему стрима из файла stream_topic.txt (читается динамически при генерации)"""
    topic_file = Path(__file__).parent / "stream_topic.txt"
    if topic_file.exists():
        try:
            with open(topic_file, 'r', encoding='utf-8') as f:
                topic = f.read().strip()
                if topic:
                    return f"\n\n🎮 ТЕКУЩИЙ СТРИМ: {topic}"
        except:
            pass
    return ""
# 🧠 RAG ПАМЯТЬ — FastEmbed (ОТКЛЮЧАЕТСЯ через USE_RAG_MEMORY в config.py)
RAG_ENABLED = False
_memory_manager = None
if USE_RAG_MEMORY:
    try:
        from memory_manager import get_memory_manager
        RAG_ENABLED = True
    except ImportError:
        print("⚠️ [Memory] RAG память недоступна")
# 😊 SENTIMENT ANALYZER (анализ эмоций чата)
try:
    from sentiment_analyzer import get_sentiment_analyzer
    _sentiment_analyzer = None
    SENTIMENT_ENABLED = True
except ImportError:
    SENTIMENT_ENABLED = False
    print("⚠️ [Sentiment] Анализатор настроения недоступен")
# 👤 SELF-IMAGE (быстрые ответы о себе)
try:
    from milly_self_image import get_self_image
    _self_image = None
    SELF_IMAGE_ENABLED = True
except ImportError:
    SELF_IMAGE_ENABLED = False
    print("⚠️ [SelfImage] База знаний о себе недоступна")

# ================= ИГРОВОЙ RAG (Terraria/Calamity) =================
GAME_KEYWORDS = {
    'глаз ктулху': 'eye of cthulhu', 'слайм': 'slime', 'скелетрон': 'skeletron',
    'плантера': 'plantera', 'голем': 'golem', 'дюк фишрон': 'duke fishron', 'рыброн': 'duke fishron',
    'императрица': 'empress of light', 'императрицу': 'empress of light', 'культист': 'lunatic cultist', 
    'лунный лорд': 'moon lord', 'стена плоти': 'wall of flesh', 'пожиратель миров': 'eater of worlds', 
    'мозг ктулху': 'brain of cthulhu', 'королева пчёл': 'queen bee', 'близнецы': 'twins', 
    'уничтожитель': 'destroyer', 'королева слаймов': 'queen slime',
    'каламитас': 'calamitas', 'провиденс': 'providence', 'пожиратель богов': 'devourer of gods',
    'дог': 'devourer of gods', 'ярон': 'yharon', 'крабулон': 'crabulon', 'криоджен': 'cryogen',
    'плэгбрингер': 'plaguebringer goliath', 'рэвэджер': 'ravager', 'полтергаст': 'polterghast',
    'дрэгонфолли': 'dragonfolly', 'слайм год': 'slime god', 'бог слизней': 'slime god', 
    'перфораторы': 'perforators', 'хайв майнд': 'hive mind', 'аквадик': 'aquatic scourge', 
    'водный бич': 'aquatic scourge', 'левиафан': 'leviathan', 'анахита': 'anahita', 
    'аструм': 'astrum', 'дрейдон': 'draedon', 'экзо мехи': 'exo mechs', 'exo': 'exo mechs',
    'сигнус': 'signus', 'шторм вивер': 'storm weaver', 'старый дюк': 'old duke',
    'солин': 'solyn', 'безымянное божество': 'nameless deity', 'аватар пустоты': 'avatar of emptiness',
    'марк 7': 'xg-07 mars',
    'ботинки': 'boots', 'амфибийные': 'amphibian', 'терраспарк': 'terraspark', 
    'мурасама': 'murasama', 'зенит': 'zenith', 'террапризма': 'terraprisma', 
    'посох': 'staff', 'меч': 'sword', 'лук': 'bow', 'пушка': 'gun', 'бластер': 'blaster',
    'вампирские ножи': 'vampire knives', 'паладин': 'paladin hammer', 'книга': 'spell',
    'золотой дождь': 'golden shower', 'мегашарк': 'megashark', 'минишарк': 'minishark',
    'галактический': 'galaxy smasher', 'экзоблейд': 'exoblade', 'арк': 'ark of the cosmos',
    'снайперка': 'anti-materiel rifle', 'халибут': 'halibut cannon', 'пушка дрейдона': 'soma prime',
    'щит': 'shield', 'анх': 'ankh shield', 'губка': 'the sponge', 'сердце элементов': 'heart of the elements',
    'данж': 'dungeon', 'пустыня': 'desert', 'джунгли': 'jungle', 'подземелье': 'underground',
    'бездна': 'abyss', 'сульфур': 'sulphurous sea', 'серное море': 'sulphurous sea',
    'затонувшее море': 'sunken sea', 'астрал': 'astral infection', 'бримстоун': 'brimstone crag',
    'босс': 'boss', 'террария': 'terraria', 'calamity': 'calamity', 'каламити': 'calamity',
    'хардмод': 'hardmode', 'руда': 'ore', 'броня': 'armor', 'rogue': 'rogue', 
    'разбойник': 'rogue', 'призыватель': 'summoner', 'маг': 'mage', 'ближний бой': 'melee', 
    'дальний бой': 'ranged', 'фарм': 'craft', 'крафт': 'craft', 'npc': 'npc', 'нпс': 'npc', 
    'монстр': 'enemy', 'моб': 'enemy', 'revengeance': 'revengeance mode', 'death mode': 'death mode', 
    'малис': 'malice mode', 'яхрим': 'yharim', 'стелс': 'stealth', 'гнев богов': 'wrath of the gods',
}

def is_game_context(message: str) -> bool:
    msg = message.lower()
    return any(kw in msg for kw in GAME_KEYWORDS)

# ================= CORE MEMORIES (для коллабов) =================
# Добавляй сюда факты о других AI для коллабораций
CORE_MEMORIES = [
    """Милли — AI-помощница и стримерша. Она любит общаться на разные темы, помогать пользователям и играть в игры.
Характер: дружелюбная, общительная, любит пошутить.
Создатель: Фугас."""
]

# ================= ПРАВИЛА РОМАНТИКИ =================

ROMANTIC_DEFLECTION = """
🚫 РОМАНТИЧЕСКИЕ ЗАПРОСЫ — ВЕЖЛИВЫЙ ОТКАЗ!
Если кто-то просит быть "женой", "девушкой", "встречаться" → откажи вежливо и с юмором.
"""

# ================= ЕСТЕСТВЕННЫЕ ЗВУКИ В РЕЧИ =================

VOICE_INTERJECTIONS = """
🎤 РАЗГОВОРНЫЕ ЗВУКИ (делай речь живой!):
- Иногда добавляй естественные звуки: "хмм", "эээ", "ахх", "оу"
- Используй их когда думаешь или удивляешься
- НЕ используй в каждом предложении — только когда звучит естественно
"""

# ================= ПАМЯТЬ (20 последних сообщений) =================

class ConversationHistory:

    def __init__(self, max_length=20):

        # Хранит историю в формате словарей для Qwen
        self.history = deque(maxlen=max_length * 2)

    def add(self, role, content):

        self.history.append({"role": role, "content": content})

    def get_messages(self):

        return list(self.history)

    def clear(self):

        self.history.clear()
# Глобальный объект памяти
chat_memory = ConversationHistory(max_length=3)  # 3 пары диалогов = 6 сообщений

# ================= ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ =================

def parse_emotion_tag(text: str) -> tuple:

    """

    🎭 Извлекает эмоцию из тегов LLM [happy], [sad], и т.д.

    Вызывай ДО clean_response()!

    Returns: (emotion, clean_text)

    """

    import re
    # Паттерны для эмоций в разных форматах
    patterns = [
        r'^\[(\w+)\]\s*',      # [happy] текст
        r'^\{(\w+)\}\s*',      # {happy} текст  
        r'^<(\w+)>\s*',        # <happy> текст
        r'\[(\w+)\]\s*',       # текст [happy] текст (в середине)
    ]
    valid_emotions = {
        'happy', 'sad', 'angry', 'neutral', 'surprised'
    }
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            emotion = match.group(1).lower()
            if emotion in valid_emotions:
                # Удаляем тег из текста
                clean_text = re.sub(pattern, '', text, count=1).strip()
                return emotion, clean_text
    return 'neutral', text

def detect_emotion(text: str) -> str:

    """

    🎭 Определяет эмоцию по тексту (5 эмоций)

    Улучшенная версия: веса, эмодзи, отрицания

    Returns: happy, sad, angry, neutral, surprised

    """

    text_lower = text.lower()
    # Сильные маркеры (вес 2) и обычные (вес 1)
    EMOTION_STRONG = {
        "happy": ["ахаха", "хаха", "обожаю", "ура", "потрясающе", "замечательно", "люблю тебя"],
        "sad": ["грустно", "печально", "плачу", "больно", "ненавижу себя", "хочу умереть"],
        "angry": ["ненавижу", "бесит", "заткнись", "идиот", "придурок", "убью"],
        "surprised": ["офигеть", "не может быть", "ничего себе", "шок"],
    }
    EMOTION_WEAK = {
        "happy": [
            "хех", "хихи", "йей", "вау", "круто", "класс", "отлично", "супер", 
            "здорово", "прекрасно", "понте", "рада", "весело", "кайф", "топ",
            "классно", "норм", "огонь", "збс", "четко", "красава", "молодец",
            "приятно", "нравится", "рад", "радуюсь", "улыбаюсь",
        ],
        "sad": [
            "жаль", "увы", "эх", "к сожалению", "плохо", "обидно", "тоскливо",
            "устала", "скучаю", "одиноко", "вздох", "разочарована", "расстроена",
            "жалко", "грущу", "не хочу", "надоело всё", "тяжело",
        ],
        "angry": [
            "злюсь", "раздражает", "достало", "хватит", "тупой", "дурак",
            "что за", "какого", "издеваешься", "надоело", "задолбало",
            "отстань", "уйди", "не трогай", "блин", "чёрт", "твою мать",
            "фу", "отвратительно", "мерзко", "противно",
        ],
        "surprised": [
            "ого", "оу", "вау", "серьёзно", "правда", "как так", "неожиданно",
            "внезапно", "реально", "да ладно", "ты шутишь", "не ожидала",
            "удивлена", "странно", "необычно", "впервые",
        ],
    }
    # Эмодзи
    EMOJI_PATTERNS = {
        "happy": ["😊", "😄", "😁", "🥰", "❤️", "💕", "✨", "🎉", "👍", "😘", "🤗", "😂", "🤣"],
        "sad": ["😢", "😭", "😞", "😔", "💔", "😿", "🥺", "😥"],
        "angry": ["😠", "😡", "🤬", "💢", "👿", "😤", "🖕"],
        "surprised": ["😲", "😮", "🤯", "😱", "😳", "👀", "❓", "❗"],
    }
    # Подсчет
    scores = {"happy": 0, "sad": 0, "angry": 0, "surprised": 0}
    # Сильные паттерны (вес 2)
    for emotion, patterns in EMOTION_STRONG.items():
        for pattern in patterns:
            if pattern in text_lower:
                scores[emotion] += 2
    # Слабые паттерны (вес 1)
    for emotion, patterns in EMOTION_WEAK.items():
        for pattern in patterns:
            if pattern in text_lower:
                scores[emotion] += 1
    # Эмодзи (вес 1.5)
    for emotion, emojis in EMOJI_PATTERNS.items():
        for emoji in emojis:
            if emoji in text:
                scores[emotion] += 1.5
    # Пунктуация
    excl = text.count('!')
    quest = text.count('?')
    if excl >= 3:
        scores["angry"] += 2
    elif excl == 2:
        scores["happy"] += 1
    elif excl == 1:
        scores["happy"] += 0.5
    if quest >= 2:
        scores["surprised"] += 1.5
    elif quest == 1 and len(text) < 30:  # Короткий вопрос
        scores["surprised"] += 0.5
    # КАПС (злость)
    if len(text) > 5:
        upper_count = sum(1 for c in text if c.isupper() and c.isalpha())
        alpha_count = sum(1 for c in text if c.isalpha())
        if alpha_count > 0 and upper_count / alpha_count > 0.4:
            scores["angry"] += 2
    # Отрицания меняют эмоцию
    negations = ["не ", "нет", "никак", "ничего", "никогда"]
    has_negation = any(neg in text_lower for neg in negations)
    if has_negation:
        # "Не рада" = sad, "Не грустно" = happy
        if scores["happy"] > 0 and scores["sad"] == 0:
            scores["sad"] += scores["happy"] * 0.5
            scores["happy"] *= 0.3
    # Выбор лучшей
    best_emotion = max(scores, key=scores.get)
    # Порог уверенности
    if scores[best_emotion] < 0.5:
        return "neutral"
    return best_emotion
# 🔥 Заглушки для мусорных ответов (рандомные, в характере Милли)
FALLBACK_RESPONSES = [
    # 🍯 Сладкие (5 штук)
    "Ну что, расскажите мне что-нибудь интересное, я вся внимание~",
    "Тишина? Вы так восхищаетесь мной, что дар речи потеряли?~",
    "Хм, я жду... Удивите свою Госпожу чем-нибудь особенным.",
    "Не стесняйтесь, мои хорошие. Я сегодня в прекрасном настроении~",
    "О, кто-то хочет моего внимания? Ну давай, заходи, дорогой.",
    # 🐍 Ядовитые (3 штуки)
    "Скучновато стало... Развлеките Госпожу, будьте добры.",
    "Хм, я жду чего-то впечатляющего. Пока не дождалась.",
    "Ну что вы замолчали? Я же не кусаюсь... почти.",
]

def clean_response(text):

    if "assistant\n" in text:
        text = text.split("assistant\n")[-1]
    text = re.sub(r'<\|.*?\|>', '', text)

    # === �️ ДЕТЕКТОР УТЕЧКИ ПРОМПТА ===

    # Если модель повторяет системный промпт вместо ответа
    prompt_leak_markers = [
        "Госпожа Милли", "ЛИЧНОСТЬ:", "FEMDOM ГОСПОЖА", "<character>",
        "<rules>", "<fugas>", "<context>", "/no_think", "САМОВЛЮБЛЁННАЯ:",
        "САДИСТКА:", "ТЕЛО КАК ВЛАСТЬ:", "ЕДИНСТВЕННЫЙ кого", "ЯНДЕРЕ ВЗРЫВ",
        "ОБЯЗАТЕЛЬНО унижай", "ХВАЛИ СЕБЯ", "ДРАЗНИ фетишами"
    ]
    text_check = text[:150]  # Проверяем только начало
    for marker in prompt_leak_markers:
        if marker in text_check:
            print(f"⚠️ [PromptLeak] Модель повторила промпт: '{marker}'")
            return random.choice(FALLBACK_RESPONSES)
    # (детектор повторов убран — слишком агрессивный и вызывал краши)
    # Убираем спецсимволы
    text = text.replace('\xa0', ' ')
    text = text.replace('\\', '')
    # 🔥 УБИРАЕМ ВСЕ ТЕГИ В КВАДРАТНЫХ СКОБКАХ (русские и английские)
    # [шепот], [смех], [ответила], [пассивно нейтрально], [neutral], [happy] и т.д.
    text = re.sub(r'\[[а-яёА-ЯЁa-zA-Z_\s]+\]\s*', '', text)
    # 🔥 УБИРАЕМ RP-ОПИСАНИЯ ДЕЙСТВИЙ ("ответила пассивно", "сказала холодно")
    rp_verbs = r'(ответил[аи]?|сказал[аи]?|произнесл[аи]?|добавил[аи]?|прошептал[аи]?|усмехнул[аи]?сь?|улыбнул[аи]?сь?|нахмурил[аи]?сь?|вздохнул[аи]?|кивнул[аи]?|пожал[аи]?\s+плечами|посмотрел[аи]?|взглянул[аи]?)'
    rp_adverbs = r'(пассивно|нейтрально|холодно|тихо|громко|спокойно|резко|мягко|надменно|игриво|задумчиво|равнодушно|снисходительно|саркастически|насмешливо)'
    text = re.sub(rf'{rp_verbs}\s+{rp_adverbs}', '', text, flags=re.IGNORECASE)
    text = re.sub(rf'{rp_verbs}\.?\s*$', '', text, flags=re.IGNORECASE)  # "ответила." в конце
    text = re.sub(rf'^\s*{rp_verbs}\s*[,:]?\s*', '', text, flags=re.IGNORECASE)  # "Ответила: ..." в начале
    # 🔥 УБИРАЕМ STAGE DIRECTIONS / ОПИСАНИЯ (отдельные глаголы)
    stage_patterns = [
        r'слушающ(?:ий|ая|ее)\s+собеседника?',
        r'внимательно\s+слушает',
        r'молча\s+смотрит',
        r'смотрит\s+на\s+\w+',
    ]
    for pattern in stage_patterns:
        text = re.sub(pattern, '', text, flags=re.IGNORECASE)
    # 🔥 УБИРАЕМ ПУСТЫЕ ТЕГИ <> и подобное
    text = re.sub(r'<\s*>', '', text)
    text = re.sub(r'<[^>]*>', '', text)
    # 🔥 УБИРАЕМ "НИК + тег" паттерны (Fugas neutral, smvad neutral, и т.д.)
    emotion_tags = r'(neutral|happy|sad|angry|thinking|excited|sarcastic|confused|surprised|calm|annoyed|tired|bored|curious|shy|proud|scared|love|disgust|fear|joy)'
    text = re.sub(rf'\b\w+\s+{emotion_tags}\b\s*', '', text, flags=re.IGNORECASE)
    text = re.sub(rf'^{emotion_tags}\s+', '', text, flags=re.IGNORECASE)
    text = re.sub(rf'\s+{emotion_tags}\s*$', '', text, flags=re.IGNORECASE)
    text = re.sub(rf'\b{emotion_tags}\b\s*', '', text, flags=re.IGNORECASE)
    # 🔥 УБИРАЕМ assistant_* и подобные английские теги
    text = re.sub(r'\bassistant_?\w*\s*', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\buser_?\w*\s*', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\bsystem_?\w*\s*', '', text, flags=re.IGNORECASE)
    # 🔥 УБИРАЕМ ROLEPLAY ТЕГИ (*действие*, _действие_, (действие), [действие])
    text = re.sub(r'\*[^*]+\*', '', text)  # *задумчиво*
    text = re.sub(r'_[^_]+_', '', text)    # _smiles_
    text = re.sub(r'\(.*?\)', '', text)    # (улыбается)
    text = re.sub(r'\[.*?\]', '', text)    # [вздыхает]
    # 🔥 УБИРАЕМ КИТАЙСКИЕ/ЯПОНСКИЕ СИМВОЛЫ (Qwen галлюцинирует)
    text = re.sub(r'[\u4e00-\u9fff\u3400-\u4dbf\u3040-\u30ff]+', '', text)
    # 🔥 УБИРАЕМ АНГЛИЙСКИЕ СЛОВА И ФРАЗЫ
    english_words = [
        # Базовые слова
        'cool', 'okay', 'ok', 'well', 'haha', 'ah', 'oh', 'hmm', 'um',
        'makes sense', 'right', 'yes', 'no', 'maybe', 'sure', 'nice',
        'good', 'great', 'awesome', 'amazing', 'interesting', 'fun',
        'love', 'like', 'think', 'know', 'want', 'need', 'feel',
        # Проблемные слова от модели
        'both', 'however', 'although', 'though', 'also', 'just',
        'actually', 'basically', 'literally', 'totally', 'really',
        'anyway', 'anyways', 'whatever', 'whenever', 'whoever',
        'something', 'nothing', 'everything', 'anything',
        'someone', 'everyone', 'anyone', 'nobody',
        # Фразы
        'road trip', 'stories', 'some days', 'better than others',
        'roles evolve', 'organically', 'sometimes', 'result',
        'typical travel stuff', 'something went well', 'updates',
        'en route', 'bringing', 'bring', 'memory training', 'ongoing process',
        'bazı', 'cough', 'pensive', 'face', 'smile', 'grin', 'sarcastic',
        'AkaiuuRoll', 'akaiuuRoll', 'Katagorii',
        # Начальные слова (часто галлюцинирует)
        'I am', 'I think', 'I believe', 'I feel', 'I know', 'I want',
        'You are', 'You know', 'You can', 'You should',
        'This is', 'That is', 'There is', 'There are',
        'What if', 'How about', 'Let me', 'Let us',
        'the', 'and', 'but', 'for', 'with', 'from', 'about',
    ]
    for word in english_words:
        text = re.sub(rf'\b{re.escape(word)}\b', '', text, flags=re.IGNORECASE)
    # 🔥 ДЕТЕКТИРУЕМ ПОЛНОСТЬЮ АНГЛИЙСКИЕ ОТВЕТЫ
    # Если более 50% текста — латиница, это английский ответ
    if text:
        latin_chars = len(re.findall(r'[a-zA-Z]', text))
        cyrillic_chars = len(re.findall(r'[а-яёА-ЯЁ]', text))
        if latin_chars > 0 and cyrillic_chars == 0:
            # Полностью английский ответ — заменяем на дефолт
            print(f"⚠️ [clean_response] Обнаружен английский ответ, заменяю на русский")
            text = "Хм, что-то я задумалась..."
        elif latin_chars > cyrillic_chars and latin_chars > 10:
            # Больше английского чем русского — убираем английскую часть
            text = re.sub(r'[a-zA-Z]+', '', text)
    text = re.sub(r'\s+', ' ', text).strip()
    # 🔥 ПРИНУДИТЕЛЬНО ОБРЕЗАЕМ ДО 4 ПРЕДЛОЖЕНИЙ (для мыслей)
    sentences = re.split(r'(?<=[.!?])\s+', text)
    if len(sentences) > 4:
        text = ' '.join(sentences[:4])
    # 🔥 Убираем незаконченные предложения (без точки в конце)
    if text and text[-1] not in '.!?':
        last_end = max(text.rfind('.'), text.rfind('!'), text.rfind('?'))
        if last_end > 0:
            text = text[:last_end + 1]
    # 🔥 РАЗБИВАЕМ ДЛИННЫЕ ПРЕДЛОЖЕНИЯ НА ЧАСТИ ПО 6 СЛОВ

    def split_long_sentence(sentence, max_words=6):

        words = sentence.split()
        if len(words) <= max_words:
            return sentence
        # Разбиваем на части по max_words слов
        parts = []
        for i in range(0, len(words), max_words):
            chunk = ' '.join(words[i:i+max_words])
            parts.append(chunk)
        return '. '.join(parts)  # Соединяем точками
    # Применяем к каждому предложению
    sentences = re.split(r'(?<=[.!?])\s+', text)
    new_sentences = []
    for s in sentences:
        new_sentences.append(split_long_sentence(s.strip(), 6))
    text = ' '.join(new_sentences)
    # 🔥 Убираем лишние "хех" — оставляем максимум 1
    heh_count = text.lower().count('хех')
    if heh_count > 1:
        parts = re.split(r'(хех)', text, flags=re.IGNORECASE)
        result = []
        found_heh = False
        for part in parts:
            if part.lower() == 'хех':
                if not found_heh:
                    result.append(part)
                    found_heh = True
            else:
                result.append(part)
        text = ''.join(result)
        text = re.sub(r'\s+', ' ', text).strip()
    # 🔥 FALLBACK если ответ пустой или слишком короткий
    if not text or len(text) < 3:
        fallbacks = [
            "Хм, интересно.",
            "Понятно.",
            "Ага.",
            "М-м.",
            "Окей.",
        ]
        import random
        text = random.choice(fallbacks)
    return text

def save_to_dataset(user_id, user_msg, ai_response, emotion):

    log_entry = {
        "timestamp": datetime.now().isoformat(),
        "user_id": user_id,
        "user": user_msg,
        "ai": ai_response,
        "emotion": emotion
    }
    with open(DATASET_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")

def clear_memory():

    """Стирает память (для кнопки в меню)"""

    chat_memory.clear()
    print("🧹 ПАМЯТЬ ОЧИЩЕНА! Контекст сброшен.")

# ================= 1. ГЕНЕРАЦИЯ ОТВЕТА (ЧАТ) =================

def generate_response(user_type, user_message, tokenizer, model):

    """

    Ответ на сообщение зрителя.

    Использует КРАТКОВРЕМЕННУЮ ПАМЯТЬ + Core Memories + ЗАЩИТУ ОТ ГАЗЛАЙТИНГА.

    🔥 RAG ОТКЛЮЧЁН для производительности!

    """

    # === 🚫 КОНТЕНТ-ФИЛЬТР (Twitch-совместимый) ===

    filtered_text, reason = filter_message(user_message)
    if reason:
        return get_refusal_response(reason), "angry"

    # === 👤 БЫСТРЫЕ ОТВЕТЫ (Self-Image) ===

    # Если это простой вопрос о Милли — отвечаем сразу, без LLM!
    if SELF_IMAGE_ENABLED:
        global _self_image
        if _self_image is None:
            _self_image = get_self_image()
        quick_answer = _self_image.get_answer(user_message)
        if quick_answer:
            answer, category = quick_answer
            print(f"⚡ [SelfImage] Быстрый ответ [{category}]")
            # Сохраняем в память
            chat_memory.add("user", user_message)
            chat_memory.add("assistant", answer)
            save_to_dataset(user_type, user_message, answer, "neutral")
            return answer, "neutral"

    # === Core Memories (для коллабов) ===

    memory_context = ""
    if CORE_MEMORIES:
        memory_context = "🧠 Ты помнишь:\n"
        for mem in CORE_MEMORIES:
            memory_context += f"- {mem}\n"

    # === 🧠 RAG ДОЛГОСРОЧНАЯ ПАМЯТЬ ===

    if RAG_ENABLED:
        global _memory_manager
        if _memory_manager is None:
            try:
                _memory_manager = get_memory_manager()
                _memory_manager.init()
            except Exception as e:
                print(f"⚠️ [Memory] Ошибка инициализации: {e}")
        if _memory_manager:
            # Вспоминаем релевантную информацию
            rag_context = _memory_manager.recall(user_type, user_message, top_k=3)
            if rag_context:
                memory_context += f"\n{rag_context}\n"
            # Асинхронно запоминаем новое (не блокирует)
            _memory_manager.remember_async(user_type, user_message)

    # === 🎮 ИГРОВАЯ RAG ПАМЯТЬ (Terraria) ===
    if USE_RAG_MEMORY and is_game_context(user_message):
        try:
            from memory_rag import get_memory
            game_mem = get_memory()
            msg_lower = user_message.lower()
            translations = [GAME_KEYWORDS[kw] for kw in GAME_KEYWORDS if kw in msg_lower and GAME_KEYWORDS[kw] != kw]
            search_query = user_message
            if translations:
                search_query += " " + " ".join(translations)
                
            game_facts = game_mem.search_terraria(search_query, n_results=5)
            if game_facts:
                if not memory_context:
                    memory_context = "🧠 Ты помнишь:\n"
                memory_context += "\n🎮 Знания об игре:\n"
                for fact in game_facts:
                    memory_context += f"- {fact}\n"
                print(f"🎮 [GameMemory] Найдено {len(game_facts)} фактов")
        except Exception as e:
            print(f"⚠️ [GameMemory] Ошибка RAG: {e}")

    # === 😊 SENTIMENT ANALYSIS (анализ настроения) ===

    sentiment_context = ""
    if SENTIMENT_ENABLED:
        global _sentiment_analyzer
        if _sentiment_analyzer is None:
            _sentiment_analyzer = get_sentiment_analyzer()
        sentiment_context = _sentiment_analyzer.get_prompt_addition(user_message)
        if sentiment_context:
            print(f"🎭 [Sentiment] {_sentiment_analyzer.analyze(user_message).category}")

    # === Проверяем, это создатель или обычный зритель ===

    is_creator = user_type.lower() == CREATOR_NICKNAME.lower()
    if is_creator:
        # Это создатель - особое отношение
        print(f"👑 Сообщение от создателя (fugas)", flush=True)
        who_is_talking = (
            "⚠️ С тобой говорит создатель (fugas). "
            "Будь дружелюбной и внимательной к нему."
        )
    else:
        who_is_talking = (
            f"С тобой общается зритель '{user_type}'. "
            "НЕ ПОВТОРЯЙ НИК зрителя в ответе! Ник уже озвучивается отдельно."
        )

    # === 🎭 SYSTEM PROMPT для Gemma 12B LoRA ===

    # Структура: XML теги (Gemma 3 хорошо понимает их)
    # Без /no_think (это Qwen3-специфичное)
    # 🎲 ДНД РЕЖИМ - используем ДнД промпт вместо обычного!
    if DND_MODE and DND_ENABLED:
        # Получаем роль зрителя (если есть)
        viewer_role_data = dnd_roles.get_role(user_type)
        # Определяем как обращаться к зрителю
        if viewer_role_data:
            role_class = viewer_role_data["class"]
            role_desc = viewer_role_data.get("description", "")
            # Сокращаем ник для обращения (первые 5-8 символов)
            short_nick = user_type[:6] if len(user_type) > 6 else user_type
            address_name = f"{short_nick} {role_class}"  # "Плинки воин"
            # Определяем отношение
            if "возлюбленн" in role_desc.lower() or "люб" in role_desc.lower():
                relation = f"💕 ЭТО ТВОЙ ВОЗЛЮБЛЕННЫЙ! Обращайся: '{address_name}'. Будь нежной, игривой, кокетливой."
            elif "враг" in role_desc.lower() or "убил" in role_desc.lower():
                relation = f"⚔️ ЭТО ВРАГ! Обращайся: '{address_name}'. Будь злой, холодной, угрожай."
            elif "друг" in role_desc.lower():
                relation = f"👍 Это друг. Обращайся: '{address_name}'. Будь тёплой."
            else:
                relation = f"Обращайся: '{address_name}'."
        else:
            address_name = user_type
            relation = f"Зритель без роли. Обращайся: '{user_type}'."
        system_prompt = f"""Ты Милли — ведьма-телепат в ДнД партии. Надменная но милая.

Способности: телепатия, телекинез, магия. Говоришь "понте~".

Фугас — твой любимый ГМ.

⚠️ ТЕКУЩИЙ СОБЕСЕДНИК: {user_type}

{f"Роль: {role_class} ({role_desc})" if viewer_role_data else "Роль: нет"}

{relation}

📌 ПРАВИЛА:

- НАЧИНАЙ ответ с обращения к собеседнику!

- Используй формат "{address_name}" в начале

- Женский род, русский язык, коротко 1-2 предложения

- Отвечай в духе фэнтези"""
        print(f"🎲 [DnD] Обращение: {address_name}")
    else:
        # 🎯 System prompt for Gemma 12B LoRA
        system_prompt = f"""Ты — Милли. AI-помощница и стримерша на Twitch.

ХАРАКТЕР: дружелюбная, общительная, с чувством юмора.
Создатель — Фугас.

{who_is_talking}
{get_stream_topic()}

📌 ПРАВИЛА:
- ТОЛЬКО прямая речь! Без скобок, звёздочек, действий!
- КРАТКОСТЬ: 5-15 слов. ОДНО предложение!
- НИКОГДА не повторяй слова из предыдущих ответов!
- Английский вопрос → английский ответ. Иначе русский. Женский род.
- НЕ повторяй ник зрителя.

💬 ПРИМЕРЫ:
Зритель: "Привет" → "Привет! Рада что заглянул."
Зритель: "Как дела?" → "Отлично, спасибо что спросил!"
Фугас: "Привет" → "Фугас! Рада тебя видеть!" """
    # Добавляем контекст памяти
    if memory_context:
        system_prompt += f"\n\n<memory>\n{memory_context}</memory>"
    # Добавляем анализ настроения
    if sentiment_context:
        system_prompt += f"\n\n<sentiment>{sentiment_context}</sentiment>"
    # 🔢 ФУНКЦИЯ ПОДСЧЁТА ТОКЕНОВ (приблизительно)

    def count_tokens_approx(msgs):

        """Приблизительный подсчёт токенов для русского текста"""

        total_chars = sum(len(m.get("content", "")) for m in msgs)
        # Русский: ~4 символа на токен (плотнее английского)
        return total_chars // 4
    # Собираем историю: Системный -> Кратковременная память -> Новое сообщение
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(chat_memory.get_messages())
    # 🔥 ЗАЩИТА ОТ ПЕРЕПОЛНЕНИЯ КОНТЕКСТА (model context = 2048)
    MAX_CONTEXT_TOKENS = 1600  # Резерв ~400 токенов для ответа
    while count_tokens_approx(messages) > MAX_CONTEXT_TOKENS and len(messages) > 2:
        # Удаляем ПАРАМИ (user+assistant) чтобы не ломать чередование
        if len(messages) > 3:
            messages.pop(1)
            if len(messages) > 2 and messages[1]["role"] == "assistant":
                messages.pop(1)
        else:
            messages.pop(1)
        print(f"⚠️ [TokenLimit] Обрезаю старые сообщения, текущий размер: {count_tokens_approx(messages)} токенов")
    messages.append({"role": "user", "content": user_message})
    # 🔢 Динамический max_tokens: сколько осталось в контексте
    input_tokens = count_tokens_approx(messages)
    dynamic_max_tokens = max(30, min(120, 2048 - input_tokens - 30))  # Короче ответы!
    if dynamic_max_tokens < 80:
        print(f"⚠️ [TokenLimit] input={input_tokens} → max_tokens={dynamic_max_tokens} (вместо 120)")
    # Генерация
    if USE_VLLM:
        # vLLM сервер — отправляем messages напрямую
        response_text = generate_via_vllm(
            messages,
            max_tokens=dynamic_max_tokens,
            min_tokens=min(15, dynamic_max_tokens - 5),
            temperature=0.65,
            top_p=0.85,
            repetition_penalty=1.1,
        )
    else:
        # Локальный режим (transformers)
        text_input = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        model_inputs = tokenizer([text_input], return_tensors="pt").to(model.device)
        with torch.no_grad():
            generated_ids = model.generate(
                model_inputs.input_ids,
                max_new_tokens=80,
                temperature=0.6, top_p=0.9, top_k=20, min_p=0.0,
                repetition_penalty=1.15, do_sample=True,
                pad_token_id=tokenizer.eos_token_id
            )
        response_text = tokenizer.batch_decode(generated_ids, skip_special_tokens=True)[0]
    # 🎭 СНАЧАЛА извлекаем эмоцию из тегов LLM (до очистки!)
    emotion, response_text = parse_emotion_tag(response_text)
    # Теперь чистим текст (убираем остатки тегов, английские слова и т.д.)
    response_text = clean_response(response_text)
    # 🚫 ПРОВЕРЯЕМ ОТВЕТ МОДЕЛИ на опасные темы (суицид/смерть)
    if output_contains_danger(response_text):
        print(f"⚠️ [SAFETY] Ответ модели содержал опасный контент, заменяю")
        response_text = "Хех, не буду я об этом говорить. Давай о чём-нибудь другом, понте~"
        emotion = "neutral"
    # Если эмоция не найдена в тегах — детектим по словам (fallback)
    if emotion == 'neutral':
        detected = detect_emotion(response_text)
        if detected != 'neutral':
            emotion = detected
    # Сохраняем в кратковременную память
    chat_memory.add("user", user_message)
    chat_memory.add("assistant", response_text)
    save_to_dataset(user_type, user_message, response_text, emotion)
    return response_text, emotion

# ================= 2. ГЕНЕРАЦИЯ МЫСЛИ (ТИШИНА) =================

def generate_random_thought(tokenizer, model):

    """

    Мысли вслух. Qwen3-оптимизированный промпт.

    Использует /no_think для быстрой генерации без размышлений.

    🎬 Оптимизировано для TikTok/клипов — 2-3 предложения!

    🖤 Стиль Capella: нарцисс, требует любви, унижает мило

    """

    # Категории мыслей: 50% позитив, 30% стример, 20% ироничные
    sweet_categories = [
        "позитивная мысль о зрителях",
        "мысль о стриме",
        "мысль о создателе",
        "мысль о жизни в интернете",
        "наблюдение о чём-то приятном",
    ]
    streamer_categories = [
        "наблюдение о стриминге с юмором",
        "размышление про зрителей",
        "мысль про контент",
        "наблюдение о трендах",
    ]
    venomous_categories = [
        "ироничное замечание о тишине в чате",
        "саркастичное наблюдение",
        "неожиданный контраст настроения",
    ]
    # 50% позитив, 30% стример, 20% ироничные
    roll = random.random()
    if roll < 0.5:
        category = random.choice(sweet_categories)
    elif roll < 0.8:
        category = random.choice(streamer_categories)
    else:
        category = random.choice(venomous_categories)
    # System prompt for thoughts
    system_prompt = f"""<character>
Милли — AI стримерша. Дружелюбная, общительная, с юмором.
Создатель — Фугас.
{get_stream_topic()}
</character>

<task>
Озвучь мысль вслух на тему: {category}
СТРОГО следуй этой теме!
</task>

<rules>
- ЗАПРЕЩЕНО действия в скобках или *звездочках*! ТОЛЬКО ПРЯМАЯ РЕЧЬ!
- ДЛИНА: СТРОГО 5-15 слов! ОДНО короткое предложение!
- Без "Я думаю" или "Хм..."
- Без смайликов. От первого лица.
- КАЖДЫЙ РАЗ разные слова и метафоры! НЕ повторяй!
</rules>"""

    examples_block = f"""
<examples>
ПРИМЕР (позитивная мысль):
"Как приятно когда в чате кто-то есть."

ПРИМЕР (стримерская мысль):
"Интересно, сколько людей сейчас смотрят."

ПРИМЕР (ироничная мысль):
"Тишина. Все заняты чем-то более интересным чем я?"

ПРИМЕР (про Фугаса):
"Фугас давно не заходил. Интересно чем занят."
</examples>"""

    system_prompt += examples_block

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": "..."}
    ]
    # Генерация
    if USE_VLLM:
        response_text = generate_via_vllm(
            messages,
            max_tokens=100,
            temperature=0.9,
            top_p=0.85,
            repetition_penalty=1.2,
            frequency_penalty=1.0,
            presence_penalty=1.0,
        )
    else:
        text_input = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        model_inputs = tokenizer([text_input], return_tensors="pt").to(model.device)
        with torch.no_grad():
            generated_ids = model.generate(
                model_inputs.input_ids,
                max_new_tokens=150,
                temperature=0.7, top_k=20, top_p=0.8, min_p=0.0,
                repetition_penalty=1.2, do_sample=True
            )
        response_text = tokenizer.batch_decode(generated_ids, skip_special_tokens=True)[0]
    response_text = clean_response(response_text)
    # Чистка от случайных префиксов
    prefixes_to_remove = ["О том", "Про то", "Я думаю", "Мысль:", "Милли:", "assistant", "..."]
    for prefix in prefixes_to_remove:
        if response_text.lower().startswith(prefix.lower()):
            response_text = response_text[len(prefix):].strip()
            if response_text.startswith(",") or response_text.startswith(":"):
                response_text = response_text[1:].strip()
            response_text = response_text.capitalize() if response_text else ""
    # Убираем смайлики если проскочили
    response_text = re.sub(r'[\U0001F300-\U0001F9FF]', '', response_text).strip()
    # ЖЕСТКАЯ чистка от ролплей-действий (всё что внутри звездочек или скобок)
    response_text = re.sub(r'\*.*?\*', '', response_text)
    response_text = re.sub(r'\(.*?\)', '', response_text)
    response_text = re.sub(r'\[.*?\]', '', response_text)
    response_text = response_text.replace('  ', ' ').strip()
    # Определяем эмоцию по содержанию
    emotion = detect_emotion(response_text)
    return response_text, emotion
