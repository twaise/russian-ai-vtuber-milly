#!/bin/bash
# ====================================
# vLLM LLM Server — Gemma 12B + Milly LoRA
# ====================================
# Оптимизации VRAM (убираем лишнее):
#   1. enforce-eager                → убирает CUDA graph capture → экономит 1-2 ГБ
#   2. gpu-memory-utilization 0.40  → ~9.6 ГБ для весов+KV кэша
#   3. max-model-len 512            → small KV cache
#   4. max-num-seqs 1               → 1 пользователь → экономит ~1-2 ГБ буферов
# Ускорения (без доп. памяти):
#   5. enable-prefix-caching        → кэш system prompt → +30-40% TTFT
#   6. attention-backend flashinfer → быстрее per-token decode на RTX 30xx
#
# Запуск: bash llm_server_gemma_fast.sh

source ~/vllm_env/bin/activate

LORA_PATH="/mnt/c/Users/Админ/PycharmProjects/alya_vtuber/gemma_milly_lora/lora_adapters"

echo "🚀 Запуск vLLM (Gemma 12B + Milly LoRA)"
echo "📦 Модель: unsloth/gemma-3-12b-it-bnb-4bit + LoRA Q4"
echo "⚡ enforce-eager + Prefix Caching + FlashInfer + single-user"
echo "🔗 LoRA: $LORA_PATH"
echo "🌐 Порт: 8001"
echo ""

python -m vllm.entrypoints.openai.api_server \
    --model unsloth/gemma-3-12b-it-bnb-4bit \
    --quantization bitsandbytes \
    --load-format bitsandbytes \
    --enable-lora \
    --lora-modules milly="$LORA_PATH" \
    --max-lora-rank 32 \
    --served-model-name milly \
    --enforce-eager \
    --gpu-memory-utilization 0.45 \
    --max-model-len 1024 \
    --max-num-seqs 1 \
    --enable-prefix-caching \
    --limit-mm-per-prompt '{"image": 0}' \
    --port 8001 \
    --dtype auto
