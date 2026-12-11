import queue
import threading
import time
import os
import re
from uuid import uuid4

import cv2


class ProcessingWorker:
  def __init__(self, application, result_queue):
    self.application = application
    self.result_queue = result_queue
    self.commands = queue.Queue()
    self.stop_event = threading.Event()
    self.thread = None
    self.gun_status = "IDLE"
    self.target_source = "NONE"
    self.smooth_x = None
    self.alpha = 0.2
    self.camera_index = application.runtime_config.camera_index
    self.message = "Choose a camera. Then stand in view to see face and pose analysis."
    self.pending_enrollment = None

  def start(self):
    if self.thread and self.thread.is_alive():
      return
    self.stop_event.clear()
    self.thread = threading.Thread(target=self._run, name="tide-processing", daemon=True)
    self.thread.start()

  def stop(self):
    self.stop_event.set()
    if self.thread and self.thread.is_alive():
      self.thread.join(timeout=2)

  def request_target(self):
    self.commands.put("target")

  def request_fire(self):
    self.commands.put("fire")

  def request_reset(self):
    self.commands.put("reset")

  def request_ignore(self):
    self.commands.put("ignore")

  def request_camera(self, index):
    self.commands.put(("camera", index))

  def request_enrollment(self, role, name):
    self.commands.put(("enroll", role, name))

  def _run(self):
    while not self.stop_event.is_set():
      self._handle_commands()
      ret, frame = self.application.camera.read()
      if not ret:
        self._publish({
          "frame": None,
          "state": "MONITORING",
          "threat_score": None,
          "face_label": "CAMERA UNAVAILABLE",
          "pose_risk_label": "UNKNOWN",
          "gun_status": self.gun_status,
          "target_source": self.target_source,
          "message": f"Camera {self.camera_index} is unavailable. Choose another camera or grant Terminal camera access.",
          "camera_index": self.camera_index,
        })
        self.stop_event.wait(0.1)
        continue

      frame = cv2.flip(frame, 1)
      pose_out = self.application.pose.process_frame(
        frame,
        time.time(),
        person_id=0,
      )
      face_out = self.application.face.process_frame(frame)
      if self.pending_enrollment:
        role, name = self.pending_enrollment
        self.pending_enrollment = None
        if len(face_out) == 1:
          folder = os.path.join("database", role, name)
          os.makedirs(folder, exist_ok=True)
          path = os.path.join(folder, f"{uuid4().hex}.jpg")
          if cv2.imwrite(path, frame):
            try:
              self.application.face.reload()
              self.message = f"Saved {role} sample for {name}. Capture 3 to 5 clear views."
            except Exception as error:
              self.message = f"Image saved, but could not reload faces: {error}"
          else:
            self.message = "Could not save the image. Check database folder permissions."
        else:
          self.message = "Show exactly one clear face, then capture again."
      threat_data = self.application.threat.update(face_out, pose_out)
      state_data = self.application.state_machine.update(threat_data)

      if state_data["state"] == "DECISION_LOCKED":
        self.gun_status = "TRACKING"
        self.target_source = "AI"

      pose_risk = threat_data["pose_risk"]
      pose_risk_label = (
        "LOW" if pose_risk < 0.3
        else "MEDIUM" if pose_risk < 0.6
        else "HIGH"
      )

      angle = self._update_control(frame, threat_data, state_data)
      self._publish({
        "frame": frame,
        "state": state_data["state"],
        "threat_score": state_data["threat_score"],
        "face_label": threat_data.get("face_label", "NONE"),
        "pose_risk_label": pose_risk_label,
        "gun_status": self.gun_status,
        "target_source": self.target_source,
        "face_bbox": threat_data.get("face_bbox"),
        "pose_keypoints": threat_data.get("pose_keypoints"),
        "angle": angle,
        "message": self.message,
        "camera_index": self.camera_index,
        "enrolled_count": len(self.application.face.friend_db) + len(self.application.face.foe_db),
      })

  def _handle_commands(self):
    while True:
      try:
        command = self.commands.get_nowait()
      except queue.Empty:
        return

      if command == "target":
        self.gun_status = "TRACKING"
        self.target_source = "OPERATOR"
      elif command == "fire":
        self._fire()
      elif command == "fire_off":
        if self.application.serial.is_connected:
          self.application.turret.fire(False)
        self.gun_status = "IDLE"
      elif command in ("ignore", "reset"):
        self.gun_status = "IDLE"
        self.target_source = "NONE"
        self.application.state_machine._reset()
      elif isinstance(command, tuple) and command[0] == "camera":
        _, index = command
        self.application.camera.release()
        self.application.camera = cv2.VideoCapture(index)
        self.camera_index = index
        self.message = f"Using camera {index}. Waiting for a frame..."
      elif isinstance(command, tuple) and command[0] == "enroll":
        _, role, name = command
        if role not in ("friend", "foe") or not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", name):
          self.message = "Enter a name using letters, numbers, _ or - (up to 40 characters)."
        else:
          self.pending_enrollment = (role, name)
          self.message = "Capturing a face on the next camera frame..."

  def _fire(self):
    if not self.application.runtime_config.armed:
      self.gun_status = "HARDWARE OFFLINE"
      return
    if not self.application.serial.is_connected:
      self.gun_status = "HARDWARE OFFLINE"
      return

    self.gun_status = "FIRING"
    if not self.application.turret.fire(True):
      self.gun_status = "DISARMED"
      return
    timer = threading.Timer(1.0, lambda: self.commands.put("fire_off"))
    timer.daemon = True
    timer.start()

  def _update_control(self, frame, threat_data, state_data):
    height, width, _ = frame.shape
    img_x = None
    keypoints = threat_data.get("pose_keypoints")

    if self.gun_status == "TRACKING" and keypoints is not None:
      kp = keypoints[0][0]
      _, left_x, left_conf = kp[5]
      _, right_x, right_conf = kp[6]
      if left_conf > 0.4 and right_conf > 0.4:
        img_x = ((left_x + right_x) / 2) * width
      elif kp[0][2] > 0.4:
        img_x = kp[0][1] * width

    if img_x is not None:
      if self.smooth_x is None:
        self.smooth_x = img_x
      else:
        self.smooth_x = self.alpha * img_x + (1 - self.alpha) * self.smooth_x
    else:
      self.smooth_x = None

    angle = self.application.controller.update(self.smooth_x, width)
    if self.application.runtime_config.hardware_enabled and self.application.serial.is_connected:
      self.application.turret.set_angle(int(angle))
      self.application.turret.set_movement(int(angle) != self.application.turret.last_angle)
      if self.application.runtime_config.auto_fire_enabled:
        self.application.turret.fire(
          state_data["state"] == "DECISION_LOCKED"
        )
    return angle

  def _publish(self, result):
    try:
      self.result_queue.put_nowait(result)
    except queue.Full:
      try:
        self.result_queue.get_nowait()
      except queue.Empty:
        pass
      self.result_queue.put_nowait(result)
