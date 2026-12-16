"""Desktop GUI for refcollect (Tkinter, no extra installs).

Run with ``refcollect gui``, ``refcollect-gui``, ``python -m refcollect.gui``
or ``python run_gui.py`` from the repository root (handy in VS Code).
"""

from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .collector import Options, collect
from .sources import ALL_SOURCES

CONFIG_PATH = Path.home() / ".refcollect.json"

VIEW_LABELS = [
    ("front", "정면"),
    ("side", "측면"),
    ("back", "후면"),
    ("three-quarter", "3/4 (반측면)"),
    ("top", "위에서"),
    ("closeup", "클로즈업"),
    ("pose", "전신 포즈"),
]
ORIENTATIONS = [("any", "상관없음"), ("portrait", "세로"), ("landscape", "가로"),
                ("square", "정사각형")]


def load_config() -> dict:
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_config(cfg: dict) -> None:
    try:
        CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
        if os.name != "nt":
            CONFIG_PATH.chmod(0o600)
    except OSError:
        pass


def open_folder(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    if sys.platform.startswith("win"):
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


class App(ttk.Frame):
    def __init__(self, master: tk.Tk):
        super().__init__(master, padding=12)
        self.master = master
        self.cfg = load_config()
        self.logq: queue.Queue = queue.Queue()
        self.cancel = threading.Event()
        self.worker: threading.Thread | None = None

        master.title("참고 사진 수집기 · refcollect")
        master.minsize(760, 640)
        self.grid(sticky="nsew")
        master.columnconfigure(0, weight=1)
        master.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        self._build_search()
        self._build_options()
        self._build_sources()
        self._build_output()
        self._build_run()
        self.after(100, self._drain_log)
        master.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------- layout ----------
    def _build_search(self) -> None:
        box = ttk.LabelFrame(self, text="검색할 항목", padding=8)
        box.grid(row=0, column=0, sticky="ew")
        box.columnconfigure(1, weight=1)
        ttk.Label(box, text="검색어").grid(row=0, column=0, sticky="w")
        self.query = tk.StringVar(value=self.cfg.get("query", ""))
        e = ttk.Entry(box, textvariable=self.query)
        e.grid(row=0, column=1, sticky="ew", padx=6)
        e.bind("<Return>", lambda _e: self.start())
        e.focus_set()
        ttk.Label(box, text='예: "knight armor", "woman running", "hand pose"  (영어가 결과가 훨씬 많아요)',
                  foreground="#666").grid(row=1, column=1, sticky="w", padx=6)

        ttk.Label(box, text="시점").grid(row=2, column=0, sticky="nw", pady=(8, 0))
        vf = ttk.Frame(box)
        vf.grid(row=2, column=1, sticky="w", padx=6, pady=(8, 0))
        saved = set(self.cfg.get("views", ["front", "side", "back"]))
        self.view_vars: dict[str, tk.BooleanVar] = {}
        for i, (key, label) in enumerate(VIEW_LABELS):
            var = tk.BooleanVar(value=key in saved)
            self.view_vars[key] = var
            ttk.Checkbutton(vf, text=label, variable=var).grid(row=i // 4, column=i % 4,
                                                               sticky="w", padx=(0, 12))
        ttk.Button(vf, text="4방향(턴어라운드)", command=self._turnaround).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(4, 0))

        ttk.Label(box, text="직접 추가").grid(row=3, column=0, sticky="w", pady=(6, 0))
        self.custom_views = tk.StringVar(value=self.cfg.get("custom_views", ""))
        ttk.Entry(box, textvariable=self.custom_views).grid(row=3, column=1, sticky="ew",
                                                            padx=6, pady=(6, 0))
        ttk.Label(box, text="쉼표로 구분. 예: sitting, walking, jumping", foreground="#666").grid(
            row=4, column=1, sticky="w", padx=6)

    def _build_options(self) -> None:
        box = ttk.LabelFrame(self, text="세부 항목", padding=8)
        box.grid(row=1, column=0, sticky="ew", pady=(8, 0))

        ttk.Label(box, text="시점당 장수").grid(row=0, column=0, sticky="w")
        self.per_view = tk.IntVar(value=self.cfg.get("per_view", 10))
        ttk.Spinbox(box, from_=1, to=200, width=6, textvariable=self.per_view).grid(
            row=0, column=1, sticky="w", padx=(6, 18))

        ttk.Label(box, text="최소 가로(px)").grid(row=0, column=2, sticky="w")
        self.min_w = tk.IntVar(value=self.cfg.get("min_width", 0))
        ttk.Spinbox(box, from_=0, to=10000, increment=100, width=7, textvariable=self.min_w).grid(
            row=0, column=3, sticky="w", padx=(6, 18))

        ttk.Label(box, text="최소 세로(px)").grid(row=0, column=4, sticky="w")
        self.min_h = tk.IntVar(value=self.cfg.get("min_height", 0))
        ttk.Spinbox(box, from_=0, to=10000, increment=100, width=7, textvariable=self.min_h).grid(
            row=0, column=5, sticky="w", padx=(6, 0))

        ttk.Label(box, text="사진 방향").grid(row=1, column=0, sticky="w", pady=(6, 0))
        names = [label for _, label in ORIENTATIONS]
        cur = dict(ORIENTATIONS).get(self.cfg.get("orientation", "any"), "상관없음")
        self.orient = tk.StringVar(value=cur)
        ttk.Combobox(box, values=names, textvariable=self.orient, state="readonly",
                     width=10).grid(row=1, column=1, columnspan=2, sticky="w", padx=6, pady=(6, 0))

        self.dry = tk.BooleanVar(value=False)
        ttk.Checkbutton(box, text="받지 않고 목록만 보기", variable=self.dry).grid(
            row=1, column=3, columnspan=3, sticky="w", pady=(6, 0))

    def _build_sources(self) -> None:
        box = ttk.LabelFrame(self, text="사진 출처", padding=8)
        box.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        box.columnconfigure(2, weight=1)
        keys = self.cfg.get("api_keys", {})
        on = set(self.cfg.get("sources", list(ALL_SOURCES)))
        self.src_vars: dict[str, tk.BooleanVar] = {}
        self.key_vars: dict[str, tk.StringVar] = {}
        for i, (name, cls) in enumerate(ALL_SOURCES.items()):
            var = tk.BooleanVar(value=name in on)
            self.src_vars[name] = var
            ttk.Checkbutton(box, text=name.capitalize(), variable=var).grid(row=i, column=0,
                                                                            sticky="w")
            if cls.key_env is None:
                ttk.Label(box, text="키 필요 없음", foreground="#2a7").grid(row=i, column=1,
                                                                      sticky="w", padx=6)
                continue
            ttk.Label(box, text="API 키").grid(row=i, column=1, sticky="w", padx=6)
            kv = tk.StringVar(value=keys.get(name) or os.environ.get(cls.key_env, ""))
            self.key_vars[name] = kv
            ttk.Entry(box, textvariable=kv, show="•").grid(row=i, column=2, sticky="ew")
            link = ttk.Label(box, text="무료 발급", foreground="#06c", cursor="hand2")
            link.grid(row=i, column=3, sticky="w", padx=6)
            link.bind("<Button-1>", lambda _e, u=cls.signup_url: _open_url(u))
            if cls.note:
                ttk.Label(box, text=cls.note, foreground="#b60").grid(row=i, column=4,
                                                                     sticky="w")
        self.save_keys = tk.BooleanVar(value=self.cfg.get("save_keys", True))
        ttk.Checkbutton(box, text="API 키를 이 컴퓨터에 저장 (다음에 다시 입력 안 해도 됨)",
                        variable=self.save_keys).grid(row=len(ALL_SOURCES), column=0,
                                                      columnspan=4, sticky="w", pady=(6, 0))

    def _build_output(self) -> None:
        box = ttk.LabelFrame(self, text="저장 폴더 (내 컴퓨터)", padding=8)
        box.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        box.columnconfigure(0, weight=1)
        default = self.cfg.get("out_dir") or str(Path.home() / "Pictures" / "references")
        self.out_dir = tk.StringVar(value=default)
        ttk.Entry(box, textvariable=self.out_dir).grid(row=0, column=0, sticky="ew")
        ttk.Button(box, text="폴더 선택…", command=self._pick_dir).grid(row=0, column=1, padx=6)
        ttk.Button(box, text="폴더 열기", command=lambda: open_folder(Path(self.out_dir.get()))
                   ).grid(row=0, column=2)

    def _build_run(self) -> None:
        bar = ttk.Frame(self)
        bar.grid(row=4, column=0, sticky="ew", pady=(10, 0))
        bar.columnconfigure(2, weight=1)
        self.start_btn = ttk.Button(bar, text="▶ 수집 시작", command=self.start)
        self.start_btn.grid(row=0, column=0)
        self.stop_btn = ttk.Button(bar, text="■ 중지", command=self.stop, state="disabled")
        self.stop_btn.grid(row=0, column=1, padx=6)
        self.progress = ttk.Progressbar(bar, mode="determinate")
        self.progress.grid(row=0, column=2, sticky="ew", padx=6)
        self.status = tk.StringVar(value="준비됨")
        ttk.Label(bar, textvariable=self.status, width=28).grid(row=0, column=3, sticky="e")

        logf = ttk.Frame(self)
        logf.grid(row=5, column=0, sticky="nsew", pady=(8, 0))
        self.rowconfigure(5, weight=1)
        logf.columnconfigure(0, weight=1)
        logf.rowconfigure(0, weight=1)
        self.log = tk.Text(logf, height=12, wrap="none", state="disabled",
                           font=("Consolas", 9) if os.name == "nt" else ("Menlo", 10))
        sb = ttk.Scrollbar(logf, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        self.log.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")

    # ---------- actions ----------
    def _turnaround(self) -> None:
        for k, v in self.view_vars.items():
            v.set(k in ("front", "side", "back", "three-quarter"))

    def _pick_dir(self) -> None:
        d = filedialog.askdirectory(initialdir=self.out_dir.get() or str(Path.home()),
                                    title="사진을 저장할 폴더 선택")
        if d:
            self.out_dir.set(d)

    def _selected_views(self) -> list[str]:
        views = [k for k, v in self.view_vars.items() if v.get()]
        for c in self.custom_views.get().split(","):
            c = c.strip()
            if c and c not in views:
                views.append(c)
        return views

    def _collect_settings(self) -> dict:
        orient = {label: key for key, label in ORIENTATIONS}.get(self.orient.get(), "any")
        cfg = {
            "query": self.query.get().strip(),
            "views": [k for k, v in self.view_vars.items() if v.get()],
            "custom_views": self.custom_views.get(),
            "per_view": _int(self.per_view, 10),
            "min_width": _int(self.min_w, 0),
            "min_height": _int(self.min_h, 0),
            "orientation": orient,
            "sources": [n for n, v in self.src_vars.items() if v.get()],
            "out_dir": self.out_dir.get().strip(),
            "save_keys": self.save_keys.get(),
        }
        if self.save_keys.get():
            cfg["api_keys"] = {n: v.get().strip() for n, v in self.key_vars.items()}
        return cfg

    def start(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        cfg = self._collect_settings()
        if not cfg["query"]:
            messagebox.showwarning("검색어 필요", "검색어를 입력해 주세요.")
            return
        if not cfg["out_dir"]:
            messagebox.showwarning("폴더 필요", "저장할 폴더를 선택해 주세요.")
            return
        sources = []
        skipped = []
        for name in cfg["sources"]:
            cls = ALL_SOURCES[name]
            key = self.key_vars[name].get().strip() if name in self.key_vars else None
            src = cls(api_key=key or None)
            (sources if src.available else skipped).append(src if src.available else name)
        if not sources:
            messagebox.showwarning("출처 없음",
                                   "사용할 수 있는 출처가 없어요. Openverse나 Wikimedia를 켜거나 API 키를 넣어 주세요.")
            return
        save_config(cfg)

        views = self._selected_views()
        opt = Options(query=cfg["query"], views=views, per_view=cfg["per_view"],
                      min_width=cfg["min_width"], min_height=cfg["min_height"],
                      orientation=cfg["orientation"], out_dir=Path(cfg["out_dir"]),
                      dry_run=self.dry.get())

        self._clear_log()
        if skipped:
            self._append(f"API 키가 없어 건너뜀: {', '.join(skipped)}")
        self._append(f"검색: {opt.query} / 시점: {', '.join(views) or '전체'} / "
                     f"출처: {', '.join(s.name for s in sources)}")
        self.cancel.clear()
        self.progress.configure(maximum=max(1, len(views)), value=0)
        self.status.set("수집 중…")
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")

        def run() -> None:
            try:
                rep = collect(opt, sources, log=self.logq.put, cancel=self.cancel,
                              progress=lambda d, t: self.logq.put(("progress", d)))
                self.logq.put(("done", rep))
            except Exception as e:  # show any unexpected error in the window
                self.logq.put(("error", e))

        self.worker = threading.Thread(target=run, daemon=True)
        self.worker.start()

    def stop(self) -> None:
        self.cancel.set()
        self.status.set("중지하는 중…")

    def _drain_log(self) -> None:
        try:
            while True:
                item = self.logq.get_nowait()
                if isinstance(item, tuple):
                    kind, val = item
                    if kind == "progress":
                        self.progress.configure(value=val)
                    elif kind == "done":
                        self._finish(f"완료: {val.downloaded}장 저장, 중복 {val.duplicates}, "
                                     f"조건 미달 {val.filtered}, 실패 {val.failed}")
                    elif kind == "error":
                        self._finish(f"오류: {val}")
                        messagebox.showerror("오류", str(val))
                else:
                    self._append(item)
        except queue.Empty:
            pass
        self.after(100, self._drain_log)

    def _finish(self, msg: str) -> None:
        self._append("\n" + msg)
        self.status.set(msg.split(",")[0])
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")

    def _append(self, line: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _clear_log(self) -> None:
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def _on_close(self) -> None:
        self.cancel.set()
        try:
            save_config(self._collect_settings())
        finally:
            self.master.destroy()


def _int(var: tk.IntVar, default: int) -> int:
    try:
        return max(0, int(var.get()))
    except (tk.TclError, ValueError):
        return default


def _open_url(url: str) -> None:
    import webbrowser
    webbrowser.open(url)


def main() -> int:
    root = tk.Tk()
    try:
        ttk.Style().theme_use("vista" if os.name == "nt" else "clam")
    except tk.TclError:
        pass
    App(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
