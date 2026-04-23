import argparse
import json
import time
from pathlib import Path

import lightgbm as lgb
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train a CPU fraud-detection benchmark with LightGBM.")
    parser.add_argument("--input-csv", required=True, help="Path to the Kaggle CSV file.")
    parser.add_argument("--output-dir", required=True, help="Directory where artifacts and metrics are written.")
    parser.add_argument("--target-column", default="Class", help="Target label column.")
    parser.add_argument("--random-state", type=int, default=42, help="Random seed for reproducibility.")
    parser.add_argument("--n-jobs", type=int, default=-1, help="Parallel workers used by LightGBM.")
    return parser.parse_args()


def ensure_output_dir(path: str) -> Path:
    output_dir = Path(path)
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def load_frame(csv_path: str) -> pd.DataFrame:
    start = time.perf_counter()
    frame = pd.read_csv(csv_path)
    load_seconds = time.perf_counter() - start
    print(f"Loaded {len(frame):,} rows from {csv_path} in {load_seconds:.2f}s")
    frame.attrs["load_seconds"] = load_seconds
    return frame


def split_dataset(frame: pd.DataFrame, target_column: str, random_state: int):
    X = frame.drop(columns=[target_column])
    y = frame[target_column]

    X_train_full, X_test, y_train_full, y_test = train_test_split(
        X,
        y,
        test_size=0.20,
        stratify=y,
        random_state=random_state,
    )
    X_train, X_valid, y_train, y_valid = train_test_split(
        X_train_full,
        y_train_full,
        test_size=0.20,
        stratify=y_train_full,
        random_state=random_state,
    )
    return X_train, X_valid, X_test, y_train, y_valid, y_test


def train_model(X_train, y_train, X_valid, y_valid, random_state: int, n_jobs: int):
    positives = int(y_train.sum())
    negatives = int(len(y_train) - positives)
    scale_pos_weight = negatives / max(positives, 1)

    model = lgb.LGBMClassifier(
        objective="binary",
        n_estimators=1500,
        learning_rate=0.05,
        num_leaves=63,
        subsample=0.8,
        colsample_bytree=0.8,
        scale_pos_weight=scale_pos_weight,
        n_jobs=n_jobs,
        random_state=random_state,
    )

    start = time.perf_counter()
    model.fit(
        X_train,
        y_train,
        eval_set=[(X_valid, y_valid)],
        eval_metric="auc",
        callbacks=[
            lgb.early_stopping(stopping_rounds=50, verbose=False),
        ],
    )
    train_seconds = time.perf_counter() - start
    best_iteration = model.best_iteration_ or model.n_estimators
    print(f"Training finished in {train_seconds:.2f}s with best_iteration={best_iteration}")
    return model, train_seconds, best_iteration


def evaluate_model(model, X_test, y_test):
    probabilities = model.predict_proba(X_test)[:, 1]
    predictions = (probabilities >= 0.5).astype(int)

    metrics = {
        "auc_roc": float(roc_auc_score(y_test, probabilities)),
        "accuracy": float(accuracy_score(y_test, predictions)),
        "f1_score": float(f1_score(y_test, predictions, zero_division=0)),
        "precision": float(precision_score(y_test, predictions, zero_division=0)),
        "recall": float(recall_score(y_test, predictions, zero_division=0)),
    }
    return metrics, probabilities


def measure_inference(model, X_test):
    batch = X_test.head(min(1000, len(X_test))).copy()
    if batch.empty:
        raise ValueError("The test split is empty; cannot measure inference.")

    single = batch.iloc[[0]]
    single_repeats = 200
    start = time.perf_counter()
    for _ in range(single_repeats):
        model.predict_proba(single)
    single_latency_ms = (time.perf_counter() - start) * 1000 / single_repeats

    batch_repeats = 20
    start = time.perf_counter()
    for _ in range(batch_repeats):
        model.predict_proba(batch)
    throughput = (len(batch) * batch_repeats) / max(time.perf_counter() - start, 1e-9)

    return {
        "single_row_latency_ms": float(single_latency_ms),
        "throughput_rows_per_sec": float(throughput),
        "throughput_batch_size": int(len(batch)),
    }, batch.iloc[[0]].to_dict(orient="records")[0]


def write_json(path: Path, payload):
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def main():
    args = parse_args()
    output_dir = ensure_output_dir(args.output_dir)

    frame = load_frame(args.input_csv)
    load_seconds = float(frame.attrs["load_seconds"])

    X_train, X_valid, X_test, y_train, y_valid, y_test = split_dataset(
        frame,
        args.target_column,
        args.random_state,
    )

    model, train_seconds, best_iteration = train_model(
        X_train,
        y_train,
        X_valid,
        y_valid,
        args.random_state,
        args.n_jobs,
    )

    eval_metrics, probabilities = evaluate_model(model, X_test, y_test)
    inference_metrics, sample_instance = measure_inference(model, X_test)

    feature_names = list(X_train.columns)
    positive_rate = float(frame[args.target_column].mean())
    artifact_metrics = {
        "dataset": {
            "input_csv": str(Path(args.input_csv).resolve()),
            "rows": int(len(frame)),
            "feature_count": int(len(feature_names)),
            "target_column": args.target_column,
            "positive_class_rate": positive_rate,
        },
        "splits": {
            "train_rows": int(len(X_train)),
            "validation_rows": int(len(X_valid)),
            "test_rows": int(len(X_test)),
        },
        "training": {
            "data_load_seconds": load_seconds,
            "train_seconds": float(train_seconds),
            "best_iteration": int(best_iteration),
        },
        "evaluation": eval_metrics,
        "inference": inference_metrics,
    }

    model.booster_.save_model(str(output_dir / "model.txt"))

    metadata = {
        "feature_names": feature_names,
        "threshold": 0.5,
        "target_column": args.target_column,
        "positive_class_rate": positive_rate,
        "example_probability": float(probabilities[0]),
    }

    sample_payload = {"instances": [{name: float(value) for name, value in sample_instance.items()}]}

    write_json(output_dir / "benchmark_result.json", artifact_metrics)
    write_json(output_dir / "model_meta.json", metadata)
    write_json(output_dir / "sample_request.json", sample_payload)

    print(json.dumps(artifact_metrics, indent=2))


if __name__ == "__main__":
    main()
