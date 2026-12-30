from tkinter import messagebox
import customtkinter as ctk
from utils.timezone import format_date_iso, now_ist


class ManualAttendanceFrame(ctk.CTkFrame):
    """Manual attendance marking with mandatory reason and audit log."""

    def __init__(self, master, student_service, attendance_service, excel_service, auth_service):
        super().__init__(master, fg_color="transparent")
        self.student_service = student_service
        self.att_service = attendance_service
        self.excel_service = excel_service
        self.auth = auth_service
        self.students = []

        self._build_ui()
        self.refresh()

    def _build_ui(self):
        ctk.CTkLabel(self, text="Manual Attendance & Audit Log", font=ctk.CTkFont(size=22, weight="bold"), text_color=("#0F2C59", "#4CC9F0")).pack(anchor="w", padx=12, pady=8)

        form = ctk.CTkFrame(self, corner_radius=10)
        form.pack(fill="x", padx=12, pady=6)
        form.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(form, text="Select Student:").grid(row=0, column=0, padx=12, pady=6, sticky="w")
        self.student_cb = ctk.CTkComboBox(form, values=[], width=340)
        self.student_cb.grid(row=0, column=1, padx=12, pady=6, sticky="ew")

        ctk.CTkLabel(form, text="Date (YYYY-MM-DD):").grid(row=1, column=0, padx=12, pady=6, sticky="w")
        self.date_ent = ctk.CTkEntry(form)
        self.date_ent.insert(0, format_date_iso(now_ist().date()))
        self.date_ent.grid(row=1, column=1, padx=12, pady=6, sticky="ew")

        ctk.CTkLabel(form, text="Status:").grid(row=2, column=0, padx=12, pady=6, sticky="w")
        self.status_cb = ctk.CTkComboBox(form, values=["Present", "Late", "Absent", "Leave"])
        self.status_cb.set("Present")
        self.status_cb.grid(row=2, column=1, padx=12, pady=6, sticky="ew")

        ctk.CTkLabel(form, text="Reason (Required):").grid(row=3, column=0, padx=12, pady=6, sticky="w")
        self.reason_ent = ctk.CTkEntry(form, placeholder_text="e.g., Non-biometric student / Camera unavailable")
        self.reason_ent.grid(row=3, column=1, padx=12, pady=6, sticky="ew")

        ctk.CTkButton(form, text="Save Manual Attendance", command=self._save, fg_color="#0F2C59").grid(row=4, column=1, padx=12, pady=10, sticky="e")

        ctk.CTkLabel(self, text="Recent Manual Audit Log", font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=14, pady=(10, 4))
        self.audit_box = ctk.CTkTextbox(self, font=ctk.CTkFont(family="Consolas", size=12))
        self.audit_box.pack(fill="both", expand=True, padx=12, pady=(0, 10))

    def refresh(self):
        self.students = self.student_service.list_students(status="Active")
        vals = [f"{s['student_id']} | {s['roll_number']} - {s['full_name']}" for s in self.students]
        self.student_cb.configure(values=vals)
        if vals:
            self.student_cb.set(vals[0])

        with self.att_service.db.get_connection() as conn:
            rows = conn.execute("SELECT * FROM manual_attendance_audit ORDER BY id DESC LIMIT 50").fetchall()
        self.audit_box.configure(state="normal")
        self.audit_box.delete("1.0", "end")
        for r in rows:
            self.audit_box.insert(
                "end",
                f"[{r['modified_at']}] Admin: {r['admin_username']} | {r['student_id']} ({r['attendance_date']}) "
                f"{r['original_status']} -> {r['updated_status']} | Reason: {r['reason']}\n",
            )
        self.audit_box.configure(state="disabled")

    def _save(self):
        sel = self.student_cb.get()
        if not sel or "|" not in sel:
            return
        sid = sel.split("|")[0].strip()
        student = self.student_service.get_student(sid)
        if not student:
            return
        admin_user = self.auth.current_session.username if self.auth.current_session else "admin"
        ok, msg, rec = self.att_service.mark_manual_attendance(
            student,
            self.date_ent.get().strip(),
            self.status_cb.get(),
            admin_user,
            self.reason_ent.get(),
        )
        if ok:
            if rec:
                self.excel_service.sync_attendance_record(rec["attendance_date"])
            self.reason_ent.delete(0, "end")
            messagebox.showinfo("Saved", msg)
            self.refresh()
        else:
            messagebox.showerror("Error", msg)
