"""Verify Soul defaults to a clean cute female voice."""

from __future__ import annotations

import numpy as np

from ultron import ultron_voice


def test_cute_female_voice_defaults(monkeypatch):
    monkeypatch.delenv("ULTRON_FX", raising=False)
    assert ultron_voice.VOICE == "en-US-AnaNeural"
    assert ultron_voice.HINDI_VOICE == "hi-IN-SwaraNeural"
    tone = np.sin(2 * np.pi * 440 * np.arange(2400) / 24000).astype(np.float32) * 0.4
    assert np.allclose(ultron_voice.fx(tone, 24000), tone)
