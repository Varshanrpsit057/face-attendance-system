from facenet_pytorch import MTCNN
from config import DEVICE

def get_mtcnn():
    return MTCNN(image_size=160, margin=0, device=DEVICE)