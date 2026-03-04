"""
excel_manager.py — FaceCampusGo
Period-wise attendance: columns = YYYY-MM-DD_P{1..8}
8 periods per day, 09:00–17:00
"""

import os, openpyxl, pandas as pd
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, Reference
from datetime import datetime, date

ERP_FILE = "data/students_erp.xlsx"
ATT_FILE = "data/attendance.xlsx"

PERIODS = {1:"09:00-10:00",2:"10:00-11:00",3:"11:00-12:00",4:"12:00-13:00",
           5:"13:00-14:00",6:"14:00-15:00",7:"15:00-16:00",8:"16:00-17:00"}

_PF  = PatternFill("solid", fgColor="C6EFCE")
_AF  = PatternFill("solid", fgColor="FFC7CE")
_WF  = PatternFill("solid", fgColor="FFEB9C")
_HF  = PatternFill("solid", fgColor="1F4E79")
_SF  = PatternFill("solid", fgColor="2E75B6")
_WFN = Font(color="FFFFFF", bold=True, size=11)
_PFN = Font(color="375623", bold=True)
_AFN = Font(color="9C0006", bold=True)
_BD  = Border(left=Side(style='thin'), right=Side(style='thin'),
               top=Side(style='thin'), bottom=Side(style='thin'))
_CTR = Alignment(horizontal="center", vertical="center", wrap_text=True)

ERP_COLS = ["Name","RollNumber","Class","Section","Department",
            "PhoneNumber","ParentPhone","Email","ParentEmail",
            "HODPhone","DateOfBirth","Address","PhotoPath","RegisteredOn"]

def _style_hdr(ws, row, n, fill=_HF):
    for c in range(1, n+1):
        cell = ws.cell(row=row, column=c)
        cell.fill = fill; cell.font = _WFN
        cell.alignment = _CTR; cell.border = _BD
    ws.row_dimensions[row].height = 26

def _auto_w(ws):
    for col in ws.columns:
        ml = max((len(str(c.value or '')) for c in col), default=0)
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(ml+4, 36)

def _period_col(date_str: str, period: int) -> str:
    return f"{date_str}_P{period}"

def _today_cols(ws, date_str: str) -> dict:
    """Ensure today's 8 period columns exist. Return {period→col_index}."""
    headers = [c.value for c in ws[1]]
    result  = {}
    for p in range(1, 9):
        key = _period_col(date_str, p)
        if key in headers:
            result[p] = headers.index(key) + 1
        else:
            nc   = len(headers) + 1
            cell = ws.cell(row=1, column=nc, value=key)
            cell.fill = _SF; cell.font = _WFN
            cell.alignment = _CTR; cell.border = _BD
            ws.column_dimensions[get_column_letter(nc)].width = 13
            headers.append(key)
            result[p] = nc
    return result


