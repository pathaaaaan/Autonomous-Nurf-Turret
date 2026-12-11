# face_module/db/loader.py
import os
import cv2
from face_module.models.facenet import get_embedding
from face_module.db.preprocess import crop_face
from face_module.vision.detector import detect_faces

def load_embeddings(db_path, include_names=False):
  friend, foe = [], []
  friend_names, foe_names = [], []

  for label in ["friend", "foe"]:
    base = os.path.join(db_path, label)
    if not os.path.isdir(base):
      continue

    for person in os.listdir(base):
      person_path = os.path.join(base, person)
      if os.path.isdir(person_path):
        images = (os.path.join(person_path, file) for file in os.listdir(person_path))
      else:
        images = (person_path,)
      for image_path in images:
        if not image_path.lower().endswith((".jpg", ".png")):
          continue

        img = cv2.imread(image_path)
        if img is None:
          continue

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = detect_faces(gray)
        if len(faces) == 0:
          continue

        x, y, w, h = faces[0]
        face = crop_face(img, x, y, w, h)
        if face is None:
          continue

        emb = get_embedding(face)

        if label == "friend":
          friend.append(emb)
          friend_names.append(person if os.path.isdir(person_path) else os.path.splitext(person)[0])
        else:
          foe.append(emb)
          foe_names.append(person if os.path.isdir(person_path) else os.path.splitext(person)[0])

  if include_names:
    return friend, foe, friend_names, foe_names
  return friend, foe
