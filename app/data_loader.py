"""Загрузка и предварительная обработка CSV-данных."""
import re
from pathlib import Path
import numpy as np
import pandas as pd


def load_csv_raw(filepath):
    path = Path(filepath)
    if not path.is_file():
        raise FileNotFoundError(f"Файл не найден: {path}")
    frame = pd.read_csv(path, encoding="utf-8-sig", sep=None, engine="python", header=0)
    if frame.empty or len(frame.columns) == 0:
        raise ValueError(f"Файл {path.name} не содержит данных.")
    return frame


def parse_russian_number(value):
    if pd.isna(value):
        return 0.0
    if isinstance(value, (int, float, np.number)):
        return float(value)
    text = str(value).strip().replace("\u00a0", "").replace(" ", "")
    text = re.sub(r"[^0-9,.\-+]", "", text)
    if not text:
        return 0.0
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".") if text.rfind(",") > text.rfind(".") else text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".")
    elif "." in text:
        parts = text.split(".")
        if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3):
            text = text.replace(".", "")
    try:
        return float(text)
    except ValueError:
        return 0.0


def _find_column(frame, keywords, fallback_index=1):
    for column in frame.columns:
        if any(word.casefold() in str(column).casefold() for word in keywords):
            return column
    if len(frame.columns) > fallback_index:
        return frame.columns[fallback_index]
    raise ValueError("В CSV отсутствует ожидаемый столбец с данными.")


def load_mortality_table(config):
    if not config.files.get("mortality"):
        return np.array([], dtype=int), np.array([], dtype=float)
    frame = load_csv_raw(config.files["mortality"])
    if len(frame.columns) < 2:
        raise ValueError("В таблице смертности должно быть минимум два столбца.")
    ages = pd.to_numeric(frame.iloc[:, 0], errors="coerce")
    lx = pd.to_numeric(frame.iloc[:, 1], errors="coerce")
    valid = ages.notna() & lx.notna()
    ages, lx = ages[valid].to_numpy(dtype=int), lx[valid].to_numpy(dtype=float)
    if len(ages) < 2 or np.any(np.diff(ages) <= 0):
        raise ValueError("Возраст в таблице смертности должен строго возрастать.")
    if np.any(lx < 0):
        raise ValueError("Значения lx не могут быть отрицательными.")
    return ages, lx


def load_inflation_data(config):
    if not config.files.get("ipc"):
        return np.array([], dtype=float)
    frame = load_csv_raw(config.files["ipc"])
    values = pd.to_numeric(frame.iloc[:, 0], errors="coerce").dropna().to_numpy(dtype=float)
    if np.any(values <= 0):
        raise ValueError("Коэффициенты ИПЦ должны быть положительными.")
    return values


def _load_price_returns(config, key, keywords, upper, lower):
    if not config.files.get(key):
        return np.array([], dtype=float)
    frame = load_csv_raw(config.files[key])
    column = _find_column(frame, keywords)
    prices = np.array([parse_russian_number(v) for v in frame[column]], dtype=float)
    prices = prices[np.isfinite(prices) & (prices > 0)]
    if len(prices) < 2:
        return np.array([], dtype=float)
    returns = prices[1:] / prices[:-1] - 1
    return returns[(returns < upper) & (returns > lower)]


def load_stock_returns(config):
    return _load_price_returns(config, "stocks", ("цена", "close"), 0.8, -0.6)


def load_bond_returns(config):
    return _load_price_returns(config, "bonds", ("цена", "close"), 0.5, -0.1)


def prepare_monthly_ipc_samples(ipc_data):
    values = np.asarray(ipc_data, dtype=float)
    if len(values) == 0:
        raise ValueError("Данные ИПЦ пусты.")
    return [values[month::12].tolist() or [1.0] for month in range(12)]
