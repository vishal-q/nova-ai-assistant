"""
NOVA Assistant — JARVIS-Style UI
==================================
Inspired by the JARVIS UI from the screenshot:
  • Pure black background
  • Large blue circular ring visualizer (center)
  • Live audio waveform bars inside the ring
  • Status text below the ring
  • Chat log (text history) — written responses
  • Clean minimal design
  • Text shown + Voice spoken simultaneously
"""

from __future__ import annotations

import math
import queue
import random
import threading
import time
import tkinter as tk
from typing import Callable, Optional

from utils.logger import get_logger

logger = get_logger(__name__)

# ── Palette — JARVIS style ────────────────────────────────────────────────────
C = {
    "bg":        "#000000",
    "ring":      "#0A84FF",
    "ring_dim":  "#0A3A6A",
    "ring_glow": "#4FC3F7",
    "listen":    "#00E676",
    "think":     "#FFD600",
    "speak":     "#AA00FF",
    "idle":      "#0A84FF",
    "text":      "#E3F2FD",
    "dim":       "#455A64",
    "user_col":  "#4FC3F7",
    "nova_col":  "#CE93D8",
    "accent":    "#0A84FF",
    "white":     "#FFFFFF",
    "bar":       "#0A84FF",
    "separator": "#1A237E",
}

STATES = {
    "idle":      {"ring": C["idle"],   "label": "Say  'Hey Nova'  or press  SPACE  to activate"},
    "listening": {"ring": C["listen"], "label": "🎙   Listening  —  speak your command …"},
    "thinking":  {"ring": C["think"],  "label": "🧠   Processing  your  request …"},
    "speaking":  {"ring": C["speak"],  "label": "🔊   Speaking  —  NOVA is responding …"},
    "booting":   {"ring": C["accent"], "label": "⚙    Initialising  NOVA  systems …"},
}


# ─────────────────────────────────────────────────────────────────────────────
# Circular Visualizer Canvas
# ─────────────────────────────────────────────────────────────────────────────

