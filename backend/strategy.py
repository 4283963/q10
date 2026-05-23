import warnings
import pandas as pd
import numpy as np

from .slippage import SlippageSimulator


def generate_ma_macd_signals(df, params):
    fast_ma = params.get("fast_ma", 5)
    slow_ma = params.get("slow_ma", 20)
    use_ma = params.get("use_ma", True)
    use_macd = params.get("use_macd", True)

    if df.empty:
        return pd.Series(dtype=int)

    signals = pd.Series(0, index=df.index, dtype=int)

    if use_ma:
        fast_col = f"ma{fast_ma}"
        slow_col = f"ma{slow_ma}"
        if fast_col in df.columns and slow_col in df.columns:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                ma_cross_up = (df[fast_col] > df[slow_col]) & \
                              (df[fast_col].shift(1) <= df[slow_col].shift(1))
                ma_cross_down = (df[fast_col] < df[slow_col]) & \
                                (df[fast_col].shift(1) >= df[slow_col].shift(1))
                signals = signals + ma_cross_up.fillna(False).astype(int) - ma_cross_down.fillna(False).astype(int)

    if use_macd and "dif" in df.columns and "dea" in df.columns:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            macd_cross_up = (df["dif"] > df["dea"]) & \
                            (df["dif"].shift(1) <= df["dea"].shift(1))
            macd_cross_down = (df["dif"] < df["dea"]) & \
                              (df["dif"].shift(1) >= df["dea"].shift(1))
            signals = signals + macd_cross_up.fillna(False).astype(int) - macd_cross_down.fillna(False).astype(int)

    result = pd.Series(0, index=df.index, dtype=int)
    result[signals > 0] = 1
    result[signals < 0] = -1
    return result


def run_backtest(df, params, slippage_sim=None, initial_capital=100000.0,
                 commission_bps=3.0, bar_seconds=60):
    if slippage_sim is None:
        slippage_sim = SlippageSimulator()

    df = df.copy().reset_index(drop=True)
    n = len(df)
    signals = generate_ma_macd_signals(df, params)

    capital = float(initial_capital)
    position = 0.0
    nav = np.empty(n, dtype=float)
    cash_curve = np.empty(n, dtype=float)
    position_curve = np.empty(n, dtype=float)
    trades = []

    comm_ratio = commission_bps / 10000.0

    for i in range(n):
        price = float(df["close"].iloc[i])
        signal = int(signals.iloc[i])

        if signal != 0 and i + 1 < n:
            exec_info = slippage_sim.simulate_execution(
                signal_bar_idx=i,
                signal_price=price,
                is_buy=(signal > 0),
                bar_seconds=bar_seconds,
                max_bars_ahead=n - i - 1,
            )
            exec_idx = min(exec_info["exec_bar_idx"], n - 1)
            exec_price = exec_info["exec_price"]

            if signal > 0 and position <= 0:
                if capital > 0 and exec_price > 0:
                    shares = (capital / (1 + comm_ratio)) / exec_price
                    cost = shares * exec_price
                    commission = cost * comm_ratio
                    capital -= (cost + commission)
                    position += shares
                    trades.append({
                        "type": "buy",
                        "signal_index": i,
                        "exec_index": exec_idx,
                        "signal_time": df["timestamp"].iloc[i].isoformat(),
                        "exec_time": df["timestamp"].iloc[exec_idx].isoformat(),
                        "signal_price": round(price, 4),
                        "exec_price": round(exec_price, 4),
                        "shares": round(shares, 6),
                        "commission": round(commission, 2),
                        "latency_bars": exec_info["latency_bars"],
                    })
            elif signal < 0 and position > 0:
                if exec_price > 0:
                    revenue = position * exec_price
                    commission = revenue * comm_ratio
                    capital += (revenue - commission)
                    trades.append({
                        "type": "sell",
                        "signal_index": i,
                        "exec_index": exec_idx,
                        "signal_time": df["timestamp"].iloc[i].isoformat(),
                        "exec_time": df["timestamp"].iloc[exec_idx].isoformat(),
                        "signal_price": round(price, 4),
                        "exec_price": round(exec_price, 4),
                        "shares": round(position, 6),
                        "commission": round(commission, 2),
                        "latency_bars": exec_info["latency_bars"],
                    })
                    position = 0.0

        cash_curve[i] = capital
        position_curve[i] = position
        nav[i] = capital + position * price

    df["nav"] = nav
    df["cash"] = cash_curve
    df["position"] = position_curve

    final_nav = float(nav[-1]) if n > 0 else float(initial_capital)
    total_return = (final_nav - initial_capital) / initial_capital if initial_capital > 0 else 0.0

    metrics = {
        "initial_capital": initial_capital,
        "final_nav": round(float(final_nav), 2),
        "total_return_pct": round(float(total_return * 100), 2),
        "total_trades": len(trades),
    }

    return {
        "df": df,
        "trades": trades,
        "metrics": metrics,
    }
