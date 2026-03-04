"""
app.py — FaceCampusGo Web Application
All original xai_module.py / models / utils kept UNCHANGED.
Changes: threshold=0.80, period-wise attendance, unknown captures,
         FaceCampusGo branding, WhatsApp auto-send.
"""

import os, base64, threading, time, traceback, json
from datetime import datetime, date
from flask import Flask, render_template, request, jsonify, send_file
from flask_socketio import SocketIO, emit
from flask_cors import CORS
from werkzeug.utils import secure_filename
import urllib.parse

try:
    import cv2
    import numpy as np
    CV2_OK = True
except ImportError:
    CV2_OK = False

FACENET_OK = False
try:
    import torch
    import torch.nn.functional as F
    FACENET_OK = True
except ImportError:
    pass

xai = None
if FACENET_OK:
    try:
        import xai_module as xai
        print(f"✅  xai_module — {len(xai.dataset_embeddings)} person(s)")
    except Exception as e:
        print(f"⚠️  xai_module: {e}")

from excel_manager import ExcelManager
excel = ExcelManager()

app = Flask(__name__)
app.config['SECRET_KEY']         = 'facecampusgo_2024'
app.config['UPLOAD_FOLDER']      = 'dataset'
app.config['MAX_CONTENT_LENGTH'] = 32 * 1024 * 1024

CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading',
                    logger=False, engineio_logger=False)

os.makedirs('data',             exist_ok=True)
os.makedirs('unknown_captures', exist_ok=True)

# ── Config ────────────────────────────────────────────────────────────────
SIMILARITY_THRESHOLD = 0.80   # raised from 0.75

PERIODS = {
    1: "09:00–10:00", 2: "10:00–11:00", 3: "11:00–12:00",
    4: "12:00–13:00", 5: "13:00–14:00", 6: "14:00–15:00",
    7: "15:00–16:00", 8: "16:00–17:00"
}

def get_current_period() -> int | None:
    h = datetime.now().hour
    if 9 <= h < 17:
        return h - 8   # 9→1, 10→2, … 16→8
    return None

# ── State ─────────────────────────────────────────────────────────────────
recognition_running = False
camera_thread       = None
marked_today        = set()
recognition_stats   = {}   # name → {correct, total, confidence_sum}
unknown_log         = []   # [{path, time, confidence}]

def refresh_names():
    if xai:
        students = excel.get_all_students()
        xai.dataset_embeddings  # already loaded
        roll_map = {s["Name"]: s["Name"] for s in students}

# ── Camera helpers ────────────────────────────────────────────────────────
def find_camera():
    for idx in range(5):
        for backend in [cv2.CAP_DSHOW, cv2.CAP_ANY]:
            try:
                cap = cv2.VideoCapture(idx, backend)
                if cap.isOpened():
                    ret, f = cap.read()
                    if ret and f is not None:
                        return cap, idx
                cap.release()
            except Exception:
                pass
    return None, -1

def save_unknown(frame, confidence):
    ts    = datetime.now().strftime("%Y%m%d_%H%M%S")
    fname = f"unknown_captures/unknown_{ts}.jpg"
    cv2.imwrite(fname, frame)
    entry = {"path": fname, "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
             "confidence": round(confidence, 2)}
    unknown_log.append(entry)
    if len(unknown_log) > 100:
        unknown_log.pop(0)
    return entry

