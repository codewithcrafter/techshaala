import threading
import time
from pathlib import Path
import cv2
import customtkinter as ctk
from PIL import Image, ImageTk
from utils.sound import play_success_sound, speak_offline
from utils.timezone import format_date_display, format_time_display, now_ist


class FaceAttendanceFrame(ctk.CTkFrame):
    """Dedicated Live Face Recognition Attendance Kiosk."""

    def __init__(
        self,
        master,
        student_service,
        attendance_service,
        excel_service,
        settings_service,
        face_detector,
        face_recognizer,
        liveness_detector,
        on_exit_kiosk=None,
    ):
        super().__init__(master, fg_color=("gray95", "gray10"))
        self.student_service = student_service
        self.att_service = attendance_service
        self.excel_service = excel_service
        self.settings = settings_service
        self.detector = face_detector
        self.recognizer = face_recognizer
        self.liveness = liveness_detector
        self.on_exit_kiosk = on_exit_kiosk

        self.cap = None
        self.running = False
        self.gallery = []
        self.stable_sid = None
        self.stable_count = 0
        self.cooldown_until = 0.0

        self._build_ui()

    def _build_ui(self):
        top = ctk.CTkFrame(self, height=64, fg_color="#0F2C59", corner_radius=0)
        top.pack(fill="x")
        ctk.CTkLabel(
            top,
            text=f"  {self.settings.get('institute_name', 'Techshaala Computer Institute')} — Face Attendance Kiosk",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="white",
        ).pack(side="left", padx=15, pady=14)

        self.clock_lbl = ctk.CTkLabel(top, text="", font=ctk.CTkFont(size=14, weight="bold"), text_color="#4CC9F0")
        self.clock_lbl.pack(side="right", padx=15)

        if self.on_exit_kiosk:
            ctk.CTkButton(top, text="Exit Kiosk", width=100, fg_color="#DC3545", command=self._exit).pack(side="right", padx=8)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=16, pady=16)
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2)
        body.grid_rowconfigure(0, weight=1)

        cam_card = ctk.CTkFrame(body, corner_radius=12)
        cam_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.video_lbl = ctk.CTkLabel(cam_card, text="Initializing Camera...")
        self.video_lbl.pack(fill="both", expand=True, padx=12, pady=12)

        self.cam_status_lbl = ctk.CTkLabel(cam_card, text="Camera: Connecting...", font=ctk.CTkFont(size=13, weight="bold"))
        self.cam_status_lbl.pack(pady=(0, 10))

        info_card = ctk.CTkFrame(body, corner_radius=12)
        info_card.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        self.banner_lbl = ctk.CTkLabel(
            info_card,
            text="Stand in front of the camera",
            font=ctk.CTkFont(size=18, weight="bold"),
            fg_color="#008080",
            text_color="white",
            corner_radius=10,
            height=54,
        )
        self.banner_lbl.pack(fill="x", padx=16, pady=16)

        self.photo_lbl = ctk.CTkLabel(info_card, text="No Photo", width=140, height=140, fg_color=("gray85", "gray20"), corner_radius=10)
        self.photo_lbl.pack(pady=8)

        self.details_lbl = ctk.CTkLabel(info_card, text="", font=ctk.CTkFont(size=14), justify="left")
        self.details_lbl.pack(fill="x", padx=20, pady=12)

        self.count_lbl = ctk.CTkLabel(info_card, text="Today's Attendance: 0", font=ctk.CTkFont(size=14, weight="bold"))
        self.count_lbl.pack(side="bottom", pady=16)

        self._tick_clock()

    def _tick_clock(self):
        dt = now_ist()
        self.clock_lbl.configure(text=f"{format_date_display(dt)}  |  {format_time_display(dt)}")
        if self.winfo_exists():
            self.after(1000, self._tick_clock)

    def start(self):
        if self.running:
            return
        self.gallery = self.student_service.load_all_embeddings()
        self.recognizer.threshold = float(self.settings.get("recognition_threshold", "0.42"))
        self.liveness.reset()
        self.running = True
        self._update_today_count()
        threading.Thread(target=self._camera_loop, daemon=True).start()

    def stop(self):
        self.running = False
        if self.cap is not None:
            try:
                self.cap.release()
            except Exception:
                pass
            self.cap = None

    def _exit(self):
        self.stop()
        if self.on_exit_kiosk:
            self.on_exit_kiosk()

    def _update_today_count(self):
        stats = self.att_service.get_dashboard_stats()
        total = stats["present_today"] + stats["late_today"]
        self.count_lbl.configure(text=f"Today's Marked Attendance: {total}")

    def _camera_loop(self):
        cam_idx = int(self.settings.get("camera_index", "0"))
        self.cap = cv2.VideoCapture(cam_idx, cv2.CAP_DSHOW)
        if not self.cap.isOpened():
            self.cap = cv2.VideoCapture(cam_idx)

        if not self.cap.isOpened():
            self.after(0, lambda: self.cam_status_lbl.configure(text="Camera: Disconnected / Not Found", text_color="#DC3545"))
            self.running = False
            return

        self.after(0, lambda: self.cam_status_lbl.configure(text="Camera: Connected (Live)", text_color="#198754"))

        while self.running:
            ret, frame = self.cap.read()
            if not ret or frame is None:
                self.after(0, lambda: self.cam_status_lbl.configure(text="Camera: Frame Read Error", text_color="#DC3545"))
                time.sleep(0.2)
                continue

            display_frame = frame.copy()
            now_ts = time.time()

            if now_ts >= self.cooldown_until:
                faces = self.detector.detect(frame)
                for f in faces:
                    x, y, w, h = int(f[0]), int(f[1]), int(f[2]), int(f[3])
                    cv2.rectangle(display_frame, (x, y), (x + w, y + h), (0, 200, 180), 2)

                ok_q, q_msg, face = self.detector.validate_face_quality(frame, faces)
                if not ok_q:
                    self.stable_sid = None
                    self.stable_count = 0
                    self.after(0, lambda m=q_msg: self._set_status(m, "#0F2C59"))
                else:
                    liveness_on = self.settings.get("liveness_enabled", "1") == "1"
                    live_ok, live_msg = (True, "OK")
                    if liveness_on:
                        live_ok, live_msg = self.liveness.check_liveness(frame, face)

                    if not live_ok:
                        self.after(0, lambda m=live_msg: self._set_status(m, "#FD7E14"))
                    else:
                        emb = self.recognizer.extract_embedding(frame, face)
                        if emb is not None:
                            sid, score, reason = self.recognizer.match_embedding(emb, self.gallery)
                            if sid is None:
                                self.stable_sid = None
                                self.stable_count = 0
                                self.after(0, lambda r=reason: self._set_status(r, "#DC3545"))
                            else:
                                if sid == self.stable_sid:
                                    self.stable_count += 1
                                else:
                                    self.stable_sid = sid
                                    self.stable_count = 1

                                if self.stable_count >= 3:
                                    self.stable_sid = None
                                    self.stable_count = 0
                                    self.liveness.reset()
                                    self._process_matched_student(sid)

            rgb = cv2.cvtColor(display_frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(rgb).resize((640, 480))
            imgtk = ImageTk.PhotoImage(image=img)
            self.after(0, lambda im=imgtk: self._update_video_label(im))
            time.sleep(0.03)

    def _update_video_label(self, imgtk):
        if self.winfo_exists():
            self.video_lbl.configure(image=imgtk, text="")
            self.video_lbl.image = imgtk

    def _set_status(self, msg: str, color: str):
        if self.winfo_exists() and time.time() >= self.cooldown_until:
            self.banner_lbl.configure(text=msg, fg_color=color)

    def _process_matched_student(self, student_id: str):
        student = self.student_service.get_student(student_id)
        if not student:
            return
        outcome, msg, rec = self.att_service.mark_face_attendance(student)
        delay_sec = float(self.settings.get("confirmation_delay_sec", "3"))
        self.cooldown_until = time.time() + delay_sec

        if outcome in ("marked", "checkout_marked"):
            if rec:
                self.excel_service.sync_attendance_record(rec["attendance_date"])
            if self.settings.get("sound_enabled", "1") == "1":
                play_success_sound()
            if self.settings.get("voice_enabled", "0") == "1":
                speak_offline(f"Welcome, {student['full_name']}. Your attendance has been marked successfully.")
            self.after(0, lambda: self._show_student_card(student, rec, "Attendance Marked Successfully", "#198754"))
            self.after(0, self._update_today_count)
        elif outcome == "already_marked":
            self.after(0, lambda: self._show_student_card(student, rec, msg, "#FD7E14"))
        else:
            self.after(0, lambda: self.banner_lbl.configure(text=msg, fg_color="#DC3545"))

        self.after(int(delay_sec * 1000), self._reset_card)

    def _show_student_card(self, student: dict, rec: dict | None, banner_text: str, color: str):
        self.banner_lbl.configure(text=banner_text, fg_color=color)
        photo_p = student.get("photo_path", "")
        if photo_p and Path(photo_p).exists():
            im = Image.open(photo_p).resize((140, 140))
            ctk_im = ctk.CTkImage(light_image=im, dark_image=im, size=(140, 140))
            self.photo_lbl.configure(image=ctk_im, text="")
        else:
            self.photo_lbl.configure(image=None, text="No Photo")

        info = (
            f"Name: {student['full_name']}\n"
            f"Roll No: {student['roll_number']}\n"
            f"Course: {student['course_name']}\n"
            f"Batch: {student['batch_name']}\n"
            f"Timing: {student['batch_start_time']} - {student['batch_end_time']}\n"
        )
        if rec:
            info += (
                f"Date: {format_date_display(rec['attendance_date'])}\n"
                f"Check-In: {rec['check_in_time']}\n"
                f"Status: {rec['status']}"
            )
        self.details_lbl.configure(text=info)

    def _reset_card(self):
        if self.winfo_exists() and time.time() >= self.cooldown_until:
            self.banner_lbl.configure(text="Stand in front of the camera", fg_color="#008080")
            self.details_lbl.configure(text="")
            self.photo_lbl.configure(image=None, text="No Photo")
