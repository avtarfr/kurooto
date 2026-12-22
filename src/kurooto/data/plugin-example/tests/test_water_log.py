import unittest
from pathlib import Path

from kurooto.selfbuild.testing import Plugin

HERE = Path(__file__).resolve().parents[1]


class WaterLogTest(unittest.TestCase):
    def setUp(self):
        self.k = Plugin(HERE)
        self.addCleanup(self.k.close)

    def test_it_loads_with_exactly_its_card(self):
        self.assertEqual(self.k.errors(), [])

    def test_glasses_add_up(self):
        self.assertIn("1 of 8", self.k.say("/water"))
        self.assertIn("3 of 8", self.k.say("I drank 2 glasses of water"))

    def test_a_wrong_word_says_how(self):
        self.assertIn("/water 2", self.k.say("/water lots"))

    def test_the_evening_message_only_when_short(self):
        self.k.say("/water 5")
        self.k.run("water_log:evening")
        self.assertIn("3 glasses short", self.k.sent[-1])
        self.k.say("/water 3")
        self.k.sent.clear()
        self.k.run("water_log:evening")
        self.assertEqual(self.k.sent, [])


if __name__ == "__main__":
    unittest.main()