# ── Camera loop ───────────────────────────────────────────────────────────
def camera_loop():
    global recognition_running, marked_today, recognition_stats

    if not CV2_OK:
        socketio.emit('camera_error', {'msg': 'OpenCV not installed.\npip install opencv-python'})
        recognition_running = False
        return

    socketio.emit('camera_status', {'status': 'searching', 'msg': 'Finding camera…'})
    cap, cam_idx = find_camera()
    if cap is None:
        socketio.emit('camera_error', {
            'msg': 'No camera found.\n• Check webcam connection\n• Try different USB port'})
        recognition_running = False
        return

    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    cap.set(cv2.CAP_PROP_FPS, 30)
    mode = 'auto' if (FACENET_OK and xai and len(xai.dataset_embeddings) > 0) else 'manual'
    socketio.emit('camera_status', {'status': 'running', 'msg': f'Camera {cam_idx}', 'mode': mode})

    frame_count = err_count = 0
    while recognition_running:
        ret, frame = cap.read()
        if not ret or frame is None:
            err_count += 1
            if err_count > 10:
                socketio.emit('camera_error', {'msg': 'Camera disconnected.'})
                break
            time.sleep(0.05); continue
        err_count = 0

        try:
            display = frame.copy()
            results = []
            period  = get_current_period()

            if mode == 'auto' and frame_count % 3 == 0:
                emb, face_tensor = xai.get_embedding(frame)

                if emb is not None:
                    best_name  = "Unknown"
                    best_score = 0.0
                    best_emb   = None
                    region_scores = {}

                    for person, d_emb in xai.dataset_embeddings.items():
                        score = F.cosine_similarity(emb, d_emb).item()
                        if score > best_score:
                            best_score = score; best_name = person; best_emb = d_emb

                    confidence  = round(best_score * 100, 2)
                    recognised  = best_score >= SIMILARITY_THRESHOLD
                    label_name  = best_name if recognised else "Unknown"
                    tier        = ("HIGH"   if best_score >= 0.90 else
                                   "MEDIUM" if best_score >= 0.80 else
                                   "LOW"    if best_score >= 0.60 else "UNKNOWN")
                    color_bgr   = {'HIGH':(0,220,0),'MEDIUM':(0,200,200),
                                   'LOW':(0,140,255),'UNKNOWN':(0,0,255)}[tier]

                    if face_tensor is not None and best_emb is not None:
                        try:
                            region_scores = xai.compute_region_similarity(face_tensor, best_emb)
                        except Exception:
                            region_scores = {}

                    # Stats tracking
                    key = best_name if recognised else "Unknown"
                    if key not in recognition_stats:
                        recognition_stats[key] = {"correct": 0, "total": 0, "conf_sum": 0}
                    recognition_stats[key]["total"]    += 1
                    recognition_stats[key]["conf_sum"] += confidence
                    if recognised:
                        recognition_stats[key]["correct"] += 1

                    # Auto-mark
                    if recognised and best_name not in marked_today:
                        res = excel.mark_attendance(best_name, 'P', period=period)
                        if res.get('success'):
                            marked_today.add(best_name)
                            student_info = excel.get_student_by_name(best_name)
                            socketio.emit('student_recognised', {
                                'name': best_name, 'confidence': confidence,
                                'tier': tier, 'status': 'P', 'region_scores': region_scores,
                                'student_info': student_info, 'period': period,
                                'timestamp': datetime.now().strftime('%H:%M:%S')
                            })

                    # Unknown capture (save every ~5s to avoid spam)
                    if not recognised and confidence > 20 and frame_count % 150 == 0:
                        face_frame = frame[
                            max(0, 0):min(frame.shape[0], frame.shape[0]),
                            max(0, 0):min(frame.shape[1], frame.shape[1])
                        ]
                        entry = save_unknown(face_frame, confidence)
                        socketio.emit('unknown_detected', entry)

                    results.append({'name': label_name, 'confidence': confidence,
                                    'tier': tier, 'region_scores': region_scores})

                    # Draw boxes
                    try:
                        from PIL import Image as PILImage
                        pil_img = PILImage.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                        boxes, _ = xai.mtcnn.detect(pil_img)
                        if boxes is not None:
                            for box in boxes:
                                x1,y1,x2,y2 = map(int, box)
                                cv2.rectangle(display,(x1,y1),(x2,y2),color_bgr,3)
                                lby = max(0,y1-50)
                                cv2.rectangle(display,(x1,lby),(x2,y1),color_bgr,-1)
                                cv2.putText(display,f"{label_name}  {confidence:.1f}%",
                                            (x1+4,y1-30),cv2.FONT_HERSHEY_SIMPLEX,0.6,(255,255,255),2)
                                cv2.putText(display,f"[{tier}]  Period:{period or'—'}",
                                            (x1+4,y1-10),cv2.FONT_HERSHEY_SIMPLEX,0.45,(220,220,220),1)
                    except Exception:
                        pass

            elif mode == 'manual':
                cv2.putText(display,"FaceCampusGo — MANUAL MODE",(10,36),
                            cv2.FONT_HERSHEY_SIMPLEX,0.9,(0,165,255),2)

            # Timestamp + period overlay
            ts  = datetime.now().strftime("%Y-%m-%d  %H:%M:%S")
            per = f"Period {period}: {PERIODS.get(period,'—')}" if period else "Outside Hours"
            cv2.putText(display,ts,(10,display.shape[0]-30),cv2.FONT_HERSHEY_SIMPLEX,0.55,(0,255,255),1)
            cv2.putText(display,per,(10,display.shape[0]-10),cv2.FONT_HERSHEY_SIMPLEX,0.5,(0,200,255),1)

            if frame_count % 2 == 0:
                _, buf = cv2.imencode('.jpg',display,[cv2.IMWRITE_JPEG_QUALITY,80])
                socketio.emit('frame',{'image':base64.b64encode(buf).decode(),
                                       'results':results,'mode':mode,'period':period})
        except Exception as e:
            print(f"Frame error: {e}")

        frame_count += 1
        time.sleep(0.033)

    cap.release()
    recognition_running = False
    socketio.emit('recognition_stopped',{})

