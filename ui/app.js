const $ = (id) => document.getElementById(id);
const video = $('camera');
const overlay = $('overlay');
const canvas = document.createElement('canvas');
const cameraSelect = $('camera-select');
let stream = null;
let analyzing = false;
let timer = null;
let lastEvent = '';
let announcedFace = '';
let pendingFace = '';
let pendingFaceCount = 0;
let announcedCue = '';

function setAlert(kind, title, detail) {
  $('live-alert').className = `live-alert ${kind}`;
  $('alert-title').textContent = title;
  $('alert-detail').textContent = detail;
}

function report(message, kind = 'info') {
  $('latest-event').textContent = message;
  $('latest-event').style.color = kind === 'error' ? '#a2382b' : '#245b6b';
  if (message !== lastEvent) {
    const item = document.createElement('li');
    item.textContent = `${new Date().toLocaleTimeString()}: ${message}`;
    $('event-list').prepend(item);
    while ($('event-list').children.length > 4) $('event-list').lastChild.remove();
    lastEvent = message;
  }
}

function setCounts(counts) {
  $('sample-count').textContent = `${counts.friend} friend · ${counts.foe} foe`;
}

async function listCameras(selected = '') {
  if (!navigator.mediaDevices?.enumerateDevices) return;
  const devices = (await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === 'videoinput');
  cameraSelect.replaceChildren(new Option('Default camera', ''));
  devices.forEach((device, index) => cameraSelect.add(new Option(device.label || `Camera ${index + 1}`, device.deviceId)));
  cameraSelect.value = selected && devices.some(d => d.deviceId === selected) ? selected : '';
}

function stopCamera() {
  if (timer) clearInterval(timer);
  timer = null;
  if (stream) stream.getTracks().forEach(track => track.stop());
  stream = null;
  video.srcObject = null;
  overlay.getContext('2d').clearRect(0, 0, overlay.width, overlay.height);
  $('camera-empty').hidden = false;
  $('camera-state').textContent = 'Camera off';
  $('camera-state').classList.remove('live');
  $('analysis-state').textContent = 'Waiting for camera';
  $('face-result').textContent = 'Waiting';
  $('pose-result').textContent = 'Waiting';
  $('assessment-result').textContent = 'Waiting';
  $('pose-detail').textContent = 'MoveNet will show a cue when your shoulders and hips are in view.';
  setAlert('idle', 'Camera stopped', 'Open a camera to resume face and posture analysis.');
  $('unknown-actions').hidden = true;
  announcedFace = '';
  announcedCue = '';
  $('stop-camera').disabled = true;
  $('save-face').disabled = true;
  report('Camera stopped. Select Open camera to continue.');
}

async function openCamera() {
  if (!navigator.mediaDevices?.getUserMedia) {
    report('This browser cannot open a camera. Use Chrome, Safari, or Edge on this Mac.', 'error');
    return;
  }
  const deviceId = cameraSelect.value;
  $('open-camera').disabled = true;
  report('Opening camera and requesting browser permission…');
  try {
    if (timer) clearInterval(timer);
    timer = null;
    if (stream) stream.getTracks().forEach(track => track.stop());
    stream = null;
    $('stop-camera').disabled = true;
    $('save-face').disabled = true;
    $('camera-state').textContent = 'Opening camera';
    $('camera-state').classList.remove('live');
    stream = await navigator.mediaDevices.getUserMedia({audio: false, video: deviceId ? {deviceId: {exact: deviceId}} : {facingMode: 'user'}});
    video.srcObject = stream;
    await video.play();
    const actualId = stream.getVideoTracks()[0].getSettings().deviceId;
    await listCameras(actualId);
    $('camera-empty').hidden = true;
    $('camera-state').textContent = 'Camera live';
    $('camera-state').classList.add('live');
    $('stop-camera').disabled = false;
    $('save-face').disabled = false;
    $('analysis-state').textContent = 'Analyzing';
    setAlert('idle', 'Analyzing live view', 'Face and posture results will appear shortly.');
    report('Camera opened. Your live picture is on screen; face and posture analysis is starting.');
    if (timer) clearInterval(timer);
    timer = setInterval(analyze, 950);
    analyze();
  } catch (error) {
    $('camera-empty').hidden = false;
    $('camera-state').textContent = 'Camera off';
    report(`Camera could not open: ${error.message}. Choose another camera or allow browser camera access.`, 'error');
  } finally {
    $('open-camera').disabled = false;
  }
}

async function currentFrame() {
  if (!stream || video.readyState < 2 || !video.videoWidth) throw new Error('Open the camera and wait for a live picture first.');
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext('2d').drawImage(video, 0, 0);
  const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.78));
  if (!blob) throw new Error('Could not capture the current camera frame.');
  return blob;
}

