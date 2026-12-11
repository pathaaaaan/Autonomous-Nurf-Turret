# face_module/scoring/matcher.py
import numpy as np

def min_distance(embedding, db):
  if not db:
    return float("inf")
  return min(np.linalg.norm(embedding - e) for e in db)

def closest_match(embedding, db):
  if not db:
    return float("inf"), None
  distances = [float(np.linalg.norm(embedding - sample)) for sample in db]
  index = int(np.argmin(distances))
  return distances[index], index
