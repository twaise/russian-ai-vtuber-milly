#!/bin/bash
# ====================================
# vLLM LLM Server — Gemma 12B GPTQ (МАКСИМАЛЬНАЯ СКОРОСТЬ)
# ====================================
# GPTQ модель: 7.87 ГБ — есть запас VRAM для CUDA graphs!
#
# Изменения vs gptq_base:
#   1. Убрали --enforce-eager → CUDA graphs включены → +30-50% decode speed
#   2. gpu-memory-utilization 0.60 → больше памяти для KV cache + CUDA graphs
#   3. Добавили --num-scheduler-steps 8 → batched scheduling
#
# Запуск: bash llm_server_gptq_fast.sh

source ~/vllm_env/bin/activate

MODEL="ISTA-DASLab/gemma-3-12b-it-GPTQ-4b-128g"

echo "🚀 Запуск vLLM (Gemma 12B GPTQ — МАКСИМАЛЬНАЯ СКОРОСТЬ)"
echo "📦 Модель: $MODEL"
echo "⚡ Marlin kernel + CUDA Graphs + Prefix Caching"
echo "🌐 Порт: 8001"
echo ""

python -m vllm.entrypoints.openai.api_server \
    --model "$MODEL" \
    --quantization compressed-tensors \
    --served-model-name milly \
    --gpu-memory-utilization 0.60 \
    --max-model-len 1024 \
    --max-num-seqs 1 \
    --enable-prefix-caching \
    --limit-mm-per-prompt '{"image": 0}' \
    --port 8001 \
    --dtype auto
