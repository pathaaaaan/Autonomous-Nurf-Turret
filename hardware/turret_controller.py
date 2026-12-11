class TurretController:
  def __init__(self, serial_controller):
    self.serial = serial_controller
    self.last_angle = None
    self.firing = False
    self.moving = False
    self.armed = False
    self.emergency_stopped = False

  def set_angle(self, angle: int):
    angle = max(50, min(130, angle))

    if self.last_angle is None or abs(angle - self.last_angle) > 2:
      self.serial.send(f"A:{angle}")
      self.last_angle = angle

  def fire(self, on: bool):
    if on and (not self.armed or self.emergency_stopped):
      return False

    if on != self.firing:
      self.serial.send(f"F:{1 if on else 0}")
      self.firing = on
    return True

  def arm(self):
    if self.emergency_stopped:
      return False
    self.serial.send("S:1")
    self.armed = True
    return True

  def disarm(self):
    self.serial.send("S:0")
    self.armed = False
    self.fire(False)

  def emergency_stop(self):
    self.serial.send("E:1")
    self.armed = False
    self.emergency_stopped = True
    self.firing = False

  def set_movement(self, on: bool):
    if on != self.moving:
      self.serial.send(f"M:{1 if on else 0}")
      self.moving = on