class ExcelManager:
    def __init__(self):
        self._init_erp()
        self._init_att()
        self._sync_dataset_folders()

    def _init_erp(self):
        if os.path.exists(ERP_FILE): return
        wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Students"
        ws.append(ERP_COLS); _style_hdr(ws, 1, len(ERP_COLS))
        ws.freeze_panes = "A2"; wb.save(ERP_FILE)

    def _init_att(self):
        if os.path.exists(ATT_FILE): return
        wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Attendance"
        ws.append(["Name","RollNumber","Class","Department"])
        _style_hdr(ws, 1, 4); ws.freeze_panes = "E2"; wb.save(ATT_FILE)

    def _sync_dataset_folders(self):
        ds = "dataset"
        if not os.path.isdir(ds): return
        existing = {s["Name"] for s in self.get_all_students()}
        for name in os.listdir(ds):
            if os.path.isdir(os.path.join(ds, name)) and name not in existing:
                self.add_student({"Name": name, "PhotoPath": os.path.join(ds, name)})
        self.sync_students_to_attendance()

    # ── ERP CRUD ──────────────────────────────────────────────────────────
    def add_student(self, data: dict) -> dict:
        self._init_erp()
        wb = openpyxl.load_workbook(ERP_FILE); ws = wb["Students"]
        for row in ws.iter_rows(min_row=2, values_only=True):
            if str(row[0]).strip().lower() == str(data.get("Name","")).strip().lower():
                return {"success": False, "message": "Student already exists"}
        data["RegisteredOn"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ws.append([data.get(c,"") for c in ERP_COLS])
        nr = ws.max_row
        alt = PatternFill("solid", fgColor="EBF3FB" if nr%2==0 else "FFFFFF")
        for c in range(1, len(ERP_COLS)+1):
            cell = ws.cell(row=nr, column=c)
            cell.fill = alt; cell.border = _BD; cell.alignment = _CTR
        _auto_w(ws); wb.save(ERP_FILE)
        return {"success": True, "message": f"{data.get('Name')} registered"}

    def get_all_students(self) -> list:
        self._init_erp()
        try:
            df = pd.read_excel(ERP_FILE, sheet_name="Students", dtype=str)
            df.fillna("", inplace=True)
            return df.to_dict(orient="records")
        except Exception: return []

    def get_student_by_name(self, name: str) -> dict:
        for s in self.get_all_students():
            if s.get("Name","").strip().lower() == name.strip().lower():
                return s
        return {"Name": name}

    def update_student(self, name: str, updates: dict) -> dict:
        self._init_erp()
        wb = openpyxl.load_workbook(ERP_FILE); ws = wb["Students"]
        headers = [c.value for c in ws[1]]
        for row in ws.iter_rows(min_row=2):
            if str(row[0].value).strip().lower() == name.strip().lower():
                for k, v in updates.items():
                    if k in headers: row[headers.index(k)].value = v
                wb.save(ERP_FILE)
                return {"success": True, "message": "Updated"}
        return {"success": False, "message": "Not found"}

    def delete_student(self, name: str) -> dict:
        self._init_erp()
        wb = openpyxl.load_workbook(ERP_FILE); ws = wb["Students"]
        for i, row in enumerate(ws.iter_rows(min_row=2), start=2):
            if str(row[0].value).strip().lower() == name.strip().lower():
                ws.delete_rows(i); wb.save(ERP_FILE)
                return {"success": True, "message": "Deleted"}
        return {"success": False, "message": "Not found"}

    # ── Attendance ─────────────────────────────────────────────────────────
    def sync_students_to_attendance(self):
        self._init_att()
        students = self.get_all_students()
        wb = openpyxl.load_workbook(ATT_FILE); ws = wb["Attendance"]
        existing = set()
        for row in ws.iter_rows(min_row=2, values_only=True):
            if row[0]: existing.add(str(row[0]).strip().lower())
        for s in students:
            n = s.get("Name","").strip()
            if n and n.lower() not in existing:
                ws.append([n, s.get("RollNumber",""), s.get("Class",""), s.get("Department","")])
                nr = ws.max_row
                for c in range(1,5):
                    ws.cell(row=nr, column=c).border = _BD
                    ws.cell(row=nr, column=c).alignment = _CTR
                existing.add(n.lower())
        wb.save(ATT_FILE)

    def mark_attendance(self, name: str, status: str, period: int = None) -> dict:
        self._init_att()
        self.sync_students_to_attendance()
        today = date.today().strftime("%Y-%m-%d")
        if period is None:
            h = datetime.now().hour
            period = max(1, min(8, h - 8)) if 9 <= h < 17 else 1

        wb = openpyxl.load_workbook(ATT_FILE); ws = wb["Attendance"]
        col_map = _today_cols(ws, today)
        tc = col_map.get(period)
        if not tc:
            wb.save(ATT_FILE)
            return {"success": False, "message": "Period column error"}

        for row in ws.iter_rows(min_row=2):
            if str(row[0].value).strip().lower() == name.strip().lower():
                cell = ws.cell(row=row[0].row, column=tc, value=status)
                cell.fill   = _PF if status=="P" else _AF
                cell.font   = _PFN if status=="P" else _AFN
                cell.border = _BD; cell.alignment = _CTR
                wb.save(ATT_FILE)
                return {"success": True, "name": name, "date": today,
                        "period": period, "status": status}
        wb.save(ATT_FILE)
        return {"success": False, "message": f"{name} not found"}

    def get_today_attendance(self) -> list:
        return self.get_attendance_by_date(date.today().strftime("%Y-%m-%d"))

    def get_attendance_by_date(self, date_str: str) -> list:
        self._init_att()
        try:
            wb = openpyxl.load_workbook(ATT_FILE); ws = wb["Attendance"]
            headers = [c.value for c in ws[1]]
            # Find columns for this date
            period_cols = {}
            for p in range(1, 9):
                key = _period_col(date_str, p)
                if key in headers:
                    period_cols[p] = headers.index(key)
            result = []
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row[0]: continue
                periods_data = {}
                present_count = 0
                for p, ci in period_cols.items():
                    val = str(row[ci]).strip() if ci < len(row) and row[ci] else "—"
                    periods_data[p] = val
                    if val == "P": present_count += 1
                # Overall status: P if any period present, A if all absent/marked
                if present_count > 0:
                    overall = "P"
                elif any(v in ("P","A") for v in periods_data.values()):
                    overall = "A"
                else:
                    overall = "—"
                result.append({
                    "Name": str(row[0]), "RollNumber": str(row[1] or ""),
                    "Class": str(row[2] or ""), "Department": str(row[3] or ""),
                    "Status": overall, "Periods": periods_data,
                    "PresentPeriods": present_count,
                    "TotalMarked": len([v for v in periods_data.values() if v in ("P","A")])
                })
            return result
        except Exception as e:
            print("get_attendance_by_date error:", e)
            return []

    def get_student_full_attendance(self, name: str) -> dict:
        """Return full period-wise history for one student."""
        self._init_att()
        try:
            wb = openpyxl.load_workbook(ATT_FILE); ws = wb["Attendance"]
            headers = [c.value for c in ws[1]]
            # Collect all date-period keys
            date_period_map = {}  # date → {period → col_index}
            for i, h in enumerate(headers[4:], start=4):
                if h and isinstance(h, str) and '_P' in h:
                    parts = h.rsplit('_P', 1)
                    if len(parts) == 2:
                        d, p = parts[0], parts[1]
                        if d not in date_period_map:
                            date_period_map[d] = {}
                        try: date_period_map[d][int(p)] = i
                        except ValueError: pass

            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row[0]: continue
                if str(row[0]).strip().lower() != name.strip().lower(): continue
                history = {}
                for d, pcols in sorted(date_period_map.items()):
                    history[d] = {}
                    for p in range(1, 9):
                        ci  = pcols.get(p)
                        val = str(row[ci]).strip() if ci is not None and ci < len(row) and row[ci] else "—"
                        history[d][p] = val
                student = self.get_student_by_name(name)
                return {"name": name, "student": student, "history": history,
                        "periods": PERIODS}
        except Exception as e:
            print("get_student_full_attendance error:", e)
        return {"name": name, "student": {}, "history": {}, "periods": PERIODS}

    def get_attendance_summary(self) -> dict:
        self._init_att()
        try:
            wb = openpyxl.load_workbook(ATT_FILE); ws = wb["Attendance"]
            headers = [c.value for c in ws[1]]
            period_cols = [i for i, h in enumerate(headers) if h and '_P' in str(h)]
            all_dates   = sorted(set(str(h).rsplit('_P',1)[0] for i,h in enumerate(headers)
                                     if i in period_cols))
            summary = []
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row[0]: continue
                vals    = [str(row[i]).strip() for i in period_cols if i < len(row) and row[i]]
                total   = len(vals)
                present = vals.count("P")
                pct     = round(present/total*100,1) if total else 0
                status  = "good" if pct>=75 else "caution" if pct>=60 else "critical"
                summary.append({
                    "Name": str(row[0]), "RollNumber": str(row[1] or ""),
                    "Class": str(row[2] or ""), "Department": str(row[3] or ""),
                    "TotalPeriods": total, "Present": present, "Absent": total-present,
                    "Percentage": pct, "Status": status
                })
            return {"students": summary, "total": len(summary), "dates": all_dates,
                    "periods": PERIODS}
        except Exception as e:
            return {"students": [], "total": 0, "dates": [], "periods": PERIODS, "error": str(e)}

    def get_available_dates(self) -> list:
        self._init_att()
        try:
            wb = openpyxl.load_workbook(ATT_FILE); ws = wb["Attendance"]
            headers = [c.value for c in ws[1]]
            dates = sorted(set(str(h).rsplit('_P',1)[0] for h in headers
                               if h and isinstance(h,str) and '_P' in h))
            return dates
        except Exception: return []

    def generate_hod_report(self) -> str:
        wb = openpyxl.load_workbook(ATT_FILE)
        sname = f"HOD_{date.today().strftime('%Y%m%d')}"
        if sname in wb.sheetnames: del wb[sname]
        ws = wb.create_sheet(sname)
        ws.merge_cells("A1:I1")
        ws["A1"] = f"FaceCampusGo — HOD Report  {date.today().strftime('%d %B %Y')}"
        ws["A1"].font = Font(bold=True, size=14, color="FFFFFF")
        ws["A1"].fill = PatternFill("solid", fgColor="1F3864")
        ws["A1"].alignment = _CTR; ws.row_dimensions[1].height = 34
        cols = ["Name","Roll","Class","Dept","Total Periods","Present","Absent","Att %","Risk"]
        ws.append(cols); _style_hdr(ws, 2, len(cols))
        for i, s in enumerate(self.get_attendance_summary()["students"], start=3):
            p  = s["Percentage"]
            rf = PatternFill("solid", fgColor="C6EFCE" if p>=75 else ("FFEB9C" if p>=60 else "FFC7CE"))
            ws.append([s["Name"],s["RollNumber"],s["Class"],s["Department"],
                       s["TotalPeriods"],s["Present"],s["Absent"],f"{p}%",
                       "Good" if p>=75 else "Caution" if p>=60 else "Critical"])
            for c in range(1,10):
                cell = ws.cell(row=i, column=c)
                cell.border = _BD; cell.alignment = _CTR
                if c in (8,9): cell.fill = rf; cell.font = Font(bold=True)
                else: cell.fill = PatternFill("solid", fgColor="E8F0FE" if i%2==0 else "FFFFFF")
        _auto_w(ws); wb.save(ATT_FILE)
        return sname
