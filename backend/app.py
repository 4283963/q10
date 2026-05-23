import os
import json
import warnings
import logging
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed

warnings.filterwarnings("ignore", category=RuntimeWarning)
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", message=".*pandas.*")
logging.getLogger("werkzeug").setLevel(logging.ERROR)

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

from .data_loader import list_available_symbols, load_kline, filter_by_time
from .indicators import add_indicators
from .strategy import run_backtest
from .metrics import calc_metrics
from .slippage import SlippageSimulator


_executor = ThreadPoolExecutor(max_workers=4)


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)
FRONTEND_DIR = os.path.join(PROJECT_DIR, "frontend")


app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")
CORS(app)


def _serialize_df(df, max_rows=5000):
    if df is None or len(df) == 0:
        return {"columns": [], "data": []}
    n = len(df)
    step = max(1, n // max_rows) if n > max_rows else 1
    sampled = df.iloc[::step].copy()
    sampled = sampled.where(~sampled.isna(), None)
    columns = list(sampled.columns)
    data = []
    for _, row in sampled.iterrows():
        rec = {}
        for col in columns:
            v = row[col]
            if col == "timestamp":
                rec[col] = v.isoformat() if hasattr(v, "isoformat") else str(v)
            elif v is None:
                rec[col] = None
            else:
                try:
                    rec[col] = float(v)
                except (TypeError, ValueError):
                    rec[col] = None if pd_isna(v) else str(v)
        data.append(rec)
    return {"columns": columns, "data": data, "total_rows": n, "step": step}


def pd_isna(v):
    try:
        import pandas as pd
        return bool(pd.isna(v))
    except Exception:
        return v is None


@app.route("/")
def index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/api/symbols", methods=["GET"])
def api_symbols():
    return jsonify({"symbols": list_available_symbols()})


@app.route("/api/kline", methods=["GET"])
def api_kline():
    symbol = request.args.get("symbol", "").strip()
    if not symbol:
        return jsonify({"error": "symbol 不能为空"}), 400
    try:
        df = load_kline(symbol)
        start = request.args.get("start")
        end = request.args.get("end")
        df = filter_by_time(df, start, end)
        return jsonify(_serialize_df(df))
    except Exception as e:
        return jsonify({"error": str(e)}), 500


def _build_signal_lists(trades):
    buy_signals = []
    sell_signals = []
    for t in trades:
        entry = {
            "time": t["exec_time"],
            "price": t["exec_price"],
            "signal_time": t["signal_time"],
            "signal_price": t["signal_price"],
            "latency_bars": t["latency_bars"],
            "commission": t["commission"],
            "shares": t["shares"],
        }
        if t["type"] == "buy":
            buy_signals.append(entry)
        else:
            sell_signals.append(entry)
    return buy_signals, sell_signals


def _run_single_backtest(symbol, payload, label="A"):
    df = load_kline(symbol)
    start = payload.get("start")
    end = payload.get("end")
    df = filter_by_time(df, start, end)

    ma_params = payload.get("ma", {}) or {}
    macd_params = payload.get("macd", {}) or {}
    strategy_params = payload.get("strategy", {}) or {}

    ma_fast = int(ma_params.get("fast", 5))
    ma_slow = int(ma_params.get("slow", 20))
    macd_fast = int(macd_params.get("fast", 12))
    macd_slow = int(macd_params.get("slow", 26))
    macd_signal = int(macd_params.get("signal", 9))

    use_ma = bool(strategy_params.get("use_ma", True))
    use_macd = bool(strategy_params.get("use_macd", True))

    slippage_cfg = payload.get("slippage", {}) or {}
    seed = payload.get("seed")
    slippage_sim = SlippageSimulator(
        latency_ms=int(slippage_cfg.get("latency_ms", 0)),
        latency_jitter_ms=int(slippage_cfg.get("latency_jitter_ms", 0)),
        slippage_bps=float(slippage_cfg.get("slippage_bps", 0)),
        slippage_jitter_bps=float(slippage_cfg.get("slippage_jitter_bps", 0)),
        seed=seed,
    )

    initial_capital = float(payload.get("initial_capital", 100000))
    commission_bps = float(payload.get("commission_bps", 3.0))
    bar_seconds = int(payload.get("bar_seconds", 60))

    ma_windows = sorted({ma_fast, ma_slow, 5, 10, 20, 60})
    df_ind = add_indicators(
        df,
        ma_windows=ma_windows,
        macd_params={"fast": macd_fast, "slow": macd_slow, "signal": macd_signal},
    )

    strategy_params_full = {
        "fast_ma": ma_fast,
        "slow_ma": ma_slow,
        "use_ma": use_ma,
        "use_macd": use_macd,
    }

    result = run_backtest(
        df_ind,
        strategy_params_full,
        slippage_sim=slippage_sim,
        initial_capital=initial_capital,
        commission_bps=commission_bps,
        bar_seconds=bar_seconds,
    )

    metrics = calc_metrics(result["df"], result["trades"], initial_capital, bar_seconds)

    buy_signals, sell_signals = _build_signal_lists(result["trades"])

    return {
        "label": label,
        "symbol": symbol,
        "kline": _serialize_df(result["df"], max_rows=8000),
        "metrics": metrics,
        "trades": result["trades"],
        "buy_signals": buy_signals,
        "sell_signals": sell_signals,
        "ma_fast": ma_fast,
        "ma_slow": ma_slow,
        "macd_fast": macd_fast,
        "macd_slow": macd_slow,
        "macd_signal": macd_signal,
        "use_ma": use_ma,
        "use_macd": use_macd,
    }


@app.route("/api/backtest", methods=["POST"])
def api_backtest():
    payload = request.get_json(force=True, silent=True) or {}
    symbol = payload.get("symbol", "").strip()
    if not symbol:
        return jsonify({"error": "symbol 不能为空"}), 400

    try:
        response = _run_single_backtest(symbol, payload, label="A")
        return jsonify(response)
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/backtest/compare", methods=["POST"])
def api_backtest_compare():
    payload = request.get_json(force=True, silent=True) or {}
    symbol = payload.get("symbol", "").strip()
    if not symbol:
        return jsonify({"error": "symbol 不能为空"}), 400

    config_a = payload.get("strategy_a")
    config_b = payload.get("strategy_b")
    if not config_a or not config_b:
        return jsonify({"error": "必须提供 strategy_a 和 strategy_b 两套参数"}), 400

    base_payload = {k: v for k, v in payload.items()
                    if k not in ("strategy_a", "strategy_b")}

    payload_a = {**base_payload, **config_a}
    payload_b = {**base_payload, **config_b}

    try:
        future_a = _executor.submit(_run_single_backtest, symbol, payload_a, "A")
        future_b = _executor.submit(_run_single_backtest, symbol, payload_b, "B")

        result_a = None
        result_b = None
        errors = []
        for fut in as_completed([future_a, future_b]):
            try:
                res = fut.result()
                if res["label"] == "A":
                    result_a = res
                else:
                    result_b = res
            except Exception as ex:
                errors.append(str(ex))

        if result_a is None and result_b is None:
            return jsonify({"error": "两条回测均失败: " + "; ".join(errors)}), 500

        response = {
            "symbol": symbol,
            "strategy_a": result_a,
            "strategy_b": result_b,
            "errors": errors,
        }
        return jsonify(response)
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


def main():
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", 5000))
    app.run(host=host, port=port, debug=True)


if __name__ == "__main__":
    main()
