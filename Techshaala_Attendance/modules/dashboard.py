import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from utils.timezone import format_date_display, format_time_display, now_ist


class DashboardFrame(ctk.CTkScrollableFrame):
    """Main dashboard with live stats, system status, recent activity, and Matplotlib charts."""

    def __init__(self, master, attendance_service, excel_service, settings_service):
        super().__init__(master, fg_color="transparent")
        self.att_service = attendance_service
        self.excel_service = excel_service
        self.settings = settings_service

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=10, pady=(5, 10))
        ctk.CTkLabel(
            header,
            text="Dashboard Overview",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color=("#0F2C59", "#4CC9F0"),
        ).pack(side="left")

        self.clock_lbl = ctk.CTkLabel(header, text="", font=ctk.CTkFont(size=14, weight="bold"))
        self.clock_lbl.pack(side="right")

        self.stats_grid = ctk.CTkFrame(self, fg_color="transparent")
        self.stats_grid.pack(fill="x", padx=10, pady=5)
        for i in range(4):
            self.stats_grid.grid_columnconfigure(i, weight=1)

        self.stat_labels: dict[str, ctk.CTkLabel] = {}
        cards = [
            ("total_students", "Total Students", "#0F2C59"),
            ("active_students", "Active Students", "#008080"),
            ("present_today", "Present Today", "#198754"),
            ("absent_today", "Absent Today", "#DC3545"),
            ("late_today", "Late Today", "#FD7E14"),
            ("total_courses", "Total Courses", "#0D6EFD"),
            ("active_batches", "Active Batches", "#6F42C1"),
            ("attendance_pct", "Today's Attendance %", "#20C997"),
        ]
        for idx, (key, title, color) in enumerate(cards):
            r, c = divmod(idx, 4)
            card = ctk.CTkFrame(self.stats_grid, corner_radius=12, border_width=1, border_color=("gray80", "gray25"))
            card.grid(row=r, column=c, padx=6, pady=6, sticky="ew")
            ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=12)).pack(anchor="w", padx=14, pady=(10, 2))
            val_lbl = ctk.CTkLabel(card, text="0", font=ctk.CTkFont(size=24, weight="bold"), text_color=color)
            val_lbl.pack(anchor="w", padx=14, pady=(0, 12))
            self.stat_labels[key] = val_lbl

        status_bar = ctk.CTkFrame(self, corner_radius=10)
        status_bar.pack(fill="x", padx=16, pady=8)
        self.sync_lbl = ctk.CTkLabel(status_bar, text="DB & Excel Sync: Checking...", font=ctk.CTkFont(size=12))
        self.sync_lbl.pack(side="left", padx=15, pady=8)

        self.charts_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.charts_frame.pack(fill="both", expand=True, padx=10, pady=8)
        self.charts_frame.grid_columnconfigure((0, 1), weight=1)

        self.recent_frame = ctk.CTkFrame(self, corner_radius=12)
        self.recent_frame.pack(fill="x", padx=16, pady=10)
        ctk.CTkLabel(self.recent_frame, text="Recent Attendance Activity", font=ctk.CTkFont(size=15, weight="bold")).pack(
            anchor="w", padx=14, pady=(10, 6)
        )
        self.recent_box = ctk.CTkTextbox(self.recent_frame, height=150)
        self.recent_box.pack(fill="x", padx=14, pady=(0, 12))

        self._update_clock()
        self.refresh()

    def _update_clock(self):
        dt = now_ist()
        self.clock_lbl.configure(text=f"{format_date_display(dt)}  |  {format_time_display(dt)} (IST)")
        self.after(1000, self._update_clock)

    def refresh(self):
        stats = self.att_service.get_dashboard_stats()
        for k, lbl in self.stat_labels.items():
            val = stats.get(k, 0)
            lbl.configure(text=f"{val}%" if k == "attendance_pct" else str(val))

        pending = self.excel_service.get_pending_queue_count()
        sync_txt = "SQLite & Excel: Synchronized" if pending == 0 else f"Excel Sync Queue: {pending} pending (will retry)"
        self.sync_lbl.configure(text=sync_txt)

        records = self.att_service.query_records()[:10]
        self.recent_box.configure(state="normal")
        self.recent_box.delete("1.0", "end")
        for r in records:
            self.recent_box.insert(
                "end",
                f"[{format_date_display(r['attendance_date'])} {r['check_in_time']}] "
                f"{r['roll_number']} - {r['student_name']} ({r['batch_name']}) -> {r['status']} ({r['method']})\n",
            )
        self.recent_box.configure(state="disabled")
        self._render_charts()

    def _render_charts(self):
        for w in self.charts_frame.winfo_children():
            w.destroy()

        fig = Figure(figsize=(9.5, 3.2), dpi=95)
        ax1 = fig.add_subplot(121)
        ax2 = fig.add_subplot(122)

        stats = self.att_service.get_dashboard_stats()
        labels = ["Present", "Late", "Absent"]
        vals = [stats["present_today"], stats["late_today"], stats["absent_today"]]
        ax1.bar(labels, vals, color=["#198754", "#FD7E14", "#DC3545"])
        ax1.set_title("Today's Attendance Breakdown")
        ax1.set_ylabel("Students")

        records = self.att_service.query_records()[:200]
        course_counts: dict[str, int] = {}
        for r in records:
            if r["status"] in ("Present", "Late"):
                course_counts[r["course_name"]] = course_counts.get(r["course_name"], 0) + 1
        if course_counts:
            c_names = list(course_counts.keys())[:5]
            c_vals = [course_counts[k] for k in c_names]
            ax2.barh(c_names, c_vals, color="#008080")
        ax2.set_title("Attendance by Course (Recent)")

        fig.tight_layout()
        canvas = FigureCanvasTkAgg(fig, master=self.charts_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=6, pady=6)
