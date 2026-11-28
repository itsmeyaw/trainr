"""ElevenLabs request shapes, without calling ElevenLabs."""

import json

import numpy as np

from trainr import voice_io


def test_speak_asks_for_16k_pcm_and_decodes_it(monkeypatch):
    sent = {}

    def fake(path, body, ctype):
        sent.update(path=path, body=json.loads(body))
        return (np.array([0, 16384, -16384], dtype=np.int16)).tobytes()

    monkeypatch.setattr(voice_io, "_post", fake)
    x = voice_io.speak("Hello.", "VOICE", {"stability": 0.5})
    assert sent["path"] == "/text-to-speech/VOICE?output_format=pcm_16000"
    assert sent["body"]["text"] == "Hello." and sent["body"]["voice_settings"] == {"stability": 0.5}
    assert np.allclose(x, [0, 0.5, -0.5])


def test_transcribe_sends_a_wav_with_model_and_language(monkeypatch):
    sent = {}

    def fake(path, body, ctype):
        sent.update(path=path, body=body, ctype=ctype)
        return b'{"text": " I barely leave the flat. "}'

    monkeypatch.setattr(voice_io, "_post", fake)
    assert voice_io.transcribe(np.zeros(1600, dtype=np.float32)) == "I barely leave the flat."
    assert sent["path"] == "/speech-to-text" and sent["ctype"].startswith("multipart/form-data; boundary=")
    assert b'name="model_id"\r\n\r\nscribe_v1' in sent["body"] and b"RIFF" in sent["body"]
