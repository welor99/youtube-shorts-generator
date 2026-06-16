import customtkinter as ctk
from tkinter import messagebox
import threading
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import Config, STYLES, LLM_PROVIDERS, WHISPER_MODEL_SIZES
from pipeline import ShortsPipeline

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


# ======================================================================
# Subtitle Settings dialog
# ======================================================================

class SubtitleDialog(ctk.CTkToplevel):
    def __init__(self, parent, config):
        super().__init__(parent)
        self.config = config
        self.title("Subtitle Settings")
        self.geometry("400x350")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self._build()
        self._load()

    def _build(self):
        ctk.CTkLabel(self, text="Font Size:", anchor="w").pack(padx=20, pady=(20, 2), fill="x")
        self.font_size_var = ctk.StringVar()
        ctk.CTkOptionMenu(self, values=["24", "28", "32", "36", "40", "48", "56", "64"],
                          variable=self.font_size_var).pack(padx=20, pady=(0, 8), fill="x")

        ctk.CTkLabel(self, text="Vertical Position:", anchor="w").pack(padx=20, pady=(2, 2), fill="x")
        self.pos_var = ctk.StringVar()
        ctk.CTkOptionMenu(self, values=["Bottom (82%)", "Lower-middle (70%)", "Middle (50%)", "Upper-middle (30%)"],
                          variable=self.pos_var).pack(padx=20, pady=(0, 8), fill="x")

        ctk.CTkLabel(self, text="Highlight Color:", anchor="w").pack(padx=20, pady=(2, 2), fill="x")
        self.color_var = ctk.StringVar()
        ctk.CTkOptionMenu(self, values=["#FFD700 (Gold)", "#00FF00 (Green)", "#FF4444 (Red)", "#00BFFF (Blue)", "#FFFFFF (White)"],
                          variable=self.color_var).pack(padx=20, pady=(0, 8), fill="x")

        ctk.CTkLabel(self, text="Background Opacity:", anchor="w").pack(padx=20, pady=(2, 2), fill="x")
        self.bg_var = ctk.StringVar()
        ctk.CTkOptionMenu(self, values=["0 (Off)", "80", "120", "160", "200", "255 (Solid)"],
                          variable=self.bg_var).pack(padx=20, pady=(0, 12), fill="x")

        ctk.CTkButton(self, text="Save", command=self._save).pack(pady=6)

    def _load(self):
        self.font_size_var.set(str(self.config.get('subtitle_font_size', 32)))
        pos_map = {0.82: "Bottom (82%)", 0.70: "Lower-middle (70%)", 0.50: "Middle (50%)", 0.30: "Upper-middle (30%)"}
        self.pos_var.set(pos_map.get(self.config.get('subtitle_position_y', 0.82), "Bottom (82%)"))
        color_map = {"#FFD700": "#FFD700 (Gold)", "#00FF00": "#00FF00 (Green)", "#FF4444": "#FF4444 (Red)",
                     "#00BFFF": "#00BFFF (Blue)", "#FFFFFF": "#FFFFFF (White)"}
        self.color_var.set(color_map.get(self.config.get('subtitle_highlight_color', '#FFD700'), "#FFD700 (Gold)"))
        self.bg_var.set(str(self.config.get('subtitle_bg_opacity', 160)))

    def _save(self):
        pos_rev = {"Bottom (82%)": 0.82, "Lower-middle (70%)": 0.70, "Middle (50%)": 0.50, "Upper-middle (30%)": 0.30}
        color_rev = {"#FFD700 (Gold)": "#FFD700", "#00FF00 (Green)": "#00FF00", "#FF4444 (Red)": "#FF4444",
                     "#00BFFF (Blue)": "#00BFFF", "#FFFFFF (White)": "#FFFFFF"}
        self.config.set('subtitle_font_size', int(self.font_size_var.get()))
        self.config.set('subtitle_position_y', pos_rev.get(self.pos_var.get(), 0.82))
        self.config.set('subtitle_highlight_color', color_rev.get(self.color_var.get(), '#FFD700'))
        bg = self.bg_var.get()
        self.config.set('subtitle_bg_opacity', 0 if bg == "0 (Off)" else int(bg.split()[0] if "(" in bg else bg))
        messagebox.showinfo("Subtitle Settings", "Saved!")
        self.destroy()


