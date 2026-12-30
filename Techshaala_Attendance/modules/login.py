import customtkinter as ctk


class LoginFrame(ctk.CTkFrame):
    """Modern Administrator Login Screen (always opens here, fixed techshaala/techshaala)."""

    def __init__(self, master, auth_service, on_login_success, on_open_kiosk):
        super().__init__(master, fg_color=("#F8FAFC", "#0F172A"))
        self.auth = auth_service
        self.on_login_success = on_login_success
        self.on_open_kiosk = on_open_kiosk
        self.show_pw = False

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        card = ctk.CTkFrame(
            self,
            width=430,
            corner_radius=16,
            fg_color=("#FFFFFF", "#1E293B"),
            border_width=1,
            border_color=("#E2E8F0", "#334155"),
        )
        card.grid(row=0, column=0, padx=24, pady=24)
        card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            card,
            text="TECHSHAALA",
            font=ctk.CTkFont(family="Segoe UI", size=24, weight="bold"),
            text_color=("#0F172A", "#F8FAFC"),
        ).grid(row=0, column=0, padx=36, pady=(32, 2))

        ctk.CTkLabel(
            card,
            text="Computer Institute • Attendance Management",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color=("#64748B", "#94A3B8"),
        ).grid(row=1, column=0, padx=36, pady=(0, 24))

        ctk.CTkLabel(
            card, text="Username", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), anchor="w"
        ).grid(row=2, column=0, sticky="w", padx=36, pady=(0, 4))
        self.username_entry = ctk.CTkEntry(
            card, placeholder_text="Enter username", width=340, height=42, corner_radius=8
        )
        self.username_entry.grid(row=3, column=0, padx=36, pady=(0, 14))

        ctk.CTkLabel(
            card, text="Password", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), anchor="w"
        ).grid(row=4, column=0, sticky="w", padx=36, pady=(0, 4))

        pw_frame = ctk.CTkFrame(card, fg_color="transparent")
        pw_frame.grid(row=5, column=0, padx=36, pady=(0, 8))
        self.password_entry = ctk.CTkEntry(
            pw_frame, placeholder_text="Enter password", show="*", width=268, height=42, corner_radius=8
        )
        self.password_entry.pack(side="left", padx=(0, 6))
        self.toggle_btn = ctk.CTkButton(
            pw_frame,
            text="Show",
            width=66,
            height=42,
            corner_radius=8,
            fg_color=("#E2E8F0", "#334155"),
            text_color=("#0F172A", "#F8FAFC"),
            hover_color=("#CBD5E1", "#475569"),
            command=self._toggle_pw,
        )
        self.toggle_btn.pack(side="left")

        self.error_lbl = ctk.CTkLabel(
            card, text="", font=ctk.CTkFont(family="Segoe UI", size=12), text_color="#DC2626"
        )
        self.error_lbl.grid(row=6, column=0, padx=36, pady=(2, 6))

        ctk.CTkButton(
            card,
            text="Sign In to Dashboard",
            width=340,
            height=44,
            corner_radius=8,
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            command=self._handle_submit,
        ).grid(row=7, column=0, padx=36, pady=(8, 10))

        ctk.CTkButton(
            card,
            text="Open Face Attendance Kiosk",
            width=340,
            height=40,
            corner_radius=8,
            fg_color="transparent",
            border_width=1,
            border_color=("#CBD5E1", "#475569"),
            text_color=("#0F172A", "#F8FAFC"),
            hover_color=("#F1F5F9", "#334155"),
            command=self.on_open_kiosk,
        ).grid(row=8, column=0, padx=36, pady=(0, 28))

        self.username_entry.bind("<Return>", lambda _e: self._handle_submit())
        self.password_entry.bind("<Return>", lambda _e: self._handle_submit())

    def _toggle_pw(self):
        self.show_pw = not self.show_pw
        self.password_entry.configure(show="" if self.show_pw else "*")
        self.toggle_btn.configure(text="Hide" if self.show_pw else "Show")

    def _handle_submit(self):
        user = self.username_entry.get().strip()
        pw = self.password_entry.get()
        ok, msg = self.auth.login(user, pw)
        if ok:
            self.error_lbl.configure(text="")
            self.on_login_success()
        else:
            self.error_lbl.configure(text=msg)
