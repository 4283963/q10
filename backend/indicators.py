import warnings
import pandas as pd
import numpy as np


def calc_ma(series, window):
    if series is None or len(series) == 0:
        return pd.Series(dtype=float)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        return series.rolling(window=window, min_periods=min(window, len(series))).mean()


def calc_ema(series, span):
    if series is None or len(series) == 0:
        return pd.Series(dtype=float)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        return series.ewm(span=span, adjust=False, ignore_na=True).mean()


def calc_macd(series, fast=12, slow=26, signal=9):
    if series is None or len(series) < max(fast, slow, signal):
        empty = pd.Series(np.nan, index=series.index if series is not None else [], dtype=float)
        return empty, empty, empty
    ema_fast = calc_ema(series, fast)
    ema_slow = calc_ema(series, slow)
    dif = ema_fast - ema_slow
    dea = calc_ema(dif, signal)
    histogram = 2 * (dif - dea)
    return dif, dea, histogram


def add_indicators(df, ma_windows=None, macd_params=None):
    df = df.copy()
    if df.empty:
        df["dif"] = pd.Series(dtype=float)
        df["dea"] = pd.Series(dtype=float)
        df["macd"] = pd.Series(dtype=float)
        return df

    ma_windows = ma_windows or [5, 10, 20, 60]
    macd_params = macd_params or {"fast": 12, "slow": 26, "signal": 9}

    for w in ma_windows:
        df[f"ma{w}"] = calc_ma(df["close"], w)

    dif, dea, hist = calc_macd(
        df["close"],
        fast=macd_params.get("fast", 12),
        slow=macd_params.get("slow", 26),
        signal=macd_params.get("signal", 9),
    )
    df["dif"] = dif
    df["dea"] = dea
    df["macd"] = hist
    return df
