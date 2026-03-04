import os
import torch
from facenet_pytorch import InceptionResnetV1, MTCNN
from PIL import Image
import pickle
import numpy as np

print("Script started")

device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
print("Using device:", device)

# Initialize MTCNN and FaceNet
mtcnn = MTCNN(image_size=160, margin=0, device=device)
model = InceptionResnetV1(pretrained='vggface2').eval().to(device)

dataset_path = "dataset/train"
embeddings = []
labels = []

print("Checking dataset folder...")

if not os.path.exists(dataset_path):
    print("Dataset folder not found!")
    exit()

print("Dataset folder exists")

persons = os.listdir(dataset_path)
print("Persons found:", persons)

for person in persons:
    person_folder = os.path.join(dataset_path, person)

    for img_name in os.listdir(person_folder):
        img_path = os.path.join(person_folder, img_name)
        print("Processing:", img_path)

        try:
            img = Image.open(img_path).convert('RGB')
        except:
            print("Error opening image:", img_path)
            continue

        face = mtcnn(img)

        if face is None:
            print("⚠ Face NOT detected in:", img_name)
            continue

        face = face.unsqueeze(0).to(device)

        with torch.no_grad():
            embedding = model(face)

        embeddings.append(embedding.cpu().numpy())
        labels.append(person)

        print("✅ Face processed:", img_name)

if len(embeddings) == 0:
    print("❌ No embeddings generated!")
    exit()

embeddings = np.vstack(embeddings)

with open("embeddings.pkl", "wb") as f:
    pickle.dump((embeddings, labels), f)

print("🎉 Training complete! Embeddings saved.")