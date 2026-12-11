import unittest
from unittest.mock import patch

from control.turret_aim_controller import TurretAimController
from hardware.turret_controller import TurretController
from state_machine.state_machine import StateMachine
from state_machine.states import SystemState
from threat_scorer.threat_scorer import ThreatScorer


class FakeSerial:
  def __init__(self):
    self.commands = []

  def send(self, command):
    self.commands.append(command)


def threat_data(score):
  return {
    "threat_score": score,
    "face_bbox": None,
    "pose_keypoints": None,
  }


class ThreatScorerTests(unittest.TestCase):
  def test_ally_suppresses_pose_risk(self):
    result = ThreatScorer().score(
      {"label": "ALLY", "risk": 0.8},
      {"risk": 1.0},
    )

    self.assertEqual(result["threat_score"], 0.0)

  def test_threat_face_amplifies_pose(self):
    result = ThreatScorer().score(
      {"label": "THREAT", "risk": 0.0},
      {"risk": 1.0},
    )

    self.assertAlmostEqual(result["threat_score"], 0.48)

  def test_score_is_capped_at_one(self):
    result = ThreatScorer().score(
      {"label": "UNKNOWN", "risk": 1.0},
      {"risk": 1.0},
    )

    self.assertEqual(result["threat_score"], 1.0)


class StateMachineTests(unittest.TestCase):
  def test_score_enters_evaluating(self):
    machine = StateMachine()

    result = machine.update(threat_data(0.3))

    self.assertEqual(result["state"], SystemState.EVALUATING.value)

  def test_high_score_locks_after_confirmation_time(self):
    machine = StateMachine()

    with patch("state_machine.state_machine.time.time", side_effect=[100.0, 102.1]):
      machine.update(threat_data(0.6))
      result = machine.update(threat_data(0.6))

    self.assertEqual(result["state"], SystemState.DECISION_LOCKED.value)
    self.assertEqual(result["threat_score"], 0.6)

  def test_low_score_returns_to_monitoring(self):
    machine = StateMachine()

    with patch("state_machine.state_machine.time.time", return_value=100.0):
      machine.update(threat_data(0.3))
      result = machine.update(threat_data(0.2))

    self.assertEqual(result["state"], SystemState.MONITORING.value)


class TurretAimControllerTests(unittest.TestCase):
  def setUp(self):
    self.controller = TurretAimController({
      "center_angle": 90,
      "kp": 0.01,
      "min_angle": 50,
      "max_angle": 130,
      "alpha": 1.0,
      "dead_zone": 10,
      "min_step": 0.2,
    })

  def test_missing_target_holds_angle(self):
    self.assertEqual(self.controller.update(None, 1000), 90)

  def test_dead_zone_holds_angle(self):
    self.assertEqual(self.controller.update(505, 1000), 90)

  def test_angle_is_clamped(self):
    self.assertEqual(self.controller.update(10000, 1000), 130)


class TurretControllerTests(unittest.TestCase):
  def test_duplicate_commands_are_suppressed(self):
    serial = FakeSerial()
    turret = TurretController(serial)

    turret.set_angle(90)
    turret.set_angle(91)
    turret.arm()
    turret.fire(True)
    turret.fire(True)
    turret.set_movement(True)
    turret.set_movement(True)

    self.assertEqual(serial.commands, ["A:90", "S:1", "F:1", "M:1"])

  def test_angle_is_clamped(self):
    serial = FakeSerial()
    turret = TurretController(serial)

    turret.set_angle(10)

    self.assertEqual(serial.commands, ["A:50"])

  def test_fire_is_blocked_while_disarmed(self):
    serial = FakeSerial()
    turret = TurretController(serial)

    self.assertFalse(turret.fire(True))
    self.assertEqual(serial.commands, [])

  def test_emergency_stop_blocks_future_fire(self):
    serial = FakeSerial()
    turret = TurretController(serial)
    turret.arm()
    turret.emergency_stop()

    self.assertFalse(turret.fire(True))
    self.assertEqual(serial.commands, ["S:1", "E:1"])

  def test_arm_and_disarm_send_safe_state_commands(self):
    serial = FakeSerial()
    turret = TurretController(serial)

    self.assertTrue(turret.arm())
    turret.disarm()

    self.assertEqual(serial.commands, ["S:1", "S:0"])
    self.assertFalse(turret.armed)


if __name__ == "__main__":
  unittest.main()
