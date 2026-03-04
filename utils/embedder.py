import os
import numpy as np
from PIL import Image
import torch
from config import DATASET_PATH, EMBEDDINGS_PATH, DEVICE
from models.facenet_model import load_facenet
from utils.face_detector import get_mtcnn

def generate_embeddings():
    model = load_facenet()
    mtcnn = get_mtcnn()

    embeddings_dict = {}

    for person_name in os.listdir(DATASET_PATH):
        person_path = os.path.join(DATASET_PATH, person_name)

        if not os.path.isdir(person_path):
            continue

        person_embeddings = []

        for img_name in os.listdir(person_path):
            img_path = os.path.join(person_path, img_name)

            try:
                img = Image.open(img_path)
            except:
                continue

            face = mtcnn(img)

            if face is not None:
                face = face.unsqueeze(0).to(DEVICE)
                embedding = model(face)
                person_embeddings.append(embedding.detach().cpu().numpy())

        if person_embeddings:
            embeddings_dict[person_name] = np.mean(person_embeddings, axis=0)

    os.makedirs("embeddings", exist_ok=True)
    np.save(EMBEDDINGS_PATH, embeddings_dict)
    print("Embeddings saved successfully.")