# ── Routes — pages ────────────────────────────────────────────────────────
@app.route('/')
def dashboard():
    return render_template('dashboard.html',
        facenet_ok=FACENET_OK, cv2_ok=CV2_OK,
        dataset_count=len(xai.dataset_embeddings) if xai else 0,
        periods=PERIODS)

@app.route('/erp')
def erp():
    return render_template('erp.html')

@app.route('/hod')
def hod():
    return render_template('hod_report.html', periods=PERIODS)

# ── Recognition control ───────────────────────────────────────────────────
@app.route('/api/start_recognition', methods=['POST'])
def start_recognition():
    global recognition_running, camera_thread, marked_today
    if not CV2_OK:
        return jsonify({'success':False,'msg':'OpenCV not installed'})
    if recognition_running:
        return jsonify({'success':False,'msg':'Already running'})
    recognition_running = True
    marked_today = set()
    camera_thread = threading.Thread(target=camera_loop, daemon=True)
    camera_thread.start()
    return jsonify({'success':True,'mode':'auto' if (FACENET_OK and xai) else 'manual'})

@app.route('/api/stop_recognition', methods=['POST'])
def stop_recognition():
    global recognition_running
    recognition_running = False
    return jsonify({'success':True})

@app.route('/api/camera_test', methods=['POST'])
def camera_test():
    if not CV2_OK:
        return jsonify({'success':False,'msg':'OpenCV not installed'})
    try:
        cap, idx = find_camera()
        if cap:
            ret,f = cap.read(); cap.release()
            if ret:
                h,w = f.shape[:2]
                return jsonify({'success':True,'idx':idx,'res':f'{w}×{h}'})
        return jsonify({'success':False,'msg':'No camera found'})
    except Exception as e:
        return jsonify({'success':False,'msg':str(e)})

@app.route('/api/status')
def status():
    return jsonify({
        'running': recognition_running,
        'facenet': FACENET_OK, 'cv2': CV2_OK,
        'xai_loaded': xai is not None,
        'dataset_count': len(xai.dataset_embeddings) if xai else 0,
        'marked_today': list(marked_today),
        'mode': 'auto' if (FACENET_OK and xai) else 'manual',
        'current_period': get_current_period(),
        'periods': PERIODS
    })

# ── Attendance ────────────────────────────────────────────────────────────
@app.route('/api/mark_manual', methods=['POST'])
def mark_manual():
    data   = request.json or {}
    name   = data.get('name','').strip()
    status = data.get('status','P')
    period = data.get('period') or get_current_period()
    if not name: return jsonify({'success':False,'msg':'Name required'})
    result = excel.mark_attendance(name, status, period=period)
    if result.get('success') and status == 'P':
        marked_today.add(name)
    socketio.emit('manual_mark',{'name':name,'status':status,'period':period})
    return jsonify(result)

@app.route('/api/mark_all_absent', methods=['POST'])
def mark_all_absent():
    period   = get_current_period()
    students = excel.get_all_students()
    count    = 0
    for s in students:
        name = s.get('Name','').strip()
        if name and name not in marked_today:
            res = excel.mark_attendance(name,'A',period=period)
            if res.get('success'):
                count += 1; marked_today.add(name)
    return jsonify({'success':True,'marked':count})

@app.route('/api/today_attendance')
def today_attendance():
    return jsonify(excel.get_today_attendance())

