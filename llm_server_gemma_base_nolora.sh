#!/bin/bash
# ====================================
# vLLM LLM Server — Gemma 12B БАЗОВАЯ (БЕЗ LoRA!)
# ====================================
# Чистая Gemma 12B-it без адаптеров
# Контекст 2048 для длинных диалогов (5 пар)
# Запуск: bash llm_server_gemma_base_nolora.sh

source ~/vllm_env/bin/activate

echo "🚀 Запуск vLLM (Gemma 12B — БАЗОВАЯ, БЕЗ LoRA)"
echo "📦 Модель: unsloth/gemma-3-12b-it-bnb-4bit"
echo "⚡ enforce-eager + Prefix Caching + single-user"
echo "📐 Контекст: 2048 токенов"
echo "🌐 Порт: 8001"
echo ""

python -m vllm.entrypoints.openai.api_server \
    --model unsloth/gemma-3-12b-it-bnb-4bit \
    --quantization bitsandbytes \
    --load-format bitsandbytes \
    --served-model-name gemma-base \
    --enforce-eager \
    --gpu-memory-utilization 0.50 \
    --max-model-len 2048 \
    --max-num-seqs 1 \
    --enable-prefix-caching \
    --limit-mm-per-prompt '{"image": 0}' \
    --port 8001 \
    --dtype auto
