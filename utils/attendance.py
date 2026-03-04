import os
import pandas as pd
from datetime import datetime
from config import ATTENDANCE_FILE

def mark_attendance(name):
    os.makedirs("outputs", exist_ok=True)

    if os.path.exists(ATTENDANCE_FILE):
        df = pd.read_excel(ATTENDANCE_FILE)
    else:
        df = pd.DataFrame(columns=["Name", "Time"])

    if name not in df["Name"].values:
        new_entry = {
            "Name": name,
            "Time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        df = pd.concat([df, pd.DataFrame([new_entry])], ignore_index=True)
        df.to_excel(ATTENDANCE_FILE, index=False)
        print(f"{name} marked present.")