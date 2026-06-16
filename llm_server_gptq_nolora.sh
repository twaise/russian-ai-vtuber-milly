#!/bin/bash
# ====================================
# 🚀 vLLM LLM Server — Gemma 12B GPTQ (ОПТИМИЗИРОВАННЫЙ)
# ====================================
# ПРИОРИТЕТ: Контекст → VRAM ≤12 ГБ → Скорость
#
# ВСЕ ОПТИМИЗАЦИИ (проверено для RTX 3090 / Ampere):
#   ✅ БЕЗ enforce-eager  → CUDA Graphs ON (+30% скорость)
#   ✅ enable-prefix-caching → Кэш system prompt (быстрый повторный TTFT)  
#   ✅ enable-chunked-prefill → Лучше ITL (меньше задержка между токенами)
#   ✅ gpu-memory-utilization 0.50 → ~12 ГБ VRAM (модель 7ГБ + KV кеш 5ГБ)
#   ✅ max-model-len 4096 → Большой контекст для диалогов
#   ✅ max-num-seqs 1 → 1 запрос = минимум overhead
#
# НЕ ПОДХОДИТ для RTX 3090:
#   ❌ --kv-cache-dtype fp8  → Нужен Hopper/Ada (sm89+), Ampere не поддерживает
#   ❌ --num-scheduler-steps → Не поддерживается этой версией vLLM
#   ❌ gptq_marlin квантизация → Модель в формате compressed-tensors
#   ❌ --cpu-offload-gb → 35x медленнее, не стоит
#
# VRAM: ~11-12 ГБ | Контекст: 4096 токенов
# Запуск: bash llm_server_gptq_nolora.sh

source ~/vllm_env/bin/activate

MODEL="ISTA-DASLab/gemma-3-12b-it-GPTQ-4b-128g"

echo "🚀 Запуск vLLM (Gemma 12B GPTQ — ОПТИМИЗИРОВАННЫЙ)"
echo "📦 Модель: $MODEL"
echo "⚡ CUDA Graphs + Prefix Cache + Chunked Prefill"
echo "📐 Контекст: 4096 токенов | VRAM ≤12 ГБ"
echo "🌐 Порт: 8001"
echo ""

python -m vllm.entrypoints.openai.api_server \
    --model "$MODEL" \
    --quantization compressed-tensors \
    --served-model-name gemma-base \
    --gpu-memory-utilization 0.50 \
    --max-model-len 4096 \
    --max-num-seqs 1 \
    --enable-prefix-caching \
    --enable-chunked-prefill \
    --limit-mm-per-prompt '{"image": 0}' \
    --port 8001 \
    --dtype auto
