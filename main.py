"""
YouTube Shorts Generator — desktop GUI.
Built with CustomTkinter.  Paste a long-form URL, pick a style, click generate.
"""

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
# Settings dialog
# ======================================================================

class SettingsDialog(ctk.CTkToplevel):
    """Configure LLM provider, API key, Whisper model."""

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
            "Where to get a free API key:\n"
            "  OpenAI  → platform.openai.com/api-keys\n"
            "  DeepSeek → platform.deepseek.com/api_keys\n"
            "  Groq    → console.groq.com/keys"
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
    """Main desktop window."""

    def __init__(self):
        super().__init__()
        self.config = Config()
        self.title("YouTube Shorts Generator")
        self.geometry("650x480")
        self.minsize(600, 420)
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
        self.url_entry.pack(fill="x", pady=(2, 12))

        # Style row
        style_row = ctk.CTkFrame(frame, fg_color="transparent")
        style_row.pack(fill="x", pady=4)
        ctk.CTkLabel(style_row, text="Style:", anchor="w",
                      font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")
        self.style_var = ctk.StringVar(value="Educational")
        self.style_menu = ctk.CTkOptionMenu(style_row, values=list(STYLES), variable=self.style_var,
                                              width=200, height=35)
        self.style_menu.pack(side="left", padx=(10, 0))
        self.settings_btn = ctk.CTkButton(style_row, text="\u2699 Settings", width=120, height=35,
                                           command=self._open_settings)
        self.settings_btn.pack(side="right")

        # Generate button
        self.gen_btn = ctk.CTkButton(frame, text="\U0001f680 Generate Short", height=50,
                                      font=ctk.CTkFont(size=16, weight="bold"),
                                      command=self._start)
        self.gen_btn.pack(fill="x", pady=16)

        # Progress
        self.progress = ctk.CTkProgressBar(frame)
        self.progress.pack(fill="x")
        self.progress.set(0)
        self.status = ctk.CTkLabel(frame, text="Ready — paste a YouTube link and press Generate.",
                                    font=ctk.CTkFont(size=12), wraplength=560)
        self.status.pack(pady=(4, 0), anchor="w")

        # Output area
        self.out_label = ctk.CTkLabel(frame, text="", font=ctk.CTkFont(size=12), text_color="#4CAF50")
        self.out_label.pack(anchor="w", pady=(6, 0))
        self.folder_btn = ctk.CTkButton(frame, text="\U0001f4c2 Open Output Folder",
                                         command=self._open_folder, width=180, height=30,
                                         font=ctk.CTkFont(size=12))

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _open_settings(self):
        SettingsDialog(self, self.config)

    def _start(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showerror("Error", "Please enter a YouTube URL.")
            return
        if "youtube.com/watch" not in url and "youtu.be/" not in url and "youtube.com/shorts" not in url:
            messagebox.showerror("Error", "Not a valid YouTube link.")
            return

        api_key = self.config.get('api_key', '')
        if not api_key:
            ans = messagebox.askyesno(
                "API Key",
                "No API key configured. The AI analysis step will use a fallback "
                "(middle of the video).\n\nOpen Settings to add a key.",
            )
            if not ans:
                self._open_settings()
                return

        if self._running:
            return
        self._running = True
        self._set_ui(False)
        threading.Thread(target=self._run, args=(url,), daemon=True).start()

    def _run(self, url):
        try:
            pipe = ShortsPipeline(
                api_key=self.config.get('api_key', ''),
                llm_provider=self.config.get('llm_provider', 'OpenAI'),
                llm_model=self.config.get('llm_model'),
                whisper_model=self.config.get('whisper_model', 'base'),
                progress_callback=self._progress,
            )
            out = pipe.run(url, self.style_var.get())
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
        self.style_menu.configure(state=st)
        self.settings_btn.configure(state=st)
        self.gen_btn.configure(text="Generate Short" if enabled else "Processing...",
                               state=st)

    def _open_folder(self):
        d = os.path.abspath("Output")
        if os.path.isdir(d):
            os.startfile(d)


# ======================================================================
# Entry point
# ======================================================================

if __name__ == "__main__":
    ShortsGeneratorApp().mainloop()
