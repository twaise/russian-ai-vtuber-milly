#!/bin/bash
# ====================================
# vLLM — Gemma 12B + Milly LoRA (OPTIMIZED)
# ====================================
# Базируется на llm_server_gemma_fast.sh (работал 37.6 tok/s)
# Изменения:
#   - max-lora-rank 32 (LoRA trainr с rank=32, use_rslora=true)
#   - gpu-memory-utilization 0.38 (целимся ≤10 ГБ, чтобы с TTS влезть в 16 ГБ)
#   - prefix-caching (кэш system prompt)
#
# НЕ используем (несовместимо с RTX 3090 / Gemma3):
#   - kv-cache-dtype fp8 (нет FP8 на Ampere SM 8.6)
#   - speculative decoding (vocab mismatch из-за unsloth merge)
#   - CUDA graphs (enforce-eager для стабильности WSL + Gemma3)
#
# VRAM бюджет: TTS ~6 ГБ + LLM ~9-10 ГБ = ~15-16 ГБ / 24 ГБ
#
# Запуск: bash llm_server_gemma_optimized.sh

source ~/vllm_env/bin/activate

LORA_PATH="/mnt/c/Users/Админ/PycharmProjects/alya_vtuber/gemma_milly_lora/lora_adapters"

echo "🚀 vLLM — Gemma 12B + Milly LoRA (OPTIMIZED)"
echo "📦 Base: unsloth/gemma-3-12b-it-bnb-4bit"
echo "🎭 LoRA: $LORA_PATH (rank=32, rslora)"
echo "⚡ Prefix Cache + enforce-eager"
echo "💾 Целевой VRAM: ≤10 ГБ (gpu-mem-util=0.38)"
echo "🌐 Порт: 8001 | Имя модели: milly"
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
    --gpu-memory-utilization 0.38 \
    --max-model-len 1024 \
    --max-num-seqs 1 \
    --enable-prefix-caching \
    --limit-mm-per-prompt '{"image": 0}' \
    --port 8001 \
    --dtype auto
