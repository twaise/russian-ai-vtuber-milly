#!/bin/bash
# ====================================
# vLLM LLM Server — Milly v2 (LoRA r=16)
# ====================================
source ~/vllm_env/bin/activate

LORA_PATH="/mnt/c/Users/Админ/PycharmProjects/alya_vtuber/milly_lora_v2/lora_adapters"

echo "🚀 Запуск vLLM LLM сервера (Milly v2)..."
echo "📦 Модель: Qwen/Qwen3-8B-AWQ + LoRA v2 (r=16)"
echo "🔗 LoRA: $LORA_PATH"
echo "🌐 Порт: 8001"
echo ""

python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen3-8B-AWQ \
    --enable-lora \
    --lora-modules milly="$LORA_PATH" \
    --max-lora-rank 16 \
    --gpu-memory-utilization 0.35 \
    --max-model-len 2048 \
    --kv-cache-dtype fp8 \
    --enforce-eager \
    --port 8001 \
    --dtype auto \
    --trust-remote-code
