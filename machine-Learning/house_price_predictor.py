# -*- coding: utf-8 -*-
"""
House price training script.

Default behavior:
- Run full training pipeline without interactive input.
- Use --interactive to start CLI prediction after training.

Feature updates in this version:
- Include district/community from cleaned data.
- Derive numeric/binary features from full_address.
"""

import argparse
import json
import re
import sys
import warnings
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import joblib
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.preprocessing import StandardScaler


if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


try:
    from xgboost import XGBRegressor

    XGBOOST_AVAILABLE = True
except ImportError:
    XGBOOST_AVAILABLE = False
    print("Warning: xgboost is not installed. XGBoost model will be skipped.")

warnings.filterwarnings("ignore")
plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False


BASE_DIR = Path(__file__).parent
INPUT_CSV = BASE_DIR / "anjuke_data_cleaned.csv"
OUTPUT_DIR = BASE_DIR / "results"
OUTPUT_DIR.mkdir(exist_ok=True)
MODELS_DIR = BASE_DIR / "trained_models"
MODELS_DIR.mkdir(exist_ok=True)


COMMUNITY_TOP_N = 80
MODEL_KEEP_PER_TYPE = 20


def load_data(filepath: Path = INPUT_CSV) -> pd.DataFrame:
    if not filepath.exists():
        raise FileNotFoundError(f"Data file not found: {filepath}")

    df = pd.read_csv(filepath)
    print(f"Loaded rows: {len(df)}")
    return df


def _ensure_text_col(df: pd.DataFrame, col: str, default: str = "未知") -> None:
    if col not in df.columns:
        df[col] = default
    else:
        df[col] = df[col].fillna(default).astype(str).str.strip()
        df.loc[df[col] == "", col] = default


def _ensure_numeric_col(df: pd.DataFrame, col: str, default: float) -> None:
    if col not in df.columns:
        df[col] = default
        return

    df[col] = pd.to_numeric(df[col], errors="coerce")
    if df[col].notna().any():
        df[col] = df[col].fillna(df[col].median())
    else:
        df[col] = default


