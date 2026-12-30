from pathlib import Path
from tkinter import filedialog, messagebox
import customtkinter as ctk
from utils.timezone import now_ist


class ReportsBackupFrame(ctk.CTkScrollableFrame):
    """Excel Reports, Monthly Attendance Register, and Backup & Restore."""

    def __init__(self, master, attendance_service, excel_service, backup_service):
        super().__init__(master, fg_color="transparent")
        self.att_service = attendance_service
        self.excel_service = excel_service
        self.backup_service = backup_service

        self._build_ui()

    def _build_ui(self):
        ctk.CTkLabel(self, text="Reports, Excel Export & Backups", font=ctk.CTkFont(size=22, weight="bold"), text_color=("#0F2C59", "#4CC9F0")).pack(anchor="w", padx=12, pady=8)

        # Monthly Register
        reg_card = ctk.CTkFrame(self, corner_radius=12)
        reg_card.pack(fill="x", padx=12, pady=8)
        ctk.CTkLabel(reg_card, text="Monthly Attendance Register (P / A / L / LV / H / NS)", font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=14, pady=(10, 6))

        row = ctk.CTkFrame(reg_card, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(0, 12))
        dt = now_ist()
        self.year_ent = ctk.CTkEntry(row, width=90)
        self.year_ent.insert(0, str(dt.year))
        self.year_ent.pack(side="left", padx=4)
        self.month_ent = ctk.CTkEntry(row, width=70)
        self.month_ent.insert(0, str(dt.month))
        self.month_ent.pack(side="left", padx=4)
        ctk.CTkButton(row, text="Export Monthly Register (XLSX)", command=self._export_monthly, fg_color="#008080").pack(side="left", padx=10)

        # Quick Exports
        exp_card = ctk.CTkFrame(self, corner_radius=12)
        exp_card.pack(fill="x", padx=12, pady=8)
        ctk.CTkLabel(exp_card, text="Quick Database & Status Exports", font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=14, pady=(10, 6))
        btn_row = ctk.CTkFrame(exp_card, fg_color="transparent")
        btn_row.pack(fill="x", padx=14, pady=(0, 12))
        ctk.CTkButton(btn_row, text="Export All Attendance (XLSX)", command=lambda: self._export_status("All"), fg_color="#0F2C59").pack(side="left", padx=4)
        ctk.CTkButton(btn_row, text="Present Report", command=lambda: self._export_status("Present"), fg_color="#198754").pack(side="left", padx=4)
        ctk.CTkButton(btn_row, text="Late Report", command=lambda: self._export_status("Late"), fg_color="#FD7E14").pack(side="left", padx=4)
        ctk.CTkButton(btn_row, text="Absent Report", command=lambda: self._export_status("Absent"), fg_color="#DC3545").pack(side="left", padx=4)

        # Backup & Restore
        bak_card = ctk.CTkFrame(self, corner_radius=12)
        bak_card.pack(fill="x", padx=12, pady=8)
        ctk.CTkLabel(bak_card, text="Backup & Restore (Database + Encryption Keys)", font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=14, pady=(10, 6))
        bak_row = ctk.CTkFrame(bak_card, fg_color="transparent")
        bak_row.pack(fill="x", padx=14, pady=(0, 12))
        ctk.CTkButton(bak_row, text="Create Manual Backup Now", command=self._create_backup, fg_color="#0F2C59").pack(side="left", padx=6)
        ctk.CTkButton(bak_row, text="Restore from Backup ZIP", command=self._restore_backup, fg_color="#DC3545").pack(side="left", padx=6)

    def _export_monthly(self):
        try:
            y = int(self.year_ent.get())
            m = int(self.month_ent.get())
        except ValueError:
            messagebox.showerror("Invalid Input", "Enter valid numeric Year and Month.")
            return
        p = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile=f"Monthly_Register_{y}_{m:02d}.xlsx")
        if p:
            ok, msg = self.excel_service.export_monthly_register(y, m, Path(p))
            messagebox.showinfo("Monthly Register", msg if ok else f"Error: {msg}")

    def _export_status(self, status: str):
        flt = {} if status == "All" else {"status": status}
        recs = self.att_service.query_records(flt)
        p = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile=f"Attendance_{status}.xlsx")
        if p:
            ok, msg = self.excel_service.export_records(recs, Path(p), f"{status} Attendance Report")
            messagebox.showinfo("Export", msg if ok else f"Error: {msg}")

    def _create_backup(self):
        ok, msg, _ = self.backup_service.create_backup("manual")
        messagebox.showinfo("Backup", msg) if ok else messagebox.showerror("Backup Error", msg)

    def _restore_backup(self):
        p = filedialog.askopenfilename(filetypes=[("Backup ZIP", "*.zip")])
        if p and messagebox.askyesno("Confirm Restore", "Restoring will overwrite the current database. Continue?"):
            ok, msg = self.backup_service.restore_backup(Path(p))
            messagebox.showinfo("Restore", msg) if ok else messagebox.showerror("Restore Error", msg)
