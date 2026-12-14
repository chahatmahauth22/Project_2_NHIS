import unittest
from core.engine import Engine
from services import voice
from services.ai_assistant import AIAssistant


class SpokenMaths(unittest.TestCase):
    def test_number_words(self):
        self.assertEqual(voice.normalize_spoken("twelve plus twenty five"), "12 plus 25")
        self.assertEqual(voice.normalize_spoken("two lakh fifty thousand divided by five"), "250000 divided by 5")
        self.assertEqual(voice.normalize_spoken("5 into 3"), "5 * 3")

    def test_offline_assistant_computes(self):
        ai = AIAssistant(Engine(), key="")
        r = ai.ask("twelve plus five times three")
        self.assertTrue(r.ok)
        self.assertEqual(r.result, "27")
        self.assertEqual(ai.ask("what is 25% of 800").result, "200")


if __name__ == "__main__":
    unittest.main()
