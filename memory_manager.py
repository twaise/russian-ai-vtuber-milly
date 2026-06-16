# -*- coding: utf-8 -*-
"""
🧠 MEMORY MANAGER - Главный менеджер памяти
Объединяет ChromaDB + фильтр важности
Интерфейс для использования в main.py

Best practices 2025-2026:
- Async saving (не блокирует)
- Smart recall with context
- Re-ranking results
"""
import threading
from typing import List, Dict, Optional
from memory_db import get_memory_db, MemoryDB
from importance_filter import get_importance_filter, ImportanceFilter, MemoryCandidate
from datetime import datetime


class MemoryManager:
    """
    Главный менеджер долгосрочной памяти.
    Использует ChromaDB + фильтр важности.
    """
    
    def __init__(self, use_llm_filter: bool = False):
        """
        Args:
            use_llm_filter: Использовать LLM для оценки важности
        """
        self._db: Optional[MemoryDB] = None
        self._filter: Optional[ImportanceFilter] = None
        self._use_llm = use_llm_filter
        self._initialized = False
        self._save_queue = []
        self._save_thread = None
        self._similarity_threshold = 0.85  # 85% похожесть = дубликат
    
    def init(self):
        """Инициализация менеджера"""
        if self._initialized:
            return
        
        print("🧠 [MemoryManager] Инициализация...")
        self._db = get_memory_db()
        self._db.init()
        self._filter = get_importance_filter(use_llm=self._use_llm)
        self._initialized = True
        print("✅ [MemoryManager] Готов!")
    
    def _ensure_init(self):
        """Проверка инициализации"""
        if not self._initialized:
            self.init()
    
    def remember(self, user: str, text: str, force: bool = False) -> bool:
        """
        Попытаться запомнить сообщение.
        Автоматически фильтрует неважное.
        
        Args:
            user: Имя пользователя
            text: Текст сообщения
            force: Принудительно запомнить (игнорировать фильтр)
            
        Returns:
            True если запомнено, False если отфильтровано
        """
        self._ensure_init()
        
        # Оцениваем важность
        if not force:
            candidate = self._filter.evaluate(text, user)
            if not candidate.should_remember:
                return False
        else:
            candidate = MemoryCandidate(
                text=text, 
                user=user,
                memory_type="forced",
                importance=1.0,
                topic="принудительное",
                should_remember=True
            )
        
        # 🔥 ПРОВЕРКА НА ДУБЛИКАТЫ
        if not force and self._is_duplicate(user, text):
            print(f"🔁 [Dedup] Skipping duplicate from {user}: {text[:40]}...")
            return False
        
        # Сохраняем в базу
        self._db.add(
            text=candidate.text,
            user=candidate.user,
            memory_type=candidate.memory_type,
            importance=candidate.importance,
            topic=candidate.topic
        )
        
        return True
    
    def remember_async(self, user: str, text: str):
        """
        Асинхронное запоминание (не блокирует основной поток).
        Используй для обработки сообщений в реальном времени.
        """
        def _save():
            self.remember(user, text)
        
        thread = threading.Thread(target=_save, daemon=True)
        thread.start()
    
    def _is_duplicate(self, user: str, text: str) -> bool:
        """
        Проверка на дубликаты
        
        Returns:
            True если сообщение дубликат
        """
        # Получаем последние 10 воспоминаний пользователя
        recent = self._db.get_user_memories(user, limit=10)
        if not recent:
            return False
        
        # Простая проверка: точное совпадение текста
        for mem in recent:
            if mem["text"].strip().lower() == text.strip().lower():
                return True
        
        # TODO: семантическая похожесть через embeddings (будущее)
        # Сейчас используем простое правило
        return False
    
    def recall(self, user: str, query: str, top_k: int = 3, time_decay: bool = True) -> str:
        """
        Вспомнить релевантную информацию для контекста.
        
        Args:
            user: Имя пользователя (приоритет)
            query: Текущий запрос/контекст
            top_k: Количество воспоминаний
            time_decay: Учитывать свежесть (новое важнее старого)
            
        Returns:
            Форматированная строка для добавления в промпт
        """
        self._ensure_init()
        
        if self._db.count() == 0:
            return ""
        
        # Ищем релевантные воспоминания
        memories = self._db.search(
            query=query,
            top_k=top_k * 2  # Берём больше для фильтрации
        )
        
        if not memories:
            return ""
        
        # 🔥 TIME DECAY: свежие воспоминания важнее
        import time as time_module
        current_time = time_module.time()
        
        scored_memories = []
        for m in memories:
            # Базовый score (из ChromaDB distance)
            distance = m.get("distance", 0.5)
            relevance = 1.0 - distance
            
            # Time decay (свежесть)
            ts_raw = m["metadata"].get("timestamp", current_time)
            try:
                timestamp = float(ts_raw)
            except (ValueError, TypeError):
                try:
                    timestamp = datetime.fromisoformat(str(ts_raw)).timestamp()
                except (ValueError, TypeError):
                    timestamp = current_time

            age_hours = (current_time - timestamp) / 3600
            recency_score = 1.0 / (1.0 + age_hours / 24)  # Decay за сутки
            
            # Бонус для текущего пользователя
            user_bonus = 0.2 if m["metadata"]["user"] == user else 0.0
            
            # Итоговый score
            if time_decay:
                final_score = relevance * 0.6 + recency_score * 0.3 + user_bonus
            else:
                final_score = relevance * 0.8 + user_bonus
            
            scored_memories.append({
                "memory": m,
                "score": final_score
            })
        
        # Сортируем по score
        scored_memories.sort(key=lambda x: x["score"], reverse=True)
        
        # Форматируем top-k
        if not scored_memories:
            return ""
        
        lines = ["🧠 Ты помнишь:"]
        for item in scored_memories[:top_k]:
            m = item["memory"]
            user_name = m["metadata"]["user"]
            text = m["text"]
            lines.append(f"- [{user_name}] {text}")
        
        return "\n".join(lines)
    
    def recall_about_user(self, user: str, limit: int = 5) -> str:
        """
        Вспомнить всё о конкретном пользователе.
        
        Args:
            user: Имя пользователя
            limit: Максимум воспоминаний
            
        Returns:
            Форматированная строка
        """
        self._ensure_init()
        
        memories = self._db.get_user_memories(user, limit=limit)
        
        if not memories:
            return ""
        
        lines = [f"🧠 Ты помнишь о {user}:"]
        for m in memories:
            lines.append(f"- {m['text']}")
        
        return "\n".join(lines)
    
    def forget_user(self, user: str) -> int:
        """
        Забыть всё о пользователе.
        
        Args:
            user: Имя пользователя
            
        Returns:
            Количество удалённых воспоминаний
        """
        self._ensure_init()
        return self._db.delete_user_memories(user)
    
    def get_stats(self) -> Dict:
        """Получить статистику памяти"""
        self._ensure_init()
        return {
            "total_memories": self._db.count(),
            "initialized": self._initialized
        }
    
    def clear_all(self):
        """Очистить всю память (осторожно!)"""
        self._ensure_init()
        self._db.clear()


