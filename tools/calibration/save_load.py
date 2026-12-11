# tools/calibration/save_load.py

import json
import os

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
CONFIG_PATH = os.path.join(BASE_DIR, "calibration", "turret_config.json")

REQUIRED_NUMERIC_KEYS = (
  "center_angle",
  "kp",
  "min_angle",
  "max_angle",
)


def validate_config(data):
  if not isinstance(data, dict):
    raise ValueError("Calibration must be a JSON object.")

  missing = [key for key in REQUIRED_NUMERIC_KEYS if key not in data]
  if missing:
    raise ValueError(f"Calibration is missing required keys: {', '.join(missing)}")

  for key in REQUIRED_NUMERIC_KEYS:
    if isinstance(data[key], bool) or not isinstance(data[key], (int, float)):
      raise ValueError(f"Calibration value '{key}' must be numeric.")

  if data["min_angle"] >= data["max_angle"]:
    raise ValueError("Calibration min_angle must be less than max_angle.")
  if not data["min_angle"] <= data["center_angle"] <= data["max_angle"]:
    raise ValueError("Calibration center_angle must be within the angle limits.")
  if data["kp"] <= 0:
    raise ValueError("Calibration kp must be greater than zero.")

  return data


def save_config(data):
  validate_config(data)
  os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)

  with open(CONFIG_PATH, "w") as f:
    json.dump(data, f, indent=4)

  print(f"[INFO] Saved calibration to: {CONFIG_PATH}")


def load_config():
  if not os.path.exists(CONFIG_PATH):
    return None

  with open(CONFIG_PATH, "r") as f:
    return validate_config(json.load(f))