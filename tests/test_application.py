import unittest
from unittest.mock import patch

from gui.application import Application


class ApplicationLifecycleTests(unittest.TestCase):
  @patch("gui.application.cv2.VideoCapture")
  @patch("gui.application.TurretController")
  @patch("gui.application.SerialController")
  @patch("gui.application.ThreatModule")
  @patch("gui.application.StateMachine")
  @patch("gui.application.FaceRecognizer")
  @patch("gui.application.PoseModule")
  @patch("gui.application.TurretAimController")
  @patch("gui.application.load_config")
  def test_initialization_isolated_from_real_hardware(
    self,
    load_config,
    aim_controller,
    pose,
    face,
    state_machine,
    threat,
    serial,
    turret,
    video_capture,
  ):
    load_config.return_value = {
      "center_angle": 90,
      "kp": 0.01,
      "min_angle": 50,
      "max_angle": 130,
    }

    application = Application()

    video_capture.assert_called_once_with(0)
    serial.assert_called_once_with(port="COM6")
    serial.return_value.connect.assert_not_called()
    application.close()
    video_capture.return_value.release.assert_called_once()
    serial.return_value.close.assert_called_once()


if __name__ == "__main__":
  unittest.main()