class JARVISRing(tk.Canvas):
    """
    JARVIS-style circular visualizer:
      • Outer glowing ring
      • Inner rotating arc segments
      • Waveform bars around the ring
      • Pulsing center orb
    """

    SIZE = 220

    def __init__(self, parent, **kw):
        super().__init__(
            parent,
            width=self.SIZE, height=self.SIZE,
            bg=C["bg"], highlightthickness=0, **kw
        )
        self.cx = self.cy = self.SIZE // 2
        self.R_outer = 95
        self.R_inner = 72
        self.R_orb   = 44

        self._state  = "booting"
        self._color  = C["accent"]
        self._target = C["accent"]
        self._tick   = 0
        self._alive  = True

        # Simulated waveform data
        self._bars   = [random.uniform(0.1, 0.4) for _ in range(36)]
        self._after_id = None
        self._animate()

    def set_state(self, state: str) -> None:
        self._state  = state
        self._target = STATES.get(state, STATES["idle"])["ring"]
        if state == "listening":
            self._bars = [random.uniform(0.3, 0.95) for _ in range(36)]
        elif state == "speaking":
            self._bars = [random.uniform(0.4, 1.0) for _ in range(36)]
        elif state == "idle":
            self._bars = [random.uniform(0.05, 0.3) for _ in range(36)]

    def kill(self) -> None:
        self._alive = False
        if self._after_id:
            try: self.after_cancel(self._after_id)
            except Exception: pass

    # ── animation ─────────────────────────────────────────────────────────
    def _animate(self) -> None:
        if not self._alive:
            return
        try:
            self._tick += 1
            t = self._tick * 0.04
            self._color = _lerp(self._color, self._target, 0.07)
            self._update_bars(t)
            self.delete("all")
            self._draw(t)
        except tk.TclError:
            return
        self._after_id = self.after(28, self._animate)

    def _update_bars(self, t: float) -> None:
        """Animate waveform bars based on state."""
        if self._state == "listening":
            for i in range(len(self._bars)):
                target = 0.3 + 0.65 * abs(math.sin(t * 6 + i * 0.4))
                self._bars[i] += (target - self._bars[i]) * 0.25
        elif self._state == "speaking":
            for i in range(len(self._bars)):
                target = 0.35 + 0.6 * abs(math.sin(t * 7 + i * 0.35))
                self._bars[i] += (target - self._bars[i]) * 0.20
        elif self._state == "thinking":
            for i in range(len(self._bars)):
                target = 0.15 + 0.3 * abs(math.sin(t * 3 + i * 0.5))
                self._bars[i] += (target - self._bars[i]) * 0.12
        else:  # idle / booting
            for i in range(len(self._bars)):
                target = 0.05 + 0.15 * abs(math.sin(t * 1.5 + i * 0.6))
                self._bars[i] += (target - self._bars[i]) * 0.08

    def _draw(self, t: float) -> None:
        c   = self._color
        dim = _blend(C["bg"], c, 0.25)

        # ── 1. Outer glow ring ────────────────────────────────────────────
        for i in range(4, 0, -1):
            r = self.R_outer + i * 5
            alpha = 0.06 * i
            gc = _blend(C["bg"], c, alpha)
            self.create_oval(
                self.cx-r, self.cy-r, self.cx+r, self.cy+r,
                fill="", outline=gc, width=2
            )

        # ── 2. Main outer ring ────────────────────────────────────────────
        self.create_oval(
            self.cx - self.R_outer, self.cy - self.R_outer,
            self.cx + self.R_outer, self.cy + self.R_outer,
            fill="", outline=c, width=2
        )

        # ── 3. Waveform bars (inside outer ring, pointing inward) ─────────
        n = len(self._bars)
        for i, amp in enumerate(self._bars):
            angle = 2 * math.pi * i / n - math.pi / 2
            bar_len = int(amp * 22)
            # bars sit just inside the outer ring
            r_start = self.R_outer - 2
            r_end   = r_start - bar_len
            x1 = self.cx + r_start * math.cos(angle)
            y1 = self.cy + r_start * math.sin(angle)
            x2 = self.cx + r_end   * math.cos(angle)
            y2 = self.cy + r_end   * math.sin(angle)
            # Colour intensity
            bar_c = _blend(dim, c, min(1.0, amp * 1.2))
            self.create_line(x1, y1, x2, y2, fill=bar_c, width=2, capstyle=tk.ROUND)

        # ── 4. Inner ring ─────────────────────────────────────────────────
        self.create_oval(
            self.cx - self.R_inner, self.cy - self.R_inner,
            self.cx + self.R_inner, self.cy + self.R_inner,
            fill="", outline=dim, width=1
        )

        # ── 5. Rotating arc (thinking / booting) ─────────────────────────
        if self._state in ("thinking", "booting"):
            a = (t * 140) % 360
            self.create_arc(
                self.cx - self.R_inner, self.cy - self.R_inner,
                self.cx + self.R_inner, self.cy + self.R_inner,
                start=a, extent=110,
                style=tk.ARC, outline=c, width=3
            )
            self.create_arc(
                self.cx - self.R_inner, self.cy - self.R_inner,
                self.cx + self.R_inner, self.cy + self.R_inner,
                start=a + 180, extent=70,
                style=tk.ARC, outline=_blend(C["bg"], c, 0.5), width=2
            )

        # ── 6. Ripple rings (speaking) ────────────────────────────────────
        if self._state == "speaking":
            for i in range(3):
                ph = (t * 1.6 + i * 0.55) % 1.6
                r = int(self.R_inner * (1 + ph * 0.55))
                alpha = max(0, (1 - ph / 1.6) * 0.5)
                rc = _blend(C["bg"], c, alpha)
                self.create_oval(
                    self.cx-r, self.cy-r, self.cx+r, self.cy+r,
                    fill="", outline=rc, width=1
                )

        # ── 7. Center orb ─────────────────────────────────────────────────
        pulse = 1.0 + 0.10 * math.sin(t * 3.5)
        ro = int(self.R_orb * pulse)
        # Orb glow
        for i in range(3, 0, -1):
            rg = ro + i * 6
            gc = _blend(C["bg"], c, 0.08 * i)
            self.create_oval(
                self.cx-rg, self.cy-rg, self.cx+rg, self.cy+rg,
                fill=gc, outline=""
            )
        # Orb body
        self.create_oval(
            self.cx-ro, self.cy-ro, self.cx+ro, self.cy+ro,
            fill=_blend(C["bg"], c, 0.35), outline=c, width=2
        )
        # Orb highlight
        hr = max(3, ro // 4)
        self.create_oval(
            self.cx - ro//3 - hr, self.cy - ro//3 - hr,
            self.cx - ro//3 + hr, self.cy - ro//3 + hr,
            fill=_lighten(c, 0.7), outline=""
        )

        # ── 8. NOVA label inside orb ──────────────────────────────────────
        self.create_text(
            self.cx, self.cy + 2,
            text="NOVA",
            fill=_lighten(c, 0.6),
            font=("Consolas", 10, "bold")
        )


# ─────────────────────────────────────────────────────────────────────────────
# Main Window
# ─────────────────────────────────────────────────────────────────────────────

class NOVAWindow:
    """
    JARVIS-inspired NOVA window.
    Black background, blue ring visualizer, chat log, mic button.
    """

    W, H = 420, 680

    def __init__(
        self,
        on_manual_trigger: Optional[Callable[[], None]] = None,
        on_close:          Optional[Callable[[], None]] = None,
    ):
        self.on_manual_trigger = on_manual_trigger
        self.on_close          = on_close

        self._q_state      : queue.Queue = queue.Queue()
        self._q_msg        : queue.Queue = queue.Queue()
        self._q_transcript : queue.Queue = queue.Queue()
        self._q_status     : queue.Queue = queue.Queue()

        self._root   : Optional[tk.Tk]       = None
        self._ring   : Optional[JARVISRing]  = None
        self._chat   : Optional[tk.Text]     = None
        self._status_var     = None
        self._transcript_var = None
        self._mic_btn: Optional[tk.Button]   = None

        self._drag_x = self._drag_y = 0

    # ── thread-safe API ───────────────────────────────────────────────────

    def set_state(self, state: str) -> None:
        self._q_state.put(state)

    def add_message(self, role: str, text: str) -> None:
        self._q_msg.put((role, text))

    def set_transcript(self, text: str) -> None:
        self._q_transcript.put(text)

    def set_status(self, text: str) -> None:
        self._q_status.put(text)

    # ── launch ────────────────────────────────────────────────────────────

    def run(self) -> None:
        self._root = tk.Tk()
        self._status_var     = tk.StringVar(value=STATES["booting"]["label"])
        self._transcript_var = tk.StringVar(value="")
        self._build()
        self._poll()
        self._root.mainloop()

    def run_threaded(self) -> threading.Thread:
        t = threading.Thread(target=self.run, daemon=True, name="NOVA-UI")
        t.start()
        return t

    def destroy(self) -> None:
        if self._root:
            try: self._root.after(0, self._root.destroy)
            except Exception: pass

    # ── build ─────────────────────────────────────────────────────────────

    def _build(self) -> None:
        r = self._root
        r.title("NOVA")
        r.configure(bg=C["bg"])
        r.overrideredirect(True)
        r.attributes("-topmost", True)
        r.attributes("-alpha", 0.96)

        sw, sh = r.winfo_screenwidth(), r.winfo_screenheight()
        x = sw - self.W - 20
        y = sh - self.H - 55
        r.geometry(f"{self.W}x{self.H}+{x}+{y}")

        # Drag
        r.bind("<Button-1>",  self._drag_start)
        r.bind("<B1-Motion>", self._drag_move)
        r.bind("<space>",     lambda e: self._trigger())
        r.bind("<Return>",    lambda e: self._trigger())
        r.focus_force()

        self._build_topbar()
        self._build_visualizer()
        self._build_status()
        self._build_chat()
        self._build_bottom()

    def _build_topbar(self) -> None:
        bar = tk.Frame(self._root, bg="#050510", height=40)
        bar.pack(fill=tk.X)
        bar.pack_propagate(False)

        # Left: logo
        tk.Label(
            bar, text="◈  N O V A   A . I .",
            bg="#050510", fg=C["accent"],
            font=("Consolas", 11, "bold")
        ).pack(side=tk.LEFT, padx=14, pady=8)

        # Right: close / minimise
        for sym, cmd, hover in [
            ("✕", self._close, "#FF4444"),
            ("—", lambda: self._root.iconify(), C["dim"])
        ]:
            lb = tk.Label(bar, text=sym, bg="#050510", fg=C["dim"],
                          font=("Segoe UI", 12), cursor="hand2", padx=10)
            lb.pack(side=tk.RIGHT, pady=4)
            lb.bind("<Button-1>", lambda e, c=cmd: c())
            lb.bind("<Enter>",    lambda e, l=lb, h=hover: l.config(fg=h))
            lb.bind("<Leave>",    lambda e, l=lb: l.config(fg=C["dim"]))

        # Separator line (blue)
        tk.Frame(self._root, bg=C["ring_dim"], height=1).pack(fill=tk.X)

    def _build_visualizer(self) -> None:
        frame = tk.Frame(self._root, bg=C["bg"])
        frame.pack(pady=(18, 0))

        self._ring = JARVISRing(frame)
        self._ring.pack()

    def _build_status(self) -> None:
        # State label
        tk.Label(
            self._root,
            textvariable=self._status_var,
            bg=C["bg"], fg=C["accent"],
            font=("Consolas", 9),
            wraplength=380
        ).pack(pady=(10, 0))

        # Live transcript (green)
        tk.Label(
            self._root,
            textvariable=self._transcript_var,
            bg=C["bg"], fg=C["listen"],
            font=("Consolas", 9, "italic"),
            wraplength=380
        ).pack(pady=(2, 8))

        # Separator
        tk.Frame(self._root, bg=C["ring_dim"], height=1).pack(fill=tk.X, padx=16)

    def _build_chat(self) -> None:
        """Scrollable chat log — shows both user and NOVA text."""
        frame = tk.Frame(self._root, bg=C["bg"])
        frame.pack(fill=tk.BOTH, expand=True, padx=14, pady=6)

        sb = tk.Scrollbar(frame, bg=C["bg"], troughcolor="#050510")
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        self._chat = tk.Text(
            frame,
            bg=C["bg"], fg=C["text"],
            font=("Consolas", 9),
            wrap=tk.WORD,
            state=tk.DISABLED,
            relief=tk.FLAT, bd=0,
            yscrollcommand=sb.set,
            padx=8, pady=4,
            insertbackground=C["text"],
            selectbackground=C["ring_dim"],
            cursor="arrow",
        )
        self._chat.pack(fill=tk.BOTH, expand=True)
        sb.config(command=self._chat.yview)

        # Text tags
        self._chat.tag_config(
            "user_tag",
            foreground=C["user_col"],
            font=("Consolas", 9, "bold")
        )
        self._chat.tag_config(
            "nova_tag",
            foreground=C["nova_col"],
            font=("Consolas", 9, "bold")
        )
        self._chat.tag_config(
            "msg_tag",
            foreground=C["text"],
            font=("Consolas", 9),
            lmargin1=12, lmargin2=12
        )
        self._chat.tag_config(
            "time_tag",
            foreground=C["dim"],
            font=("Consolas", 7)
        )
        self._chat.tag_config(
            "sep_tag",
            foreground=C["ring_dim"],
            font=("Consolas", 6)
        )

        # Separator
        tk.Frame(self._root, bg=C["ring_dim"], height=1).pack(fill=tk.X, padx=16)

    def _build_bottom(self) -> None:
        bottom = tk.Frame(self._root, bg=C["bg"], pady=10)
        bottom.pack(fill=tk.X, padx=14)

        self._mic_btn = tk.Button(
            bottom,
            text="⬤   TAP  TO  SPEAK   [ SPACE ]",
            bg=C["accent"],
            fg=C["white"],
            font=("Consolas", 11, "bold"),
            relief=tk.FLAT, bd=0,
            pady=13,
            cursor="hand2",
            command=self._trigger,
            activebackground=C["listen"],
            activeforeground=C["white"],
        )
        self._mic_btn.pack(fill=tk.X)

        tk.Label(
            bottom,
            text='Or say  "Hey Jarvis"  to activate  •  Press SPACE anytime',
            bg=C["bg"], fg=C["dim"],
            font=("Consolas", 7),
        ).pack(pady=(5, 0))

    # ── polling ───────────────────────────────────────────────────────────

    def _poll(self) -> None:
        try:
            while not self._q_state.empty():
                self._apply_state(self._q_state.get_nowait())

            while not self._q_msg.empty():
                role, text = self._q_msg.get_nowait()
                self._append_chat(role, text)

            while not self._q_transcript.empty():
                t = self._q_transcript.get_nowait()
                self._transcript_var.set(f'▶  "{t}"' if t else "")

            while not self._q_status.empty():
                self._status_var.set(self._q_status.get_nowait())

        except Exception:
            pass

        if self._root:
            try: self._root.after(40, self._poll)
            except Exception: pass

    def _apply_state(self, state: str) -> None:
        info = STATES.get(state, STATES["idle"])
        if self._ring:
            self._ring.set_state(state)
        self._status_var.set(info["label"])

        # Button colour
        btn_colors = {
            "idle":      C["accent"],
            "listening": C["listen"],
            "thinking":  C["think"],
            "speaking":  C["speak"],
            "booting":   C["dim"],
        }
        if self._mic_btn:
            self._mic_btn.config(bg=btn_colors.get(state, C["accent"]))

    def _append_chat(self, role: str, text: str) -> None:
        if not self._chat:
            return
        self._chat.config(state=tk.NORMAL)
        ts = time.strftime("%H:%M:%S")

        if role == "user":
            self._chat.insert(tk.END, f"\n[ {ts} ]  ", "time_tag")
            self._chat.insert(tk.END, "YOU  ▶\n", "user_tag")
        else:
            self._chat.insert(tk.END, f"\n[ {ts} ]  ", "time_tag")
            self._chat.insert(tk.END, "NOVA ▶\n", "nova_tag")

        self._chat.insert(tk.END, f"  {text}\n", "msg_tag")
        self._chat.insert(tk.END, "  " + "─"*40 + "\n", "sep_tag")

        self._chat.config(state=tk.DISABLED)
        self._chat.see(tk.END)

    # ── events ────────────────────────────────────────────────────────────

    def _trigger(self) -> None:
        if self.on_manual_trigger:
            threading.Thread(target=self.on_manual_trigger, daemon=True).start()

    def _close(self) -> None:
        if self._ring:
            self._ring.kill()
        if self.on_close:
            self.on_close()
        if self._root:
            try: self._root.destroy()
            except Exception: pass

    def _drag_start(self, e) -> None:
        self._drag_x, self._drag_y = e.x, e.y

    def _drag_move(self, e) -> None:
        if self._root:
            x = self._root.winfo_x() + e.x - self._drag_x
            y = self._root.winfo_y() + e.y - self._drag_y
            self._root.geometry(f"+{x}+{y}")


# ── colour helpers ────────────────────────────────────────────────────────────

def _parse(h: str):
    return tuple(int(h[i:i+2], 16) for i in (1, 3, 5))

def _clamp(v): return max(0, min(255, int(v)))

def _blend(bg: str, fg: str, r: float) -> str:
    b, f = _parse(bg), _parse(fg)
    return "#{:02x}{:02x}{:02x}".format(*(_clamp(b[i]+(f[i]-b[i])*r) for i in range(3)))

def _lighten(c: str, a: float) -> str:
    v = _parse(c)
    return "#{:02x}{:02x}{:02x}".format(*(_clamp(v[i]+(255-v[i])*a) for i in range(3)))

def _lerp(a: str, b: str, t: float) -> str:
    return _blend(a, b, t)
