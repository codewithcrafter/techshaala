import threading
import time
from tkinter import filedialog, messagebox
import cv2
import customtkinter as ctk
import numpy as np
from PIL import Image
from utils.timezone import format_date_display, now_ist


class StudentRegistrationFrame(ctk.CTkScrollableFrame):
    """4-Step Student Registration Wizard (strictly separated from Attendance)."""

    def __init__(
        self,
        master,
        student_service,
        course_batch_service,
        excel_service,
        settings_service,
        face_detector,
        face_recognizer,
        on_navigate=None,
    ):
        super().__init__(master, fg_color="transparent")
        self.student_service = student_service
        self.cb_service = course_batch_service
        self.excel_service = excel_service
        self.settings = settings_service
        self.detector = face_detector
        self.recognizer = face_recognizer
        self.on_navigate = on_navigate

        self.courses = []
        self.batches = []
        self.photo_path = ""
        self.capturing = False
        self.cap = None
        self.collected_embeddings: list[np.ndarray] = []
        self.registered_student_id: str | None = None
        self.current_step = 1

        self._build_ui()
        self.refresh_dropdowns()

    def _build_ui(self):
        ctk.CTkLabel(
            self,
            text="Register New Student",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color=("#0F172A", "#F8FAFC"),
        ).pack(anchor="w", padx=12, pady=(4, 8))

        self.stepper_lbl = ctk.CTkLabel(
            self,
            text="Step 1: Personal Info  →  Step 2: Course & Batch  →  Step 3: Face Enrollment  →  Step 4: Confirmation",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#2563EB",
        )
        self.stepper_lbl.pack(anchor="w", padx=12, pady=(0, 12))

        self.blocker_frame = ctk.CTkFrame(self, corner_radius=12, fg_color=("#FFFFFF", "#1E293B"), border_width=1, border_color=("#E2E8F0", "#334155"))
        self.blocker_lbl = ctk.CTkLabel(self.blocker_frame, text="", font=ctk.CTkFont(size=14, weight="bold"), text_color="#DC2626")
        self.blocker_lbl.pack(pady=(24, 10))
        self.blocker_btn = ctk.CTkButton(self.blocker_frame, text="Go to Setup", fg_color="#2563EB")
        self.blocker_btn.pack(pady=(0, 24))

        self.wizard_card = ctk.CTkFrame(self, corner_radius=12, fg_color=("#FFFFFF", "#1E293B"), border_width=1, border_color=("#E2E8F0", "#334155"))

        # Variables
        self.sid_var = ctk.StringVar(value=self.student_service.generate_student_id())
        self.roll_var = ctk.StringVar()
        self.name_var = ctk.StringVar()
        self.father_var = ctk.StringVar()
        self.mobile_var = ctk.StringVar()
        self.email_var = ctk.StringVar()
        self.adm_var = ctk.StringVar(value=format_date_display(now_ist()))
        self.comp_var = ctk.StringVar()
        self.timing_var = ctk.StringVar(value="Select a batch")
        self.days_var = ctk.StringVar(value="-")
        self.consent_var = ctk.BooleanVar(value=False)

    def refresh_dropdowns(self):
        self.stop_camera()
        self.courses = self.cb_service.list_courses(active_only=True)
        all_batches = self.cb_service.list_batches(active_only=True)

        self.blocker_frame.pack_forget()
        self.wizard_card.pack_forget()

        if not self.courses:
            self.blocker_lbl.configure(text="No courses available. Please create a course first.")
            self.blocker_btn.configure(
                text="+ Add Course",
                command=lambda: self.on_navigate("manage_courses") if self.on_navigate else None,
            )
            self.blocker_frame.pack(fill="x", padx=12, pady=20)
            return

        if not all_batches:
            self.blocker_lbl.configure(text="No batches available. Please create a batch first.")
            self.blocker_btn.configure(
                text="+ Add Batch",
                command=lambda: self.on_navigate("manage_batches") if self.on_navigate else None,
            )
            self.blocker_frame.pack(fill="x", padx=12, pady=20)
            return

        self.wizard_card.pack(fill="both", expand=True, padx=12, pady=6)
        self._render_step(self.current_step)

    def _clear_wizard(self):
        for w in self.wizard_card.winfo_children():
            w.destroy()

    def _render_step(self, step: int):
        self.current_step = step
        self.stop_camera()
        self._clear_wizard()

        if step == 1:
            self.stepper_lbl.configure(text="● Step 1: Personal Info  →  Step 2: Course & Batch  →  Step 3: Face Enrollment  →  Step 4: Confirmation")
            self._build_step1()
        elif step == 2:
            self.stepper_lbl.configure(text="✓ Step 1: Personal Info  →  ● Step 2: Course & Batch  →  Step 3: Face Enrollment  →  Step 4: Confirmation")
            self._build_step2()
        elif step == 3:
            self.stepper_lbl.configure(text="✓ Step 1: Personal Info  →  ✓ Step 2: Course & Batch  →  ● Step 3: Face Enrollment  →  Step 4: Confirmation")
            self._build_step3()
        elif step == 4:
            self.stepper_lbl.configure(text="✓ Step 1: Personal Info  →  ✓ Step 2: Course & Batch  →  ✓ Step 3: Face Enrollment  →  ● Step 4: Confirmation")
            self._build_step4()

    def _build_step1(self):
        self.wizard_card.grid_columnconfigure(1, weight=1)
        fields = [
            ("Student ID (Auto):", self.sid_var, True),
            ("Roll Number *:", self.roll_var, False),
            ("Full Name *:", self.name_var, False),
            ("Father's Name:", self.father_var, False),
            ("Mobile Number:", self.mobile_var, False),
            ("Email Address:", self.email_var, False),
            ("Admission Date:", self.adm_var, False),
        ]
        for idx, (lbl, var, ro) in enumerate(fields):
            ctk.CTkLabel(self.wizard_card, text=lbl).grid(row=idx, column=0, sticky="w", padx=18, pady=6)
            ctk.CTkEntry(self.wizard_card, textvariable=var, state="readonly" if ro else "normal", width=340).grid(
                row=idx, column=1, sticky="ew", padx=18, pady=6
            )

        btn_row = ctk.CTkFrame(self.wizard_card, fg_color="transparent")
        btn_row.grid(row=len(fields), column=0, columnspan=2, pady=16, padx=18, sticky="e")
        ctk.CTkButton(btn_row, text="Select Photo (Optional)", command=self._pick_photo, fg_color="#64748B").pack(side="left", padx=6)
        ctk.CTkButton(btn_row, text="Next: Course & Batch →", command=self._next_from_step1, fg_color="#2563EB").pack(side="left", padx=6)

    def _pick_photo(self):
        p = filedialog.askopenfilename(filetypes=[("Image files", "*.jpg *.jpeg *.png")])
        if p:
            self.photo_path = p

    def _next_from_step1(self):
        roll = self.roll_var.get().strip()
        name = self.name_var.get().strip()
        if not roll or not name:
            messagebox.showerror("Required Fields", "Roll Number and Full Name are required.")
            return
        if self.student_service.roll_number_exists(roll):
            messagebox.showerror("Duplicate Roll Number", f"Roll Number '{roll}' already exists.")
            return
        self._render_step(2)

    def _build_step2(self):
        self.wizard_card.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(self.wizard_card, text="Select Course *:").grid(row=0, column=0, sticky="w", padx=18, pady=8)
        c_names = [c["course_name"] for c in self.courses]
        self.course_cb = ctk.CTkComboBox(self.wizard_card, values=c_names, command=self._on_course_change, width=340)
        self.course_cb.grid(row=0, column=1, sticky="ew", padx=18, pady=8)

        ctk.CTkLabel(self.wizard_card, text="Select Batch *:").grid(row=1, column=0, sticky="w", padx=18, pady=8)
        self.batch_cb = ctk.CTkComboBox(self.wizard_card, values=[], command=self._on_batch_change, width=340)
        self.batch_cb.grid(row=1, column=1, sticky="ew", padx=18, pady=8)

        ctk.CTkLabel(self.wizard_card, text="Batch Timing:").grid(row=2, column=0, sticky="w", padx=18, pady=8)
        ctk.CTkLabel(self.wizard_card, textvariable=self.timing_var, font=ctk.CTkFont(weight="bold")).grid(row=2, column=1, sticky="w", padx=18, pady=8)

        ctk.CTkLabel(self.wizard_card, text="Working Days:").grid(row=3, column=0, sticky="w", padx=18, pady=8)
        ctk.CTkLabel(self.wizard_card, textvariable=self.days_var).grid(row=3, column=1, sticky="w", padx=18, pady=8)

        ctk.CTkLabel(self.wizard_card, text="Completion Date:").grid(row=4, column=0, sticky="w", padx=18, pady=8)
        ctk.CTkEntry(self.wizard_card, textvariable=self.comp_var).grid(row=4, column=1, sticky="ew", padx=18, pady=8)

        ctk.CTkLabel(self.wizard_card, text="Status:").grid(row=5, column=0, sticky="w", padx=18, pady=8)
        self.status_cb = ctk.CTkComboBox(self.wizard_card, values=["Active", "Inactive", "Completed"])
        self.status_cb.set("Active")
        self.status_cb.grid(row=5, column=1, sticky="ew", padx=18, pady=8)

        if c_names:
            self.course_cb.set(c_names[0])
            self._on_course_change(c_names[0])

        btn_row = ctk.CTkFrame(self.wizard_card, fg_color="transparent")
        btn_row.grid(row=6, column=0, columnspan=2, pady=16, padx=18, sticky="e")
        ctk.CTkButton(btn_row, text="← Back", command=lambda: self._render_step(1), fg_color="#64748B").pack(side="left", padx=6)
        ctk.CTkButton(btn_row, text="Save & Continue to Face Enrollment →", command=self._save_and_step3, fg_color="#2563EB").pack(side="left", padx=6)

    def _on_course_change(self, course_name: str):
        course = next((c for c in self.courses if c["course_name"] == course_name), None)
        if not course:
            return
        self.batches = self.cb_service.list_batches(course_id=course["id"], active_only=True)
        b_names = [b["batch_name"] for b in self.batches]
        self.batch_cb.configure(values=b_names)
        if b_names:
            self.batch_cb.set(b_names[0])
            self._on_batch_change(b_names[0])
        else:
            self.batch_cb.set("")
            self.timing_var.set("No batches for this course")
            self.days_var.set("-")

    def _on_batch_change(self, batch_name: str):
        batch = next((b for b in self.batches if b["batch_name"] == batch_name), None)
        if batch:
            self.timing_var.set(f"{batch['start_time']} – {batch['end_time']}")
            self.days_var.set(batch["batch_days"])

    def _save_and_step3(self):
        course = next((c for c in self.courses if c["course_name"] == self.course_cb.get()), None)
        batch = next((b for b in self.batches if b["batch_name"] == self.batch_cb.get()), None)
        if not course or not batch:
            messagebox.showerror("Missing Batch", "Please select a valid Course and Batch.")
            return

        ok, msg, sid = self.student_service.register_student({
            "student_id": self.sid_var.get(),
            "roll_number": self.roll_var.get(),
            "full_name": self.name_var.get(),
            "father_name": self.father_var.get(),
            "mobile": self.mobile_var.get(),
            "email": self.email_var.get(),
            "course_id": course["id"],
            "batch_id": batch["id"],
            "admission_date": self.adm_var.get(),
            "completion_date": self.comp_var.get(),
            "photo_path": self.photo_path,
            "status": self.status_cb.get(),
            "biometric_consent": True,
        })
        if ok:
            self.registered_student_id = sid
            self.excel_service.sync_students_excel()
            self._render_step(3)
        else:
            messagebox.showerror("Registration Error", msg)

    def _build_step3(self):
        ctk.CTkLabel(
            self.wizard_card,
            text="Step 3: Face Enrollment (Does NOT mark attendance)",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(pady=(14, 6))

        ctk.CTkCheckBox(
            self.wizard_card,
            text="Student / Guardian consents to biometric face enrollment",
            variable=self.consent_var,
        ).pack(pady=6)

        self.cam_lbl = ctk.CTkLabel(self.wizard_card, text="Click 'Start Camera' to capture 25 face samples", width=440, height=300, fg_color=("#F1F5F9", "#0F172A"), corner_radius=10)
        self.cam_lbl.pack(pady=8)

        self.progress = ctk.CTkProgressBar(self.wizard_card, width=360)
        self.progress.set(0)
        self.progress.pack(pady=6)

        self.face_status_lbl = ctk.CTkLabel(self.wizard_card, text="Samples: 0 / 25")
        self.face_status_lbl.pack(pady=4)

        btn_row = ctk.CTkFrame(self.wizard_card, fg_color="transparent")
        btn_row.pack(pady=14)
        self.capture_btn = ctk.CTkButton(btn_row, text="Start Camera", command=self._toggle_capture, fg_color="#16A34A")
        self.capture_btn.pack(side="left", padx=6)
        ctk.CTkButton(btn_row, text="Skip / Manual Attendance Only", command=lambda: self._render_step(4), fg_color="#64748B").pack(side="left", padx=6)

    def _toggle_capture(self):
        if not self.consent_var.get():
            messagebox.showwarning("Consent Required", "Please confirm biometric consent first.")
            return
        if self.capturing:
            self.stop_camera()
            return
        self.collected_embeddings.clear()
        self.progress.set(0)
        self.capturing = True
        self.capture_btn.configure(text="Stop Camera", fg_color="#DC2626")
        threading.Thread(target=self._capture_loop, daemon=True).start()

    def stop_camera(self):
        self.capturing = False
        if self.cap is not None:
            try:
                self.cap.release()
            except Exception:
                pass
            self.cap = None

    def _capture_loop(self):
        cam_idx = int(self.settings.get("camera_index", "0"))
        self.cap = cv2.VideoCapture(cam_idx, cv2.CAP_DSHOW)
        if not self.cap.isOpened():
            self.cap = cv2.VideoCapture(cam_idx)
        if not self.cap.isOpened():
            self.after(0, lambda: messagebox.showerror("Camera Error", "Could not open webcam."))
            self.stop_camera()
            return

        target = 25
        while self.capturing and len(self.collected_embeddings) < target:
            ret, frame = self.cap.read()
            if not ret or frame is None:
                continue
            disp = frame.copy()
            faces = self.detector.detect(frame)
            ok_q, q_msg, face = self.detector.validate_face_quality(frame, faces)
            if ok_q and face is not None:
                x, y, w, h = int(face[0]), int(face[1]), int(face[2]), int(face[3])
                cv2.rectangle(disp, (x, y), (x + w, y + h), (22, 163, 74), 2)
                emb = self.recognizer.extract_embedding(frame, face)
                if emb is not None:
                    self.collected_embeddings.append(emb)
                    cnt = len(self.collected_embeddings)
                    self.after(0, lambda c=cnt: (self.progress.set(c / target), self.face_status_lbl.configure(text=f"Samples: {c} / {target}")))
            else:
                self.after(0, lambda m=q_msg: self.face_status_lbl.configure(text=m))

            rgb = cv2.cvtColor(disp, cv2.COLOR_BGR2RGB)
            im = Image.fromarray(rgb)
            ctk_im = ctk.CTkImage(light_image=im, dark_image=im, size=(420, 300))
            self.after(0, lambda i=ctk_im: self._update_cam(i))
            time.sleep(0.12)

        self.stop_camera()
        if len(self.collected_embeddings) >= target and self.registered_student_id:
            avg_emb = np.mean(self.collected_embeddings, axis=0)
            norm = np.linalg.norm(avg_emb)
            if norm > 0:
                avg_emb = avg_emb / norm
            self.student_service.save_face_embedding(self.registered_student_id, avg_emb, len(self.collected_embeddings))
            self.excel_service.sync_students_excel()
            self.after(0, lambda: self._render_step(4))

    def _update_cam(self, ctk_im):
        if self.winfo_exists() and hasattr(self, "cam_lbl") and self.cam_lbl.winfo_exists():
            self.cam_lbl.configure(image=ctk_im, text="")
            self.cam_lbl.image = ctk_im

    def _build_step4(self):
        st = self.student_service.get_student(self.registered_student_id) if self.registered_student_id else None
        ctk.CTkLabel(
            self.wizard_card,
            text="Student Registered Successfully",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color="#16A34A",
        ).pack(pady=(24, 12))

        if st:
            info = (
                f"Student ID: {st['student_id']}\n"
                f"Roll Number: {st['roll_number']}\n"
                f"Name: {st['full_name']}\n"
                f"Course: {st['course_name']}  |  Batch: {st['batch_name']} ({st['batch_start_time']} - {st['batch_end_time']})\n"
                f"Face Enrollment: {'Completed' if st['face_registered'] else 'Not Enrolled'}\n"
                f"Attendance Status: Not Marked (Pending scan in Face Attendance module)"
            )
            ctk.CTkLabel(self.wizard_card, text=info, font=ctk.CTkFont(size=14), justify="center").pack(pady=10)

        btn_row = ctk.CTkFrame(self.wizard_card, fg_color="transparent")
        btn_row.pack(pady=20)
        ctk.CTkButton(btn_row, text="Register Another Student", command=self._reset_wizard, fg_color="#2563EB").pack(side="left", padx=8)
        if self.on_navigate:
            ctk.CTkButton(btn_row, text="Go to Dashboard", command=lambda: self.on_navigate("dashboard"), fg_color="#0F172A").pack(side="left", padx=8)

    def _reset_wizard(self):
        self.sid_var.set(self.student_service.generate_student_id())
        self.roll_var.set("")
        self.name_var.set("")
        self.father_var.set("")
        self.mobile_var.set("")
        self.email_var.set("")
        self.photo_path = ""
        self.registered_student_id = None
        self.consent_var.set(False)
        self._render_step(1)
