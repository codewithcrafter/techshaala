from tkinter import messagebox
import customtkinter as ctk


class SettingsFrame(ctk.CTkScrollableFrame):
    """Application settings, holidays, theme, and password change."""

    def __init__(self, master, settings_service, auth_service, on_theme_change):
        super().__init__(master, fg_color="transparent")
        self.settings = settings_service
        self.auth = auth_service
        self.on_theme_change = on_theme_change
        self._build_ui()

    def _build_ui(self):
        ctk.CTkLabel(self, text="System Settings", font=ctk.CTkFont(size=22, weight="bold"), text_color=("#0F2C59", "#4CC9F0")).pack(anchor="w", padx=12, pady=8)

        card = ctk.CTkFrame(self, corner_radius=12)
        card.pack(fill="x", padx=12, pady=6)
        card.grid_columnconfigure(1, weight=1)

        s = self.settings.get_all()
        self.vars = {
            "institute_name": ctk.StringVar(value=s.get("institute_name", "Techshaala Computer Institute")),
            "camera_index": ctk.StringVar(value=s.get("camera_index", "0")),
            "recognition_threshold": ctk.StringVar(value=s.get("recognition_threshold", "0.42")),
            "grace_period_min": ctk.StringVar(value=s.get("grace_period_min", "10")),
            "weekly_holidays": ctk.StringVar(value=s.get("weekly_holidays", "Sun")),
            "theme_mode": ctk.StringVar(value=s.get("theme_mode", "light")),
        }

        labels = [
            ("Institute Name:", "institute_name"),
            ("Webcam Index (0, 1...):", "camera_index"),
            ("Face Recognition Threshold (0.35-0.55):", "recognition_threshold"),
            ("Default Grace Period (Minutes):", "grace_period_min"),
            ("Weekly Holidays (e.g. Sun):", "weekly_holidays"),
        ]
        for idx, (lbl, key) in enumerate(labels):
            ctk.CTkLabel(card, text=lbl).grid(row=idx, column=0, padx=14, pady=6, sticky="w")
            ctk.CTkEntry(card, textvariable=self.vars[key]).grid(row=idx, column=1, padx=14, pady=6, sticky="ew")

        self.liveness_var = ctk.BooleanVar(value=s.get("liveness_enabled", "1") == "1")
        self.sound_var = ctk.BooleanVar(value=s.get("sound_enabled", "1") == "1")
        self.voice_var = ctk.BooleanVar(value=s.get("voice_enabled", "0") == "1")
        self.checkout_var = ctk.BooleanVar(value=s.get("checkout_mode_enabled", "0") == "1")

        r = len(labels)
        ctk.CTkCheckBox(card, text="Enable Basic Liveness Detection", variable=self.liveness_var).grid(row=r, column=0, columnspan=2, padx=14, pady=4, sticky="w")
        ctk.CTkCheckBox(card, text="Enable Success Sound", variable=self.sound_var).grid(row=r + 1, column=0, columnspan=2, padx=14, pady=4, sticky="w")
        ctk.CTkCheckBox(card, text="Enable Offline Voice Announcement", variable=self.voice_var).grid(row=r + 2, column=0, columnspan=2, padx=14, pady=4, sticky="w")
        ctk.CTkCheckBox(card, text="Enable Check-In / Check-Out Mode", variable=self.checkout_var).grid(row=r + 3, column=0, columnspan=2, padx=14, pady=4, sticky="w")

        ctk.CTkLabel(card, text="Theme Mode:").grid(row=r + 4, column=0, padx=14, pady=6, sticky="w")
        theme_cb = ctk.CTkComboBox(card, values=["light", "dark"], variable=self.vars["theme_mode"])
        theme_cb.grid(row=r + 4, column=1, padx=14, pady=6, sticky="w")

        ctk.CTkButton(card, text="Save Settings", command=self._save, fg_color="#0F2C59").grid(row=r + 5, column=1, padx=14, pady=12, sticky="e")

        # Change Password
        pw_card = ctk.CTkFrame(self, corner_radius=12)
        pw_card.pack(fill="x", padx=12, pady=8)
        ctk.CTkLabel(pw_card, text="Change Administrator Password", font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=14, pady=(10, 6))
        self.old_pw = ctk.CTkEntry(pw_card, placeholder_text="Current Password", show="*", width=260)
        self.old_pw.pack(anchor="w", padx=14, pady=4)
        self.new_pw = ctk.CTkEntry(pw_card, placeholder_text="New Password (min 6 chars)", show="*", width=260)
        self.new_pw.pack(anchor="w", padx=14, pady=4)
        ctk.CTkButton(pw_card, text="Update Password", command=self._change_pw, fg_color="#008080").pack(anchor="w", padx=14, pady=10)

    def _save(self):
        updates = {k: v.get().strip() for k, v in self.vars.items()}
        updates["liveness_enabled"] = "1" if self.liveness_var.get() else "0"
        updates["sound_enabled"] = "1" if self.sound_var.get() else "0"
        updates["voice_enabled"] = "1" if self.voice_var.get() else "0"
        updates["checkout_mode_enabled"] = "1" if self.checkout_var.get() else "0"
        self.settings.set_many(updates)
        self.on_theme_change(updates["theme_mode"])
        messagebox.showinfo("Settings", "Settings saved successfully.")

    def _change_pw(self):
        user = self.auth.current_session.username if self.auth.current_session else "admin"
        ok, msg = self.auth.change_password(user, self.old_pw.get(), self.new_pw.get())
        if ok:
            self.old_pw.delete(0, "end")
            self.new_pw.delete(0, "end")
            messagebox.showinfo("Password Updated", msg)
        else:
            messagebox.showerror("Error", msg)