# ── Cloud API: receive attendance from local recognition client ────────────
@app.route('/api/attendance', methods=['POST'])
def receive_attendance():
    """
    Called by the local recognition client (recognize.py).
    Payload: { "name": "Student Name", "time": "YYYY-MM-DD HH:MM:SS" }
    Uses the same excel.mark_attendance() storage path as the camera loop.
    """
    data   = request.get_json(silent=True) or {}
    name   = data.get('name', '').strip()
    time_str = data.get('time', '')

    if not name:
        return jsonify({'success': False, 'msg': 'name is required'}), 400

    period = get_current_period()
    result = excel.mark_attendance(name, 'P', period=period)

    if result.get('success'):
        marked_today.add(name)
        student_info = excel.get_student_by_name(name)
        socketio.emit('student_recognised', {
            'name':         name,
            'confidence':   data.get('confidence', None),
            'tier':         'HIGH',
            'status':       'P',
            'region_scores': {},
            'student_info': student_info,
            'period':       period,
            'timestamp':    time_str or datetime.now().strftime('%H:%M:%S'),
            'source':       'remote_client'
        })

    return jsonify(result)

@app.route('/api/attendance_summary')
def attendance_summary():
    return jsonify(excel.get_attendance_summary())

@app.route('/api/attendance_by_date')
def attendance_by_date():
    d = request.args.get('date', date.today().strftime('%Y-%m-%d'))
    return jsonify(excel.get_attendance_by_date(d))

@app.route('/api/recognition_stats')
def rec_stats():
    stats = []
    for name, s in recognition_stats.items():
        avg_conf = round(s['conf_sum'] / s['total'], 1) if s['total'] > 0 else 0
        accuracy = round(s['correct'] / s['total'] * 100, 1) if s['total'] > 0 else 0
        stats.append({'name':name,'total':s['total'],'correct':s['correct'],
                      'avg_confidence':avg_conf,'accuracy':accuracy})
    return jsonify(stats)

@app.route('/api/unknown_captures')
def get_unknowns():
    return jsonify(unknown_log[-50:])

@app.route('/api/unknown_image/<path:filename>')
def unknown_image(filename):
    path = filename if os.path.isabs(filename) else filename
    if os.path.exists(path):
        return send_file(path)
    return jsonify({'error':'Not found'}), 404

# ── ERP ───────────────────────────────────────────────────────────────────
@app.route('/api/students', methods=['GET'])
def get_students():
    return jsonify(excel.get_all_students())

@app.route('/api/students', methods=['POST'])
def add_student():
    data = request.form.to_dict() if request.content_type and 'multipart' in request.content_type else (request.json or {})
    name = data.get('Name','').strip()
    photos = request.files.getlist('photos')
    if photos and name:
        person_dir = os.path.join('dataset', name)
        os.makedirs(person_dir, exist_ok=True)
        existing = len([f for f in os.listdir(person_dir) if f.lower().endswith(('.jpg','.jpeg','.png'))])
        for i, photo in enumerate(photos):
            if photo.filename:
                ext   = os.path.splitext(photo.filename)[1] or '.jpg'
                photo.save(os.path.join(person_dir, f"img_{existing+i+1}{ext}"))
        data['PhotoPath'] = os.path.join('dataset', name)
    result = excel.add_student(data)
    if result.get('success'):
        excel.sync_students_to_attendance()
    return jsonify(result)

@app.route('/api/students/<n>', methods=['PUT'])
def update_student(n):
    return jsonify(excel.update_student(n, request.json or {}))

@app.route('/api/students/<n>', methods=['DELETE'])
def delete_student(n):
    return jsonify(excel.delete_student(n))

@app.route('/api/students/<n>/photo')
def student_photo(n):
    student   = excel.get_student_by_name(n)
    photo_dir = student.get('PhotoPath', os.path.join('dataset', n))
    if os.path.isdir(photo_dir):
        imgs = sorted([f for f in os.listdir(photo_dir) if f.lower().endswith(('.jpg','.jpeg','.png'))])
        if imgs:
            return send_file(os.path.join(photo_dir, imgs[0]))
    return jsonify({'error':'No photo'}), 404

@app.route('/api/students/<n>/attendance')
def student_full_attendance(n):
    return jsonify(excel.get_student_full_attendance(n))

@app.route('/api/retrain', methods=['POST'])
def retrain():
    global xai
    try:
        import importlib
        m = importlib.import_module('xai_module')
        importlib.reload(m)
        xai = m
        return jsonify({'success':True,'msg':f'Reloaded — {len(xai.dataset_embeddings)} person(s)'})
    except Exception as e:
        return jsonify({'success':False,'msg':str(e)})

