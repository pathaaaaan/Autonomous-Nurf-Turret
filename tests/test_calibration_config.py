import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.calibration import save_load
from gui.runtime_config import RuntimeConfig
from gui.application import Application


class CalibrationConfigTests(unittest.TestCase):
  def test_validate_config_accepts_current_calibration(self):
    config = {
      "center_angle": 90,
      "kp": 0.01,
      "min_angle": 50,
      "max_angle": 130,
    }

    self.assertIs(save_load.validate_config(config), config)

  def test_validate_config_rejects_missing_required_key(self):
    config = {
      "center_angle": 90,
      "kp": 0.01,
      "min_angle": 50,
    }

    with self.assertRaisesRegex(ValueError, "missing required keys"):
      save_load.validate_config(config)

  def test_load_config_validates_json(self):
    with tempfile.TemporaryDirectory() as directory:
      path = Path(directory) / "turret_config.json"
      path.write_text(json.dumps({
        "center_angle": 90,
        "kp": 0.01,
        "min_angle": 50,
        "max_angle": 130,
      }))

      with patch.object(save_load, "CONFIG_PATH", str(path)):
        config = save_load.load_config()

    self.assertEqual(config["center_angle"], 90)

  def test_runtime_config_disables_auto_fire_without_hardware(self):
    with patch.dict("os.environ", {"TIDE_AUTO_FIRE": "1", "TIDE_ARMED": "1"}, clear=True):
      config = RuntimeConfig.from_environment()

    self.assertFalse(config.hardware_enabled)
    self.assertFalse(config.armed)
    self.assertFalse(config.auto_fire_enabled)

  def test_runtime_config_rejects_invalid_camera_index(self):
    with patch.dict("os.environ", {"TIDE_CAMERA_INDEX": "camera"}, clear=True):
      with self.assertRaisesRegex(ValueError, "TIDE_CAMERA_INDEX"):
        RuntimeConfig.from_environment()


if __name__ == "__main__":
  unittest.main()
