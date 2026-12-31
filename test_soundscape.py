import os
import tempfile
import unittest
import wave

import soundscape


class TestSoundscape(unittest.TestCase):
    def test_parse_preset_and_custom_mix(self):
        preset = soundscape.parse_mix("deep-work")
        self.assertIn("rain", preset)
        custom = soundscape.parse_mix("rain:0.8,drone:0.4")
        self.assertEqual(custom["rain"], 0.8)
        self.assertEqual(custom["drone"], 0.4)
        with self.assertRaises(ValueError):
            soundscape.parse_mix("laser:0.5")

    def test_synthesize_is_deterministic_and_bounded(self):
        mix = soundscape.parse_mix("rain:0.5,binaural:0.3,vinyl:0.2")
        l1, r1 = soundscape.synthesize(mix, duration=0.5, sample_rate=8000, seed=7)
        l2, r2 = soundscape.synthesize(mix, duration=0.5, sample_rate=8000, seed=7)
        self.assertEqual(len(l1), 4000)
        self.assertEqual(l1, l2)
        self.assertEqual(r1, r2)
        self.assertLessEqual(max(abs(x) for x in l1 + r1), 1.0)
        self.assertGreater(max(abs(x) for x in l1), 0.01)

    def test_write_wav_creates_valid_stereo_file(self):
        mix = soundscape.parse_mix("cosmic-sleep")
        left, right = soundscape.synthesize(mix, duration=0.25, sample_rate=8000)
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "test.wav")
            soundscape.write_wav(out, left, right, sample_rate=8000)
            with wave.open(out, "rb") as wf:
                self.assertEqual(wf.getnchannels(), 2)
                self.assertEqual(wf.getsampwidth(), 2)
                self.assertEqual(wf.getframerate(), 8000)
                self.assertEqual(wf.getnframes(), 2000)


if __name__ == "__main__":
    unittest.main()
