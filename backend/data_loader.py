import os
import pandas as pd


DEFAULT_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")


def list_available_symbols(data_dir=None):
    data_dir = data_dir or DEFAULT_DATA_DIR
    if not os.path.isdir(data_dir):
        return []
    symbols = []
    for name in os.listdir(data_dir):
        if name.lower().endswith(".csv"):
            symbols.append(name[:-4])
    return sorted(symbols)


def load_kline(symbol, data_dir=None):
    data_dir = data_dir or DEFAULT_DATA_DIR
    path = os.path.join(data_dir, f"{symbol}.csv")
    if not os.path.isfile(path):
        raise FileNotFoundError(f"找不到 K 线数据文件: {path}")

    df = pd.read_csv(path)
    required = {"timestamp", "open", "high", "low", "close"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"数据缺少必要列: {missing}")

    if "volume" not in df.columns:
        df["volume"] = 0.0

    if not pd.api.types.is_datetime64_any_dtype(df["timestamp"]):
        df["timestamp"] = pd.to_datetime(df["timestamp"])

    df = df.sort_values("timestamp").reset_index(drop=True)
    return df


def filter_by_time(df, start=None, end=None):
    if start is not None:
        start = pd.to_datetime(start)
        df = df[df["timestamp"] >= start]
    if end is not None:
        end = pd.to_datetime(end)
        df = df[df["timestamp"] <= end]
    return df.reset_index(drop=True)
