#!/bin/bash
# ====================================
# vLLM LLM Server — Gemma 12B GPTQ + Milly LoRA
# ====================================
# GPTQ + Marlin + CUDA Graphs = 70-80 tok/s
# LoRA overhead: ~0.2 ГБ VRAM (rank 32)
#
# Запуск: bash llm_server_gptq.sh

source ~/vllm_env/bin/activate

MODEL="ISTA-DASLab/gemma-3-12b-it-GPTQ-4b-128g"
LORA_PATH="/mnt/c/Users/Админ/PycharmProjects/alya_vtuber/milly_lora_gptq/lora_adapters"

echo "🚀 Запуск vLLM (Gemma 12B GPTQ + Milly LoRA)"
echo "📦 Модель: $MODEL"
echo "⚡ Marlin kernel + CUDA Graphs + LoRA"
echo "🔗 LoRA: $LORA_PATH"
echo "🌐 Порт: 8001"
echo ""

python -m vllm.entrypoints.openai.api_server \
    --model "$MODEL" \
    --quantization compressed-tensors \
    --enable-lora \
    --lora-modules milly="$LORA_PATH" \
    --max-lora-rank 32 \
    --served-model-name milly \
    --gpu-memory-utilization 0.60 \
    --max-model-len 1024 \
    --max-num-seqs 1 \
    --enable-prefix-caching \
    --limit-mm-per-prompt '{"image": 0}' \
    --port 8001 \
    --dtype auto