async function responseJson(response) {
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status}).`);
  return data;
}

function drawOverlay(data) {
  overlay.width = data.image_width;
  overlay.height = data.image_height;
  const ctx = overlay.getContext('2d');
  if (data.bbox) {
    const [x1, y1, x2, y2] = data.bbox;
    ctx.strokeStyle = data.face === 'FRIEND' ? '#58e1ae' : data.face === 'FOE' ? '#ff866d' : '#f6d377';
    ctx.lineWidth = 4;
    ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
  }
  if (data.keypoints) {
    const lines = [[5,6],[5,7],[7,9],[6,8],[8,10],[5,11],[6,12],[11,12],[11,13],[13,15],[12,14],[14,16]];
    ctx.strokeStyle = '#5de1d0'; ctx.fillStyle = '#5de1d0'; ctx.lineWidth = 3;
    lines.forEach(([a,b]) => {
      const p = data.keypoints[a], q = data.keypoints[b];
      if (p[2] < .4 || q[2] < .4) return;
      ctx.beginPath(); ctx.moveTo(p[1]*overlay.width,p[0]*overlay.height);
      ctx.lineTo(q[1]*overlay.width,q[0]*overlay.height); ctx.stroke();
    });
  }
}

async function analyze() {
  if (analyzing || !stream) return;
  analyzing = true;
  try {
    const frame = await currentFrame();
    const data = await responseJson(await fetch('/api/analyze', {method: 'POST', body: frame}));
    if (!stream) return;
    drawOverlay(data);
    setCounts(data.counts);
    const who = data.name ? data.name.replaceAll('_', ' ') : '';
    const faceText = data.face === 'FRIEND' ? `${who || 'Saved person'} · Friend` :
      data.face === 'FOE' ? `${who || 'Saved person'} · Foe` :
      data.face === 'UNKNOWN' ? 'Unknown · no saved match' : 'No face detected';
    $('face-result').textContent = faceText;
    $('unknown-actions').hidden = data.face !== 'UNKNOWN';
    const cue = data.action_cue || {label: 'Posture unclear', detail: 'Show your shoulders and hips.', level: 'unclear'};
    $('pose-result').textContent = cue.label;
    $('assessment-result').textContent = cue.level === 'observe' ? 'Review visible cue' : cue.level === 'neutral' ? 'No notable cue' : 'Move into view';
    $('pose-detail').textContent = cue.detail;
    $('analysis-state').textContent = 'Live · updated now';
    if (data.face === 'FRIEND') setAlert('friend', `${who || 'Saved person'} detected · Friend`, 'Matched a face you saved as Friend.');
    else if (data.face === 'FOE') setAlert('foe', `${who || 'Saved person'} detected · Foe`, 'Matched a face you saved as Foe. This is your database label, not a judgment of behavior.');
    else if (data.face === 'UNKNOWN') setAlert('unknown', 'Unrecognized person', 'No saved face matched. Add this person as Friend or Foe, or review the posture cue below.');
    else setAlert('no-face', 'No face detected', 'Face the camera with good lighting; keep your face clear and centered.');
    $('interpretation').textContent = cue.level === 'observe' ? `${cue.label}: ${cue.detail} This cue does not establish intent or danger.` :
      'Face matching uses your saved images. Pose results describe only visible body position and movement.';
    const faceKey = `${data.face}:${data.name || ''}`;
    if (faceKey === pendingFace) pendingFaceCount += 1;
    else { pendingFace = faceKey; pendingFaceCount = 1; }
    if (pendingFaceCount >= 2 && faceKey !== announcedFace && data.face !== 'NONE') {
      announcedFace = faceKey;
      report(data.face === 'UNKNOWN' ? 'Unknown face detected. Save as Friend or Foe if you know this person.' :
        `${who || 'Saved person'} detected: ${data.face === 'FRIEND' ? 'Friend' : 'Foe'} match.`);
    }
    if (data.face === 'NONE' && pendingFaceCount >= 2) announcedFace = '';
    if (cue.level === 'observe' && cue.label !== announcedCue) {
      announcedCue = cue.label;
      report(`Posture cue: ${cue.label}. ${cue.detail}`);
    } else if (cue.level !== 'observe') announcedCue = '';
  } catch (error) {
    $('analysis-state').textContent = 'Analysis paused';
    setAlert('unknown', 'Analysis paused', 'The camera is open, but analysis failed. Check the activity message and retry.');
    report(`Analysis problem: ${error.message}`, 'error');
  } finally { analyzing = false; }
}

async function saveFace(roleOverride = null) {
  const role = roleOverride || document.querySelector('input[name="role"]:checked').value;
  if (roleOverride) document.querySelector(`input[name="role"][value="${roleOverride}"]`).checked = true;
  const name = $('person-name').value.trim();
  if (!/^[A-Za-z0-9_-]{1,40}$/.test(name)) {
    report('Enter a name using letters, numbers, _ or - (up to 40 characters).', 'error');
    $('person-name').focus();
    return;
  }
  $('save-face').disabled = true;
  report(`Capturing one ${role} image for ${name}…`);
  try {
    const frame = await currentFrame();
    const query = new URLSearchParams({role, name});
    const data = await responseJson(await fetch(`/api/enroll?${query}`, {method: 'POST', body: frame}));
    setCounts(data.counts);
    report(data.message);
    analyze();
  } catch (error) { report(`Face not saved: ${error.message}`, 'error'); }
  finally { $('save-face').disabled = !stream; }
}

$('open-camera').addEventListener('click', openCamera);
$('stop-camera').addEventListener('click', stopCamera);
$('save-face').addEventListener('click', () => saveFace());
$('unknown-friend').addEventListener('click', () => saveFace('friend'));
$('unknown-foe').addEventListener('click', () => saveFace('foe'));
window.addEventListener('beforeunload', () => stream?.getTracks().forEach(track => track.stop()));
fetch('/api/status').then(responseJson).then(data => setCounts(data.counts)).catch(() => report('The analysis server is unavailable. Restart the Python command.', 'error'));
listCameras().catch(() => {});
