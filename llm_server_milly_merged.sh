#!/bin/bash
# ====================================
# vLLM — Gemma 12B + Milly (MERGED, без LoRA)
# ====================================
# Модель: gemma_milly_merged (bf16 веса + bnb 4-bit при загрузке)
# LoRA не нужен — уже смержен в базу
# Скорость: ~15-25 tok/s (vLLM в 3-5x быстрее transformers)
#
# Запуск: bash llm_server_milly_merged.sh

source ~/vllm_env/bin/activate

MERGED_PATH="/mnt/c/Users/Админ/PycharmProjects/alya_vtuber/gemma_milly_merged"

echo "🚀 vLLM — Gemma 12B Milly MERGED"
echo "📦 Модель: $MERGED_PATH"
echo "⚡ enforce-eager + Prefix Caching + max-num-seqs=1"
echo "🌐 Порт: 8001 | Имя модели: milly"
echo ""

python -m vllm.entrypoints.openai.api_server \
    --model "$MERGED_PATH" \
    --served-model-name milly \
    --quantization bitsandbytes \
    --load-format bitsandbytes \
    --enforce-eager \
    --gpu-memory-utilization 0.40 \
    --max-model-len 1024 \
    --max-num-seqs 1 \
    --enable-prefix-caching \
    --limit-mm-per-prompt '{"image": 0}' \
    --port 8001 \
    --dtype auto
