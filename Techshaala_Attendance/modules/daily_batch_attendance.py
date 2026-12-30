from pathlib import Path
from tkinter import filedialog, messagebox
import customtkinter as ctk
from utils.timezone import format_date_display, format_date_iso, now_ist

STATUS_COLORS = {
    "Present": "#16A34A",
    "Late": "#F59E0B",
    "Absent": "#DC2626",
    "Pending": "#EAB308",
    "Leave": "#2563EB",
    "Holiday": "#64748B",
    "Not Scheduled": "#64748B",
}


class DailyBatchAttendanceFrame(ctk.CTkScrollableFrame):
    """Dedicated Daily Batch Attendance Dashboard with chronological batch cards & expandable rosters."""

    def __init__(self, master, attendance_service, excel_service):
        super().__init__(master, fg_color="transparent")
        self.att_service = attendance_service
        self.excel_service = excel_service
        self.expanded_batches: set[int] = set()
        self.overview_data: list[dict] = []

        self._build_ui()
        self.refresh()

    def _build_ui(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=12, pady=(4, 8))
        ctk.CTkLabel(
            hdr, text="Daily Batch Attendance", font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color=("#0F172A", "#F8FAFC"),
        ).pack(side="left")

        ctk.CTkButton(hdr, text="Export Complete Daily", fg_color="#2563EB", command=self._export_complete_daily).pack(side="right", padx=4)
        ctk.CTkButton(hdr, text="Refresh", width=90, fg_color="#0F172A", command=self.refresh).pack(side="right", padx=4)

        flt = ctk.CTkFrame(self, corner_radius=12, fg_color=("#FFFFFF", "#1E293B"), border_width=1, border_color=("#E2E8F0", "#334155"))
        flt.pack(fill="x", padx=12, pady=6)

        ctk.CTkLabel(flt, text="Date (YYYY-MM-DD):").grid(row=0, column=0, padx=8, pady=10)
        self.date_ent = ctk.CTkEntry(flt, width=130)
        self.date_ent.insert(0, format_date_iso(now_ist().date()))
        self.date_ent.grid(row=0, column=1, padx=6, pady=10)

        self.search_ent = ctk.CTkEntry(flt, placeholder_text="Search Student / Roll...", width=190)
        self.search_ent.grid(row=0, column=2, padx=6, pady=10)

        self.status_cb = ctk.CTkComboBox(flt, values=["All", "Present", "Late", "Absent", "Pending", "Leave"], width=120)
        self.status_cb.set("All")
        self.status_cb.grid(row=0, column=3, padx=6, pady=10)

        ctk.CTkButton(flt, text="Apply", width=80, command=self.refresh, fg_color="#2563EB").grid(row=0, column=4, padx=6, pady=10)
        ctk.CTkButton(flt, text="Expand All", width=90, command=self._expand_all, fg_color="#64748B").grid(row=0, column=5, padx=4, pady=10)
        ctk.CTkButton(flt, text="Collapse All", width=95, command=self._collapse_all, fg_color="#64748B").grid(row=0, column=6, padx=6, pady=10)

        self.cards_container = ctk.CTkFrame(self, fg_color="transparent")
        self.cards_container.pack(fill="both", expand=True, padx=12, pady=6)

    def _expand_all(self):
        self.expanded_batches = {item["batch"]["id"] for item in self.overview_data}
        self._render_cards()

    def _collapse_all(self):
        self.expanded_batches.clear()
        self._render_cards()

    def refresh(self):
        date_iso = self.date_ent.get().strip() or format_date_iso(now_ist().date())
        try:
            self.overview_data = self.att_service.get_daily_batch_overview(date_iso)
        except Exception as e:
            messagebox.showerror("Invalid Date", f"Use YYYY-MM-DD format.\n{e}")
            return
        self._render_cards()

    def _render_cards(self):
        for w in self.cards_container.winfo_children():
            w.destroy()

        if not self.overview_data:
            empty = ctk.CTkFrame(self.cards_container, corner_radius=12, fg_color=("#FFFFFF", "#1E293B"))
            empty.pack(fill="x", pady=20)
            ctk.CTkLabel(empty, text="No active batches scheduled.", font=ctk.CTkFont(size=14), text_color="#64748B").pack(pady=30)
            return

        q = self.search_ent.get().strip().lower()
        st_flt = self.status_cb.get()

        for item in self.overview_data:
            b = item["batch"]
            bid = b["id"]
            c = item["counts"]
            card = ctk.CTkFrame(
                self.cards_container, corner_radius=12, fg_color=("#FFFFFF", "#1E293B"),
                border_width=1, border_color=("#E2E8F0", "#334155"),
            )
            card.pack(fill="x", pady=6)

            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x", padx=14, pady=10)

            title = f"{b['batch_name']}  •  {b['course_name']}  •  {b['start_time']} – {b['end_time']}  [{item['session_status']}]"
            ctk.CTkLabel(top, text=title, font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")

            is_exp = bid in self.expanded_batches
            ctk.CTkButton(
                top, text="Collapse ▲" if is_exp else "View Students ▼", width=120, height=30,
                fg_color="#2563EB", command=lambda i=bid: self._toggle_batch(i),
            ).pack(side="right", padx=4)

            stats_txt = (
                f"Total: {item['total_students']}  |  Present: {c['Present']}  |  Late: {c['Late']}  |  "
                f"Absent: {c['Absent']}  |  Pending: {c['Pending']}  |  Leave: {c['Leave']}  |  Attendance: {item['attendance_pct']}%"
            )
            ctk.CTkLabel(card, text=stats_txt, font=ctk.CTkFont(size=12), text_color=("#64748B", "#94A3B8")).pack(
                anchor="w", padx=14, pady=(0, 6)
            )

            pbar = ctk.CTkProgressBar(card, height=8)
            pbar.set(item["attendance_pct"] / 100.0)
            pbar.pack(fill="x", padx=14, pady=(0, 10))

            if is_exp:
                roster_frame = ctk.CTkFrame(card, fg_color=("#F8FAFC", "#0F172A"), corner_radius=8)
                roster_frame.pack(fill="x", padx=14, pady=(0, 12))
                for idx, r in enumerate(item["roster"], start=1):
                    if q and q not in r["full_name"].lower() and q not in r["roll_number"].lower():
                        continue
                    if st_flt != "All" and r["status"] != st_flt:
                        continue
                    row = ctk.CTkFrame(roster_frame, fg_color="transparent")
                    row.pack(fill="x", padx=8, pady=2)
                    ctk.CTkLabel(
                        row,
                        text=f"{idx}. {r['roll_number']} — {r['full_name']}  |  Check-In: {r['check_in_time'] or '-'}  |  Method: {r['method']}",
                        font=ctk.CTkFont(size=12),
                    ).pack(side="left", padx=6)
                    ctk.CTkLabel(
                        row,
                        text=r["status"],
                        font=ctk.CTkFont(size=12, weight="bold"),
                        text_color=STATUS_COLORS.get(r["status"], "#64748B"),
                    ).pack(side="right", padx=10)

    def _toggle_batch(self, batch_id: int):
        if batch_id in self.expanded_batches:
            self.expanded_batches.remove(batch_id)
        else:
            self.expanded_batches.add(batch_id)
        self._render_cards()

    def _export_complete_daily(self):
        date_iso = self.date_ent.get().strip() or format_date_iso(now_ist().date())
        p = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile=f"Daily_Batch_Attendance_{date_iso}.xlsx")
        if p:
            recs = self.att_service.query_records({"date_from": date_iso, "date_to": date_iso})
            ok, msg = self.excel_service.export_records(recs, Path(p), f"Daily Attendance - {format_date_display(date_iso)}")
            messagebox.showinfo("Export", msg if ok else f"Error: {msg}")
