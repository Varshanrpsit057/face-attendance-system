from facenet_pytorch import InceptionResnetV1
from config import DEVICE

def load_facenet():
    model = InceptionResnetV1(pretrained='vggface2').eval().to(DEVICE)
    return model