# ── WhatsApp ──────────────────────────────────────────────────────────────
def fmt_phone(phone: str) -> str:
    """Return E.164 format. Indian numbers: prefix +91."""
    p = str(phone).strip().replace(' ','').replace('-','').replace('(','').replace(')','')
    # Remove leading 0 if present
    if p.startswith('0'):
        p = p[1:]
    # Add +91 if not already has country code
    if not p.startswith('+'):
        p = '+91' + p
    return p

def wa_link(phone, msg):
    return f"https://wa.me/{fmt_phone(phone).replace('+','')}?text={urllib.parse.quote(msg)}"

def absent_msg(s):
    today = date.today().strftime("%d %b %Y")
    period = get_current_period()
    per_str = f"Period {period} ({PERIODS.get(period,'')})" if period else "today"
    return (f"📢 *FaceCampusGo — Attendance Alert*\n\n"
            f"Dear Parent/Guardian,\n\n"
            f"Your ward *{s.get('Name','N/A')}* "
            f"(Roll No: {s.get('RollNumber','N/A')}, Class: {s.get('Class','')}) "
            f"was marked *ABSENT* on {today} — {per_str}.\n\n"
            f"Please ensure regular attendance.\n\n"
            f"— FaceCampusGo Attendance System 🎓")

def present_msg(s):
    today = date.today().strftime("%d %b %Y")
    return (f"✅ *FaceCampusGo — Attendance Confirmed*\n\n"
            f"Dear Parent/Guardian,\n\n"
            f"*{s.get('Name','N/A')}* (Roll: {s.get('RollNumber','N/A')}) "
            f"has been marked *PRESENT* on {today}. ✅\n\n"
            f"— FaceCampusGo Attendance System 🎓")

@app.route('/api/whatsapp/absent', methods=['POST'])
def wa_absent():
    data   = request.json or {}
    rolls  = data.get('rolls', [])
    all_att = excel.get_today_attendance()
    if rolls:
        absent = [r for r in all_att if r.get('Name') in rolls or r.get('RollNumber') in rolls]
    else:
        absent = [r for r in all_att if r.get('Status') == 'A']
    results = []
    for a in absent:
        s     = excel.get_student_by_name(a['Name'])
        phone = s.get('ParentPhone') or s.get('PhoneNumber','')
        msg   = absent_msg(s)
        results.append({'name':a['Name'],'phone':phone,
                        'msg':msg,'link':wa_link(phone,msg) if phone else ''})
    return jsonify({'results':results,'count':len(results)})

@app.route('/api/whatsapp/present', methods=['POST'])
def wa_present():
    all_att = excel.get_today_attendance()
    present = [r for r in all_att if r.get('Status')=='P']
    results = []
    for p in present:
        s     = excel.get_student_by_name(p['Name'])
        phone = s.get('ParentPhone') or s.get('PhoneNumber','')
        msg   = present_msg(s)
        results.append({'name':p['Name'],'phone':phone,
                        'msg':msg,'link':wa_link(phone,msg) if phone else ''})
    return jsonify({'results':results})

@app.route('/api/whatsapp/hod', methods=['POST'])
def wa_hod():
    data  = request.json or {}
    phone = data.get('hod_phone','')
    summary = excel.get_attendance_summary()
    students = summary.get('students',[])
    today = date.today().strftime("%d %b %Y")
    low   = [s for s in students if s.get('Percentage',100) < 75]
    msg   = (f"📊 *FaceCampusGo HOD Report — {today}*\n\n"
             f"Total: {len(students)} | Below 75%: {len(low)}\n\n")
    for s in low[:10]:
        msg += f"• {s['Name']} — {s['Percentage']}%\n"
    return jsonify({'success':True,'link':wa_link(phone,msg) if phone else '','msg':msg})

@app.route('/api/whatsapp/custom', methods=['POST'])
def wa_custom():
    data  = request.json or {}
    phone = data.get('phone','')
    msg   = data.get('message','')
    return jsonify({'success':True,'link':wa_link(phone,msg) if phone else ''})

