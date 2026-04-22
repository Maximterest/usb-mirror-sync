from __future__ import annotations

import sys
import tkinter as tk
from tkinter import messagebox
from typing import Callable, Optional

from .config_loader import AppConfig, load_config
from .device_watcher import DeviceWatcher
from .sync_runner import SyncSession

SB_BG = "#1A1A1A"
SB_BORDER = "#2D2D2D"

BG = "#212121"
BG_CARD = "#272727"
BG_HOVER = "#303030"
ACCENT = "#3D8C7A"
ACCENT_DIM = "#2E6B5E"
ACCENT_GLOW = "#4AA090"

FG = "#D4D4D4"
FG_DIM = "#7A7A7A"
FG_MUTED = "#484848"

BORDER = "#303030"
LOG_BG = "#181818"
LOG_FG = "#5DBD8A"

FONT = ("Segoe UI", 10)
FONT_SM = ("Segoe UI", 9)
FONT_XS = ("Segoe UI", 8)
FONT_BOLD = ("Segoe UI", 10, "bold")
FONT_HEAD = ("Segoe UI", 13, "bold")
FONT_MONO = ("Consolas", 9)
FONT_LABEL = ("Segoe UI", 8)

PAD = 12
R = 6


def _rounded_rect(canvas, x1, y1, x2, y2, r, **kw):
    canvas.create_arc(x1, y1, x1 + 2 * r, y1 + 2 * r, start=90, extent=90, **kw)
    canvas.create_arc(x2 - 2 * r, y1, x2, y1 + 2 * r, start=0, extent=90, **kw)
    canvas.create_arc(x1, y2 - 2 * r, x1 + 2 * r, y2, start=180, extent=90, **kw)
    canvas.create_arc(x2 - 2 * r, y2 - 2 * r, x2, y2, start=270, extent=90, **kw)
    canvas.create_rectangle(x1 + r, y1, x2 - r, y2, **kw)
    canvas.create_rectangle(x1, y1 + r, x2, y2 - r, **kw)


def _divider(parent):
    tk.Frame(parent, bg=BORDER, height=1).pack(fill="x", pady=8)


class RoundedButton(tk.Canvas):
    def __init__(
        self,
        parent,
        text,
        command,
        bg=ACCENT,
        fg="#FFFFFF",
        hover_bg=None,
        font=FONT,
        padx=14,
        pady=7,
        radius=R,
        **kw,
    ):
        super().__init__(parent, highlightthickness=0, bd=0, bg=parent.cget("bg"), **kw)
        self._text = text
        self._command = command
        self._bg = bg
        self._fg = fg
        self._hover = hover_bg or self._darken(bg)
        self._font = font
        self._padx = padx
        self._pady = pady
        self._radius = radius
        self._current_bg = bg

        self.bind("<Configure>", self._draw)
        self.bind("<Button-1>", lambda _: command())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

        tmp = tk.Label(font=font)
        w = tmp.tk.call("font", "measure", font, text) + padx * 2
        h = tmp.tk.call("font", "metrics", font, "-linespace") + pady * 2
        self.configure(width=w, height=h)

    def _darken(self, hex_color):
        h = hex_color.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return "#{:02x}{:02x}{:02x}".format(
            max(0, r - 20), max(0, g - 20), max(0, b - 20)
        )

    def _draw(self, _=None):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4:
            return
        _rounded_rect(
            self,
            1,
            1,
            w - 1,
            h - 1,
            self._radius,
            fill=self._current_bg,
            outline=self._current_bg,
        )
        self.create_text(
            w // 2, h // 2, text=self._text, fill=self._fg, font=self._font
        )

    def _on_enter(self, _):
        self._current_bg = self._hover
        self._draw()

    def _on_leave(self, _):
        self._current_bg = self._bg
        self._draw()

    def set_text(self, text: str):
        self._text = text
        self._draw()

    def set_state(self, enabled: bool):
        if enabled:
            self._bg = self._original_bg if hasattr(self, "_original_bg") else ACCENT
            self._current_bg = self._bg
        else:
            self._original_bg = self._bg
            self._bg = FG_MUTED
            self._current_bg = FG_MUTED
        self._draw()
        self._command_enabled = enabled

    def _safe_command(self):
        if getattr(self, "_command_enabled", True):
            self._command()


