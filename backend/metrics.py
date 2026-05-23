import warnings
import numpy as np
import pandas as pd


def calc_metrics(df, trades, initial_capital, bar_seconds=60):
    nav_raw = df["nav"].values if "nav" in df.columns else np.array([])
    if nav_raw is None or len(nav_raw) == 0:
        return {
            "initial_capital": round(float(initial_capital), 2),
            "final_nav": round(float(initial_capital), 2),
            "total_return_pct": 0.0,
            "annual_return_pct": 0.0,
            "max_drawdown_pct": 0.0,
            "max_drawdown_start": None,
            "max_drawdown_end": None,
            "volatility_pct": 0.0,
            "sharpe_ratio": 0.0,
            "total_trades": len(trades or []),
            "winning_trades": 0,
            "losing_trades": 0,
            "win_rate_pct": 0.0,
            "avg_trade_pnl_pct": 0.0,
        }

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)

        nav = nav_raw.astype(float)
        n = len(nav)
        if n == 0:
            return {}

        peak = np.maximum.accumulate(nav)
        peak_safe = np.where(peak == 0, np.nan, peak)
        drawdown = (nav - peak_safe) / peak_safe
        drawdown = np.nan_to_num(drawdown, nan=0.0, posinf=0.0, neginf=0.0)

        max_drawdown = float(np.min(drawdown))
        max_drawdown_end_idx = int(np.argmin(drawdown))
        if max_drawdown_end_idx < 0 or max_drawdown_end_idx >= n:
            max_drawdown_end_idx = n - 1

        segment = nav[: max_drawdown_end_idx + 1]
        max_drawdown_start_idx = int(np.argmax(segment)) if len(segment) > 0 else 0
        if max_drawdown_start_idx < 0 or max_drawdown_start_idx >= n:
            max_drawdown_start_idx = 0

        final_nav = float(nav[-1])
        total_return = (final_nav - initial_capital) / initial_capital if initial_capital > 0 else 0.0

        total_bars = len(df)
        bars_per_day = (24 * 60 * 60) / bar_seconds
        years = total_bars / bars_per_day / 365.0 if total_bars > 0 else 0.0
        if years > 0 and initial_capital > 0 and final_nav > 0:
            annual_return = (final_nav / initial_capital) ** (1.0 / years) - 1.0
        else:
            annual_return = 0.0

        nav_safe = np.where(nav[:-1] == 0, np.nan, nav[:-1])
        rets = np.diff(nav) / nav_safe
        rets = rets[~np.isnan(rets) & ~np.isinf(rets)]
        volatility = float(np.std(rets) * np.sqrt(bars_per_day * 365)) if len(rets) > 1 else 0.0
        sharpe = float(annual_return / volatility) if volatility > 0 else 0.0

    wins = 0
    losses = 0
    pnl_list = []
    buy_price = None
    for t in trades or []:
        if t["type"] == "buy":
            buy_price = t["exec_price"]
        elif t["type"] == "sell" and buy_price is not None:
            pnl = (t["exec_price"] - buy_price) / buy_price if buy_price != 0 else 0.0
            pnl_list.append(pnl)
            if pnl > 0:
                wins += 1
            else:
                losses += 1
            buy_price = None

    win_rate = (wins / (wins + losses)) if (wins + losses) > 0 else 0.0
    avg_pnl = float(np.mean(pnl_list) * 100) if pnl_list else 0.0

    ts_start = df["timestamp"].iloc[max_drawdown_start_idx]
    ts_end = df["timestamp"].iloc[max_drawdown_end_idx]

    result = {
        "initial_capital": round(float(initial_capital), 2),
        "final_nav": round(final_nav, 2),
        "total_return_pct": round(float(total_return * 100), 2),
        "annual_return_pct": round(float(annual_return * 100), 2),
        "max_drawdown_pct": round(max_drawdown * 100, 2),
        "max_drawdown_start": ts_start.isoformat() if pd.notna(ts_start) else None,
        "max_drawdown_end": ts_end.isoformat() if pd.notna(ts_end) else None,
        "volatility_pct": round(volatility * 100, 2),
        "sharpe_ratio": round(sharpe, 3),
        "total_trades": len(trades or []),
        "winning_trades": wins,
        "losing_trades": losses,
        "win_rate_pct": round(win_rate * 100, 2),
        "avg_trade_pnl_pct": round(avg_pnl, 2),
    }
    return result
