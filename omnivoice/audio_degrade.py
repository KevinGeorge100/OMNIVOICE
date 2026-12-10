"""Telephone-channel degradation for Experiment A stage 2 (OV-065). No provider calls, no new dependency.

A recording is made narrowband the way a G.711 phone leg does it: resample to 8 kHz, mu-law encode and
decode, then bring it back to 16 kHz for the STT. Noise is added after the codec at a stated
signal-to-noise ratio, measured against the speech's own RMS, with a seeded generator so a run can be
repeated exactly. The SNR levels are fixed here before any data exist.
"""
import io
import wave

import numpy as np

from .audio import mulaw_decode, mulaw_encode

CONDITIONS = {"clean": None, "narrowband": None, "snr20": 20.0, "snr10": 10.0, "snr5": 5.0}


def read_wav(data: bytes) -> tuple[np.ndarray, int]:
    with wave.open(io.BytesIO(data), "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError("only 16-bit PCM WAV is supported")
        channels, rate = w.getnchannels(), w.getframerate()
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float64)
    if channels > 1:
        pcm = pcm.reshape(-1, channels).mean(axis=1)
    return pcm, rate


def write_wav(samples: np.ndarray, rate: int) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(np.clip(np.rint(samples), -32768, 32767).astype("<i2").tobytes())
    return out.getvalue()


def lowpass(samples: np.ndarray, rate: int, cutoff_hz: float, taps: int = 255) -> np.ndarray:
    """Windowed-sinc FIR low-pass (Hamming), zero phase via a centred convolution."""
    m = np.arange(taps) - (taps - 1) / 2
    h = np.sinc(2 * cutoff_hz / rate * m) * np.hamming(taps)
    h /= h.sum()
    return np.convolve(samples, h, mode="same")


def resample(samples: np.ndarray, src: int, dst: int) -> np.ndarray:
    if src == dst or len(samples) == 0:
        return samples.copy()
    if dst < src:  # low-pass below the target Nyquist (telephone band edge 3.4 kHz at 8 kHz) before decimating
        samples = lowpass(samples, src, min(3400.0, 0.425 * dst))
    n = max(1, round(len(samples) * dst / src))
    return np.interp(np.linspace(0, len(samples) - 1, n), np.arange(len(samples)), samples)


def narrowband(samples: np.ndarray, rate: int, out_rate: int = 16000) -> np.ndarray:
    low = np.clip(np.rint(resample(samples, rate, 8000)), -32768, 32767).astype("<i2")
    coded = np.frombuffer(mulaw_decode(mulaw_encode(low.tobytes())), dtype="<i2").astype(np.float64)
    return resample(coded, 8000, out_rate)


def add_noise(samples: np.ndarray, snr_db: float, seed: int) -> np.ndarray:
    rms = float(np.sqrt(np.mean(samples**2))) if len(samples) else 0.0
    if rms == 0.0:
        return samples.copy()
    noise = np.random.default_rng(seed).standard_normal(len(samples))
    noise *= rms / (10 ** (snr_db / 20)) / float(np.sqrt(np.mean(noise**2)))
    return samples + noise


def degrade(wav_bytes: bytes, condition: str, seed: int = 0) -> bytes:
    """Return 16 kHz mono WAV bytes for the named condition."""
    if condition not in CONDITIONS:
        raise ValueError(f"unknown condition {condition!r}")
    samples, rate = read_wav(wav_bytes)
    if condition == "clean":
        return write_wav(resample(samples, rate, 16000), 16000)
    out = narrowband(samples, rate)
    if CONDITIONS[condition] is not None:
        out = add_noise(out, CONDITIONS[condition], seed)
    return write_wav(out, 16000)


def measured_snr_db(clean: np.ndarray, noisy: np.ndarray) -> float:
    noise = noisy - clean
    return 20 * float(np.log10(np.sqrt(np.mean(clean**2)) / np.sqrt(np.mean(noise**2))))