# Глобальный менеджер
_memory_manager = None

def get_memory_manager(use_llm: bool = False) -> MemoryManager:
    """Получить глобальный менеджер памяти"""
    global _memory_manager
    if _memory_manager is None:
        _memory_manager = MemoryManager(use_llm_filter=use_llm)
    return _memory_manager


# ================= ТЕСТ =================
if __name__ == "__main__":
    print("🧪 Тест Memory Manager")
    print("=" * 50)
    
    manager = get_memory_manager()
    manager.init()
    
    # Тестируем запоминание
    print("\n📝 Тест запоминания:")
    
    tests = [
        ("smvad25", "привет"),  # Не запомнится
        ("smvad25", "Я программист из Москвы"),  # Запомнится
        ("smvad25", "Люблю кошек и аниме"),  # Запомнится
        ("e1sendrache_", "Первый раз на стриме"),  # Не запомнится (коротко)
        ("e1sendrache_", "Я новый зритель, люблю смотреть стримы по вечерам"),  # Запомнится
    ]
    
    for user, text in tests:
        result = manager.remember(user, text)
        status = "✅ Запомнено" if result else "❌ Отфильтровано"
        print(f"  {status}: [{user}] {text[:40]}...")
    
    # Статистика
    stats = manager.get_stats()
    print(f"\n📊 Статистика: {stats}")
    
    # Тест recall
    print("\n🔍 Тест recall:")
    context = manager.recall("smvad25", "Расскажи о себе")
    print(context if context else "  (пусто)")
    
    # Тест recall о пользователе
    print("\n👤 Recall о smvad25:")
    user_context = manager.recall_about_user("smvad25")
    print(user_context if user_context else "  (пусто)")
    
    print("\n" + "=" * 50)
    print("✅ Тест завершён!")