@app.route('/api/whatsapp/auto_send', methods=['POST'])
def wa_auto_send():
    """
    Auto-send WhatsApp to ALL absent students using pywhatkit + pyautogui.
    Runs in background thread so browser doesn't time out.
    """
    data = request.json or {}
    mode = data.get('mode', 'absent')   # 'absent' or 'present'

    all_att = excel.get_today_attendance()
    if mode == 'absent':
        targets = [r for r in all_att if r.get('Status') == 'A']
    else:
        targets = [r for r in all_att if r.get('Status') == 'P']

    if not targets:
        return jsonify({'success':False,'msg':'No students to notify'})

    def send_all():
        try:
            import pywhatkit as pwk
            import pyautogui, time as t
        except ImportError:
            socketio.emit('wa_progress',{'done':0,'total':0,
                'error':'pywhatkit/pyautogui not installed.\npip install pywhatkit pyautogui'})
            return

        total = len(targets); done = 0
        socketio.emit('wa_progress',{'done':0,'total':total,'status':'starting'})

        for r in targets:
            s     = excel.get_student_by_name(r['Name'])
            phone = s.get('ParentPhone') or s.get('PhoneNumber','')
            if not phone:
                done += 1
                socketio.emit('wa_progress',{'done':done,'total':total,
                    'name':r['Name'],'status':'skipped','reason':'no phone'})
                continue

            phone_fmt = fmt_phone(phone)
            msg = absent_msg(s) if mode == 'absent' else present_msg(s)

            try:
                now  = datetime.now()
                hr   = now.hour
                mn   = now.minute + 2
                if mn >= 60: hr += 1; mn -= 60

                socketio.emit('wa_progress',{'done':done,'total':total,
                    'name':r['Name'],'status':'sending','phone':phone_fmt})

                pwk.sendwhatmsg(phone_fmt, msg, hr, mn, wait_time=18, tab_close=False)
                t.sleep(22)
                pyautogui.press('enter')
                t.sleep(3)
                pyautogui.hotkey('ctrl','w')
                t.sleep(2)

                done += 1
                socketio.emit('wa_progress',{'done':done,'total':total,
                    'name':r['Name'],'status':'sent','phone':phone_fmt})
            except Exception as e:
                done += 1
                socketio.emit('wa_progress',{'done':done,'total':total,
                    'name':r['Name'],'status':'error','reason':str(e)})

        socketio.emit('wa_progress',{'done':total,'total':total,'status':'complete'})

    threading.Thread(target=send_all, daemon=True).start()
    return jsonify({'success':True,'count':len(targets),
                    'msg':f'Sending to {len(targets)} students in background…'})

# ── HOD ───────────────────────────────────────────────────────────────────
@app.route('/api/hod/report')
def hod_report():
    return jsonify(excel.get_attendance_summary())

@app.route('/api/hod/generate_excel', methods=['POST'])
def hod_excel():
    sheet = excel.generate_hod_report()
    return jsonify({'success':True,'sheet':sheet})

@app.route('/api/download/attendance')
def dl_att():
    from excel_manager import ATT_FILE
    if os.path.exists(ATT_FILE):
        return send_file(ATT_FILE, as_attachment=True, download_name='attendance.xlsx')
    return jsonify({'error':'Not found'}), 404

@app.route('/api/download/erp')
def dl_erp():
    from excel_manager import ERP_FILE
    if os.path.exists(ERP_FILE):
        return send_file(ERP_FILE, as_attachment=True, download_name='students_erp.xlsx')
    return jsonify({'error':'Not found'}), 404

# ── Socket.IO ─────────────────────────────────────────────────────────────
@socketio.on('connect')
def on_connect():
    emit('connected',{
        'running':recognition_running,'facenet':FACENET_OK,'cv2':CV2_OK,
        'dataset':len(xai.dataset_embeddings) if xai else 0,
        'mode':'auto' if (FACENET_OK and xai) else 'manual',
        'periods':PERIODS, 'current_period':get_current_period()
    })

if __name__ == '__main__':
    print(f"\n{'='*58}\n  FaceCampusGo — Facial Attendance System\n"
          f"  PyTorch: {'✅' if FACENET_OK else '❌'}  "
          f"OpenCV: {'✅' if CV2_OK else '❌'}  "
          f"Dataset: {len(xai.dataset_embeddings) if xai else 0} person(s)\n"
          f"  http://localhost:5000\n{'='*58}\n")
    socketio.run(app, host='0.0.0.0', port=5000, debug=False, allow_unsafe_werkzeug=True)

@app.route('/api/available_dates')
def available_dates():
    return jsonify(excel.get_available_dates())
