"""Typed ML tools: leak-safe splits, a naive baseline for every task, honest
metrics, and explicit limitations. Predictions are never framed as guarantees.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import (
    IsolationForest,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    precision_score,
    r2_score,
    recall_score,
    silhouette_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from app.tools.results import ToolResult

RANDOM_STATE = 42


class MLError(ValueError):
    pass


def _numeric_features(df: pd.DataFrame, exclude: list[str]) -> list[str]:
    return [c for c in df.columns if c not in exclude and pd.api.types.is_numeric_dtype(df[c])]


def _prepare(df: pd.DataFrame, target: str, features: list[str] | None):
    if target not in df.columns:
        raise MLError(f"Target column {target!r} not found.")
    requested = features or _numeric_features(df, exclude=[target])
    # Keep only numeric feature columns, even when the caller named them
    # explicitly — a text column (e.g. a category) would otherwise crash the
    # float conversion. Report the dropped columns so the answer can explain it.
    feats = [
        f
        for f in requested
        if f in df.columns and f != target and pd.api.types.is_numeric_dtype(df[f])
    ]
    if not feats:
        dropped = [f for f in requested if f in df.columns and f != target]
        if dropped:
            raise MLError(
                "No usable numeric feature columns: "
                f"{', '.join(dropped)} are not numeric. "
                "Pick numeric columns, or ask for a different kind of analysis."
            )
        raise MLError("No usable numeric feature columns.")
    data = df[[*feats, target]].dropna()
    if len(data) < 10:
        raise MLError("Not enough complete rows (need at least 10) to train.")
    return data, feats


def regression(df: pd.DataFrame, target: str, features: list[str] | None = None) -> ToolResult:
    data, feats = _prepare(df, target, features)
    if not pd.api.types.is_numeric_dtype(data[target]):
        raise MLError("Regression target must be numeric.")
    X, y = data[feats].to_numpy(dtype="float64"), data[target].to_numpy(dtype="float64")
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, random_state=RANDOM_STATE)

    models = {
        "baseline_mean": DummyRegressor(strategy="mean"),
        "linear_regression": LinearRegression(),
        "random_forest": RandomForestRegressor(n_estimators=200, random_state=RANDOM_STATE),
    }
    metrics: dict[str, dict] = {}
    res = ToolResult(summary="", kind="ml")
    for name, model in models.items():
        model.fit(X_tr, y_tr)
        pred = model.predict(X_te)
        mae = float(mean_absolute_error(y_te, pred))
        rmse = float(np.sqrt(np.mean((y_te - pred) ** 2)))
        r2 = float(r2_score(y_te, pred)) if name != "baseline_mean" else 0.0
        metrics[name] = {"MAE": round(mae, 4), "RMSE": round(rmse, 4), "R2": round(r2, 4)}
        res.add_numbers(mae, rmse, r2)
    res.metrics = {
        "task": "regression",
        "target": target,
        "features": feats,
        "n_train": len(X_tr),
        "n_test": len(X_te),
        "models": metrics,
    }
    best = min(("linear_regression", "random_forest"), key=lambda m: metrics[m]["MAE"])
    res.summary = (
        f"Regression on {target} ({len(feats)} features, {len(X_tr)} train / {len(X_te)} test). "
        f"Baseline MAE={metrics['baseline_mean']['MAE']}; best model '{best}' "
        f"MAE={metrics[best]['MAE']}, R2={metrics[best]['R2']}. "
        "Predictions are estimates with error, not guarantees."
    )
    return res


def classification(df: pd.DataFrame, target: str, features: list[str] | None = None) -> ToolResult:
    data, feats = _prepare(df, target, features)
    X = data[feats].to_numpy(dtype="float64")
    y = data[target].astype("category").cat.codes.to_numpy()
    if len(np.unique(y)) < 2:
        raise MLError("Classification needs at least two classes in the target.")
    X_tr, X_te, y_tr, y_te = train_test_split(
        X,
        y,
        test_size=0.25,
        random_state=RANDOM_STATE,
        stratify=y if len(np.unique(y)) > 1 else None,
    )
    models = {
        "baseline_majority": DummyClassifier(strategy="most_frequent"),
        "logistic_regression": LogisticRegression(max_iter=1000),
        "random_forest": RandomForestClassifier(n_estimators=200, random_state=RANDOM_STATE),
    }
    metrics: dict[str, dict] = {}
    res = ToolResult(summary="", kind="ml")
    for name, model in models.items():
        model.fit(X_tr, y_tr)
        pred = model.predict(X_te)
        metrics[name] = {
            "accuracy": round(float(accuracy_score(y_te, pred)), 4),
            "precision": round(
                float(precision_score(y_te, pred, average="weighted", zero_division=0)), 4
            ),
            "recall": round(
                float(recall_score(y_te, pred, average="weighted", zero_division=0)), 4
            ),
            "f1": round(float(f1_score(y_te, pred, average="weighted", zero_division=0)), 4),
        }
        res.add_numbers(*metrics[name].values())
    res.metrics = {
        "task": "classification",
        "target": target,
        "features": feats,
        "n_train": len(X_tr),
        "n_test": len(X_te),
        "classes": int(len(np.unique(y))),
        "models": metrics,
    }
    best = max(("logistic_regression", "random_forest"), key=lambda m: metrics[m]["f1"])
    res.summary = (
        f"Classification of {target} ({int(len(np.unique(y)))} classes). "
        f"Majority-baseline accuracy={metrics['baseline_majority']['accuracy']}; "
        f"best model '{best}' f1={metrics[best]['f1']}, accuracy={metrics[best]['accuracy']}."
    )
    return res


def clustering(df: pd.DataFrame, features: list[str] | None = None, k: int = 3) -> ToolResult:
    feats = features or _numeric_features(df, exclude=[])
    feats = [f for f in feats if f in df.columns and pd.api.types.is_numeric_dtype(df[f])]
    if len(feats) < 2:
        raise MLError("Clustering needs at least two numeric features.")
    data = df[feats].dropna()
    if len(data) < k:
        raise MLError("Not enough rows for the requested number of clusters.")
    k = max(2, min(int(k), 10))
    X = StandardScaler().fit_transform(data.to_numpy(dtype="float64"))
    km = KMeans(n_clusters=k, random_state=RANDOM_STATE, n_init=10).fit(X)
    sil = float(silhouette_score(X, km.labels_)) if len(set(km.labels_)) > 1 else 0.0
    sizes = np.bincount(km.labels_).tolist()
    res = ToolResult(
        summary="",
        kind="ml",
        metrics={
            "task": "clustering",
            "k": k,
            "features": feats,
            "silhouette": round(sil, 4),
            "cluster_sizes": sizes,
        },
    )
    res.add_numbers(k, sil, *sizes)
    res.summary = (
        f"KMeans clustering into {k} clusters on {len(feats)} features; "
        f"silhouette={sil:.4f}; cluster sizes={sizes}."
    )
    return res


def anomaly_detection(df: pd.DataFrame, features: list[str] | None = None) -> ToolResult:
    feats = features or _numeric_features(df, exclude=[])
    feats = [f for f in feats if f in df.columns and pd.api.types.is_numeric_dtype(df[f])]
    if not feats:
        raise MLError("Anomaly detection needs numeric features.")
    data = df[feats].dropna()
    if len(data) < 10:
        raise MLError("Not enough rows for anomaly detection.")
    X = StandardScaler().fit_transform(data.to_numpy(dtype="float64"))
    model = IsolationForest(random_state=RANDOM_STATE, contamination="auto")
    labels = model.fit_predict(X)
    n_anom = int((labels == -1).sum())
    pct = round(100 * n_anom / len(data), 2)
    res = ToolResult(
        summary="",
        kind="ml",
        metrics={
            "task": "anomaly_detection",
            "features": feats,
            "anomalies": n_anom,
            "anomaly_pct": pct,
            "n_rows": len(data),
        },
    )
    res.add_numbers(n_anom, pct, len(data))
    res.summary = f"Isolation Forest flagged {n_anom} anomalies ({pct}%) across {len(data)} rows."
    return res


def forecast(df: pd.DataFrame, time_col: str, value_col: str, horizon: int = 5) -> ToolResult:
    if time_col not in df.columns or value_col not in df.columns:
        raise MLError("Unknown time or value column.")
    if not pd.api.types.is_numeric_dtype(df[value_col]):
        raise MLError(f"Forecast value column {value_col!r} must be numeric.")
    data = df[[time_col, value_col]].dropna().sort_values(time_col).reset_index(drop=True)
    if len(data) < 12:
        raise MLError("Need at least 12 chronological points to forecast.")
    y = data[value_col].to_numpy(dtype="float64")
    split = int(len(y) * 0.8)
    train, test = y[:split], y[split:]
    if len(test) == 0:
        raise MLError("Not enough data for a chronological test split.")

    # Naive baseline: carry the last training value forward.
    naive = np.full(len(test), train[-1])
    # Linear-trend model fit on train index -> extrapolate (leak-safe).
    idx = np.arange(len(train)).reshape(-1, 1)
    lin = LinearRegression().fit(idx, train)
    test_idx = np.arange(len(train), len(train) + len(test)).reshape(-1, 1)
    pred = lin.predict(test_idx)

    def _mae(a, b):
        return float(mean_absolute_error(a, b))

    def _rmse(a, b):
        return float(np.sqrt(np.mean((np.asarray(a) - np.asarray(b)) ** 2)))

    naive_mae, model_mae = _mae(test, naive), _mae(test, pred)
    naive_rmse, model_rmse = _rmse(test, naive), _rmse(test, pred)
    res = ToolResult(
        summary="",
        kind="ml",
        metrics={
            "task": "forecast",
            "value": value_col,
            "time": time_col,
            "n_train": len(train),
            "n_test": len(test),
            "naive": {"MAE": round(naive_mae, 4), "RMSE": round(naive_rmse, 4)},
            "linear_trend": {"MAE": round(model_mae, 4), "RMSE": round(model_rmse, 4)},
        },
    )
    res.add_numbers(naive_mae, model_mae, naive_rmse, model_rmse)
    better = "beats" if model_mae < naive_mae else "does not beat"
    res.summary = (
        f"Forecast of {value_col} (chronological 80/20 split). "
        f"Naive MAE={naive_mae:.4g} vs linear-trend MAE={model_mae:.4g} — the model {better} "
        "the naive baseline. Forecasts carry uncertainty and are not guaranteed."
    )
    return res
