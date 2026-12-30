from pathlib import Path
from tkinter import filedialog, messagebox
import customtkinter as ctk
from utils.timezone import format_date_display


class AttendanceRecordsFrame(ctk.CTkFrame):
    """Searchable, filterable attendance records viewer with export."""

    def __init__(self, master, attendance_service, course_batch_service, excel_service):
        super().__init__(master, fg_color="transparent")
        self.att_service = attendance_service
        self.cb_service = course_batch_service
        self.excel_service = excel_service
        self.current_records = []

        self._build_ui()
        self.refresh()

    def _build_ui(self):
        ctk.CTkLabel(self, text="Attendance Records", font=ctk.CTkFont(size=22, weight="bold"), text_color=("#0F2C59", "#4CC9F0")).pack(anchor="w", padx=12, pady=(4, 8))

        flt = ctk.CTkFrame(self, corner_radius=10)
        flt.pack(fill="x", padx=12, pady=4)

        self.name_ent = ctk.CTkEntry(flt, placeholder_text="Student Name", width=150)
        self.name_ent.grid(row=0, column=0, padx=6, pady=8)
        self.roll_ent = ctk.CTkEntry(flt, placeholder_text="Roll Number", width=120)
        self.roll_ent.grid(row=0, column=1, padx=6, pady=8)
        self.status_cb = ctk.CTkComboBox(flt, values=["All", "Present", "Late", "Absent", "Leave"], width=120)
        self.status_cb.set("All")
        self.status_cb.grid(row=0, column=2, padx=6, pady=8)
        self.method_cb = ctk.CTkComboBox(flt, values=["All", "Face Recognition", "Manual", "Auto-System"], width=150)
        self.method_cb.set("All")
        self.method_cb.grid(row=0, column=3, padx=6, pady=8)
        self.from_ent = ctk.CTkEntry(flt, placeholder_text="From (YYYY-MM-DD)", width=130)
        self.from_ent.grid(row=0, column=4, padx=6, pady=8)
        self.to_ent = ctk.CTkEntry(flt, placeholder_text="To (YYYY-MM-DD)", width=130)
        self.to_ent.grid(row=0, column=5, padx=6, pady=8)

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=12, pady=4)
        ctk.CTkButton(btns, text="Apply Filters", width=110, command=self.refresh, fg_color="#0F2C59").pack(side="left", padx=4)
        ctk.CTkButton(btns, text="Clear Filters", width=110, command=self._clear).pack(side="left", padx=4)
        ctk.CTkButton(btns, text="Export Filtered (XLSX)", width=160, command=lambda: self._export("xlsx"), fg_color="#008080").pack(side="right", padx=4)
        ctk.CTkButton(btns, text="Export Filtered (CSV)", width=150, command=lambda: self._export("csv"), fg_color="#198754").pack(side="right", padx=4)

        self.summary_lbl = ctk.CTkLabel(self, text="Total Records: 0", font=ctk.CTkFont(weight="bold"))
        self.summary_lbl.pack(anchor="w", padx=14, pady=4)

        self.table_box = ctk.CTkTextbox(self, font=ctk.CTkFont(family="Consolas", size=12))
        self.table_box.pack(fill="both", expand=True, padx=12, pady=(0, 10))

    def _clear(self):
        self.name_ent.delete(0, "end")
        self.roll_ent.delete(0, "end")
        self.from_ent.delete(0, "end")
        self.to_ent.delete(0, "end")
        self.status_cb.set("All")
        self.method_cb.set("All")
        self.refresh()

    def refresh(self):
        filters = {
            "student_name": self.name_ent.get(),
            "roll_number": self.roll_ent.get(),
            "status": self.status_cb.get(),
            "method": self.method_cb.get(),
            "date_from": self.from_ent.get().strip(),
            "date_to": self.to_ent.get().strip(),
        }
        self.current_records = self.att_service.query_records(filters)
        self.summary_lbl.configure(text=f"Total Records: {len(self.current_records)}")

        self.table_box.configure(state="normal")
        self.table_box.delete("1.0", "end")
        header = f"{'Date':<12} {'Roll':<10} {'Name':<22} {'Batch':<14} {'Check-In':<13} {'Status':<10} {'Method':<16}\n"
        self.table_box.insert("end", header + "-" * 100 + "\n")
        for r in self.current_records[:500]:
            line = (
                f"{format_date_display(r['attendance_date']):<12} "
                f"{r['roll_number']:<10} "
                f"{r['student_name'][:20]:<22} "
                f"{r['batch_name'][:12]:<14} "
                f"{r['check_in_time']:<13} "
                f"{r['status']:<10} "
                f"{r['method']:<16}\n"
            )
            self.table_box.insert("end", line)
        self.table_box.configure(state="disabled")

    def _export(self, fmt: str):
        ext = f".{fmt}"
        p = filedialog.asksaveasfilename(defaultextension=ext, initialfile=f"attendance_export{ext}")
        if p:
            ok, msg = self.excel_service.export_records(self.current_records, Path(p), "Filtered Attendance Report", fmt=fmt)
            if ok:
                messagebox.showinfo("Exported", msg)
            else:
                messagebox.showerror("Export Error", msg)
