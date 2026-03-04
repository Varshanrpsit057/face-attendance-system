import torch

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

DATASET_PATH = "dataset/train"
EMBEDDINGS_PATH = "embeddings/face_embeddings.npy"
ATTENDANCE_FILE = "outputs/attendance.xlsx"

THRESHOLD = 0.9