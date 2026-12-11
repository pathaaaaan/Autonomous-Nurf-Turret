import queue
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from gui.processing_worker import ProcessingWorker


class GuidedDemoTests(unittest.TestCase):
  def setUp(self):
    self.camera = Mock()
    self.application = SimpleNamespace(
      runtime_config=SimpleNamespace(camera_index=0),
      camera=self.camera,
    )
    self.worker = ProcessingWorker(self.application, queue.Queue(maxsize=1))

  def test_enrollment_requires_valid_name_and_role(self):
    self.worker.request_enrollment("friend", "../other")
    self.worker._handle_commands()
    self.assertIsNone(self.worker.pending_enrollment)
    self.assertIn("Enter a name", self.worker.message)

    self.worker.request_enrollment("friend", "Demo_Person")
    self.worker._handle_commands()
    self.assertEqual(self.worker.pending_enrollment, ("friend", "Demo_Person"))

  @patch("gui.processing_worker.cv2.VideoCapture")
  def test_camera_switch_releases_previous_camera(self, capture):
    self.worker.request_camera(1)
    self.worker._handle_commands()
    self.camera.release.assert_called_once()
    capture.assert_called_once_with(1)
    self.assertIs(self.application.camera, capture.return_value)
    self.assertEqual(self.worker.camera_index, 1)


if __name__ == "__main__":
  unittest.main()
