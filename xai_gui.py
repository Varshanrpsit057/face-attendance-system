import tkinter as tk
from PIL import Image, ImageTk
import cv2
import time
import torch
import torch.nn.functional as F
from datetime import datetime
from openpyxl import Workbook, load_workbook
import os

from xai_module import get_embedding, dataset_embeddings, compute_region_similarity


ATTENDANCE_FILE = "attendance.xlsx"
SIMILARITY_THRESHOLD = 0.75  # Adjust if needed


class FaceRecognitionGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("AI Face Recognition Attendance System")

        self.video = cv2.VideoCapture(0)

        self.label = tk.Label(root)
        self.label.pack()

        self.result_label = tk.Label(root, text="", font=("Arial", 13))
        self.result_label.pack()

        self.next_button = tk.Button(
            root,
            text="Check Next Person",
            command=self.start_next_person
        )
        self.next_button.pack(pady=10)

        self.person_list = list(dataset_embeddings.keys())
        self.current_index = 0

        self.initialize_excel()

        self.start_recognition()

    # ==============================
    # Excel Initialization
    # ==============================
    def initialize_excel(self):
        if not os.path.exists(ATTENDANCE_FILE):
            wb = Workbook()
            ws = wb.active
            ws.append(["Name", "Attendance", "Time"])
            wb.save(ATTENDANCE_FILE)

    def mark_attendance(self, name, status):
        wb = load_workbook(ATTENDANCE_FILE)
        ws = wb.active
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ws.append([name, status, current_time])
        wb.save(ATTENDANCE_FILE)

    # ==============================
    # Recognition Logic
    # ==============================
    def start_recognition(self):
        self.start_time = time.time()
        self.best_score = 0
        self.best_face_tensor = None
        self.update_video()

    def update_video(self):
        ret, frame = self.video.read()

        if ret:
            emb, face_tensor = get_embedding(frame)

            if emb is not None:
                person = self.person_list[self.current_index]
                dataset_emb = dataset_embeddings[person]

                score = F.cosine_similarity(emb, dataset_emb).item()

                if score > self.best_score:
                    self.best_score = score
                    self.best_face_tensor = face_tensor

            elapsed = time.time() - self.start_time

            if elapsed >= 10:
                self.show_final_result()
                return

            img = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(img)
            img = img.resize((600, 450))
            imgtk = ImageTk.PhotoImage(image=img)

            self.label.imgtk = imgtk
            self.label.configure(image=imgtk)

        self.root.after(30, self.update_video)

    # ==============================
    # Final Result
    # ==============================
    def show_final_result(self):
        person = self.person_list[self.current_index]
        confidence = round(self.best_score * 100, 2)

        if self.best_score >= SIMILARITY_THRESHOLD:
            status = "Present"
        else:
            status = "Absent"

        explanation = ""
        if self.best_face_tensor is not None:
            region_scores = compute_region_similarity(
                self.best_face_tensor,
                dataset_embeddings[person]
            )

            explanation = "\nFeature Contribution:\n"
            for region, score in region_scores.items():
                explanation += f"{region}: {score}%\n"

        self.result_label.config(
            text=f"Person: {person}\n"
                 f"Highest Similarity: {confidence}%\n"
                 f"Attendance: {status}\n"
                 f"{explanation}"
        )

        self.mark_attendance(person, status)

    # ==============================
    # Next Person
    # ==============================
    def start_next_person(self):
        self.current_index += 1

        if self.current_index >= len(self.person_list):
            self.result_label.config(
                text="All persons checked.\nAttendance Completed."
            )
            return

        self.start_recognition()

    def __del__(self):
        self.video.release()


if __name__ == "__main__":
    root = tk.Tk()
    app = FaceRecognitionGUI(root)
    root.mainloop()