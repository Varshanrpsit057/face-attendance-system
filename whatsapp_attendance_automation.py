"""
WhatsApp Attendance Automation System - AUTO SEND VERSION
Automatically clicks the Send button after typing message
"""

import pandas as pd
import pywhatkit as pwk
import pyautogui
import time
from datetime import datetime

class WhatsAppAttendanceBot:
    def __init__(self, excel_file_path):
        """
        Initialize the WhatsApp Attendance Bot
        
        Args:
            excel_file_path: Path to Excel file containing student attendance data
        """
        self.excel_file = excel_file_path
        self.absent_students = []
        
    def load_attendance_data(self):
        """Load attendance data from Excel file"""
        try:
            # Read Excel file
            df = pd.read_excel(self.excel_file)
            
            print("📊 Loaded Excel file successfully!")
            print(f"Total records: {len(df)}")
            
            # Filter absent students (assuming 'Status' column has 'Absent' value)
            self.absent_students = df[df['Status'].str.lower() == 'absent']
            
            print(f"🔴 Found {len(self.absent_students)} absent students")
            return True
            
        except Exception as e:
            print(f"❌ Error loading Excel file: {str(e)}")
            return False
    
    def send_message_to_student(self, phone_number, student_name, date):
        """
        Send WhatsApp message to individual student with AUTO SEND
        
        Args:
            phone_number: Student's phone number with country code (e.g., +919876543210)
            student_name: Name of the student
            date: Date of absence
        """
        message = f"""Dear {student_name},

This is an automated notification from the college attendance system.

⚠️ ABSENCE ALERT
You were marked ABSENT on {date}.

Please ensure regular attendance as per college regulations. If this absence was due to valid reasons, kindly submit your leave application to the concerned department.

For queries, contact your class coordinator.

Regards,
College Administration"""
        
        try:
            # Get current time and add 2 minutes for scheduling
            now = datetime.now()
            hour = now.hour
            minute = now.minute + 2
            
            if minute >= 60:
                hour += 1
                minute = minute - 60
            
            print(f"📱 Scheduling message to {student_name} ({phone_number}) at {hour}:{minute}")
            
            # Send message (will open WhatsApp Web)
            # Using wait_time=15 and tab_close=False to keep control
            pwk.sendwhatmsg(phone_number, message, hour, minute, wait_time=15, tab_close=False)
            
            # Wait for WhatsApp Web to load and message to be typed
            print("⏳ Waiting for message to be typed...")
            time.sleep(20)  # Wait for message to be fully typed
            
            # Click the Send button using Enter key (more reliable than clicking)
            print("📤 Pressing Enter to send message...")
            pyautogui.press('enter')
            
            # Wait for message to be sent
            time.sleep(3)
            
            print(f"✅ Message sent to {student_name}")
            
            # Close the tab (optional)
            pyautogui.hotkey('ctrl', 'w')
            time.sleep(2)
            
            return True
            
        except Exception as e:
            print(f"❌ Error sending message to {student_name}: {str(e)}")
            return False
    
    def send_summary_to_hod(self, hod_phone, hod_name, date):
        """
        Send summary report to HOD with AUTO SEND
        
        Args:
            hod_phone: HOD's phone number with country code
            hod_name: Name of HOD
            date: Date of attendance
        """
        # Create summary
        total_absent = len(self.absent_students)
        
        # Create student list
        student_list = "\n".join([
            f"{i+1}. {row['Name']} - {row['Roll_Number']}" 
            for i, (_, row) in enumerate(self.absent_students.iterrows())
        ])
        
        message = f"""Dear {hod_name},

📊 DAILY ATTENDANCE REPORT
Date: {date}

Total Absent Students: {total_absent}

ABSENT STUDENTS LIST:
{student_list}

Automated messages have been sent to all absent students.

This is an automated report from the Attendance Management System.

Regards,
System Administrator"""
        
        try:
            now = datetime.now()
            hour = now.hour
            minute = now.minute + 2
            
            if minute >= 60:
                hour += 1
                minute = minute - 60
            
            print(f"📱 Scheduling summary to HOD at {hour}:{minute}")
            
            pwk.sendwhatmsg(hod_phone, message, hour, minute, wait_time=15, tab_close=False)
            
            # Wait for message to be typed
            print("⏳ Waiting for message to be typed...")
            time.sleep(20)
            
            # Press Enter to send
            print("📤 Pressing Enter to send message...")
            pyautogui.press('enter')
            time.sleep(3)
            
            # Close tab
            pyautogui.hotkey('ctrl', 'w')
            time.sleep(2)
            
            print("✅ Summary sent to HOD")
            return True
            
        except Exception as e:
            print(f"❌ Error sending message to HOD: {str(e)}")
            return False
    
    def run_automation(self, hod_phone, hod_name, attendance_date):
        """
        Main function to run the complete automation
        
        Args:
            hod_phone: HOD's phone number
            hod_name: HOD's name
            attendance_date: Date of attendance
        """
        print("🚀 Starting WhatsApp Attendance Automation System (AUTO SEND)")
        print("=" * 60)
        print("⚠️  IMPORTANT: Do NOT use keyboard/mouse during automation!")
        print("=" * 60)
        
        # Load data
        if not self.load_attendance_data():
            return
        
        if len(self.absent_students) == 0:
            print("✅ No absent students found. All students are present!")
            return
        
        print("\n📤 Sending messages to absent students...")
        print("-" * 60)
        
        # Send messages to each absent student
        success_count = 0
        for index, row in self.absent_students.iterrows():
            student_name = row['Name']
            phone_number = str(row['Phone_Number'])
            
            # Ensure phone number has country code
            if not phone_number.startswith('+'):
                phone_number = '+91' + phone_number  # Add India country code
            
            if self.send_message_to_student(phone_number, student_name, attendance_date):
                success_count += 1
        
        print(f"\n✅ Successfully sent {success_count}/{len(self.absent_students)} messages to students")
        
        # Send summary to HOD
        print("\n📤 Sending summary report to HOD...")
        print("-" * 60)
        self.send_summary_to_hod(hod_phone, hod_name, attendance_date)
        
        print("\n" + "=" * 60)
        print("🎉 Automation completed successfully!")


# Example usage
if __name__ == "__main__":
    # ========== CONFIGURATION - UPDATE THESE VALUES ==========
    
    # Excel file path (use raw string for Windows)
    EXCEL_FILE = r"C:\Users\barat\Desktop\project 1\facial_attendance_system\attendance.xlsx"

    # HOD Details
    HOD_PHONE = "+916374821177"     # HOD's phone number with country code
    HOD_NAME = "Dr. varshan "   # HOD's name
    ATTENDANCE_DATE = "15-Feb-2026" # Date of attendance
    
    # ==========================================================
    
    print("\n" + "="*60)
    print("  WhatsApp Attendance Automation - AUTO SEND Mode")
    print("="*60)
    print("\n⚠️  IMPORTANT INSTRUCTIONS:")
    print("1. Make sure WhatsApp Web is logged in")
    print("2. Keep Chrome window visible (don't minimize)")
    print("3. Do NOT touch keyboard or mouse during automation")
    print("4. Each message will auto-send using Enter key")
    print("5. Script will close tabs automatically")
    print("\n" + "="*60)
    
    input("\nPress Enter to start automation...")
    
    # Create bot instance
    bot = WhatsAppAttendanceBot(EXCEL_FILE)
    
    # Run automation
    bot.run_automation(HOD_PHONE, HOD_NAME, ATTENDANCE_DATE)