class LogStrip:
    def __init__(self, parent):
        outer = tk.Frame(parent, bg=LOG_BG, height=180)
        outer.pack(fill="x", side="bottom")
        outer.pack_propagate(False)

        hdr = tk.Frame(outer, bg=LOG_BG)
        hdr.pack(fill="x", padx=PAD, pady=(5, 0))
        tk.Label(hdr, text="Output", bg=LOG_BG, fg=FG_DIM, font=FONT_XS).pack(
            side="left"
        )
        clear_lbl = tk.Label(hdr, text="Clear", bg=LOG_BG, fg=FG_MUTED, font=FONT_XS)
        clear_lbl.pack(side="right")
        clear_lbl.bind("<Button-1>", lambda _: self.clear())
        clear_lbl.bind("<Enter>", lambda _: clear_lbl.configure(fg=FG_DIM))
        clear_lbl.bind("<Leave>", lambda _: clear_lbl.configure(fg=FG_MUTED))

        self.text = tk.Text(
            outer,
            height=5,
            bg=LOG_BG,
            fg=LOG_FG,
            font=FONT_MONO,
            relief="flat",
            bd=0,
            state="disabled",
            wrap="word",
            selectbackground=BG_HOVER,
        )
        self.text.pack(fill="both", expand=True, padx=PAD, pady=(2, 6))

    def write(self, msg: str):
        self.text.configure(state="normal")
        self.text.insert("end", msg)
        self.text.see("end")
        self.text.configure(state="disabled")

    def clear(self):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")

    def flush(self):
        pass


