#!/bin/bash
# KOOS — Raspberry Pi 5 setup script
# Run as: bash scripts/setup_rpi.sh

set -e

echo "=== KOOS Setup: Raspberry Pi 5 ==="

# --- System dependencies ---
echo "[1/5] Installing system packages..."
sudo apt-get update -qq
sudo apt-get install -y \
    python3-pip \
    python3-venv \
    libcamera-apps \
    libcap-dev \
    libatlas-base-dev \
    libjpeg-dev \
    libopenblas-dev \
    ffmpeg \
    git \
    python3-picamera2

# --- Python venv ---
echo "[2/5] Creating virtual environment..."
python3 -m venv venv
source venv/bin/activate

# --- pip upgrade ---
pip install --upgrade pip wheel

# --- tflite-runtime (ARM build for RPi) ---
echo "[3/5] Installing tflite-runtime for RPi..."
pip install tflite-runtime

# --- OpenCV (headless for RPi, no GUI deps) ---
echo "[4/5] Installing OpenCV headless..."
pip install opencv-python-headless numpy Pillow supabase python-dotenv

# --- Download MoveNet Lightning model ---
echo "[5/5] Downloading MoveNet Lightning model..."
mkdir -p models
MODEL_URL="https://tfhub.dev/google/lite-model/movenet/singlepose/lightning/tflite/float16/4?lite-format=tflite"
MODEL_PATH="models/movenet_lightning.tflite"

if [ ! -f "$MODEL_PATH" ]; then
    wget -q -O "$MODEL_PATH" "$MODEL_URL"
    echo "    Model saved to $MODEL_PATH"
else
    echo "    Model already exists, skipping."
fi

echo ""
echo "=== Setup complete ==="
echo "Activate venv: source venv/bin/activate"
echo "Run day 1 test: python dag1_test.py"
