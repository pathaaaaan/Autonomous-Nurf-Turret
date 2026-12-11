import os
from dataclasses import dataclass


def _read_bool(name, default=False):
  value = os.environ.get(name)
  if value is None:
    return default

  normalized = value.strip().lower()
  if normalized in {"1", "true", "yes", "on"}:
    return True
  if normalized in {"0", "false", "no", "off"}:
    return False

  raise ValueError(f"{name} must be a boolean value.")


@dataclass(frozen=True)
class RuntimeConfig:
  hardware_enabled: bool = False
  armed: bool = False
  auto_fire_enabled: bool = False
  serial_port: str = "COM6"
  camera_index: int = 0

  @classmethod
  def from_environment(cls):
    hardware_enabled = _read_bool("TIDE_HARDWARE")
    armed = _read_bool("TIDE_ARMED")
    auto_fire_enabled = _read_bool("TIDE_AUTO_FIRE")
    serial_port = os.environ.get("TIDE_SERIAL_PORT", "COM6").strip()
    if not serial_port:
      raise ValueError("TIDE_SERIAL_PORT must not be empty.")

    try:
      camera_index = int(os.environ.get("TIDE_CAMERA_INDEX", "0"))
    except ValueError as error:
      raise ValueError("TIDE_CAMERA_INDEX must be an integer.") from error

    if camera_index < 0:
      raise ValueError("TIDE_CAMERA_INDEX must not be negative.")

    return cls(
      hardware_enabled=hardware_enabled,
      armed=hardware_enabled and armed,
      auto_fire_enabled=hardware_enabled and armed and auto_fire_enabled,
      serial_port=serial_port,
      camera_index=camera_index
    )