def preprocess_data(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    for c in ["unit_price", "area"]:
        if c not in df.columns:
            raise ValueError(f"Missing required column: {c}")

    df["unit_price"] = pd.to_numeric(df["unit_price"], errors="coerce")
    df["area"] = pd.to_numeric(df["area"], errors="coerce")
    df = df.dropna(subset=["unit_price", "area"])

    # Basic outlier filters
    df = df[(df["unit_price"] >= 3000) & (df["unit_price"] <= 120000)]
    df = df[(df["area"] >= 15) & (df["area"] <= 800)]

    _ensure_text_col(df, "direction", "未知")
    _ensure_text_col(df, "floor_level", "未知")
    _ensure_text_col(df, "district", "未知")
    _ensure_text_col(df, "community", "未知")
    _ensure_text_col(df, "full_address", "")

    for col, default in [
        ("total_floors", 30),
        ("floor_height", 0),
        ("rooms", 2),
        ("halls", 1),
        ("toilets", 1),
    ]:
        _ensure_numeric_col(df, col, default)

    if "build_year" not in df.columns:
        df["build_year"] = datetime.now().year - 10
    else:
        df["build_year"] = pd.to_numeric(df["build_year"], errors="coerce")
        valid = (df["build_year"] >= 1900) & (df["build_year"] <= datetime.now().year)
        df.loc[~valid, "build_year"] = np.nan
        if df["build_year"].notna().any():
            df["build_year"] = df["build_year"].fillna(int(df["build_year"].median()))
        else:
            df["build_year"] = datetime.now().year - 10

    current_year = datetime.now().year
    df["house_age"] = (current_year - df["build_year"]).clip(lower=0)

    print(f"Rows after preprocessing: {len(df)}")
    return df


def _build_address_features(series: pd.Series) -> pd.DataFrame:
    s = series.fillna("").astype(str)

    out = pd.DataFrame(index=s.index)
    out["addr_len"] = s.str.len()
    out["addr_digit_count"] = s.str.count(r"\d")
    out["addr_has_house_no"] = s.str.contains(r"\d+\s*号", regex=True).astype(int)
    out["addr_has_road"] = s.str.contains(r"路", regex=False).astype(int)
    out["addr_has_street"] = s.str.contains(r"街", regex=False).astype(int)
    out["addr_has_avenue"] = s.str.contains(r"道", regex=False).astype(int)
    out["addr_has_lane"] = s.str.contains(r"巷", regex=False).astype(int)
    out["addr_has_comma"] = s.str.contains(r"[,，]", regex=True).astype(int)

    return out


def _normalize_community(df: pd.DataFrame) -> pd.Series:
    community = df["community"].fillna("未知").astype(str).str.strip()
    community.loc[community == ""] = "未知"

    top_values = community.value_counts().head(COMMUNITY_TOP_N).index
    grouped = community.where(community.isin(top_values), "其他")
    return grouped


def prepare_features(df: pd.DataFrame):
    df = df.copy()

    # Numeric base features
    numeric_candidates = [
        "area",
        "total_floors",
        "floor_height",
        "rooms",
        "halls",
        "toilets",
        "house_age",
        "build_year",
    ]
    numeric_features = [c for c in numeric_candidates if c in df.columns]

    # Floor level ordered encoding
    floor_order = {"低层": 1, "中层": 2, "高层": 3, "未知": 2}
    df["floor_level_code"] = df["floor_level"].map(floor_order).fillna(2)

    # District and direction one-hot
    df = pd.get_dummies(df, columns=["direction"], prefix="dir")
    df = pd.get_dummies(df, columns=["district"], prefix="district")

    # Community grouped one-hot (avoid too high cardinality)
    df["community_group"] = _normalize_community(df)
    df = pd.get_dummies(df, columns=["community_group"], prefix="community")

    # Address-derived features from full_address
    addr_feats = _build_address_features(df["full_address"])
    for c in addr_feats.columns:
        df[c] = addr_feats[c]

    if "unit_price" not in df.columns:
        raise ValueError("Missing target column: unit_price")

    df = df.dropna(subset=["unit_price"])

    feature_cols = numeric_features + ["floor_level_code"]
    feature_cols += [c for c in df.columns if c.startswith("dir_")]
    feature_cols += [c for c in df.columns if c.startswith("district_")]
    feature_cols += [c for c in df.columns if c.startswith("community_")]
    feature_cols += [
        "addr_len",
        "addr_digit_count",
        "addr_has_house_no",
        "addr_has_road",
        "addr_has_street",
        "addr_has_avenue",
        "addr_has_lane",
        "addr_has_comma",
    ]

    feature_cols = [c for c in feature_cols if c in df.columns]

    X = df[feature_cols].fillna(0)
    y = pd.to_numeric(df["unit_price"], errors="coerce")

    print(f"\nFeature count: {len(feature_cols)}")
    print(f"Feature columns: {feature_cols}")

    return X, y, feature_cols


def train_and_evaluate_models(X: pd.DataFrame, y: pd.Series):
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    models = {
        "LinearRegression": LinearRegression(),
        "RandomForest": RandomForestRegressor(n_estimators=150, random_state=42, n_jobs=-1),
    }

    if XGBOOST_AVAILABLE:
        models["XGBoost"] = XGBRegressor(
            n_estimators=150,
            learning_rate=0.08,
            max_depth=6,
            random_state=42,
            n_jobs=-1,
        )

    results = {}
    trained_models = {}

    for name, model in models.items():
        print(f"\n{'=' * 50}")
        print(f"Training: {name}")
        print("=" * 50)

        if name == "LinearRegression":
            X_tr, X_te = X_train_scaled, X_test_scaled
        else:
            X_tr, X_te = X_train.values, X_test.values

        model.fit(X_tr, y_train)
        y_pred = model.predict(X_te)

        mse = mean_squared_error(y_test, y_pred)
        mae = mean_absolute_error(y_test, y_pred)
        rmse = np.sqrt(mse)
        r2 = r2_score(y_test, y_pred)

        cv = min(5, len(y_train))
        if cv >= 2:
            cv_scores = cross_val_score(model, X_tr, y_train, cv=cv, scoring="neg_mean_squared_error")
            cv_rmse = np.sqrt(-cv_scores)
            cv_rmse_mean = float(cv_rmse.mean())
            cv_rmse_std = float(cv_rmse.std())
        else:
            cv_rmse_mean = float("nan")
            cv_rmse_std = float("nan")

        results[name] = {
            "model": model,
            "mse": float(mse),
            "mae": float(mae),
            "rmse": float(rmse),
            "r2": float(r2),
            "cv_rmse_mean": cv_rmse_mean,
            "cv_rmse_std": cv_rmse_std,
            "y_pred": y_pred,
            "y_test": y_test,
            "scaler": scaler if name == "LinearRegression" else None,
        }
        trained_models[name] = model

        print(f"MSE:  {mse:,.0f}")
        print(f"MAE:  {mae:,.0f} 元/㎡")
        print(f"RMSE: {rmse:,.0f} 元/㎡")
        print(f"R2:   {r2:.4f}")
        if cv >= 2:
            print(f"CV RMSE: {cv_rmse_mean:,.0f} ± {cv_rmse_std:,.0f}")

    return results, trained_models


def find_best_model(results: dict):
    comparison = []
    for name, res in results.items():
        comparison.append({"model": name, "RMSE": res["rmse"], "MAE": res["mae"], "R2": res["r2"]})

    comp_df = pd.DataFrame(comparison).sort_values("RMSE")
    print(f"\n{'=' * 50}")
    print("Model comparison")
    print("=" * 50)
    print(comp_df.to_string(index=False))

    best_name = comp_df.iloc[0]["model"]
    print(f"\nBest model: {best_name}")
    return best_name, results[best_name]


def plot_predictions(results: dict, best_name: str):
    best_res = results[best_name]

    plt.figure(figsize=(10, 6))
    plt.scatter(best_res["y_test"], best_res["y_pred"], alpha=0.6, s=40)
    low = min(best_res["y_test"].min(), best_res["y_pred"].min())
    high = max(best_res["y_test"].max(), best_res["y_pred"].max())
    plt.plot([low, high], [low, high], "r--", lw=2, label="Ideal")
    plt.xlabel("Actual unit price (CNY/㎡)")
    plt.ylabel("Predicted unit price (CNY/㎡)")
    plt.title(f"{best_name} prediction vs actual\nR2 = {best_res['r2']:.4f}")
    plt.legend()
    plt.grid(True, alpha=0.3)

    filepath = OUTPUT_DIR / "prediction_scatter.png"
    plt.savefig(filepath, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved chart: {filepath}")


def plot_feature_importance(model, feature_cols):
    if not hasattr(model, "feature_importances_"):
        print("Current best model does not support feature importance.")
        return

    importance = pd.DataFrame({"feature": feature_cols, "importance": model.feature_importances_})
    importance = importance.sort_values("importance", ascending=False)

    top_n = min(20, len(importance))
    top_features = importance.head(top_n)

    plt.figure(figsize=(11, 8))
    plt.barh(range(len(top_features)), top_features["importance"].values)
    plt.yticks(range(len(top_features)), top_features["feature"].values)
    plt.xlabel("Importance")
    plt.title(f"Top {top_n} feature importances")
    plt.tight_layout()

    filepath = OUTPUT_DIR / "feature_importance.png"
    plt.savefig(filepath, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved chart: {filepath}")


def plot_data_exploration(df: pd.DataFrame):
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))

    axes[0, 0].hist(df["unit_price"], bins=30, edgecolor="black", alpha=0.7)
    axes[0, 0].set_xlabel("Unit price (CNY/㎡)")
    axes[0, 0].set_ylabel("Count")
    axes[0, 0].set_title("Unit price distribution")

    axes[0, 1].scatter(df["area"], df["unit_price"], alpha=0.5, s=20)
    axes[0, 1].set_xlabel("Area (㎡)")
    axes[0, 1].set_ylabel("Unit price (CNY/㎡)")
    axes[0, 1].set_title("Area vs unit price")

    if "direction" in df.columns:
        df.boxplot(column="unit_price", by="direction", ax=axes[1, 0])
        axes[1, 0].set_xlabel("Direction")
        axes[1, 0].set_ylabel("Unit price")
        axes[1, 0].set_title("Direction vs unit price")
        plt.setp(axes[1, 0].xaxis.get_majorticklabels(), rotation=45)

    if "rooms" in df.columns:
        df.boxplot(column="unit_price", by="rooms", ax=axes[1, 1])
        axes[1, 1].set_xlabel("Rooms")
        axes[1, 1].set_ylabel("Unit price")
        axes[1, 1].set_title("Rooms vs unit price")

    plt.tight_layout()

    filepath = OUTPUT_DIR / "data_exploration.png"
    plt.savefig(filepath, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved chart: {filepath}")


def _address_features_from_input(address: str) -> dict:
    text = (address or "").strip()
    return {
        "addr_len": len(text),
        "addr_digit_count": len(re.findall(r"\d", text)),
        "addr_has_house_no": 1 if re.search(r"\d+\s*号", text) else 0,
        "addr_has_road": 1 if "路" in text else 0,
        "addr_has_street": 1 if "街" in text else 0,
        "addr_has_avenue": 1 if "道" in text else 0,
        "addr_has_lane": 1 if "巷" in text else 0,
        "addr_has_comma": 1 if ("," in text or "，" in text) else 0,
    }


def predict_price(model, feature_cols, scaler=None):
    print(f"\n{'=' * 50}")
    print("House price prediction tool")
    print("=" * 50)

    try:
        area = float(input("Area (㎡): "))
        direction = input("Direction (东/南/西/北/东南/西南/东北/西北): ").strip()
        rooms = int(input("Rooms: "))
        build_year = int(input("Build year: "))
        district = input("District (optional): ").strip()
        community = input("Community (optional): ").strip()
        full_address = input("Full address (optional): ").strip()

        current_year = datetime.now().year
        house_age = max(current_year - build_year, 0)

        input_data = {
            "area": area,
            "total_floors": 30,
            "floor_height": 0,
            "rooms": rooms,
            "halls": 2,
            "toilets": 2,
            "house_age": house_age,
            "build_year": build_year,
            "floor_level_code": 2,
        }

        input_data.update(_address_features_from_input(full_address))

        # Fill one-hot cols dynamically
        for col in feature_cols:
            if col.startswith("dir_"):
                input_data[col] = 1 if col == f"dir_{direction}" else 0
            elif col.startswith("district_"):
                input_data[col] = 1 if district and col == f"district_{district}" else 0
            elif col.startswith("community_"):
                if community and col == f"community_{community}":
                    input_data[col] = 1
                else:
                    input_data[col] = 0

        input_df = pd.DataFrame([input_data]).reindex(columns=feature_cols, fill_value=0)

        if scaler is not None:
            pred = model.predict(scaler.transform(input_df))[0]
        else:
            pred = model.predict(input_df.values)[0]

        total_price = pred * area / 10000
        print(f"\nPredicted unit price: {pred:,.0f} CNY/㎡")
        print(f"Estimated total price: {total_price:.1f} 万")

    except Exception as exc:
        print(f"Input error: {exc}")


def save_results(results: dict):
    output = {}
    for name, res in results.items():
        output[name] = {
            "RMSE": float(res["rmse"]),
            "MAE": float(res["mae"]),
            "R2": float(res["r2"]),
            "CV_RMSE_mean": float(res["cv_rmse_mean"]),
            "CV_RMSE_std": float(res["cv_rmse_std"]),
        }

    filepath = OUTPUT_DIR / "model_results.json"
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"Saved results: {filepath}")


def _load_versioned_metadata() -> dict:
    metadata_path = MODELS_DIR / "metadata.json"
    if not metadata_path.exists():
        return {
            "schema_version": 2,
            "feature_cols": [],
            "community_top_n": COMMUNITY_TOP_N,
            "keep_per_model": MODEL_KEEP_PER_TYPE,
            "updated_at": None,
            "latest_model_ids": {},
            "model_versions": [],
            "models": [],
        }

    try:
        with open(metadata_path, "r", encoding="utf-8") as f:
            metadata = json.load(f)
    except Exception:
        metadata = {}

    if metadata.get("schema_version") != 2:
        return {
            "schema_version": 2,
            "feature_cols": [],
            "community_top_n": COMMUNITY_TOP_N,
            "keep_per_model": MODEL_KEEP_PER_TYPE,
            "updated_at": None,
            "latest_model_ids": {},
            "model_versions": [],
            "models": [],
        }

    metadata.setdefault("feature_cols", [])
    metadata.setdefault("community_top_n", COMMUNITY_TOP_N)
    metadata.setdefault("keep_per_model", MODEL_KEEP_PER_TYPE)
    metadata.setdefault("updated_at", None)
    metadata.setdefault("latest_model_ids", {})
    metadata.setdefault("model_versions", [])
    metadata.setdefault("models", [])
    return metadata


def _prune_old_versions(metadata: dict, keep_per_model: int) -> None:
    grouped: dict[str, list[dict]] = {}
    for item in metadata.get("model_versions", []):
        name = item.get("model_name")
        if not name:
            continue
        grouped.setdefault(name, []).append(item)

    retained: list[dict] = []
    latest_model_ids: dict[str, str] = {}

    for name, items in grouped.items():
        items.sort(key=lambda x: x.get("version_tag", ""), reverse=True)
        kept = items[:keep_per_model]
        removed = items[keep_per_model:]

        for old in removed:
            file_path = MODELS_DIR / old.get("file_path", "")
            try:
                if file_path.exists():
                    file_path.unlink()
            except Exception:
                pass

        for index, item in enumerate(kept):
            item["is_latest"] = index == 0

        if kept:
            latest_model_ids[name] = kept[0]["model_id"]
        retained.extend(kept)

    retained.sort(key=lambda x: x.get("trained_at", ""), reverse=True)
    metadata["model_versions"] = retained
    metadata["latest_model_ids"] = latest_model_ids
    metadata["models"] = sorted(latest_model_ids.keys())


def save_models(trained_models: dict, feature_cols: list, results: dict):
    train_time = datetime.now()
    train_time_iso = train_time.isoformat(timespec="seconds")
    version_tag = train_time.strftime("%Y%m%d_%H%M%S")

    metadata = _load_versioned_metadata()
    keep_per_model = int(metadata.get("keep_per_model") or MODEL_KEEP_PER_TYPE)

    new_items: list[dict] = []

    for name, model in trained_models.items():
        model_dir = MODELS_DIR / name
        model_dir.mkdir(parents=True, exist_ok=True)

        model_id = f"{name}@{version_tag}"
        filename = f"{name}_{version_tag}.joblib"
        relative_path = f"{name}/{filename}"
        model_path = MODELS_DIR / relative_path

        scaler = results[name].get("scaler")
        payload = {
            "model": model,
            "scaler": scaler,
            "model_name": name,
            "model_id": model_id,
            "trained_at": train_time_iso,
        }
        joblib.dump(payload, model_path)
        print(f"Saved model: {model_path}")

        metric_obj = {
            "RMSE": float(results[name].get("rmse", float("nan"))),
            "MAE": float(results[name].get("mae", float("nan"))),
            "R2": float(results[name].get("r2", float("nan"))),
            "CV_RMSE_mean": float(results[name].get("cv_rmse_mean", float("nan"))),
            "CV_RMSE_std": float(results[name].get("cv_rmse_std", float("nan"))),
        }

        new_items.append(
            {
                "model_id": model_id,
                "model_name": name,
                "version_tag": version_tag,
                "trained_at": train_time_iso,
                "file_path": relative_path,
                "metrics": metric_obj,
                "is_latest": True,
            }
        )

    metadata["schema_version"] = 2
    metadata["feature_cols"] = feature_cols
    metadata["community_top_n"] = COMMUNITY_TOP_N
    metadata["keep_per_model"] = keep_per_model
    metadata["updated_at"] = train_time_iso
    metadata["model_versions"] = metadata.get("model_versions", []) + new_items

    _prune_old_versions(metadata, keep_per_model)

    metadata_path = MODELS_DIR / "metadata.json"
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    print(f"Saved metadata: {metadata_path}")


def run_training_pipeline():
    print("\nHouse price prediction - model training")
    print("=" * 50)

    df = load_data()
    df = preprocess_data(df)

    print("\nGenerating exploration charts...")
    plot_data_exploration(df)

    X, y, feature_cols = prepare_features(df)
    results, trained_models = train_and_evaluate_models(X, y)

    best_name, _ = find_best_model(results)
    best_model = trained_models[best_name]
    scaler = results[best_name].get("scaler")

    plot_predictions(results, best_name)
    plot_feature_importance(best_model, feature_cols)

    save_results(results)
    save_models(trained_models, feature_cols, results)

    return best_model, feature_cols, scaler


def run_interactive_predict_loop(best_model, feature_cols, scaler):
    while True:
        choice = input("\nDo you want to predict a new house price? (y/n): ").strip().lower()
        if choice == "y":
            predict_price(best_model, feature_cols, scaler)
        elif choice == "n":
            break
        else:
            print("Please enter y or n.")


def parse_args():
    parser = argparse.ArgumentParser(description="House price model training and optional interactive prediction")
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Enable interactive CLI prediction after training",
    )
    return parser.parse_args()


def main(interactive: bool = False):
    best_model, feature_cols, scaler = run_training_pipeline()

    if interactive:
        run_interactive_predict_loop(best_model, feature_cols, scaler)

    print("\nAnalysis complete.")


if __name__ == "__main__":
    args = parse_args()
    main(interactive=args.interactive)
