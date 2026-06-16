
import os
try:
    from groq import Groq
except ImportError:
    Groq = None

# Load key from environment variables
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

class GroqAnalysisResult:
    def __init__(self, tts_nickname, is_direct_mention, should_respond, priority, should_remember, memory_topic, memory_text, is_interesting=False, is_casual_mention=False, priority_reason="", groq_latency_ms=0):
        self.tts_nickname = tts_nickname
        self.is_direct_mention = is_direct_mention
        self.should_respond = should_respond
        self.priority = priority
        self.priority_reason = priority_reason
        self.should_remember = should_remember
        self.memory_topic = memory_topic
        self.memory_text = memory_text
        self.is_interesting = is_interesting
        self.is_casual_mention = is_casual_mention
        self.groq_latency_ms = groq_latency_ms
        
    def get(self, key, default=None):
        return getattr(self, key, default)

class GroqMessagePreprocessor:
    def __init__(self):
        self.client = None
        if Groq:
            try:
                self.client = Groq(api_key=GROQ_API_KEY)
                self.model = "llama-3.3-70b-versatile"
            except:
                pass

    async def process_message(self, user: str, text: str) -> GroqAnalysisResult:
        # Fallback logic logic (simple rule based)
        # This prevents crashing and provides basic functionality
        is_direct = False
        text_lower = text.lower()
        if "милли" in text_lower or "milly" in text_lower:
            is_direct = True
            
        return GroqAnalysisResult(
            tts_nickname=user,
            is_direct_mention=is_direct,
            should_respond=is_direct,
            priority=5,
            should_remember=False,
            memory_topic="",
            memory_text="",
            is_interesting=False,
            is_casual_mention=False
        )

_preprocessor = None

def get_preprocessor():
    global _preprocessor
    if _preprocessor is None:
        _preprocessor = GroqMessagePreprocessor()
    return _preprocessor
