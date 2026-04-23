#!/bin/bash
set -euo pipefail
exec > >(tee /var/log/user-data.log | logger -t user-data -s 2>/dev/console) 2>&1

DEPLOYMENT_MODE="${deployment_mode}"

echo "Starting user_data setup for deployment mode: $${DEPLOYMENT_MODE}"

if [ "$${DEPLOYMENT_MODE}" = "cpu" ]; then
  export DEBIAN_FRONTEND=noninteractive

  apt-get update -y
  apt-get install -y python3-pip python3-venv unzip libgomp1

  mkdir -p /opt/ml-benchmark/data /opt/ml-benchmark/artifacts

  cat > /opt/ml-benchmark/benchmark.py <<'PY'
${benchmark_py}
PY

  cat > /opt/ml-benchmark/app.py <<'PY'
${app_py}
PY

  python3 -m venv /opt/ml-benchmark/.venv
  /opt/ml-benchmark/.venv/bin/pip install --upgrade pip
  /opt/ml-benchmark/.venv/bin/pip install --no-cache-dir lightgbm scikit-learn pandas numpy fastapi "uvicorn[standard]" kagglehub

  export KAGGLE_API_TOKEN="${kaggle_api_token}"

  if [ -z "$${KAGGLE_API_TOKEN}" ]; then
    echo "KAGGLE_API_TOKEN is empty. CPU bootstrap cannot continue."
    exit 1
  fi

  /opt/ml-benchmark/.venv/bin/python - <<PY
import kagglehub

dataset_path = kagglehub.dataset_download(
    "${kaggle_dataset}",
    output_dir="/opt/ml-benchmark/data",
    force_download=True,
)
with open("/tmp/kaggle_dataset_path", "w", encoding="utf-8") as handle:
    handle.write(dataset_path)
PY

  DATASET_PATH="$(tr -d '\r' < /tmp/kaggle_dataset_path)"

  if [ -d "$${DATASET_PATH}" ]; then
    CSV_PATH="$${DATASET_PATH}/${kaggle_dataset_file}"
  else
    CSV_PATH="$${DATASET_PATH}"
  fi

  if [ ! -f "$${CSV_PATH}" ]; then
    echo "Expected dataset file not found at $${CSV_PATH}"
    find /opt/ml-benchmark/data -maxdepth 4 -type f | sort
    exit 1
  fi

  /opt/ml-benchmark/.venv/bin/python /opt/ml-benchmark/benchmark.py \
    --input-csv "$${CSV_PATH}" \
    --output-dir /opt/ml-benchmark/artifacts

  unset KAGGLE_API_TOKEN

  cat > /etc/systemd/system/ml-benchmark-api.service <<'SERVICE'
[Unit]
Description=CPU ML Benchmark API
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=/opt/ml-benchmark
Environment=MODEL_ARTIFACT_DIR=/opt/ml-benchmark/artifacts
ExecStart=/opt/ml-benchmark/.venv/bin/python -m uvicorn app:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
SERVICE

  systemctl daemon-reload
  systemctl enable --now ml-benchmark-api.service

  echo "CPU benchmark API started on port 8000"
else
  systemctl enable docker
  systemctl start docker

  docker pull vllm/vllm-openai:latest

  export HF_TOKEN="${hf_token}"
  MODEL="${model_id}"

  docker run -d --name vllm \
    --runtime nvidia --gpus all \
    --restart unless-stopped \
    -e HF_TOKEN="$${HF_TOKEN}" \
    -v /opt/huggingface:/root/.cache/huggingface \
    -p 8000:8000 \
    --ipc=host \
    vllm/vllm-openai:latest \
    --model "$${MODEL}" \
    --max-model-len 2048 \
    --gpu-memory-utilization 0.90 \
    --host 0.0.0.0

  echo "vLLM container started with model $${MODEL}"
fi
