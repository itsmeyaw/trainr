import numpy as np

from trainr_agent.timing import Preflight, first_sound


def test_preflight_offers_the_words_once_the_student_stops_and_keeps_the_final_in_step():
    p = Preflight()
    assert p.on_interim("And how have") is None  # still speaking: nothing to start a reply on
    assert p.stop() == "And how have"
    assert p.on_interim("And how have you been sleeping?") == "And how have you been sleeping?"  # the last words came late
    assert p.stop() is None  # already offered
    assert p.on_final("and how have you been sleeping?") == "And how have you been sleeping?"  # same words: LiveKit keeps its reply
    p.started()
    p.on_interim("Any pain")
    assert p.stop() == "Any pain"
    assert p.on_final("Any pain? Or aches?") == "Any pain? Or aches?"  # more words, and a question mark the controller counts
    assert p.so_far() == "And how have you been sleeping? Any pain? Or aches?"
    p.reset()
    assert p.on_interim("Hello") is None and p.so_far() == "Hello"


def test_first_sound_keeps_the_sigh_and_drops_the_breath_after_it():
    rate = 24000
    tone = lambda s: (np.sin(np.arange(int(s * rate)) / 3) * 8000).astype(np.int16)
    x = np.concatenate([np.zeros(int(0.1 * rate), np.int16), tone(0.5), np.zeros(int(0.4 * rate), np.int16), tone(0.2)])
    assert abs(len(first_sound(x, rate)) / rate - 0.58) < 0.015  # 20 ms before the 0.5 s sound, 60 ms after
    assert len(first_sound(np.zeros(rate, np.int16), rate)) == 0
