"""Train the Volve multi-output production model during the Docker build."""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.pipeline import Pipeline


ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "Volve production data.xlsx"
OUTPUT_PATH = ROOT / "production_model.joblib"
FEATURES = [
    "DATEPRD",
    "NPD_WELL_BORE_CODE",
    "ON_STREAM_HRS",
    "AVG_DOWNHOLE_PRESSURE",
    "AVG_DOWNHOLE_TEMPERATURE",
    "AVG_DP_TUBING",
    "AVG_ANNULUS_PRESS",
    "AVG_CHOKE_SIZE_P",
    "AVG_WHP_P",
    "AVG_WHT_P",
    "DP_CHOKE_SIZE",
]
TARGETS = ["BORE_OIL_VOL", "BORE_GAS_VOL", "BORE_WAT_VOL"]


def train_model(output_path: Path = OUTPUT_PATH) -> dict:
    if not DATA_PATH.is_file():
        raise FileNotFoundError(f"Required Volve data workbook is missing: {DATA_PATH}")

    data = pd.read_excel(DATA_PATH, sheet_name=0)
    required = set(FEATURES + TARGETS)
    missing = sorted(required - set(data.columns))
    if missing:
        raise ValueError(f"Volve workbook is missing required columns: {', '.join(missing)}")

    data = data[FEATURES + TARGETS].copy()
    data["DATEPRD"] = pd.to_datetime(data["DATEPRD"], errors="coerce")
    # Match the notebook's datetime-to-numeric representation (nanoseconds).
    data["DATEPRD"] = data["DATEPRD"].astype("int64").where(data["DATEPRD"].notna(), np.nan)
    data[FEATURES] = data[FEATURES].apply(pd.to_numeric, errors="coerce")
    data[TARGETS] = data[TARGETS].apply(pd.to_numeric, errors="coerce")
    observed = data.dropna(subset=TARGETS).sort_values("DATEPRD").reset_index(drop=True)
    if len(observed) < 100:
        raise ValueError(f"Only {len(observed)} complete target rows are available; refusing to train.")

    # A chronological holdout better reflects future dates than random row mixing.
    split = max(1, min(len(observed) - 1, int(len(observed) * 0.8)))
    train, holdout = observed.iloc[:split], observed.iloc[split:]
    pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("model", RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=1)),
    ])
    pipeline.fit(train[FEATURES], train[TARGETS])
    predictions = pipeline.predict(holdout[FEATURES])

    # Refit on all observed production rows after recording the temporal holdout.
    final_pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("model", RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=1)),
    ])
    final_pipeline.fit(observed[FEATURES], observed[TARGETS])
    medians = observed[FEATURES].median().to_dict()
    well_codes = sorted(int(code) for code in observed["NPD_WELL_BORE_CODE"].dropna().unique())
    well_date_ranges = {}
    for code, well_rows in observed.groupby("NPD_WELL_BORE_CODE"):
        well_date_ranges[str(int(code))] = {
            "min": str(pd.to_datetime(well_rows["DATEPRD"].min()).date()),
            "max": str(pd.to_datetime(well_rows["DATEPRD"].max()).date()),
            "rows": int(len(well_rows)),
        }
    feature_ranges = {
        feature: {
            "min": float(observed[feature].min()),
            "max": float(observed[feature].max()),
        }
        for feature in FEATURES if feature not in {"DATEPRD", "NPD_WELL_BORE_CODE"}
        and observed[feature].notna().any()
    }
    metrics = {
        target: {
            "mae": round(float(mean_absolute_error(holdout[target], predictions[:, idx])), 4),
            "r2": round(float(r2_score(holdout[target], predictions[:, idx])), 4),
        }
        for idx, target in enumerate(TARGETS)
    }
    artifact = {
        "pipeline": final_pipeline,
        "features": FEATURES,
        "targets": TARGETS,
        "metrics": metrics,
        "medians": {key: float(value) for key, value in medians.items()},
        "well_codes": well_codes,
        "well_date_ranges": well_date_ranges,
        "feature_ranges": feature_ranges,
        "rows_used": int(len(observed)),
        "holdout_rows": int(len(holdout)),
        "date_min": str(pd.to_datetime(observed["DATEPRD"].min()).date()),
        "date_max": str(pd.to_datetime(observed["DATEPRD"].max()).date()),
        "validation": "chronological final 20% of records; targets observed only",
    }
    joblib.dump(artifact, output_path, compress=3)
    print(json.dumps({key: value for key, value in artifact.items() if key not in {"pipeline", "medians"}}, indent=2))
    print(f"Saved trained production model to {output_path}")
    return artifact


def main() -> None:
    train_model()


if __name__ == "__main__":
    main()

