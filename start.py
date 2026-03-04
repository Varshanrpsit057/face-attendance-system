"""
start.py  —  Run this to install missing packages and start the web server.
             python start.py
"""
import subprocess, sys, os

CORE = {
    "flask":          "flask",
    "flask_socketio": "flask-socketio",
    "flask_cors":     "flask-cors",
    "eventlet":       "eventlet",
    "cv2":            "opencv-python",
    "numpy":          "numpy",
    "pandas":         "pandas",
    "openpyxl":       "openpyxl",
    "PIL":            "Pillow",
}

TORCH = {
    "torch":           "torch torchvision --index-url https://download.pytorch.org/whl/cpu",
    "facenet_pytorch": "facenet-pytorch",
}

def ok(mod):
    try: __import__(mod); return True
    except ImportError: return False

def install(pip_str):
    subprocess.check_call([sys.executable,"-m","pip","install"]+pip_str.split()+" --quiet".split(),
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def main():
    print("=" * 58)
    print("  Facial Attendance System — Web GUI")
    print("=" * 58)

    os.makedirs("data",      exist_ok=True)
    os.makedirs("dataset",   exist_ok=True)
    os.makedirs("embeddings",exist_ok=True)
    os.makedirs("templates", exist_ok=True)
    os.makedirs("static/css",exist_ok=True)
    os.makedirs("static/js", exist_ok=True)

    missing_core  = [(m,p) for m,p in CORE.items()  if not ok(m)]
    missing_torch = [(m,p) for m,p in TORCH.items() if not ok(m)]

    if missing_core:
        print(f"Installing {len(missing_core)} core package(s)...")
        for mod, pkg in missing_core:
            print(f"  {pkg}", end=" ... ", flush=True)
            try: install(pkg); print("✅")
            except: print("❌ — run manually: pip install " + pkg); sys.exit(1)

    if missing_torch:
        print(f"\nInstalling PyTorch / facenet-pytorch ({len(missing_torch)} pkg)...")
        print("  (first-time install may take a few minutes)\n")
        for mod, pkg in missing_torch:
            print(f"  {pkg.split()[0]}", end=" ... ", flush=True)
            try: install(pkg); print("✅")
            except Exception as e:
                print("❌")
                print(f"""
  ─────────────────────────────────────────────────────
  PyTorch install failed. Try manually:
    pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
    pip install facenet-pytorch

  Or visit: https://pytorch.org/get-started/locally/
  ─────────────────────────────────────────────────────""")
                input("\nPress Enter to continue (recognition will be in manual mode)...")
                break

    print()
    print("  Starting server...")
    print("  ─────────────────────────────────────────────")
    print("  Dashboard  →  http://localhost:5000")
    print("  ERP        →  http://localhost:5000/erp")
    print("  HOD Report →  http://localhost:5000/hod")
    print("  ─────────────────────────────────────────────")
    print("  Press CTRL+C to stop.\n")

    from app import socketio, app
    socketio.run(app, host="0.0.0.0", port=5000, debug=False, allow_unsafe_werkzeug=True)

if __name__ == "__main__":
    main()
