from pathlib import Path
from tkinter import filedialog, messagebox
import customtkinter as ctk


class StudentManagementFrame(ctk.CTkFrame):
    """Search, view, edit, archive, bulk import, and manage student biometrics."""

    def __init__(self, master, student_service, course_batch_service, excel_service):
        super().__init__(master, fg_color="transparent")
        self.student_service = student_service
        self.cb_service = course_batch_service
        self.excel_service = excel_service
        self.selected_sid: str | None = None

        self._build_ui()
        self.refresh()

    def _build_ui(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(4, 8))
        ctk.CTkLabel(top, text="Manage Students", font=ctk.CTkFont(size=22, weight="bold"), text_color=("#0F2C59", "#4CC9F0")).pack(side="left")

        ctk.CTkButton(top, text="Download Import Template", width=165, command=self._download_template, fg_color="#008080").pack(side="right", padx=4)
        ctk.CTkButton(top, text="Bulk Import Excel", width=140, command=self._bulk_import, fg_color="#0F2C59").pack(side="right", padx=4)

        search_bar = ctk.CTkFrame(self, fg_color="transparent")
        search_bar.pack(fill="x", padx=12, pady=4)
        self.search_var = ctk.StringVar()
        ctk.CTkEntry(search_bar, textvariable=self.search_var, placeholder_text="Search by Name, Roll No, or Student ID...", width=300).pack(side="left", padx=(0, 8))
        self.status_filter = ctk.CTkComboBox(search_bar, values=["All", "Active", "Inactive", "Completed"], width=130)
        self.status_filter.set("All")
        self.status_filter.pack(side="left", padx=4)
        ctk.CTkButton(search_bar, text="Search", width=90, command=self.refresh).pack(side="left", padx=6)

        self.list_frame = ctk.CTkScrollableFrame(self, height=340)
        self.list_frame.pack(fill="both", expand=True, padx=12, pady=8)

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x", padx=12, pady=6)
        self.sel_lbl = ctk.CTkLabel(actions, text="Selected: None", font=ctk.CTkFont(weight="bold"))
        self.sel_lbl.pack(side="left", padx=6)

        ctk.CTkButton(actions, text="Activate", width=90, fg_color="#198754", command=lambda: self._set_status("Active")).pack(side="right", padx=4)
        ctk.CTkButton(actions, text="Deactivate / Archive", width=140, fg_color="#FD7E14", command=lambda: self._set_status("Inactive")).pack(side="right", padx=4)
        ctk.CTkButton(actions, text="Delete Biometrics", width=130, fg_color="#DC3545", command=self._delete_bio).pack(side="right", padx=4)

    def refresh(self):
        for w in self.list_frame.winfo_children():
            w.destroy()
        students = self.student_service.list_students(
            search=self.search_var.get(),
            status=self.status_filter.get(),
        )
        for s in students:
            row = ctk.CTkFrame(self.list_frame, corner_radius=8)
            row.pack(fill="x", pady=3, padx=4)
            face_txt = "Face: Yes" if s["face_registered"] else "Face: No"
            txt = f"{s['student_id']} | Roll: {s['roll_number']} | {s['full_name']} | {s['course_name']} ({s['batch_name']}) | {s['status']} | {face_txt}"
            ctk.CTkLabel(row, text=txt, anchor="w").pack(side="left", padx=10, pady=6)
            ctk.CTkButton(row, text="Select", width=70, command=lambda sid=s["student_id"], nm=s["full_name"]: self._select(sid, nm)).pack(side="right", padx=8, pady=4)

    def _select(self, sid: str, name: str):
        self.selected_sid = sid
        self.sel_lbl.configure(text=f"Selected: {sid} ({name})")

    def _set_status(self, status: str):
        if not self.selected_sid:
            messagebox.showwarning("Select Student", "Please select a student first.")
            return
        self.student_service.set_student_status(self.selected_sid, status)
        self.excel_service.sync_students_excel()
        self.refresh()

    def _delete_bio(self):
        if not self.selected_sid:
            messagebox.showwarning("Select Student", "Please select a student first.")
            return
        if messagebox.askyesno("Confirm Biometric Deletion", "Delete stored face template? Historical attendance will be preserved."):
            ok, msg = self.student_service.delete_biometric_data(self.selected_sid)
            self.excel_service.sync_students_excel()
            messagebox.showinfo("Biometric Data", msg)
            self.refresh()

    def _download_template(self):
        p = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile="students_import_template.xlsx", filetypes=[("Excel", "*.xlsx")])
        if p:
            self.student_service.generate_import_template(Path(p))
            messagebox.showinfo("Template Saved", f"Saved to {p}")

    def _bulk_import(self):
        p = filedialog.askopenfilename(filetypes=[("Excel", "*.xlsx")])
        if p:
            imp, skip, errs = self.student_service.import_from_excel(Path(p))
            self.excel_service.sync_students_excel()
            msg = f"Imported: {imp}\nSkipped: {skip}"
            if errs:
                msg += "\n\nErrors:\n" + "\n".join(errs[:5])
            messagebox.showinfo("Bulk Import Complete", msg)
            self.refresh()
