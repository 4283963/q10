import random
import numpy as np


class SlippageSimulator:
    def __init__(self, latency_ms=0, latency_jitter_ms=0,
                 slippage_bps=0, slippage_jitter_bps=0,
                 seed=None):
        self.latency_ms = max(0, int(latency_ms))
        self.latency_jitter_ms = max(0, int(latency_jitter_ms))
        self.slippage_bps = float(slippage_bps)
        self.slippage_jitter_bps = float(slippage_jitter_bps)
        self._rng = random.Random(seed)
        self._np_rng = np.random.default_rng(seed)

    def sample_latency_ms(self):
        base = self.latency_ms
        jitter = self.latency_jitter_ms
        if jitter <= 0:
            return base
        return int(base + self._rng.uniform(-jitter, jitter))

    def sample_latency_bars(self, bar_seconds=60):
        ms = self.sample_latency_ms()
        return max(0, int(round(ms / bar_seconds)))

    def sample_slippage_ratio(self, is_buy):
        base = self.slippage_bps / 10000.0
        jitter = self.slippage_jitter_bps / 10000.0
        noise = self._rng.uniform(-jitter, jitter) if jitter > 0 else 0.0
        ratio = base + noise
        return ratio if is_buy else -ratio

    def apply_slippage(self, price, is_buy):
        ratio = self.sample_slippage_ratio(is_buy)
        return price * (1.0 + ratio)

    def simulate_execution(self, signal_bar_idx, signal_price, is_buy,
                           bar_seconds=60, max_bars_ahead=20):
        latency_bars = self.sample_latency_bars(bar_seconds)
        latency_bars = min(latency_bars, max_bars_ahead)
        exec_bar_idx = signal_bar_idx + latency_bars
        exec_price = self.apply_slippage(signal_price, is_buy)
        return {
            "signal_bar_idx": signal_bar_idx,
            "exec_bar_idx": exec_bar_idx,
            "latency_bars": latency_bars,
            "exec_price": exec_price,
        }
