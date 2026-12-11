import cv2
import queue

from control.turret_aim_controller import TurretAimController
from face_module import FaceRecognizer
from gui.runtime_config import RuntimeConfig
from hardware.serial_controller import SerialController
from hardware.turret_controller import TurretController
from pose_module.pose_module import PoseModule
from state_machine.state_machine import StateMachine
from threat_scorer.threat_module import ThreatModule
from tools.calibration.save_load import load_config
from gui.processing_worker import ProcessingWorker


class Application:
  def __init__(self):
    self.pose = PoseModule("pose_module/model/movenet_thunder.tflite")
    self.face = FaceRecognizer(db_path="database")
    self.threat = ThreatModule()
    self.state_machine = StateMachine()

    calibration = load_config()
    if calibration is None:
      raise RuntimeError("[ERROR] Calibration not found. Run calibration tool first.")
    self.controller = TurretAimController(calibration)

    self.runtime_config = RuntimeConfig.from_environment()
    self.serial = SerialController(port=self.runtime_config.serial_port)
    if self.runtime_config.hardware_enabled:
      self.serial.connect()

    self.turret = TurretController(self.serial)
    if self.runtime_config.armed and self.serial.is_connected:
      self.turret.arm()
    self.camera = cv2.VideoCapture(self.runtime_config.camera_index)
    self.results = queue.Queue(maxsize=1)
    self.worker = ProcessingWorker(self, self.results)

  def close(self):
    self.worker.stop()
    if self.serial.is_connected:
      self.turret.disarm()
    self.camera.release()
    self.serial.close()
