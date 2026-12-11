import tempfile
import threading
import unittest
import json
from pathlib import Path
from unittest.mock import Mock, patch

import cv2
import numpy as np

from ui import app as demo


class BrowserEnrollmentTests(unittest.TestCase):
    def setUp(self):
        _, encoded = cv2.imencode(".jpg", np.zeros((240, 320, 3), dtype=np.uint8))
        self.image = encoded.tobytes()
        self.engine = demo.VisionEngine.__new__(demo.VisionEngine)
        self.engine.lock = threading.Lock()
        self.engine.face = Mock(friend_db=[], foe_db=[])
        self.engine.action_cues = Mock()
        self.engine.action_cues.analyze.return_value = {"label": "Upright / neutral", "detail": "No selected posture cue is visible right now.", "level": "neutral"}

    def test_rejects_invalid_name_before_writing(self):
        with self.assertRaisesRegex(ValueError, "Enter a name"):
            self.engine.enroll(self.image, "friend", "../outside")

    def test_saves_and_reloads_one_detected_face(self):
        with tempfile.TemporaryDirectory() as directory:
            self.engine.face.reload.side_effect = lambda: setattr(self.engine.face, "friend_db", [object()])
            with patch.object(demo, "ROOT", Path(directory)), patch.object(demo, "detect_faces", return_value=[(20, 20, 100, 100)]):
                result = self.engine.enroll(self.image, "friend", "DemoPerson")
                self.assertTrue((Path(directory) / result["path"]).is_file())
                self.assertEqual(result["counts"], {"friend": 1, "foe": 0})
        self.engine.face.reload.assert_called_once()

    def test_analysis_with_opencv_box_is_json_serializable(self):
        self.engine.face.process_frame.return_value = [{
            "label": "FRIEND", "name": "Hasnain", "risk": 0.0,
            "bbox": [np.int32(10), np.int32(20), np.int32(110), np.int32(120)],
        }]
        self.engine.pose = Mock()
        self.engine.pose.process_frame.return_value = {
            "keypoints": np.zeros((1, 1, 17, 3), dtype=np.float32),
            "pose_risk": 0.0, "pose_features": {},
        }
        self.engine.threat = Mock()
        self.engine.threat.update.return_value = {"threat_score": 0.2}

        result = self.engine.analyze(self.image)

        self.assertEqual(result["name"], "Hasnain")
        self.assertEqual(result["action_cue"]["label"], "Upright / neutral")
        self.assertEqual(json.loads(json.dumps(result))["bbox"], [10, 20, 110, 120])


if __name__ == "__main__":
    unittest.main()
