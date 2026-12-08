"""Inference support for the Volve oil, gas, and water production model."""
from __future__ import annotations

import os
import threading
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from logger import setup_logger
from train_production_model import train_model

logger = setup_logger(__name__)
ROOT = Path(__file__).resolve().parent
ARTIFACT_PATH = Path(os.getenv("PRODUCTION_MODEL_PATH", str(ROOT / "production_model.joblib")))
_lock = threading.Lock()
_ready = threading.Event()
_artifact: dict | None = None
_load_error: str | None = None


def load_production_model() -> None:
    global _artifact, _load_error
    with _lock:
        try:
            logger.info("Loading Volve production model from %s", ARTIFACT_PATH)
            if not ARTIFACT_PATH.is_file():
                logger.info("Production model artifact is missing; training from the bundled Volve workbook")
                train_model(ARTIFACT_PATH)
            loaded = joblib.load(ARTIFACT_PATH)
            if not isinstance(loaded, dict) or not loaded.get("pipeline"):
                raise ValueError("Production model artifact has an invalid format")
            _artifact = loaded
            _load_error = None
            _ready.set()
            logger.info("Volve production model ready (%s training rows)", loaded.get("rows_used"))
        except Exception as exc:
            _artifact = None
            _load_error = type(exc).__name__
            _ready.clear()
            logger.exception("Could not load Volve production model")


def get_status() -> dict:
    artifact = _artifact
    if artifact is None:
        return {"status": "error" if _load_error else "loading", "message": _load_error}
    return {
        "status": "ready",
        "features": artifact["features"],
        "targets": artifact["targets"],
        "well_codes": artifact["well_codes"],
        "well_date_ranges": artifact.get("well_date_ranges", {}),
        "feature_ranges": artifact.get("feature_ranges", {}),
        "medians": artifact["medians"],
        "rows_used": artifact["rows_used"],
        "holdout_rows": artifact["holdout_rows"],
        "date_min": artifact["date_min"],
        "date_max": artifact["date_max"],
        "validation": artifact["validation"],
        "metrics": artifact["metrics"],
    }


def predict_production(values: dict) -> dict:
    if not _ready.is_set() or _artifact is None:
        raise RuntimeError("The production model is still loading or unavailable")
    well_range = _artifact.get("well_date_ranges", {}).get(str(values["well_code"]))
    date_min = well_range["min"] if well_range else _artifact["date_min"]
    date_max = well_range["max"] if well_range else _artifact["date_max"]
    if not date.fromisoformat(date_min) <= values["date"] <= date.fromisoformat(date_max):
        raise ValueError(f"For well {values['well_code']}, choose a date from {date_min} to {date_max}; the model has no observed records outside that period.")

    row = dict(values)
    row["DATEPRD"] = int(np.datetime64(values["date"], "ns").astype("int64"))
    row["NPD_WELL_BORE_CODE"] = values["well_code"]
    row.pop("date")
    row.pop("well_code")
    features = _artifact["features"]
    matrix = pd.DataFrame([[row.get(name) for name in features]], columns=features, dtype=float)
    prediction = _artifact["pipeline"].predict(matrix)[0]
    return {target: max(0.0, float(value)) for target, value in zip(_artifact["targets"], prediction)}

