import json
import os
from pathlib import Path
from typing import Dict, List

import lightgbm as lgb
import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


ARTIFACT_DIR = Path(os.environ.get("MODEL_ARTIFACT_DIR", "/opt/ml-benchmark/artifacts"))
MODEL_PATH = ARTIFACT_DIR / "model.txt"
META_PATH = ARTIFACT_DIR / "model_meta.json"
METRICS_PATH = ARTIFACT_DIR / "benchmark_result.json"
SAMPLE_PATH = ARTIFACT_DIR / "sample_request.json"

if not MODEL_PATH.exists():
    raise FileNotFoundError(f"Missing LightGBM model at {MODEL_PATH}")
if not META_PATH.exists():
    raise FileNotFoundError(f"Missing model metadata at {META_PATH}")

with META_PATH.open("r", encoding="utf-8") as handle:
    MODEL_META = json.load(handle)

with METRICS_PATH.open("r", encoding="utf-8") as handle:
    BENCHMARK_METRICS = json.load(handle)

with SAMPLE_PATH.open("r", encoding="utf-8") as handle:
    SAMPLE_PAYLOAD = json.load(handle)

FEATURE_NAMES = MODEL_META["feature_names"]
THRESHOLD = float(MODEL_META.get("threshold", 0.5))
MODEL = lgb.Booster(model_file=str(MODEL_PATH))

app = FastAPI(title="CPU Fraud Detection Benchmark API", version="1.0.0")


class PredictionRequest(BaseModel):
    instances: List[Dict[str, float]]


@app.get("/")
def root():
    return {
        "service": "cpu-fraud-benchmark-api",
        "deployment_mode": "cpu",
        "routes": ["/health", "/metrics", "/example", "/predict"],
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_loaded": True,
        "feature_count": len(FEATURE_NAMES),
    }


@app.get("/metrics")
def metrics():
    return BENCHMARK_METRICS


@app.get("/example")
def example():
    return SAMPLE_PAYLOAD


@app.post("/predict")
def predict(request: PredictionRequest):
    if not request.instances:
        raise HTTPException(status_code=400, detail="Request must contain at least one instance.")

    frame = pd.DataFrame(request.instances)
    missing = [feature for feature in FEATURE_NAMES if feature not in frame.columns]

    if missing:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Missing required features for prediction.",
                "missing_features": missing,
            },
        )

    ordered = frame[FEATURE_NAMES].astype(float)
    probabilities = MODEL.predict(ordered)
    predictions = (probabilities >= THRESHOLD).astype(int)

    return {
        "count": len(predictions),
        "threshold": THRESHOLD,
        "predictions": [
            {"label": int(label), "probability": float(probability)}
            for label, probability in zip(predictions, probabilities)
        ],
    }
