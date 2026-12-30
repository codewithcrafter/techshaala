from tkinter import messagebox
import customtkinter as ctk

TIME_OPTIONS = [
    "07:00 AM", "07:30 AM", "08:00 AM", "08:30 AM", "09:00 AM", "09:30 AM",
    "10:00 AM", "10:30 AM", "11:00 AM", "11:30 AM", "12:00 PM", "12:30 PM",
    "01:00 PM", "01:30 PM", "02:00 PM", "02:30 PM", "03:00 PM", "03:30 PM",
    "04:00 PM", "04:30 PM", "05:00 PM", "05:30 PM", "06:00 PM", "06:30 PM",
    "07:00 PM", "07:30 PM", "08:00 PM",
]


class CourseManagementFrame(ctk.CTkScrollableFrame):
    """Custom Course Management with search, status toggle, and empty state."""

    def __init__(self, master, cb_service):
        super().__init__(master, fg_color="transparent")
        self.cb_service = cb_service
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=12, pady=(4, 10))
        ctk.CTkLabel(
            hdr, text="Manage Courses", font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color=("#0F172A", "#F8FAFC"),
        ).pack(side="left")

        self.search_ent = ctk.CTkEntry(hdr, placeholder_text="Search courses...", width=220)
        self.search_ent.pack(side="right", padx=6)
        self.search_ent.bind("<KeyRelease>", lambda _e: self.refresh())

        form = ctk.CTkFrame(self, corner_radius=12, fg_color=("#FFFFFF", "#1E293B"), border_width=1, border_color=("#E2E8F0", "#334155"))
        form.pack(fill="x", padx=12, pady=6)
        form.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.c_name = ctk.CTkEntry(form, placeholder_text="Course Name *")
        self.c_name.grid(row=0, column=0, padx=8, pady=12, sticky="ew")
        self.c_code = ctk.CTkEntry(form, placeholder_text="Course Code * (e.g. PY)")
        self.c_code.grid(row=0, column=1, padx=8, pady=12, sticky="ew")
        self.c_dur = ctk.CTkEntry(form, placeholder_text="Duration (e.g. 6 Months)")
        self.c_dur.grid(row=0, column=2, padx=8, pady=12, sticky="ew")
        self.c_desc = ctk.CTkEntry(form, placeholder_text="Description (Optional)")
        self.c_desc.grid(row=0, column=3, padx=8, pady=12, sticky="ew")
        ctk.CTkButton(form, text="+ Add Course", command=self._add_course, fg_color="#2563EB", hover_color="#1D4ED8").grid(
            row=0, column=4, padx=10, pady=12
        )

        self.list_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.list_frame.pack(fill="both", expand=True, padx=12, pady=8)

    def refresh(self):
        for w in self.list_frame.winfo_children():
            w.destroy()
        courses = self.cb_service.list_courses(search=self.search_ent.get())
        if not courses:
            empty = ctk.CTkFrame(self.list_frame, corner_radius=12, fg_color=("#FFFFFF", "#1E293B"))
            empty.pack(fill="x", pady=20)
            ctk.CTkLabel(
                empty, text="No courses available. Please create a course first.",
                font=ctk.CTkFont(size=14), text_color=("#64748B", "#94A3B8"),
            ).pack(pady=30)
            return

        for c in courses:
            card = ctk.CTkFrame(self.list_frame, corner_radius=10, fg_color=("#FFFFFF", "#1E293B"), border_width=1, border_color=("#E2E8F0", "#334155"))
            card.pack(fill="x", pady=4)
            info = f"[{c['course_code']}] {c['course_name']}  •  Duration: {c['course_duration'] or 'N/A'}  •  Batches: {c['batch_count']}  •  Students: {c['student_count']}"
            ctk.CTkLabel(card, text=info, font=ctk.CTkFont(size=13, weight="bold")).pack(side="left", padx=14, pady=10)

            new_st = "Inactive" if c["status"] == "Active" else "Active"
            btn_txt = "Deactivate" if c["status"] == "Active" else "Activate"
            btn_col = "#F59E0B" if c["status"] == "Active" else "#16A34A"
            ctk.CTkButton(
                card, text=btn_txt, width=90, height=30, fg_color=btn_col,
                command=lambda cid=c["id"], st=new_st: (self.cb_service.set_course_status(cid, st), self.refresh()),
            ).pack(side="right", padx=10, pady=8)

    def _add_course(self):
        ok, msg = self.cb_service.add_course(self.c_name.get(), self.c_code.get(), self.c_dur.get(), self.c_desc.get())
        if ok:
            self.c_name.delete(0, "end")
            self.c_code.delete(0, "end")
            self.c_dur.delete(0, "end")
            self.c_desc.delete(0, "end")
            self.refresh()
        else:
            messagebox.showerror("Course Error", msg)


