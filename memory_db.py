# -*- coding: utf-8 -*-
"""
🧠 MEMORY DB - ChromaDB Vector Database
Долгосрочная память для Милли (как у Neuro-sama)

Best practices 2025-2026:
- Semantic chunking
- Metadata filtering
- Fast embedding model (all-MiniLM-L6-v2)
"""
import os
import time
from datetime import datetime
from typing import List, Dict, Optional
import chromadb
from chromadb.config import Settings
# 🔥 FastEmbed вместо sentence-transformers (совместим с PyTorch 2.6!)
from fastembed import TextEmbedding

# ================= КОНФИГУРАЦИЯ =================
MEMORY_DIR = "./memory_db"
COLLECTION_NAME = "millie_memories"

# 🔥 EMBEDDING МОДЕЛЬ для FastEmbed
# BAAI/bge-small-en-v1.5 — поддерживаемая модель
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"

TOP_K = 5  # Сколько воспоминаний возвращать

# 🔥 ЛИМИТЫ ПАМЯТИ (чтобы не замедлять)
MAX_MEMORIES = 1000  # Максимум воспоминаний в базе
CLEANUP_THRESHOLD = 1200  # Когда запускать очистку
DAYS_TO_KEEP = 30  # Сколько дней хранить старые воспоминания с низкой важностью


class MemoryDB:
    """
    Vector Database для долгосрочной памяти.
    Использует ChromaDB + SentenceTransformers.
    """
    
    def __init__(self, persist_dir: str = MEMORY_DIR):
        self.persist_dir = persist_dir
        self._client = None
        self._collection = None
        self._embedder = None
        self._initialized = False
    
    def init(self):
        """Инициализация базы (ленивая загрузка)"""
        if self._initialized:
            return
        
        print("🧠 [Memory] Инициализация ChromaDB...")
        
        # Создаём папку если нет
        os.makedirs(self.persist_dir, exist_ok=True)
        
        # Инициализируем ChromaDB с persistence
        self._client = chromadb.PersistentClient(
            path=self.persist_dir,
            settings=Settings(anonymized_telemetry=False)
        )
        
        # 🔥 Загружаем FastEmbed (ONNX, не конфликтует с PyTorch!)
        print("🧠 [Memory] Загрузка FastEmbed...")
        try:
            self._embedder = TextEmbedding(
                model_name=EMBEDDING_MODEL,
                cache_dir="./fastembed_cache"
            )
            print("✅ [Memory] FastEmbed загружен!")
        except Exception as e:
            print(f"⚠️ [Memory] Не удалось загрузить FastEmbed: {e}")
            self._embedder = None
        
        # Создаём или получаем коллекцию
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"description": "Millie long-term memories"}
        )
        
        count = self._collection.count()
        print(f"✅ [Memory] База готова! Воспоминаний: {count}")
        self._initialized = True
    
    def _ensure_init(self):
        """Проверяем инициализацию"""
        if not self._initialized:
            self.init()
    
    def add(self, 
            text: str, 
            user: str = "unknown",
            memory_type: str = "general",
            importance: float = 0.5,
            topic: str = "общее") -> str:
        """
        Добавить воспоминание в базу.
        
        Args:
            text: Текст для запоминания
            user: Имя пользователя
            memory_type: Тип (fact/event/promise/joke)
            importance: Важность 0-1
            topic: Тема
            
        Returns:
            ID созданного документа
        """
        self._ensure_init()
        
        # Генерируем уникальный ID
        doc_id = f"{user}_{int(time.time() * 1000)}"
        
        # Создаём embedding через FastEmbed
        # FastEmbed.embed() возвращает generator, преобразуем в список
        embedding = list(self._embedder.embed([text]))[0].tolist()
        
        # Metadata для фильтрации
        metadata = {
            "user": user,
            "type": memory_type,
            "importance": importance,
            "topic": topic,
            "timestamp": datetime.now().isoformat(),
            "length": len(text)
        }
        
        # Добавляем в коллекцию
        self._collection.add(
            ids=[doc_id],
            embeddings=[embedding],
            documents=[text],
            metadatas=[metadata]
        )
        
        return doc_id
    
    def search(self, 
               query: str, 
               user: Optional[str] = None,
               memory_type: Optional[str] = None,
               min_importance: float = 0.0,
               top_k: int = TOP_K) -> List[Dict]:
        """
        Поиск похожих воспоминаний.
        
        Args:
            query: Поисковый запрос
            user: Фильтр по пользователю
            memory_type: Фильтр по типу
            min_importance: Минимальная важность
            top_k: Количество результатов
            
        Returns:
            Список воспоминаний с метаданными
        """
        self._ensure_init()
        
        if self._collection.count() == 0:
            return []
        
        # Создаём embedding запроса через FastEmbed
        query_embedding = list(self._embedder.embed([query]))[0].tolist()
        
        # Формируем фильтры
        where_filters = {}
        if user:
            where_filters["user"] = user
        if memory_type:
            where_filters["type"] = memory_type
        if min_importance > 0:
            where_filters["importance"] = {"$gte": min_importance}
        
        # Выполняем поиск
        results = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, self._collection.count()),
            where=where_filters if where_filters else None,
            include=["documents", "metadatas", "distances"]
        )
        
        # Форматируем результаты
        memories = []
        if results["documents"] and results["documents"][0]:
            for i, doc in enumerate(results["documents"][0]):
                memories.append({
                    "text": doc,
                    "metadata": results["metadatas"][0][i],
                    "distance": results["distances"][0][i],
                    "relevance": 1 - results["distances"][0][i]  # Чем меньше distance, тем лучше
                })
        
        # Сортируем по релевантности
        memories.sort(key=lambda x: x["relevance"], reverse=True)
        
        return memories
    
    def get_user_memories(self, user: str, limit: int = 10) -> List[Dict]:
        """Получить все воспоминания о пользователе"""
        self._ensure_init()
        
        results = self._collection.get(
            where={"user": user},
            limit=limit,
            include=["documents", "metadatas"]
        )
        
        memories = []
        if results["documents"]:
            for i, doc in enumerate(results["documents"]):
                memories.append({
                    "text": doc,
                    "metadata": results["metadatas"][i]
                })
        
        return memories
    
    def delete_user_memories(self, user: str) -> int:
        """Удалить все воспоминания о пользователе"""
        self._ensure_init()
        
        # Получаем IDs
        results = self._collection.get(
            where={"user": user},
            include=[]
        )
        
        if results["ids"]:
            self._collection.delete(ids=results["ids"])
            return len(results["ids"])
        
        return 0
    
    def count(self) -> int:
        """Количество воспоминаний в базе"""
        self._ensure_init()
        return self._collection.count()
    
    def clear(self):
        """Очистить всю базу"""
        self._ensure_init()
        self._client.delete_collection(COLLECTION_NAME)
        self._collection = self._client.create_collection(
            name=COLLECTION_NAME,
            metadata={"description": "Millie long-term memories"}
        )
        print("🗑️ [Memory] База очищена!")
    
    def cleanup_old_memories(self, max_memories: int = MAX_MEMORIES, days: int = DAYS_TO_KEEP) -> int:
        """
        Очистка старых воспоминаний.
        Удаляет старые записи с низкой важностью.
        
        Args:
            max_memories: Максимум воспоминаний
            days: Удалять записи старше N дней с importance < 0.7
            
        Returns:
            Количество удалённых записей
        """
        self._ensure_init()
        
        count = self._collection.count()
        if count < CLEANUP_THRESHOLD:
            return 0  # Не нужна очистка
        
        print(f"🧹 [Memory] Запуск очистки... (воспоминаний: {count})")
        
        # Получаем все записи для анализа
        all_data = self._collection.get(
            include=["metadatas"]
        )
        
        if not all_data["ids"]:
            return 0
        
        # Анализируем что удалить
        from datetime import datetime, timedelta
        cutoff_date = datetime.now() - timedelta(days=days)
        
        ids_to_delete = []
        for i, meta in enumerate(all_data["metadatas"]):
            try:
                timestamp = datetime.fromisoformat(meta.get("timestamp", ""))
                importance = meta.get("importance", 0.5)
                
                # Удаляем старые с низкой важностью
                if timestamp < cutoff_date and importance < 0.7:
                    ids_to_delete.append(all_data["ids"][i])
            except:
                continue
        
        # Если всё ещё много — удаляем самые старые
        if count - len(ids_to_delete) > max_memories:
            # Сортируем по дате и удаляем старые
            sorted_items = []
            for i, meta in enumerate(all_data["metadatas"]):
                try:
                    timestamp = datetime.fromisoformat(meta.get("timestamp", ""))
                    importance = meta.get("importance", 0.5)
                    sorted_items.append((all_data["ids"][i], timestamp, importance))
                except:
                    continue
            
            sorted_items.sort(key=lambda x: (x[2], x[1]))  # По важности, потом по дате
            
            excess = count - max_memories
            for item in sorted_items[:excess]:
                if item[0] not in ids_to_delete:
                    ids_to_delete.append(item[0])
        
        # Удаляем
        if ids_to_delete:
            self._collection.delete(ids=ids_to_delete)
            print(f"🗑️ [Memory] Удалено {len(ids_to_delete)} старых воспоминаний")
        
        return len(ids_to_delete)


