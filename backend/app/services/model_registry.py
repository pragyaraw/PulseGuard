from __future__ import annotations

import pickle
from pathlib import Path

from app.ml.seasonality import SeasonalityBaseline

MODEL_DIR = Path(__file__).resolve().parents[3] / "data" / "processed"


def model_path(merchant_id: str) -> Path:
    return MODEL_DIR / f"{merchant_id}_seasonality_model.pkl"


def save_model(merchant_id: str, model: SeasonalityBaseline) -> None:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    with open(model_path(merchant_id), "wb") as f:
        pickle.dump(model, f)


def load_model(merchant_id: str) -> SeasonalityBaseline | None:
    path = model_path(merchant_id)
    if not path.exists():
        return None
    with open(path, "rb") as f:
        return pickle.load(f)


def delete_model(merchant_id: str) -> None:
    path = model_path(merchant_id)
    if path.exists():
        path.unlink()