class BatchManagementFrame(ctk.CTkScrollableFrame):
    """Custom Batch Management with time pickers, weekday checkboxes, and batch cards."""

    def __init__(self, master, cb_service):
        super().__init__(master, fg_color="transparent")
        self.cb_service = cb_service
        self.courses = []
        self.day_vars: dict[str, ctk.BooleanVar] = {}
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=12, pady=(4, 10))
        ctk.CTkLabel(
            hdr, text="Manage Batches", font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color=("#0F172A", "#F8FAFC"),
        ).pack(side="left")

        self.search_ent = ctk.CTkEntry(hdr, placeholder_text="Search batches...", width=220)
        self.search_ent.pack(side="right", padx=6)
        self.search_ent.bind("<KeyRelease>", lambda _e: self.refresh())

        form = ctk.CTkFrame(self, corner_radius=12, fg_color=("#FFFFFF", "#1E293B"), border_width=1, border_color=("#E2E8F0", "#334155"))
        form.pack(fill="x", padx=12, pady=6)
        form.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.b_name = ctk.CTkEntry(form, placeholder_text="Batch Name * (e.g. Morning A)")
        self.b_name.grid(row=0, column=0, padx=8, pady=(12, 6), sticky="ew")
        self.b_code = ctk.CTkEntry(form, placeholder_text="Batch Code (e.g. MA-01)")
        self.b_code.grid(row=0, column=1, padx=8, pady=(12, 6), sticky="ew")
        self.course_cb = ctk.CTkComboBox(form, values=[])
        self.course_cb.grid(row=0, column=2, padx=8, pady=(12, 6), sticky="ew")
        self.grace_ent = ctk.CTkEntry(form, placeholder_text="Grace Min (10)")
        self.grace_ent.insert(0, "10")
        self.grace_ent.grid(row=0, column=3, padx=8, pady=(12, 6), sticky="ew")

        self.start_cb = ctk.CTkComboBox(form, values=TIME_OPTIONS)
        self.start_cb.set("09:00 AM")
        self.start_cb.grid(row=1, column=0, padx=8, pady=6, sticky="ew")
        self.end_cb = ctk.CTkComboBox(form, values=TIME_OPTIONS)
        self.end_cb.set("10:00 AM")
        self.end_cb.grid(row=1, column=1, padx=8, pady=6, sticky="ew")
        self.cap_ent = ctk.CTkEntry(form, placeholder_text="Max Capacity (30)")
        self.cap_ent.insert(0, "30")
        self.cap_ent.grid(row=1, column=2, padx=8, pady=6, sticky="ew")
        ctk.CTkButton(form, text="+ Create Batch", command=self._add_batch, fg_color="#2563EB", hover_color="#1D4ED8").grid(
            row=1, column=3, padx=8, pady=6, sticky="ew"
        )

        days_row = ctk.CTkFrame(form, fg_color="transparent")
        days_row.grid(row=2, column=0, columnspan=4, sticky="w", padx=8, pady=(4, 12))
        ctk.CTkLabel(days_row, text="Working Days:", font=ctk.CTkFont(weight="bold")).pack(side="left", padx=(0, 8))
        for d in ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]:
            var = ctk.BooleanVar(value=(d != "Sun"))
            self.day_vars[d] = var
            ctk.CTkCheckBox(days_row, text=d, variable=var, width=60).pack(side="left", padx=4)

        self.list_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.list_frame.pack(fill="both", expand=True, padx=12, pady=8)

    def refresh(self):
        self.courses = self.cb_service.list_courses(active_only=True)
        c_names = [c["course_name"] for c in self.courses]
        self.course_cb.configure(values=c_names)
        if c_names and self.course_cb.get() not in c_names:
            self.course_cb.set(c_names[0])

        for w in self.list_frame.winfo_children():
            w.destroy()

        batches = self.cb_service.list_batches(search=self.search_ent.get())
        if not batches:
            empty = ctk.CTkFrame(self.list_frame, corner_radius=12, fg_color=("#FFFFFF", "#1E293B"))
            empty.pack(fill="x", pady=20)
            ctk.CTkLabel(
                empty, text="No batches available. Please create a batch first.",
                font=ctk.CTkFont(size=14), text_color=("#64748B", "#94A3B8"),
            ).pack(pady=30)
            return

        for b in batches:
            card = ctk.CTkFrame(self.list_frame, corner_radius=10, fg_color=("#FFFFFF", "#1E293B"), border_width=1, border_color=("#E2E8F0", "#334155"))
            card.pack(fill="x", pady=4)
            txt = (
                f"{b['batch_name']} ({b['course_name']})  •  {b['start_time']} – {b['end_time']}  •  "
                f"Days: {b['batch_days']}  •  Students: {b['student_count']}/{b['max_students']}  •  Grace: {b['grace_period_min']}m"
            )
            ctk.CTkLabel(card, text=txt, font=ctk.CTkFont(size=13, weight="bold")).pack(side="left", padx=14, pady=10)
            new_st = "Inactive" if b["status"] == "Active" else "Active"
            btn_txt = "Deactivate" if b["status"] == "Active" else "Activate"
            btn_col = "#F59E0B" if b["status"] == "Active" else "#16A34A"
            ctk.CTkButton(
                card, text=btn_txt, width=90, height=30, fg_color=btn_col,
                command=lambda bid=b["id"], st=new_st: (self.cb_service.set_batch_status(bid, st), self.refresh()),
            ).pack(side="right", padx=10, pady=8)

    def _add_batch(self):
        if not self.courses:
            messagebox.showwarning("No Courses", "No courses available. Please create a course first.")
            return
        course = next((c for c in self.courses if c["course_name"] == self.course_cb.get()), None)
        if not course:
            messagebox.showerror("Error", "Please select a valid course.")
            return
        days = ",".join([d for d, v in self.day_vars.items() if v.get()])
        try:
            grace = int(self.grace_ent.get() or 10)
            cap = int(self.cap_ent.get() or 30)
        except ValueError:
            grace, cap = 10, 30
        ok, msg = self.cb_service.add_batch(
            self.b_name.get(), course["id"], self.start_cb.get(), self.end_cb.get(),
            days, cap, grace, batch_code=self.b_code.get(),
        )
        if ok:
            self.b_name.delete(0, "end")
            self.b_code.delete(0, "end")
            self.refresh()
        else:
            messagebox.showerror("Batch Error", msg)
