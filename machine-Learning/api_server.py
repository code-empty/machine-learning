"""
FastAPI backend service for cleaning, training and prediction.

Key behavior:
- /api/train runs training script, then tries to reload models in memory.
- /api/models always returns latest model list + model_version + loaded_count.
- /api/reload-models uses the same internal reload routine.
"""

import asyncio
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import joblib
import pandas as pd
import uvicorn
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse


BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "results"
ORIGINAL_DATA = r"c:\Users\pengyu\Desktop\anjuke_data.json"
CLEANED_DATA = BASE_DIR / "anjuke_data_cleaned.csv"
MODELS_DIR = BASE_DIR / "trained_models"

# Always use current interpreter; avoid hard dependency on py launcher.
PYTHON_BIN = sys.executable or "python"

app = FastAPI(title="安居客房价预测 API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# In-memory model state
loaded_models: dict = {}
model_catalog: dict = {}
latest_model_ids: dict = {}
feature_cols: list = []
model_results: dict = {}


def _read_model_results_file() -> dict:
    results_path = DATA_DIR / "model_results.json"
    if not results_path.exists():
        return {}
    try:
        with open(results_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _get_model_version() -> str | None:
    """
    Get model version from trained_models/metadata.json.updated_at.
    Fallback: metadata file mtime iso string.
    """
    metadata_path = MODELS_DIR / "metadata.json"
    if not metadata_path.exists():
        return None

    try:
        with open(metadata_path, "r", encoding="utf-8") as f:
            metadata = json.load(f)
        updated_at = metadata.get("updated_at")
        if isinstance(updated_at, str) and updated_at.strip():
            return updated_at.strip()
    except Exception:
        pass

    try:
        return datetime.fromtimestamp(metadata_path.stat().st_mtime).isoformat(timespec="seconds")
    except Exception:
        return None


def _read_metadata_file() -> dict:
    metadata_path = MODELS_DIR / "metadata.json"
    if not metadata_path.exists():
        return {}
    try:
        with open(metadata_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _safe_float(value: Any) -> float | None:
    try:
        if value is None:
            return None
        return float(value)
    except Exception:
        return None


def _load_model_by_id(model_id: str) -> dict:
    if model_id in loaded_models:
        return loaded_models[model_id]

    entry = model_catalog.get(model_id)
    if not entry:
        raise KeyError(f"未找到模型ID: {model_id}")

    file_path = MODELS_DIR / str(entry.get("file_path", ""))
    if not file_path.exists():
        raise FileNotFoundError(f"模型文件不存在: {file_path}")

    data = joblib.load(file_path)
    loaded_models[model_id] = data
    return data


def _build_model_summary(entry: dict) -> dict:
    model_id = str(entry.get("model_id", "")).strip()
    model_name = str(entry.get("model_name", "")).strip()
    metrics = entry.get("metrics") or {}

    rmse = _safe_float(metrics.get("RMSE"))
    mae = _safe_float(metrics.get("MAE"))
    r2 = _safe_float(metrics.get("R2"))

    if (rmse is None or mae is None or r2 is None) and model_name in model_results:
        fallback = model_results.get(model_name, {})
        rmse = rmse if rmse is not None else _safe_float(fallback.get("RMSE"))
        mae = mae if mae is not None else _safe_float(fallback.get("MAE"))
        r2 = r2 if r2 is not None else _safe_float(fallback.get("R2"))

    return {
        "model_id": model_id,
        "name": model_name,
        "timestamp": entry.get("trained_at"),
        "version_tag": entry.get("version_tag"),
        "is_latest": bool(entry.get("is_latest")),
        "loaded": model_id in loaded_models,
        "rmse": rmse,
        "mae": mae,
        "r2": r2,
    }


def load_trained_models() -> None:
    """Load trained models from disk into memory (latest versions preloaded)."""
    global loaded_models, model_catalog, latest_model_ids, feature_cols, model_results

    metadata = _read_metadata_file()
    if not metadata:
        return

    model_results = _read_model_results_file()

    if metadata.get("schema_version") != 2:
        return

    fc = metadata.get("feature_cols", [])
    feature_cols = fc if isinstance(fc, list) else []

    versions = metadata.get("model_versions", [])
    if not isinstance(versions, list):
        versions = []

    catalog: dict[str, dict] = {}
    grouped: dict[str, list[dict]] = {}

    for raw in versions:
        if not isinstance(raw, dict):
            continue
        model_id = str(raw.get("model_id", "")).strip()
        model_name = str(raw.get("model_name", "")).strip()
        file_path = str(raw.get("file_path", "")).strip()
        if not model_id or not model_name or not file_path:
            continue

        abs_path = MODELS_DIR / file_path
        if not abs_path.exists():
            continue

        item = {
            "model_id": model_id,
            "model_name": model_name,
            "file_path": file_path,
            "trained_at": raw.get("trained_at"),
            "version_tag": raw.get("version_tag"),
            "metrics": raw.get("metrics") or {},
            "is_latest": bool(raw.get("is_latest")),
        }
        catalog[model_id] = item
        grouped.setdefault(model_name, []).append(item)

    model_catalog.update(catalog)

    declared_latest = metadata.get("latest_model_ids", {})
    if not isinstance(declared_latest, dict):
        declared_latest = {}

    for model_name, items in grouped.items():
        items.sort(key=lambda x: str(x.get("version_tag") or ""), reverse=True)
        latest_id = declared_latest.get(model_name)
        if not latest_id or latest_id not in catalog:
            latest_id = items[0]["model_id"]

        latest_model_ids[model_name] = latest_id
        for item in items:
            item["is_latest"] = item["model_id"] == latest_id

    for model_id in latest_model_ids.values():
        try:
            _load_model_by_id(model_id)
        except Exception:
            continue


def _reload_models_internal() -> dict:
    """Single source of truth for model reload response payload."""
    global loaded_models, model_catalog, latest_model_ids, feature_cols, model_results

    loaded_models.clear()
    model_catalog.clear()
    latest_model_ids.clear()
    feature_cols.clear()
    model_results.clear()

    load_trained_models()

    model_summaries = [_build_model_summary(item) for item in model_catalog.values()]
    model_summaries.sort(
        key=lambda x: (
            float("inf") if x["rmse"] is None else x["rmse"],
            str(x.get("version_tag") or ""),
        )
    )

    models = sorted(latest_model_ids.keys())
    model_version = _get_model_version()

    return {
        "success": True,
        "message": f"已重新加载 {len(loaded_models)} 个最新模型，发现 {len(model_catalog)} 个历史版本",
        "models": models,
        "model_versions": model_summaries,
        "latest_model_ids": latest_model_ids,
        "model_version": model_version,
        "loaded_count": len(loaded_models),
        "total_versions": len(model_catalog),
    }


async def run_script_async(script_path: Path, timeout: int = 300, args: list[str] = None) -> str:
    """Run python script asynchronously and return stdout."""
    try:
        cmd = [PYTHON_BIN, str(script_path)]
        if args:
            cmd.extend(args)

        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            stdin=asyncio.subprocess.DEVNULL,
            cwd=str(BASE_DIR),
        )

        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)

        if process.returncode != 0:
            raise Exception(stderr.decode("utf-8", errors="ignore"))

        return stdout.decode("utf-8", errors="ignore")

    except asyncio.TimeoutError:
        raise Exception(f"脚本执行超时（{timeout}秒）")


def get_latest_results() -> dict:
    results = {}

    if CLEANED_DATA.exists():
        results["cleaned_csv"] = str(CLEANED_DATA)

    if DATA_DIR.exists():
        for file in DATA_DIR.glob("*.png"):
            results[file.stem] = str(file)

        model_results_file = DATA_DIR / "model_results.json"
        if model_results_file.exists():
            with open(model_results_file, "r", encoding="utf-8") as f:
                results["model_results"] = json.load(f)

    return results


@app.get("/")
async def root():
    return {
        "name": "安居客房价预测 API",
        "version": "1.0.0",
        "endpoints": {
            "/api/health": "健康检查",
            "/api/clean": "数据清洗",
            "/api/train": "模型训练",
            "/api/models": "模型列表",
            "/api/reload-models": "重载模型",
            "/api/predict": "房价预测",
            "/api/results": "获取结果",
            "/api/results/image/{filename}": "获取结果图片",
            "/docs": "Swagger API 文档",
        },
    }


@app.get("/api/health")
async def health():
    return {"status": "healthy", "backend": "python"}


@app.post("/api/upload")
async def upload_json_file(file: UploadFile = File(...)):
    """上传 JSON 数据文件"""
    # 验证文件类型
    if not file.filename or not file.filename.endswith('.json'):
        raise HTTPException(status_code=400, detail="只支持 JSON 文件")

    # 保存到项目目录
    upload_path = BASE_DIR / f"anjuke_data_uploaded_{int(time.time())}.json"

    try:
        content = await file.read()
        # 验证 JSON 格式
        json.loads(content)

        with open(upload_path, 'wb') as f:
            f.write(content)

        return {
            "success": True,
            "filename": file.filename,
            "saved_path": str(upload_path)
        }
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="无效的 JSON 文件")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"上传失败: {str(e)}")


