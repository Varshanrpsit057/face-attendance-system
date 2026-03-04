import torch
import torch.nn.functional as F
import numpy as np
import cv2
from facenet_pytorch import InceptionResnetV1, MTCNN
from PIL import Image
import os
import time

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

mtcnn = MTCNN(keep_all=False, device=device)
model = InceptionResnetV1(pretrained='vggface2').eval().to(device)


def load_dataset_embeddings(dataset_path="dataset"):
    embeddings = {}

    for person in os.listdir(dataset_path):
        person_path = os.path.join(dataset_path, person)
        if os.path.isdir(person_path):
            emb_list = []

            for img_name in os.listdir(person_path):
                img_path = os.path.join(person_path, img_name)
                img = Image.open(img_path).convert("RGB")

                face = mtcnn(img)
                if face is not None:
                    face = face.unsqueeze(0).to(device)
                    emb = model(face).detach().cpu()
                    emb_list.append(emb)

            if len(emb_list) > 0:
                avg_emb = torch.mean(torch.stack(emb_list), dim=0)
                embeddings[person] = avg_emb

    return embeddings


dataset_embeddings = load_dataset_embeddings()


def get_embedding(frame):
    img = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    img = Image.fromarray(img)

    face = mtcnn(img)
    if face is None:
        return None, None

    face = face.unsqueeze(0).to(device)
    emb = model(face).detach().cpu()
    return emb, face


def compute_region_similarity(face_tensor, dataset_emb):
    face_np = face_tensor.squeeze().permute(1,2,0).cpu().numpy()
    h, w, _ = face_np.shape

    regions = {
        "Eyes Region": face_np[0:int(h*0.33), :, :],
        "Nose Region": face_np[int(h*0.33):int(h*0.66), :, :],
        "Mouth Region": face_np[int(h*0.66):h, :, :]
    }

    scores = {}

    for region_name, region_img in regions.items():
        region_img = cv2.resize(region_img, (160,160))
        region_img = torch.tensor(region_img).permute(2,0,1).float().unsqueeze(0).to(device)

        region_emb = model(region_img).detach().cpu()
        score = F.cosine_similarity(region_emb, dataset_emb).item()
        scores[region_name] = round(score*100,2)

    return scores