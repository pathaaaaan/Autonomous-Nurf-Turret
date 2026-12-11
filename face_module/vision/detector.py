# face_module/vision/detector.py
import cv2
from facenet_pytorch import MTCNN

cascade = cv2.CascadeClassifier(
  cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)
_mtcnn = MTCNN(keep_all=True, min_face_size=60, device="cpu")

def detect_faces(frame):
  """Return (x, y, width, height) boxes from a BGR or grayscale frame."""
  if frame.ndim == 2:
    rgb = cv2.cvtColor(frame, cv2.COLOR_GRAY2RGB)
    gray = frame
  else:
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
  height, width = gray.shape
  try:
    boxes, probabilities = _mtcnn.detect(rgb)
    if boxes is not None:
      result = []
      for box, probability in zip(boxes, probabilities):
        if probability is None or probability < 0.90:
          continue
        x1, y1, x2, y2 = box
        x1, y1 = max(0, int(x1)), max(0, int(y1))
        x2, y2 = min(width, int(x2)), min(height, int(y2))
        if x2 > x1 and y2 > y1:
          result.append((x1, y1, x2 - x1, y2 - y1))
      if result:
        return result
  except (RuntimeError, ValueError):
    pass
  return cascade.detectMultiScale(gray, 1.2, 4)