@app.post("/api/clean")
async def clean_data(filepath: Optional[str] = None):
    """数据清洗接口，支持传入上传的文件路径"""
    input_file = filepath if filepath else ORIGINAL_DATA

    if not os.path.exists(input_file):
        raise HTTPException(status_code=404, detail=f"找不到数据文件: {input_file}")

    try:
        # 传递文件路径参数给清洗脚本
        args = ["--input", input_file] if filepath else []
        output = await run_script_async(BASE_DIR / "data_cleaning.py", timeout=120, args=args)
        lines = output.split("\n")

        return {
            "success": True,
            "message": "数据清洗完成",
            "output": lines[-20:] if len(lines) > 20 else lines,
            "cleaned_file": str(CLEANED_DATA) if CLEANED_DATA.exists() else None,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/train")
async def train_model():
    if not CLEANED_DATA.exists():
        raise HTTPException(status_code=404, detail="请先进行数据清洗")

    try:
        output = await run_script_async(BASE_DIR / "house_price_predictor.py", timeout=300)
        lines = output.split("\n")

        latest_results = _read_model_results_file()

        # Training success; reload failure should not turn this into failure.
        reload_success = True
        reload_message = "模型已重载"
        reloaded_models: list[str] = []
        reloaded_model_versions: list[dict] = []
        model_version = _get_model_version()
        loaded_count = len(loaded_models)
        total_versions = len(model_catalog)

        try:
            reload_info = _reload_models_internal()
            reload_success = True
            reload_message = reload_info.get("message", "模型已重载")
            reloaded_models = reload_info.get("models", [])
            reloaded_model_versions = reload_info.get("model_versions", [])
            model_version = reload_info.get("model_version")
            loaded_count = reload_info.get("loaded_count", len(reloaded_models))
            total_versions = reload_info.get("total_versions", len(reloaded_model_versions))
        except Exception as reload_exc:
            reload_success = False
            reload_message = str(reload_exc)
            reloaded_models = sorted(latest_model_ids.keys())
            reloaded_model_versions = [_build_model_summary(item) for item in model_catalog.values()]
            model_version = _get_model_version()
            loaded_count = len(loaded_models)
            total_versions = len(model_catalog)

        return {
            "success": True,
            "message": "模型训练完成",
            "output": lines[-30:] if len(lines) > 30 else lines,
            "model_results": latest_results,
            "reload_success": reload_success,
            "reload_message": reload_message,
            "reloaded_models": reloaded_models,
            "reloaded_model_versions": reloaded_model_versions,
            "model_version": model_version,
            "loaded_count": loaded_count,
            "total_versions": total_versions,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/models")
async def get_models():
    model_version = _get_model_version()

    if not model_catalog:
        return {
            "available": False,
            "message": "尚未训练模型",
            "models": [],
            "best_model": None,
            "best_model_name": None,
            "latest_model_ids": {},
            "model_version": model_version,
            "loaded_count": len(loaded_models),
            "total_versions": 0,
        }

    models_info = [_build_model_summary(item) for item in model_catalog.values()]
    models_info.sort(
        key=lambda x: (
            float("inf") if x["rmse"] is None else x["rmse"],
            str(x.get("version_tag") or ""),
        )
    )

    best_model = models_info[0]["model_id"] if models_info else None
    best_model_name = models_info[0]["name"] if models_info else None

    return {
        "available": True,
        "models": models_info,
        "best_model": best_model,
        "best_model_name": best_model_name,
        "latest_model_ids": latest_model_ids,
        "model_version": model_version,
        "loaded_count": len(loaded_models),
        "total_versions": len(model_catalog),
    }


@app.post("/api/reload-models")
async def reload_models():
    try:
        return _reload_models_internal()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/predict")
async def predict_price(data: dict):
    try:
        area = data.get("area")
        direction = data.get("direction")
        rooms = data.get("rooms")
        build_year = data.get("build_year")
        model_id = data.get("model_id")
        model_name = data.get("model_name")

        if not all([area, direction, rooms, build_year]):
            raise HTTPException(
                status_code=400,
                detail="缺少必要参数: area, direction, rooms, build_year",
            )

        if not model_catalog:
            raise HTTPException(
                status_code=400,
                detail="尚未训练模型，请先执行模型训练",
            )

        if model_id is None:
            if model_name:
                model_id = latest_model_ids.get(str(model_name))
            elif model_results and latest_model_ids:
                best_name = min(
                    latest_model_ids.keys(),
                    key=lambda k: model_results.get(k, {}).get("RMSE", float("inf")),
                )
                model_id = latest_model_ids.get(best_name)
            else:
                model_id = next(iter(model_catalog.keys()))

        if model_id not in model_catalog:
            raise HTTPException(
                status_code=400,
                detail=f"模型不存在: {model_id}，可用模型数量: {len(model_catalog)}",
            )

        model_data = _load_model_by_id(str(model_id))
        selected_entry = model_catalog[str(model_id)]
        model = model_data["model"]
        scaler = model_data.get("scaler")

        current_year = datetime.now().year
        house_age = current_year - int(build_year)

        input_data = {
            "area": float(area),
            "total_floors": 30,
            "rooms": int(rooms),
            "halls": 2,
            "toilets": 2,
            "house_age": house_age,
            "build_year": int(build_year),
            "floor_level_code": 2,
        }

        # Direction one-hot. Other unseen features default to 0.
        for col in feature_cols:
            if col.startswith("dir_"):
                input_data[col] = 1 if col == f"dir_{direction}" else 0

        for col in feature_cols:
            if col not in input_data:
                input_data[col] = 0

        input_df = pd.DataFrame([input_data])[feature_cols]

        if scaler is not None:
            pred = model.predict(scaler.transform(input_df))[0]
        else:
            pred = model.predict(input_df.values)[0]

        total_price = pred * float(area) / 10000

        return {
            "success": True,
            "model_used": model_id,
            "model_name": selected_entry.get("model_name"),
            "model_version": selected_entry.get("trained_at") or _get_model_version(),
            "input": {
                "area": area,
                "direction": direction,
                "rooms": rooms,
                "build_year": build_year,
            },
            "prediction": {
                "unit_price": round(float(pred), 0),
                "total_price": round(total_price, 1),
            },
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/results")
async def get_results():
    return get_latest_results()


@app.get("/api/results/image/{filename}")
async def get_image(filename: str):
    file_path = DATA_DIR / f"{filename}.png"
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="图片不存在")
    return FileResponse(file_path, media_type="image/png")


if __name__ == "__main__":
    print("=" * 50)
    print("安居客房价预测 API 服务")
    print("=" * 50)
    print("服务地址: http://localhost:8000")
    print("API文档: http://localhost:8000/docs")
    print("=" * 50)

    uvicorn.run(app, host="localhost", port=8000)
