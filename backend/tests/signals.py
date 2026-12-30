"""Synthetic test signals. All return float32 mono in [-1, 1]."""

import numpy as np

SR = 48000


def _t(seconds: float, sample_rate: int = SR) -> np.ndarray:
    return np.arange(int(sample_rate * seconds)) / sample_rate


def pure(hz: float, seconds: float = 0.1, sample_rate: int = SR) -> np.ndarray:
    return (0.5 * np.sin(2 * np.pi * hz * _t(seconds, sample_rate))).astype(np.float32)


def strong_harmonics(hz: float, seconds: float = 0.1, sample_rate: int = SR) -> np.ndarray:
    """Harmonics 1-8 with amplitude 1/n, like a bright voice."""
    t = _t(seconds, sample_rate)
    x = sum(
        (1 / n) * np.sin(2 * np.pi * hz * n * t) for n in range(1, 9) if hz * n < sample_rate / 2
    )
    return (0.3 * x).astype(np.float32)


def weak_fundamental(hz: float, seconds: float = 0.1, sample_rate: int = SR) -> np.ndarray:
    """Fundamental at 10% of harmonics 2-6. The classic way to fool a detector by one octave."""
    t = _t(seconds, sample_rate)
    x = 0.1 * np.sin(2 * np.pi * hz * t) + sum(
        np.sin(2 * np.pi * hz * n * t) for n in range(2, 7) if hz * n < sample_rate / 2
    )
    return (0.15 * x).astype(np.float32)


def silence(seconds: float = 0.1, sample_rate: int = SR) -> np.ndarray:
    return np.zeros(int(sample_rate * seconds), dtype=np.float32)


def white_noise(seconds: float = 0.1, sample_rate: int = SR, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return (0.3 * rng.standard_normal(int(sample_rate * seconds))).astype(np.float32)


KINDS = {"pure": pure, "strong_harmonics": strong_harmonics, "weak_fundamental": weak_fundamental}
