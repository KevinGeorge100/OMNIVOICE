import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from omnivoice.audio_degrade import add_noise, degrade, measured_snr_db, narrowband, read_wav, write_wav

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import run_experiment_a_stage2 as stage2  # noqa: E402


def tone(rate=16000, seconds=0.5, hz=440):
    t = np.arange(int(rate * seconds)) / rate
    return 8000 * np.sin(2 * np.pi * hz * t)


def test_wav_roundtrip_and_clean_keeps_16k():
    out, rate = read_wav(degrade(write_wav(tone(), 16000), "clean"))
    assert rate == 16000 and len(out) == len(tone())


def test_narrowband_removes_high_frequency():
    hi = tone(hz=6000)
    assert np.sqrt(np.mean(narrowband(hi, 16000) ** 2)) < 0.2 * np.sqrt(np.mean(hi**2))
    lo = tone(hz=500)
    assert np.sqrt(np.mean(narrowband(lo, 16000) ** 2)) > 0.8 * np.sqrt(np.mean(lo**2))


@pytest.mark.parametrize("snr", [20.0, 10.0, 5.0])
def test_noise_hits_target_snr_and_is_seeded(snr):
    clean = tone()
    noisy = add_noise(clean, snr, seed=3)
    assert abs(measured_snr_db(clean, noisy) - snr) < 0.1
    assert np.array_equal(noisy, add_noise(clean, snr, seed=3))
    assert not np.array_equal(noisy, add_noise(clean, snr, seed=4))


def test_unknown_condition_and_silence():
    with pytest.raises(ValueError):
        degrade(write_wav(tone(), 16000), "snr99")
    assert np.all(add_noise(np.zeros(100), 10, 0) == 0)


def test_runner_plan_counts_and_run_uses_injected_transcriber(tmp_path):
    (tmp_path / "a.wav").write_bytes(write_wav(tone(), 16000))
    rows = [{"audio_file": "a.wav", "speaker": "S01"}, {"audio_file": "gone.wav", "speaker": "S01"}]
    jobs, missing = stage2.plan(rows, tmp_path, ["clean", "snr5"])
    assert len(jobs) == 2 and missing == ["gone.wav"]

    async def fake(wav):
        return SimpleNamespace(text="yes confirm")

    out = asyncio.run(stage2.run(jobs, tmp_path, fake))
    assert [r["condition"] for r in out] == ["clean", "snr5"] and out[0]["transcript"] == "yes confirm"