class ModeSelector(tk.Frame):
    MODES = [
        ("mirror", "MIRROR", "Exact copy"),
        ("compressed", "COMPRESSED", "Compressed archive"),
    ]

    BTN_H = 44

    def __init__(self, parent, initial_mode: str = "mirror", **kw):
        super().__init__(parent, bg=BG, **kw)
        self._mode = tk.StringVar(value=initial_mode)
        self._canvases: dict[str, tk.Canvas] = {}
        self._desc_var = tk.StringVar()
        self._build()
        self._highlight()

    def _build(self):
        btn_row = tk.Frame(self, bg=BG)
        btn_row.pack(fill="x")

        btn_row.grid_columnconfigure(0, weight=1, uniform="buttons")
        btn_row.grid_columnconfigure(1, weight=1, uniform="buttons")

        for i, (mode, label, desc) in enumerate(self.MODES):
            cv = tk.Canvas(
                btn_row,
                height=self.BTN_H,
                highlightthickness=0,
                bd=0,
                bg=BG,
            )
            cv.grid(
                row=0,
                column=i,
                sticky="nsew",
                padx=(0, 6) if i == 0 else (0, 0),
            )
            self._canvases[mode] = cv

            cv.bind("<Configure>", lambda _, m=mode: self._draw_btn(m))
            cv.bind("<Button-1>", lambda _, m=mode: self._select(m))
            cv.bind("<Enter>", lambda _, m=mode: self._on_enter(m))
            cv.bind("<Leave>", lambda _, m=mode: self._draw_btn(m))

        self._desc_lbl = tk.Label(
            self,
            textvariable=self._desc_var,
            bg=BG,
            fg=FG_DIM,
            font=FONT_XS,
            anchor="w",
        )
        self._desc_lbl.pack(anchor="w", pady=(4, 0))

    def _draw_btn(self, mode: str):
        cv = self._canvases[mode]
        cv.delete("all")
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 8 or h < 8:
            return

        active = self._mode.get() == mode
        bg_col = ACCENT_DIM if active else BG_CARD
        border_col = ACCENT if active else BORDER
        fg_col = "#FFFFFF" if active else FG_DIM

        _rounded_rect(cv, 1, 1, w - 1, h - 1, R, fill=bg_col, outline=bg_col)
        _rounded_rect(cv, 1, 1, w - 1, h - 1, R, fill="", outline=border_col)

        label = next(lbl for m, lbl, _ in self.MODES if m == mode)
        cv.create_text(
            w // 2,
            h // 2,
            text=label,
            fill=fg_col,
            font=FONT_BOLD,
        )

    def _on_enter(self, mode: str):
        cv = self._canvases[mode]
        cv.delete("all")
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 8 or h < 8:
            return
        active = self._mode.get() == mode
        bg_col = ACCENT if active else BG_HOVER
        border_col = ACCENT_GLOW if active else BORDER
        fg_col = "#FFFFFF" if active else FG
        _rounded_rect(cv, 1, 1, w - 1, h - 1, R, fill=bg_col, outline=bg_col)
        _rounded_rect(cv, 1, 1, w - 1, h - 1, R, fill="", outline=border_col)
        label = next(lbl for m, lbl, _ in self.MODES if m == mode)
        cv.create_text(w // 2, h // 2, text=label, fill=fg_col, font=FONT_BOLD)

    def _select(self, mode: str):
        self._mode.set(mode)
        self._highlight()

    def _highlight(self):
        active = self._mode.get()
        for mode in self._canvases:
            self._draw_btn(mode)
        desc = next(d for m, _, d in self.MODES if m == active)
        self._desc_var.set(desc)

    def get(self) -> str:
        return self._mode.get()

    def set(self, mode: str):
        self._mode.set(mode)
        self._highlight()


class SyncDialog(tk.Toplevel):
    def __init__(
        self,
        parent,
        drive_letter: str,
        uuid: str,
        label: str,
        mode: str,
        on_start: Callable[[str, str, str], None],
        config_paths: list[str],
    ):
        super().__init__(parent)
        self.title("USB Mirror Sync")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.geometry("520x560")
        self.attributes("-topmost", True)

        self._drive = drive_letter
        self._uuid = uuid
        self._label = label
        self._on_start = on_start
        self._session = None
        self._syncing = False

        self._build(mode, config_paths)

        sys.stdout = self._log

        self.update_idletasks()
        x = (self.winfo_screenwidth() - self.winfo_width()) // 2
        y = (self.winfo_screenheight() - self.winfo_height()) // 2
        self.geometry(f"+{x}+{y}")

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build(self, mode: str, config_paths: list[str]):
        title_bar = tk.Frame(self, bg=SB_BG)
        title_bar.pack(fill="x")
        tk.Label(
            title_bar,
            text="USB MIRROR SYNC",
            bg=SB_BG,
            fg=FG,
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", padx=PAD, pady=10)
        _divider_frame = tk.Frame(self, bg=BORDER, height=1)
        _divider_frame.pack(fill="x")

        content = tk.Frame(self, bg=BG)
        content.pack(fill="both", expand=True)

        info_card = tk.Frame(
            content, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER
        )
        info_card.pack(fill="x", padx=PAD, pady=(PAD, 0))

        tk.Label(
            info_card, text="DETECTED DEVICE", bg=BG_CARD, fg=ACCENT, font=FONT_BOLD
        ).pack(anchor="w", padx=8, pady=(6, 2))

        row = tk.Frame(info_card, bg=BG_CARD)
        row.pack(fill="x", padx=8, pady=(0, 6))

        rows = tk.Frame(info_card, bg=BG_CARD)
        rows.pack(fill="x", padx=8, pady=(0, 8))
        for lbl, val in [
            ("Drive", self._drive),
            ("Label", self._label),
            ("UUID", self._uuid),
        ]:
            r = tk.Frame(rows, bg=BG_CARD)
            r.pack(fill="x", pady=1)
            tk.Label(
                r,
                text=f"{lbl}:",
                bg=BG_CARD,
                fg=FG_DIM,
                font=FONT_SM,
                width=9,
                anchor="w",
            ).pack(side="left")
            tk.Label(r, text=val, bg=BG_CARD, fg=FG, font=FONT_MONO, anchor="w").pack(
                side="left"
            )

        _divider(content)
        tk.Label(
            content, text="SOURCE FOLDERS", bg=BG, fg=FG_DIM, font=FONT_LABEL
        ).pack(anchor="w", padx=PAD)
        paths_card = tk.Frame(
            content, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER
        )
        paths_card.pack(fill="x", padx=PAD, pady=(4, 0))
        for p in config_paths:
            tk.Label(
                paths_card, text=f"  {p}", bg=BG_CARD, fg=FG, font=FONT_MONO, anchor="w"
            ).pack(anchor="w", padx=4, pady=2)

        _divider(content)
        tk.Label(content, text="SYNC MODE", bg=BG, fg=FG_DIM, font=FONT_LABEL).pack(
            anchor="w", padx=PAD
        )
        self._mode_sel = ModeSelector(content, initial_mode=mode)
        self._mode_sel.pack(fill="x", padx=PAD, pady=(4, 0))

        _divider(content)
        btn_row = tk.Frame(content, bg=BG)
        btn_row.pack(fill="x", padx=PAD, pady=(0, PAD))

        self._start_btn = RoundedButton(
            btn_row,
            text="▶  START SYNC",
            command=self._start,
            bg=ACCENT,
            hover_bg=ACCENT_DIM,
            font=FONT_BOLD,
            padx=20,
            pady=9,
        )
        self._start_btn.pack(side="left", padx=(0, 8))

        self._cancel_btn = RoundedButton(
            btn_row,
            text="✕  CANCEL",
            command=self._cancel,
            bg=BG_CARD,
            hover_bg=BG_HOVER,
            fg=FG_DIM,
            font=FONT,
            padx=14,
            pady=9,
        )
        self._cancel_btn.pack(side="left")

        self._status_var = tk.StringVar(value="")
        tk.Label(
            content, textvariable=self._status_var, bg=BG, fg=FG_DIM, font=FONT_SM
        ).pack(anchor="w", padx=PAD)

        self._log = LogStrip(self)

    def _start(self):
        if self._syncing:
            return
        self._syncing = True
        mode = self._mode_sel.get()
        self._status_var.set(f"⏳ Syncing in {mode.upper()} mode…")
        self._start_btn.set_text("⏳ Syncing…")
        self._cancel_btn.set_text("⏹  ABORT")
        self._on_start(self._drive, self._uuid, mode)

    def _cancel(self):
        if self._syncing and self._session:
            self._session.abort()
            self._status_var.set("⚠️  Abort requested…")
        else:
            self._close()

    def _on_close(self):
        if self._syncing:
            if messagebox.askyesno(
                "Sync in progress", "A sync is running. Abort and close?", parent=self
            ):
                if self._session:
                    self._session.abort()
                self._close()
        else:
            self._close()

    def _close(self):
        sys.stdout = sys.__stdout__
        self.destroy()

    def on_sync_done(self, success: bool):
        self.after(0, self._update_done, success)

    def _update_done(self, success: bool):
        self._syncing = False
        if success:
            self._status_var.set("✅  Sync complete!")
            self._start_btn.set_text("▶  START SYNC")
            self._cancel_btn.set_text("✕  CLOSE")
        else:
            self._status_var.set("❌  Sync failed or aborted.")
            self._start_btn.set_text("▶  RETRY")
            self._cancel_btn.set_text("✕  CLOSE")

    def bind_session(self, session):
        self._session = session


class App:
    def __init__(self, config):
        self._config: AppConfig = config

        self._root = tk.Tk()
        self._root.withdraw()
        self._root.title("USB Mirror Sync — background")
        self._root.configure(bg=BG)

        self._root.protocol("WM_DELETE_WINDOW", self._quit)

        self._active_dialog: Optional[SyncDialog] = None

    def run(self):
        self._watcher = DeviceWatcher(callback=self._on_device_detected)
        self._watcher.start()

        print("USB Mirror Sync running — waiting for devices…")
        self._root.mainloop()

    def _quit(self):
        if self._watcher:
            self._watcher.stop()
        self._root.quit()

    def _on_device_detected(self, drive_letter: str, uuid: str, label: str):
        self._root.after(0, self._show_dialog, drive_letter, uuid, label)

    def _show_dialog(self, drive_letter: str, uuid: str, label: str):
        sys.__stdout__.flush()

        dev_cfg = self._config.devices.get(uuid)
        if dev_cfg is None:
            sys.__stdout__.write(
                "  → UUID not found in config.yaml — ignoring device.\n"
            )
            sys.__stdout__.flush()
            return

        mode = dev_cfg.mode if dev_cfg else "mirror"

        dialog = SyncDialog(
            parent=self._root,
            drive_letter=drive_letter,
            uuid=uuid,
            label=label,
            mode=mode,
            on_start=self._start_sync,
            config_paths=self._config.sync_paths,
        )
        self._active_dialog = dialog

    def _start_sync(self, drive_letter: str, uuid: str, mode: str):
        dialog = self._active_dialog

        def on_done(success: bool):
            if dialog:
                dialog.on_sync_done(success)

        session = SyncSession(
            usb_root=drive_letter,
            uuid=uuid,
            mode=mode,
            config=self._config,
            on_done=on_done,
        )
        if dialog:
            dialog.bind_session(session)
        session.start()


def launch(config=None):
    if config is None:
        config = load_config()
    App(config).run()