# ======================================================================
# LLM Settings dialog
# ======================================================================

class SettingsDialog(ctk.CTkToplevel):
    def __init__(self, parent, config):
        super().__init__(parent)
        self.config = config
        self.title("Settings")
        self.geometry("520x470")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self._build()
        self._load()

    def _build(self):
        ctk.CTkLabel(self, text="LLM Provider:", anchor="w").pack(padx=20, pady=(20, 2), fill="x")
        self.provider_var = ctk.StringVar()
        self.provider_menu = ctk.CTkOptionMenu(
            self, values=list(LLM_PROVIDERS), variable=self.provider_var,
            command=self._on_provider_change,
        )
        self.provider_menu.pack(padx=20, pady=(0, 8), fill="x")

        ctk.CTkLabel(self, text="Model:", anchor="w").pack(padx=20, pady=(2, 2), fill="x")
        self.model_var = ctk.StringVar()
        self.model_menu = ctk.CTkOptionMenu(self, values=[], variable=self.model_var)
        self.model_menu.pack(padx=20, pady=(0, 8), fill="x")

        ctk.CTkLabel(self, text="API Key:", anchor="w").pack(padx=20, pady=(2, 2), fill="x")
        self.api_entry = ctk.CTkEntry(self, show="*", placeholder_text="sk-...")
        self.api_entry.pack(padx=20, pady=(0, 8), fill="x")

        ctk.CTkLabel(self, text="Whisper Model (larger = slower but more accurate):", anchor="w").pack(padx=20, pady=(2, 2), fill="x")
        self.whisper_var = ctk.StringVar(value="base")
        ctk.CTkOptionMenu(self, values=WHISPER_MODEL_SIZES, variable=self.whisper_var).pack(padx=20, pady=(0, 12), fill="x")

        ctk.CTkButton(self, text="Save Settings", command=self._save).pack(pady=6)
        info = (
            "Auto mode requires an API key:\n"
            "  OpenAI  \u2192 platform.openai.com/api-keys\n"
            "  DeepSeek \u2192 platform.deepseek.com/api_keys\n"
            "  Groq    \u2192 console.groq.com/keys"
        )
        ctk.CTkLabel(self, text=info, justify="left", font=("Arial", 11)).pack(padx=20, pady=(10, 0), anchor="w")

    def _on_provider_change(self, provider):
        models = LLM_PROVIDERS.get(provider, {}).get('models', [])
        self.model_menu.configure(values=models)
        if models:
            self.model_var.set(LLM_PROVIDERS[provider].get('default_model', models[0]))

    def _load(self):
        self.provider_var.set(self.config.get('llm_provider', 'OpenAI'))
        self._on_provider_change(self.provider_var.get())
        self.model_var.set(self.config.get('llm_model', ''))
        self.api_entry.delete(0, 'end')
        self.api_entry.insert(0, self.config.get('api_key', ''))
        self.whisper_var.set(self.config.get('whisper_model', 'base'))

    def _save(self):
        self.config.set('llm_provider', self.provider_var.get())
        self.config.set('llm_model', self.model_var.get())
        self.config.set('api_key', self.api_entry.get())
        self.config.set('whisper_model', self.whisper_var.get())
        messagebox.showinfo("Settings", "Saved!")
        self.destroy()


# ======================================================================
# Main application
# ======================================================================

class ShortsGeneratorApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.config = Config()
        self.title("YouTube Shorts Generator")
        self.geometry("650x560")
        self.minsize(600, 500)
        self._center()
        self._build_ui()
        self._running = False

    def _center(self):
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        self.geometry(f"+{(self.winfo_screenwidth()-w)//2}+{(self.winfo_screenheight()-h)//2}")

    def _build_ui(self):
        frame = ctk.CTkFrame(self)
        frame.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(frame, text="YouTube Shorts Generator",
                      font=ctk.CTkFont(size=24, weight="bold")).pack(pady=(0, 18))

        # URL
        ctk.CTkLabel(frame, text="YouTube Video URL:", anchor="w",
                      font=ctk.CTkFont(size=14, weight="bold")).pack(fill="x")
        self.url_entry = ctk.CTkEntry(frame, height=40,
                                       placeholder_text="https://www.youtube.com/watch?v=...")
        self.url_entry.pack(fill="x", pady=(2, 6))

        # Mode row
        mode_row = ctk.CTkFrame(frame, fg_color="transparent")
        mode_row.pack(fill="x", pady=4)
        ctk.CTkLabel(mode_row, text="Mode:", anchor="w",
                      font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")
        self.mode_var = ctk.StringVar(value="auto")
        self.mode_menu = ctk.CTkOptionMenu(mode_row, values=["Auto (AI selects clip)", "Manual (choose times)"],
                                            variable=self.mode_var, width=250, height=35,
                                            command=self._on_mode_change)
        self.mode_menu.pack(side="left", padx=(10, 0))

        # Manual time inputs
        self.manual_frame = ctk.CTkFrame(frame, fg_color="transparent")
        self.manual_frame = ctk.CTkFrame(frame, fg_color="transparent")
        ctk.CTkLabel(self.manual_frame, text="Start (s):", font=ctk.CTkFont(size=12)).pack(side="left", padx=(0, 4))
        self.start_entry = ctk.CTkEntry(self.manual_frame, width=80, height=30, placeholder_text="0")
        self.start_entry.pack(side="left", padx=(0, 12))
        ctk.CTkLabel(self.manual_frame, text="End (s):", font=ctk.CTkFont(size=12)).pack(side="left", padx=(0, 4))
        self.end_entry = ctk.CTkEntry(self.manual_frame, width=80, height=30, placeholder_text="60")
        self.end_entry.pack(side="left")

        # Style row
        style_row = ctk.CTkFrame(frame, fg_color="transparent")
        style_row.pack(fill="x", pady=4)
        ctk.CTkLabel(style_row, text="Style:", anchor="w",
                      font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")
        self.style_var = ctk.StringVar(value="Educational")
        self.style_menu = ctk.CTkOptionMenu(style_row, values=list(STYLES), variable=self.style_var,
                                              width=200, height=35)
        self.style_menu.pack(side="left", padx=(10, 0))

        # Right-side buttons row
        btn_row = ctk.CTkFrame(style_row, fg_color="transparent")
        btn_row.pack(side="right")
        self.subtitle_btn = ctk.CTkButton(btn_row, text="Aa Subtitles", width=100, height=35,
                                           command=self._open_subtitle_settings)
        self.subtitle_btn.pack(side="left", padx=(0, 6))
        self.settings_btn = ctk.CTkButton(btn_row, text="\u2699 API", width=80, height=35,
                                           command=self._open_settings)
        self.settings_btn.pack(side="left")

        # Generate button
        self.gen_btn = ctk.CTkButton(frame, text="Generate Short", height=50,
                                      font=ctk.CTkFont(size=16, weight="bold"),
                                      command=self._start)
        self.gen_btn.pack(fill="x", pady=16)

        # Progress
        self.progress = ctk.CTkProgressBar(frame)
        self.progress.pack(fill="x")
        self.progress.set(0)
        self.status = ctk.CTkLabel(frame, text="Ready \u2014 paste a YouTube link and press Generate.",
                                    font=ctk.CTkFont(size=12), wraplength=560)
        self.status.pack(pady=(4, 0), anchor="w")

        # Output area
        self.out_label = ctk.CTkLabel(frame, text="", font=ctk.CTkFont(size=12), text_color="#4CAF50")
        self.out_label.pack(anchor="w", pady=(6, 0))
        self.folder_btn = ctk.CTkButton(frame, text="Open Output Folder",
                                         command=self._open_folder, width=180, height=30,
                                         font=ctk.CTkFont(size=12))

    def _on_mode_change(self, mode_choice):
        is_manual = "Manual" in mode_choice
        if is_manual:
            self.manual_frame.pack(fill="x", pady=2, before=self.style_menu.master)
        else:
            self.manual_frame.pack_forget()

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _open_settings(self):
        SettingsDialog(self, self.config)

    def _open_subtitle_settings(self):
        SubtitleDialog(self, self.config)

    def _start(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showerror("Error", "Please enter a YouTube URL.")
            return
        if "youtube.com/watch" not in url and "youtu.be/" not in url and "youtube.com/shorts" not in url:
            messagebox.showerror("Error", "Not a valid YouTube link.")
            return

        is_auto = "Auto" in self.mode_var.get()
        api_key = self.config.get('api_key', '')

        if is_auto and not api_key:
            messagebox.showerror(
                "API Key Required",
                "Auto mode requires an API key for AI clip selection.\n\n"
                "Go to Settings (\u2699 API) and add your key, or switch to Manual mode."
            )
            return

        if not is_auto:
            start_str = self.start_entry.get().strip()
            end_str = self.end_entry.get().strip()
            try:
                s = float(start_str) if start_str else 0
                e = float(end_str) if end_str else 0
            except ValueError:
                messagebox.showerror("Error", "Start/End times must be numbers (seconds).")
                return
            if s < 0:
                messagebox.showerror("Error", "Start time cannot be negative.")
                return
            if e > 0 and e <= s:
                messagebox.showerror("Error", "End time must be greater than start time.")
                return

        if self._running:
            return
        self._running = True
        self._set_ui(False)
        threading.Thread(target=self._run, args=(url,), daemon=True).start()

    def _run(self, url):
        try:
            is_auto = "Auto" in self.mode_var.get()
            manual_start = None
            manual_end = None
            if not is_auto:
                s = self.start_entry.get().strip()
                e = self.end_entry.get().strip()
                manual_start = float(s) if s else 0
                manual_end = float(e) if e else 0

            subtitle_opts = {
                'font_size': self.config.get('subtitle_font_size', 32),
                'position_y': self.config.get('subtitle_position_y', 0.82),
                'highlight_color': self.config.get('subtitle_highlight_color', '#FFD700'),
                'bg_opacity': self.config.get('subtitle_bg_opacity', 160),
            }

            pipe = ShortsPipeline(
                api_key=self.config.get('api_key', ''),
                llm_provider=self.config.get('llm_provider', 'OpenAI'),
                llm_model=self.config.get('llm_model'),
                whisper_model=self.config.get('whisper_model', 'base'),
                progress_callback=self._progress,
            )
            out = pipe.run(
                url, self.style_var.get(),
                mode="auto" if is_auto else "manual",
                manual_start=manual_start,
                manual_end=manual_end,
                subtitle_opts=subtitle_opts,
            )
            if out:
                self.after(0, self._success, out)
            else:
                self.after(0, self._fail, "Pipeline returned no output.")
        except Exception as e:
            self.after(0, self._fail, str(e))
        finally:
            self._running = False
            self.after(0, lambda: self._set_ui(True))

    def _progress(self, msg, pct):
        def update():
            if pct >= 0:
                self.progress.set(pct / 100.0)
            self.status.configure(text=msg,
                                  text_color="#4CAF50" if pct == 100 else "#FF5252" if pct < 0 else "white")
        self.after(0, update)

    def _success(self, path):
        self.status.configure(text="Done! Short generated successfully.", text_color="#4CAF50")
        self.out_label.configure(text=f"Saved: {path}")
        if not self.folder_btn.winfo_ismapped():
            self.folder_btn.pack(pady=4, anchor="w")

    def _fail(self, msg):
        self.status.configure(text=f"Error: {msg}", text_color="#FF5252")
        self.progress.set(0)

    def _set_ui(self, enabled):
        st = "normal" if enabled else "disabled"
        self.url_entry.configure(state=st)
        self.mode_menu.configure(state=st)
        self.style_menu.configure(state=st)
        self.settings_btn.configure(state=st)
        self.subtitle_btn.configure(state=st)
        self.gen_btn.configure(text="Generate Short" if enabled else "Processing...", state=st)

    def _open_folder(self):
        d = os.path.abspath("Output")
        if os.path.isdir(d):
            os.startfile(d)


if __name__ == "__main__":
    ShortsGeneratorApp().mainloop()