# Глобальный экземпляр (ленивая инициализация)
_memory_db = None

def get_memory_db() -> MemoryDB:
    """Получить глобальный экземпляр базы"""
    global _memory_db
    if _memory_db is None:
        _memory_db = MemoryDB()
    return _memory_db


# ================= ТЕСТ =================
if __name__ == "__main__":
    print("🧪 Тест Memory DB")
    print("=" * 50)
    
    db = get_memory_db()
    db.init()
    
    # Добавляем тестовые воспоминания
    db.add(
        text="smvad25 — программист из Москвы, любит кошек",
        user="smvad25",
        memory_type="fact",
        importance=0.9,
        topic="личное"
    )
    
    db.add(
        text="smvad25 обещал показать свой проект на следующей неделе",
        user="smvad25",
        memory_type="promise",
        importance=0.8,
        topic="проекты"
    )
    
    db.add(
        text="e1sendrache_ первый раз на стриме",
        user="e1sendrache_",
        memory_type="event",
        importance=0.6,
        topic="стрим"
    )
    
    print(f"\n📊 Всего воспоминаний: {db.count()}")
    
    # Поиск
    print("\n🔍 Поиск: 'программист'")
    results = db.search("программист")
    for r in results:
        print(f"  [{r['relevance']:.2f}] {r['text']}")
    
    # Воспоминания о пользователе
    print("\n👤 Воспоминания о smvad25:")
    for m in db.get_user_memories("smvad25"):
        print(f"  - {m['text']}")
    
    print("\n✅ Тест завершён!")
