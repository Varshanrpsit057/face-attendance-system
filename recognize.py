import torch
import cv2
import pickle
import numpy as np
import requests
from datetime import datetime
from facenet_pytorch import InceptionResnetV1, MTCNN

# ── Cloud API endpoint ─────────────────────────────────────────────────────
# Replace this URL with your deployed Render/Railway app URL.
# Example: "https://facecampusgo.onrender.com"
API_URL = "http://localhost:5000"   # change before deploying client

print("Starting Recognition System...")

device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
print("Using device:", device)

# Load FaceNet model
model = InceptionResnetV1(pretrained='vggface2').eval().to(device)

# Load trained embeddings
with open("embeddings.pkl", "rb") as f:
    embeddings, labels = pickle.load(f)

print("Embeddings loaded successfully")

# Initialize MTCNN
mtcnn = MTCNN(image_size=160, margin=0, device=device)

# Open webcam
cap = cv2.VideoCapture(0)

attendance_marked = set()

def mark_attendance(name):
    if name not in attendance_marked:
        now = datetime.now()
        time_string = now.strftime("%Y-%m-%d %H:%M:%S")
        try:
            response = requests.post(
                f"{API_URL}/api/attendance",
                json={"name": name, "time": time_string},
                timeout=5
            )
            if response.ok:
                attendance_marked.add(name)
                print(f"Attendance sent for {name} → {response.json()}")
            else:
                print(f"Server error for {name}: {response.status_code} {response.text}")
        except requests.exceptions.RequestException as e:
            print(f"Failed to send attendance for {name}: {e}")

print("Press 'q' to exit")

while True:
    ret, frame = cap.read()
    if not ret:
        break

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    boxes, _ = mtcnn.detect(rgb)

    if boxes is not None:
        for box in boxes:
            x1, y1, x2, y2 = map(int, box)
            face = rgb[y1:y2, x1:x2]

            try:
                face = cv2.resize(face, (160, 160))
            except:
                continue

            face = torch.tensor(face).permute(2,0,1).float()/255
            face = face.unsqueeze(0).to(device)

            with torch.no_grad():
                embedding = model(face)

            embedding = embedding.cpu().numpy()

            # Compare with saved embeddings
            distances = np.linalg.norm(embeddings - embedding, axis=1)
            min_dist = np.min(distances)
            min_index = np.argmin(distances)

            if min_dist < 1.0:
                name = labels[min_index]
                mark_attendance(name)
            else:
                name = "Unknown"

            cv2.rectangle(frame, (x1,y1), (x2,y2), (0,255,0), 2)
            cv2.putText(frame, name, (x1, y1-10),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.9, (0,255,0), 2)

    cv2.imshow("Face Attendance System", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()