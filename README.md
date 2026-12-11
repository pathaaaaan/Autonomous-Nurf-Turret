# Autonomous Nerf Turret — vision demonstration

This local demo shows face recognition and posture analysis in a browser. It does not connect to or control the Arduino or turret hardware.

## Run the demo on macOS

From the project folder:

```bash
python3 ui/app.py
```

The launcher uses this project's `.venv` automatically when it exists. Wait for `Vision demo ready: http://127.0.0.1:8765`; your browser should open. If it does not, open that address yourself. Allow the browser to use your camera when asked.

1. In **Live camera**, choose a device and click **Open camera**. The video appears directly on the page. Choose another device if the iPhone opens instead of the Mac camera.
2. Stand in view. **Live response** updates automatically with a named face match when one is found, a posture band, an attention cue, and an experimental score. No Target or Fire button is needed.
3. To add a face, select **Friend** or **Foe**, enter a name, and click **Save this face** while exactly one clear, front-facing person is visible. The page confirms the saved path or explains why it could not save. Repeat for 3–5 views.
4. Step away and return to check the match. Saved images are under `database/friend/<name>/` or `database/foe/<name>/` and are reloaded immediately. Existing images directly in `database/friend/` or `database/foe/` also load. If the face is Unknown, the page offers **Save as Friend** and **Save as Foe**. Enter the name before choosing one.

Close the browser tab or press **Stop** to release the camera. Press `Ctrl+C` in Terminal to stop the server.

The face label is based on image similarity to manually labeled examples. An unknown person is never automatically a Foe. The attention cue describes visible posture only; it cannot determine whether someone is harmful.
