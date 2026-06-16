#!/bin/bash
# =============================================
# Ollama — Milly GGUF Server
# =============================================
# Запускает Milly через Ollama (~20-25 tok/s на RTX 3090)
#
# ПЕРВЫЙ ЗАПУСК (установка Ollama):
#   curl -fsSL https://ollama.com/install.sh | sh
#
# Запуск: bash llm_server_ollama.sh

PROJECT="/mnt/c/Users/Админ/PycharmProjects/alya_vtuber"
GGUF_FILE="$PROJECT/milly_gguf/milly_q4_k_m.gguf"
MODELFILE="$PROJECT/Modelfile"
SYSTEM_PROMPT="$PROJECT/system_prompt.txt"

# Проверяем наличие GGUF
if [ ! -f "$GGUF_FILE" ]; then
    # Ищем любой GGUF в папке
    GGUF_FILE=$(ls "$PROJECT/milly_gguf/"*.gguf 2>/dev/null | head -1)
    if [ -z "$GGUF_FILE" ]; then
        echo "❌ GGUF не найден в $PROJECT/milly_gguf/"
        echo "   Сначала запусти обучение: python train_gemma_milly.py"
        exit 1
    fi
fi

echo "🚀 Запуск Milly через Ollama"
echo "📦 GGUF: $GGUF_FILE"
echo "🌐 API: http://localhost:11434 (OpenAI-совместимый)"
echo ""

# Обновляем Modelfile с актуальным путём к GGUF
SYSTEM_TEXT=$(cat "$SYSTEM_PROMPT" 2>/dev/null || echo "Ты Милли.")
cat > "$MODELFILE" << MODELFILE_EOF
FROM $GGUF_FILE

SYSTEM """$SYSTEM_TEXT"""

PARAMETER temperature 0.8
PARAMETER top_p 0.9
PARAMETER top_k 64
PARAMETER repeat_penalty 1.1
PARAMETER num_ctx 1024
PARAMETER num_gpu 99
MODELFILE_EOF

echo "📝 Modelfile обновлён"

# ⚡ Запускаем сервер ПЕРВЫМ (иначе create не найдёт его)
echo "🌐 Запуск Ollama сервера..."
# НЕ ставим CUDA_VISIBLE_DEVICES — Ollama сам определит GPU в WSL
export OLLAMA_MAX_LOADED_MODELS=1
export OLLAMA_KEEP_ALIVE=-1
export OLLAMA_ORIGINS="*"
export OLLAMA_FLASH_ATTENTION=1
# Ключевой фикс для WSL2: принудительно используем system CUDA
export OLLAMA_LLM_LIBRARY=cuda
export LD_LIBRARY_PATH=/usr/lib/wsl/lib:/usr/local/lib/ollama:$LD_LIBRARY_PATH
# Линкуем WSL CUDA libs в директорию Ollama
ln -sf /usr/lib/wsl/lib/libcuda.so.1 /usr/local/lib/ollama/libcuda.so.1 2>/dev/null || true
ln -sf /usr/lib/wsl/lib/libcuda.so.1 /usr/local/lib/ollama/libcuda.so 2>/dev/null || true
echo "🔗 Symlinks CUDA: $(ls /usr/local/lib/ollama/libcuda* 2>/dev/null || echo 'не создались (нормально)')"

ollama serve &
OLLAMA_PID=$!

echo "⏳ Ждём запуска сервера..."
sleep 5

# Создаём модель (теперь сервер уже работает)
echo "🔄 Создание модели milly в Ollama..."
ollama create milly -f "$MODELFILE"

echo ""
echo "✅ Модель создана!"
echo "🔗 API: http://localhost:11434/v1/chat/completions"
echo "🔗 Модель: milly"
echo ""
echo "Нажми Ctrl+C для остановки"

wait $OLLAMA_PID
