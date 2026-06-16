#!/bin/bash
# ====================================
# vLLM LLM Server — Gemma 12B + Milly LoRA (БАЗОВЫЙ — для сравнения)
# ====================================
# Без оптимизаций — --enforce-eager, стандартные настройки
# Запуск: bash llm_server_gemma_base.sh

source ~/vllm_env/bin/activate

LORA_PATH="/mnt/c/Users/Админ/PycharmProjects/alya_vtuber/gemma_milly_lora/lora_adapters"

echo "🚀 Запуск vLLM (Gemma 12B + Milly LoRA) — БАЗОВЫЙ"
echo "📦 Модель: unsloth/gemma-3-12b-it-bnb-4bit + LoRA Q4"
echo "⚠️  enforce-eager (без torch.compile)"
echo "🔗 LoRA: $LORA_PATH"
echo "🌐 Порт: 8001"
echo ""

python -m vllm.entrypoints.openai.api_server \
    --model unsloth/gemma-3-12b-it-bnb-4bit \
    --quantization bitsandbytes \
    --load-format bitsandbytes \
    --enable-lora \
    --lora-modules milly="$LORA_PATH" \
    --max-lora-rank 16 \
    --gpu-memory-utilization 0.45 \
    --max-model-len 2048 \
    --limit-mm-per-prompt '{"image": 0}' \
    --enforce-eager \
    --port 8001 \
    --dtype auto
