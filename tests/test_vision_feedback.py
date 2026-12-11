import unittest
from unittest.mock import patch

import numpy as np

from face_module.recognizer import FaceRecognizer
from pose_module.feature_extraction.pose_features import PoseFeatureExtractor
from pose_module.temporal_aggregation.pose_aggregator import PoseAggregator


class RecognitionNameTests(unittest.TestCase):
    @patch("face_module.recognizer.get_embedding", return_value=np.zeros((1, 512), dtype=np.float32))
    @patch("face_module.recognizer.detect_faces", return_value=[(20, 20, 100, 100)])
    @patch("face_module.recognizer.load_embeddings")
    def test_matching_face_returns_saved_name(self, load_embeddings, detect_faces, get_embedding):
        load_embeddings.return_value = ([np.zeros((1, 512), dtype=np.float32)], [], ["Hasnain"], [])
        recognizer = FaceRecognizer("unused")
        result = recognizer.process_frame(np.zeros((160, 160, 3), dtype=np.uint8))
        self.assertEqual(result[0]["label"], "FRIEND")
        self.assertEqual(result[0]["name"], "Hasnain")


class PoseConfidenceTests(unittest.TestCase):
    def test_unseen_legs_do_not_accumulate_crouch_risk(self):
        keypoints = np.zeros((1, 1, 17, 3), dtype=np.float32)
        keypoints[0, 0, 5, 2] = 0.8
        keypoints[0, 0, 6, 2] = 0.8
        features = PoseFeatureExtractor().extract(keypoints)
        self.assertFalse(features["legs_visible"])
        aggregator = PoseAggregator()
        for _ in range(20):
            aggregator.update(features, 0.1)
        self.assertEqual(aggregator.crouch_score, 0.0)


if __name__ == "__main__":
    unittest.main()
