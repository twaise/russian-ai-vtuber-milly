#!/bin/bash
# ====================================
# vLLM — Gemma 12B Milly (Speculative Decoding)
# ====================================
# Draft model: google/gemma-3-1b-it  (~1-2 ГБ доп. VRAM)
# Speedup:     1.4-2.5x (ожидаем ~12-18 tok/s)
# VRAM total:  ~13-14 ГБ
#
# Запуск: bash llm_server_milly_spec.sh

source ~/vllm_env/bin/activate

MERGED_PATH="/mnt/c/Users/Админ/PycharmProjects/alya_vtuber/gemma_milly_merged"

echo "🚀 vLLM — Gemma 12B Milly + Speculative Decoding"
echo "📦 Основная: $MERGED_PATH"
echo "✏️  Draft:    google/gemma-3-1b-it (авто-скачает ~2 ГБ)"
echo "⚡ Ожидаем:  ~12-18 tok/s (было 7-8)"
echo "🌐 Порт: 8001"
echo ""

python -m vllm.entrypoints.openai.api_server \
    --model "$MERGED_PATH" \
    --served-model-name milly \
    --quantization bitsandbytes \
    --load-format bitsandbytes \
    --gpu-memory-utilization 0.40 \
    --max-model-len 1024 \
    --max-num-seqs 1 \
    --enable-prefix-caching \
    --speculative-config '{"model": "google/gemma-3-1b-it", "num_speculative_tokens": 5}' \
    --limit-mm-per-prompt '{"image": 0}' \
    --port 8001 \
    --dtype bfloat16
