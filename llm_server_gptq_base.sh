#!/bin/bash
# ====================================
# vLLM LLM Server — Gemma 12B GPTQ (базовая, без LoRA)
# ====================================
# Для тестирования скорости GPTQ + Marlin без LoRA
# Запуск: bash llm_server_gptq_base.sh

source ~/vllm_env/bin/activate

MODEL="ISTA-DASLab/gemma-3-12b-it-GPTQ-4b-128g"

echo "🚀 Запуск vLLM (Gemma 12B GPTQ — базовая, БЕЗ LoRA)"
echo "📦 Модель: $MODEL"
echo "⚡ compressed-tensors + Marlin kernel"
echo "🌐 Порт: 8001"
echo ""

python -m vllm.entrypoints.openai.api_server \
    --model "$MODEL" \
    --quantization compressed-tensors \
    --served-model-name milly \
    --enforce-eager \
    --gpu-memory-utilization 0.45 \
    --max-model-len 1024 \
    --max-num-seqs 1 \
    --enable-prefix-caching \
    --limit-mm-per-prompt '{"image": 0}' \
    --port 8001 \
    --dtype auto
