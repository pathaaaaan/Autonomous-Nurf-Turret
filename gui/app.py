import sys, os, cv2, tkinter as tk
import queue

# ---- fix imports ----
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, PROJECT_ROOT)

# ---- GUI ----
from gui.video_panel import VideoPanel
from gui.application import Application


application = Application()

# =========================
# GUI SETUP
# =========================
root = tk.Tk()
root.title("Vision demo — face and posture")
root.geometry("1180x760")
root.minsize(900, 620)
root.configure(bg="#eaf0f4")

header = tk.Frame(root, bg="#17324d", padx=18, pady=12)
header.pack(fill="x")
tk.Label(header, text="Vision demo", font=("Helvetica", 22, "bold"),
         bg="#17324d", fg="white").pack(anchor="w")
tk.Label(header, text="Choose a camera • Save faces • Watch live face and posture analysis",
         font=("Helvetica", 11), bg="#17324d", fg="#d9e6ef").pack(anchor="w")

main_frame = tk.Frame(root, bg="#eaf0f4")
main_frame.pack(fill="both", expand=True, padx=10, pady=10)

sidebar = tk.Frame(main_frame, bg="white", width=350, padx=15, pady=14)
sidebar.pack(side="left", fill="y", padx=(0, 10))
sidebar.pack_propagate(False)

def info(text, size=11, bold=False):
  tk.Label(sidebar, text=text, bg="white", fg="#17324d", anchor="w",
           justify="left", wraplength=315,
           font=("Helvetica", size, "bold" if bold else "normal")).pack(fill="x", pady=(0, 9))

info("How to use this demo", 17, True)
info("1. Choose a camera until your live picture appears.")
info("2. Stand in view. Face and posture analysis start automatically.")
info("3. To recognize someone, select Friend or Foe, enter a name, and save 3–5 clear face images.")
info("4. Step away and back to compare the live face with saved images.")

info("Camera", 13, True)
camera_index = tk.StringVar(value=str(application.runtime_config.camera_index))
camera_row = tk.Frame(sidebar, bg="white")
camera_row.pack(fill="x", pady=(0, 8))
tk.OptionMenu(camera_row, camera_index, "0", "1", "2", "3").pack(side="left")
tk.Button(camera_row, text="Use this camera", bg="#1769aa", fg="white",
          command=lambda: application.worker.request_camera(int(camera_index.get()))).pack(side="left", padx=8)
info("If your iPhone appears, try camera 1 or 2.")

info("Save a face", 13, True)
role = tk.StringVar(value="friend")
role_row = tk.Frame(sidebar, bg="white")
role_row.pack(fill="x")
for value in ("friend", "foe"):
  tk.Radiobutton(role_row, text=value.title(), variable=role, value=value,
                 bg="white").pack(side="left", padx=(0, 12))
info("Person's name (letters, numbers, _ or -)")
name_entry = tk.Entry(sidebar, font=("Helvetica", 12))
name_entry.pack(fill="x", ipady=5, pady=(0, 8))
tk.Button(sidebar, text="Save face from live camera", bg="#1769aa", fg="white",
          command=lambda: application.worker.request_enrollment(role.get(), name_entry.get().strip())).pack(fill="x", ipady=7)
info("Images are saved in the database folder. Keep your face clear and centered.")

video_container = tk.Frame(
  main_frame,
  bg="white", padx=15, pady=15
)
video_container.pack(side="right", fill="both", expand=True)

video_panel = VideoPanel(video_container)
tk.Label(video_container, text="Live camera", bg="white", fg="#17324d",
         font=("Helvetica", 17, "bold")).pack(anchor="w")
video_panel.configure(text="Waiting for a camera frame...", bg="#dfe8ec", fg="#17324d",
                      font=("Helvetica", 14), width=64, height=18)
video_panel.pack(fill="both", expand=True, pady=(8, 12))
if not application.camera.isOpened():
  video_panel.configure(
    text="Camera unavailable\nChoose another camera on the left",
    justify="center"
  )
result_text = tk.StringVar(value="Waiting for live analysis...")
message_text = tk.StringVar(value="Choose a camera and stand in view. No button press is needed for analysis.")
tk.Label(video_container, textvariable=result_text, bg="white", fg="#17324d",
         font=("Helvetica", 12), justify="left", anchor="w", wraplength=650).pack(fill="x")
tk.Label(video_container, textvariable=message_text, bg="#e5f2fa", fg="#17324d",
         font=("Helvetica", 11), justify="left", anchor="w", wraplength=650,
         padx=10, pady=8).pack(fill="x", pady=(8, 0))
tk.Label(video_container, text="Friend/Foe means a match to saved images. Posture and threat scores are experimental.",
         bg="white", fg="#516779", font=("Helvetica", 10), anchor="w",
         wraplength=650).pack(fill="x", pady=(8, 0))

# =========================
# DRAWING HELPERS
# =========================
def draw_face_bbox(frame, bbox, label):
  if bbox is None:
    return

  x1, y1, x2, y2 = map(int, bbox)

  color_map = {
    "ALLY": (0, 255, 0),
    "UNKNOWN": (0, 255, 255),
    "THREAT": (0, 0, 255)
  }

  color = color_map.get(label, (255, 255, 255))

  cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
  cv2.putText(frame, label, (x1, y1 - 8),
              cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

def draw_skeleton(frame, keypoints, conf_thresh=0.4):
  if keypoints is None:
    return

  h, w, _ = frame.shape
  kp = keypoints[0][0]

  SKELETON = [
    (5, 6), (5, 7), (7, 9),
    (6, 8), (8, 10),
    (5, 11), (6, 12), (11, 12),
    (11, 13), (13, 15),
    (12, 14), (14, 16)
  ]

  for y, x, c in kp:
    if c > conf_thresh:
      cv2.circle(frame, (int(x*w), int(y*h)), 4, (0,255,255), -1)

  for i, j in SKELETON:
    y1, x1, c1 = kp[i]
    y2, x2, c2 = kp[j]
    if c1 > conf_thresh and c2 > conf_thresh:
      cv2.line(frame,
        (int(x1*w), int(y1*h)),
        (int(x2*w), int(y2*h)),
        (0,255,0), 2)

# =========================
# MAIN LOOP
# =========================
def update():
  try:
    result = application.results.get_nowait()
  except queue.Empty:
    root.after(30, update)
    return

  frame = result.get("frame")
  if frame is not None:
    frame = frame.copy()
    draw_face_bbox(frame, result.get("face_bbox"), result.get("face_label"))
    draw_skeleton(frame, result.get("pose_keypoints"))
    video_panel.update_frame(frame)
    face = {"ALLY": "Friend", "THREAT": "Foe", "UNKNOWN": "Unknown",
            None: "No face detected"}.get(result.get("face_label"), "No face detected")
    score = result.get("threat_score")
    score_text = f"{score:.2f}" if isinstance(score, (int, float)) else "--"
    result_text.set(f"Face: {face}   |   Posture: {result.get('pose_risk_label', '--')}\n"
                    f"Threat score: {score_text}   |   State: {result.get('state', '--')}   |   "
                    f"Saved samples: {result.get('enrolled_count', 0)}")
  else:
    video_panel.configure(image="", text=f"Camera {result.get('camera_index', 0)} unavailable\n"
                          "Choose another camera on the left.")
    video_panel.image = None
    result_text.set("No camera frames yet. Face and posture analysis are waiting.")
  message_text.set(result.get("message", ""))
  root.after(10, update)


def shutdown():
  application.close()
  root.destroy()


root.protocol("WM_DELETE_WINDOW", shutdown)
application.worker.start()
update()
root.mainloop()
