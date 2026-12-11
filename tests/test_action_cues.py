import unittest

import numpy as np

from pose_module.action_cues import ActionCueAnalyzer


def pose():
    points = np.zeros((1, 1, 17, 3), dtype=np.float32)
    for index, y, x in ((5, .3, .4), (6, .3, .6), (11, .6, .43), (12, .6, .57),
                        (13, .85, .43), (14, .85, .57), (9, .55, .38), (10, .55, .62)):
        points[0, 0, index] = (y, x, .95)
    return points


class ActionCueTests(unittest.TestCase):
    def test_neutral_posture(self):
        self.assertEqual(ActionCueAnalyzer().analyze(pose(), 1)["label"], "Upright / neutral")

    def test_hands_raised(self):
        points = pose()
        points[0, 0, 9, 0] = .18
        points[0, 0, 10, 0] = .18
        self.assertEqual(ActionCueAnalyzer().analyze(points, 1)["label"], "Both hands raised")

    def test_low_stance(self):
        points = pose()
        points[0, 0, 13, 0] = .7
        points[0, 0, 14, 0] = .7
        self.assertEqual(ActionCueAnalyzer().analyze(points, 1)["label"], "Low stance / crouching")

    def test_missing_torso_returns_unclear(self):
        points = pose()
        points[0, 0, 11, 2] = 0
        self.assertEqual(ActionCueAnalyzer().analyze(points, 1)["level"], "unclear")


if __name__ == "__main__":
    unittest.main()
