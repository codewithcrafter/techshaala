from tkinter import messagebox
import customtkinter as ctk

from database.db import DatabaseManager
from modules.attendance_records import AttendanceRecordsFrame
from modules.course_batch_management import BatchManagementFrame, CourseManagementFrame
from modules.daily_batch_attendance import DailyBatchAttendanceFrame
from modules.dashboard import DashboardFrame
from modules.face_attendance import FaceAttendanceFrame
from modules.login import LoginFrame
from modules.manual_attendance import ManualAttendanceFrame
from modules.reports import ReportsBackupFrame
from modules.settings import SettingsFrame
from modules.student_management import StudentManagementFrame
from modules.student_registration import StudentRegistrationFrame
from services.attendance_service import AttendanceService
from services.auth_service import AuthService
from services.backup_service import BackupService
from services.course_batch_service import CourseBatchService
from services.excel_service import ExcelService
from services.face_detection import FaceDetectionService
from services.face_recognition import FaceRecognitionService
from services.liveness_detection import LivenessDetectionService
from services.security_service import SecurityService
from services.settings_service import SettingsService
from services.student_service import StudentService


class TechshaalaApp(ctk.CTk):
    """Main application window for Techshaala Face Recognition Attendance System."""

    def __init__(self):
        super().__init__()
        self.title("Techshaala Computer Institute — Face Recognition Attendance System")
        self.geometry("1366x768")
        self.minsize(1100, 680)

        self.db = DatabaseManager()
        self.security = SecurityService()
        self.settings = SettingsService(self.db)
        self.auth = AuthService(self.db, self.security)
        self.cb_service = CourseBatchService(self.db)
        self.student_service = StudentService(self.db, self.security)
        self.att_service = AttendanceService(self.db, self.settings)
        self.excel_service = ExcelService(self.db, self.settings)
        self.backup_service = BackupService()
        self.face_detector = FaceDetectionService()
        self.face_recognizer = FaceRecognitionService(
            threshold=float(self.settings.get("recognition_threshold", "0.42"))
        )
        self.liveness_detector = LivenessDetectionService()

        ctk.set_appearance_mode(self.settings.get("theme_mode", "light"))
        ctk.set_default_color_theme("blue")

        jumped, jump_msg = self.settings.check_clock_jump()
        if jumped:
            self.after(500, lambda: messagebox.showwarning("System Clock Warning", jump_msg))

        self.sidebar_collapsed = False
        self.pages: dict[str, ctk.CTkBaseClass] = {}
        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        self.kiosk_frame: FaceAttendanceFrame | None = None

        self.show_login()
        self._background_maintenance()

    def _clear_root(self):
        if self.kiosk_frame:
            self.kiosk_frame.stop()
            self.kiosk_frame = None
        for w in self.winfo_children():
            w.destroy()
        self.pages.clear()
        self.nav_buttons.clear()

    def show_login(self):
        self._clear_root()
        login = LoginFrame(
            self,
            self.auth,
            on_login_success=self.show_main_shell,
            on_open_kiosk=self.show_kiosk_only,
        )
        login.pack(fill="both", expand=True)

    def show_kiosk_only(self):
        self._clear_root()
        self.kiosk_frame = FaceAttendanceFrame(
            self,
            self.student_service,
            self.att_service,
            self.excel_service,
            self.settings,
            self.face_detector,
            self.face_recognizer,
            self.liveness_detector,
            on_exit_kiosk=self.show_login,
        )
        self.kiosk_frame.pack(fill="both", expand=True)
        self.kiosk_frame.start()

    def show_main_shell(self):
        self._clear_root()
        shell = ctk.CTkFrame(self, fg_color="transparent")
        shell.pack(fill="both", expand=True)
        shell.grid_columnconfigure(1, weight=1)
        shell.grid_rowconfigure(0, weight=1)

        self.sidebar = ctk.CTkFrame(shell, width=240, corner_radius=0, fg_color="#0F172A")
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        top_sb = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        top_sb.pack(fill="x", padx=12, pady=14)
        ctk.CTkLabel(
            top_sb, text="TECHSHAALA", font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"), text_color="#F8FAFC"
        ).pack(side="left", padx=4)
        ctk.CTkButton(top_sb, text="≡", width=32, fg_color="#1E293B", command=self._toggle_sidebar).pack(side="right")

        self.content = ctk.CTkFrame(shell, fg_color=("#F8FAFC", "#0F172A"), corner_radius=0)
        self.content.grid(row=0, column=1, sticky="nsew")

        sections = [
            ("OVERVIEW", [("Dashboard", "dashboard"), ("Daily Batch Attendance", "daily_batch")]),
            ("ATTENDANCE", [("Face Attendance", "face_attendance"), ("Attendance Records", "attendance_records"), ("Manual Attendance", "manual_attendance")]),
            ("MANAGEMENT", [("Manage Courses", "manage_courses"), ("Manage Batches", "manage_batches"), ("Register Student", "register_student"), ("Manage Students", "manage_students")]),
            ("REPORTS & SYSTEM", [("Reports & Backup", "reports"), ("Settings", "settings")]),
        ]

        nav_scroll = ctk.CTkScrollableFrame(self.sidebar, fg_color="transparent")
        nav_scroll.pack(fill="both", expand=True, padx=6, pady=4)

        for sec_title, items in sections:
            ctk.CTkLabel(
                nav_scroll, text=sec_title, font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
                text_color="#64748B", anchor="w",
            ).pack(fill="x", padx=10, pady=(10, 2))
            for label, key in items:
                btn = ctk.CTkButton(
                    nav_scroll,
                    text=label,
                    anchor="w",
                    height=36,
                    corner_radius=8,
                    fg_color="transparent",
                    hover_color="#1E293B",
                    text_color="#E2E8F0",
                    font=ctk.CTkFont(family="Segoe UI", size=13),
                    command=lambda k=key: self._navigate(k),
                )
                btn.pack(fill="x", padx=4, pady=2)
                self.nav_buttons[key] = btn

        ctk.CTkButton(
            self.sidebar,
            text="Logout",
            anchor="w",
            height=38,
            corner_radius=8,
            fg_color="#DC2626",
            hover_color="#B91C1C",
            text_color="white",
            command=self._logout,
        ).pack(side="bottom", fill="x", padx=12, pady=14)

        self._navigate("dashboard")

    def _toggle_sidebar(self):
        self.sidebar_collapsed = not self.sidebar_collapsed
        self.sidebar.configure(width=64 if self.sidebar_collapsed else 240)

    def _navigate(self, key: str):
        # Release any active camera when switching modules
        if self.kiosk_frame and key != "face_attendance":
            self.kiosk_frame.stop()
        if "register_student" in self.pages and key != "register_student":
            reg_page = self.pages["register_student"]
            if hasattr(reg_page, "stop_camera"):
                reg_page.stop_camera()

        for k, btn in self.nav_buttons.items():
            btn.configure(fg_color="#2563EB" if k == key else "transparent")

        for w in self.content.winfo_children():
            w.pack_forget()

        if key not in self.pages:
            if key == "dashboard":
                self.pages[key] = DashboardFrame(self.content, self.att_service, self.excel_service, self.settings)
            elif key == "daily_batch":
                self.pages[key] = DailyBatchAttendanceFrame(self.content, self.att_service, self.excel_service)
            elif key == "face_attendance":
                self.kiosk_frame = FaceAttendanceFrame(
                    self.content,
                    self.student_service,
                    self.att_service,
                    self.excel_service,
                    self.settings,
                    self.face_detector,
                    self.face_recognizer,
                    self.liveness_detector,
                )
                self.pages[key] = self.kiosk_frame
            elif key == "register_student":
                self.pages[key] = StudentRegistrationFrame(
                    self.content, self.student_service, self.cb_service, self.excel_service,
                    self.settings, self.face_detector, self.face_recognizer, on_navigate=self._navigate
                )
            elif key == "manage_students":
                self.pages[key] = StudentManagementFrame(self.content, self.student_service, self.cb_service, self.excel_service)
            elif key == "manage_courses":
                self.pages[key] = CourseManagementFrame(self.content, self.cb_service)
            elif key == "manage_batches":
                self.pages[key] = BatchManagementFrame(self.content, self.cb_service)
            elif key == "attendance_records":
                self.pages[key] = AttendanceRecordsFrame(self.content, self.att_service, self.cb_service, self.excel_service)
            elif key == "manual_attendance":
                self.pages[key] = ManualAttendanceFrame(self.content, self.student_service, self.att_service, self.excel_service, self.auth)
            elif key == "reports":
                self.pages[key] = ReportsBackupFrame(self.content, self.att_service, self.excel_service, self.backup_service)
            elif key == "settings":
                self.pages[key] = SettingsFrame(
                    self.content, self.settings, self.auth,
                    on_theme_change=lambda m: ctk.set_appearance_mode(m)
                )

        page = self.pages[key]
        page.pack(fill="both", expand=True, padx=10, pady=10)
        if hasattr(page, "refresh"):
            page.refresh()
        if hasattr(page, "refresh_dropdowns"):
            page.refresh_dropdowns()
        if key == "face_attendance" and isinstance(page, FaceAttendanceFrame):
            page.start()

    def _logout(self):
        self.auth.logout()
        self.show_login()

    def _background_maintenance(self):
        try:
            self.att_service.auto_mark_absent_for_ended_batches()
            self.excel_service.process_pending_queue()
        except Exception:
            pass
        self.after(60000, self._background_maintenance)


if __name__ == "__main__":
    app = TechshaalaApp()
    app.mainloop()
