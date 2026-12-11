"""Small, explainable posture cues for the vision-only demonstration.

MoveNet locates joints; these rules describe visible positions and motion.
They are not trained action or intent recognition.
"""

import math


class ActionCueAnalyzer:
    def __init__(self):
        self.previous_center = None
        self.previous_time = None

    def analyze(self, keypoints, timestamp):
        points = keypoints[0][0]

        def visible(*indices):
            return all(points[index][2] >= 0.4 for index in indices)

        if not visible(5, 6, 11, 12):
            self.previous_center = None
            self.previous_time = None
            return {"label": "Posture unclear", "detail": "Show your shoulders and hips in the camera.", "level": "unclear"}

        shoulder = (points[5][:2] + points[6][:2]) / 2
        hip = (points[11][:2] + points[12][:2]) / 2
        torso = max(0.08, math.dist(shoulder, hip))
        center = (shoulder + hip) / 2
        speed = 0.0
        if self.previous_center is not None and self.previous_time is not None:
            elapsed = timestamp - self.previous_time
            if 0 < elapsed < 2.5:
                speed = math.dist(center, self.previous_center) / torso / elapsed
        self.previous_center = center.copy()
        self.previous_time = timestamp

        raised = sum(
            visible(shoulder_id, wrist_id)
            and points[wrist_id][0] < points[shoulder_id][0] - 0.18 * torso
            for shoulder_id, wrist_id in ((5, 9), (6, 10))
        )
        if visible(11, 12, 13, 14):
            knee_y = (points[13][0] + points[14][0]) / 2
            low_stance = (knee_y - hip[0]) / torso < 0.65
        else:
            low_stance = False
        lean = abs(shoulder[1] - hip[1]) / torso > 0.42

        if low_stance:
            return {"label": "Low stance / crouching", "detail": "Hips appear close to the knees. Sitting may look similar.", "level": "observe"}
        if raised == 2:
            return {"label": "Both hands raised", "detail": "Both wrists appear above the shoulders.", "level": "observe"}
        if raised == 1:
            return {"label": "One hand raised", "detail": "One wrist appears above its shoulder.", "level": "observe"}
        if speed > 0.7:
            return {"label": "Quick body movement", "detail": "The upper body changed position between camera readings.", "level": "observe"}
        if lean:
            return {"label": "Leaning", "detail": "The shoulders appear offset from the hips.", "level": "observe"}
        return {"label": "Upright / neutral", "detail": "No selected posture cue is visible right now.", "level": "neutral"}
