import os
import random
import datetime
import numpy as np
import pandas as pd


OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def generate_random_walk_bars(start, end, freq_minutes=1, initial_price=100.0,
                              volatility=0.003, drift=0.0, seed=42):
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start=start, end=end, freq=f"{freq_minutes}min")
    n = len(idx)
    if n == 0:
        return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])

    rets = rng.normal(drift * freq_minutes / (24 * 60), volatility * np.sqrt(freq_minutes / (24 * 60)), size=n)
    close = initial_price * np.exp(np.cumsum(rets))

    opens = np.empty(n)
    highs = np.empty(n)
    lows = np.empty(n)
    volumes = np.empty(n)
    opens[0] = close[0] * (1 + rng.uniform(-0.001, 0.001))
    for i in range(1, n):
        opens[i] = close[i - 1] * (1 + rng.uniform(-0.0005, 0.0005))
    for i in range(n):
        hi = max(opens[i], close[i]) * (1 + abs(rng.normal(0, volatility * 0.5)))
        lo = min(opens[i], close[i]) * (1 - abs(rng.normal(0, volatility * 0.5)))
        highs[i] = hi
        lows[i] = lo
        volumes[i] = max(0, rng.normal(1000, 300))

    df = pd.DataFrame({
        "timestamp": idx,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": close,
        "volume": volumes,
    })
    return df


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    now = datetime.datetime.now()
    start = (now - datetime.timedelta(days=60)).strftime("%Y-%m-%d")
    end = now.strftime("%Y-%m-%d %H:%M:%S")

    symbols = {
        "BTCUSDT": {"initial_price": 65000.0, "volatility": 0.005},
        "ETHUSDT": {"initial_price": 3200.0, "volatility": 0.006},
        "AAPL": {"initial_price": 180.0, "volatility": 0.0025},
        "TSLA": {"initial_price": 240.0, "volatility": 0.004},
    }

    for name, cfg in symbols.items():
        df = generate_random_walk_bars(
            start=start,
            end=end,
            freq_minutes=1,
            initial_price=cfg["initial_price"],
            volatility=cfg["volatility"],
            seed=hash(name) & 0xFFFF,
        )
        path = os.path.join(OUTPUT_DIR, f"{name}.csv")
        df.to_csv(path, index=False)
        print(f"[OK] 生成 {path}，共 {len(df)} 条记录")


if __name__ == "__main__":
    main()
