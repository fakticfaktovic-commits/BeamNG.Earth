#!/usr/bin/env python3
"""Experimental desktop front end for BeamNG.Earth (Windows and other Tk platforms).

Run with: python desktop_launcher.py
The existing launcher remains responsible for game discovery, server lifecycle and starting BeamNG.drive.
"""
from __future__ import annotations

import json
import math
import os
import signal
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox, ttk

ROOT = os.path.dirname(os.path.abspath(__file__))
ZOOM = 10
TILE = 256


def world_pixel(lat: float, lon: float, zoom: int) -> tuple[float, float]:
    lat = max(-85.05112878, min(85.05112878, lat))
    scale = TILE * (2 ** zoom)
    x = (lon + 180.0) / 360.0 * scale
    sin_lat = math.sin(math.radians(lat))
    y = (0.5 - math.log((1 + sin_lat) / (1 - sin_lat)) / (4 * math.pi)) * scale
    return x, y


def geo_pixel(x: float, y: float, zoom: int) -> tuple[float, float]:
    scale = TILE * (2 ** zoom)
    lon = x / scale * 360.0 - 180.0
    n = math.pi - 2.0 * math.pi * y / scale
    lat = math.degrees(math.atan(math.sinh(n)))
    return lat, lon


class RegionLauncher:
    """Map canvas with draggable rectangular region selection and a Play action."""

    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("BeamNG.Earth")
        root.geometry("1050x720")
        root.minsize(760, 520)
        self.center_lat, self.center_lon = 54.6872, 25.2797
        self.zoom = ZOOM
        self.origin = world_pixel(self.center_lat, self.center_lon, self.zoom)
        self.drag_start = None
        self.selection = None
        self.status = tk.StringVar(value="Drag on the map to select an area.")
        self.region = None
        self.download_proc = None
        self.region_file = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "BeamNG.Earth", "desktop-region.json")
        self.bounds = tk.StringVar(value="No region selected")
        self._images = []
        self._build()
        self.root.after(150, self._draw_map)

    def _build(self):
        top = ttk.Frame(self.root, padding=(12, 10))
        top.pack(fill="x")
        ttk.Label(top, text="BeamNG.Earth", font=("Segoe UI", 18, "bold")).pack(side="left")
        ttk.Label(top, text="Select a region to prepare for offline driving", font=("Segoe UI", 10)).pack(side="left", padx=18)
        body = ttk.Frame(self.root)
        body.pack(fill="both", expand=True, padx=12)
        self.canvas = tk.Canvas(body, background="#dce6e8", highlightthickness=0, cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<ButtonPress-1>", self._start_select)
        self.canvas.bind("<B1-Motion>", self._move_select)
        self.canvas.bind("<ButtonRelease-1>", self._finish_select)
        self.canvas.bind("<MouseWheel>", self._wheel)
        self.canvas.bind("<Button-4>", lambda e: self._zoom_at(e.x, e.y, 1))
        self.canvas.bind("<Button-5>", lambda e: self._zoom_at(e.x, e.y, -1))
        bottom = ttk.Frame(self.root, padding=12)
        bottom.pack(fill="x")
        ttk.Label(bottom, textvariable=self.bounds).pack(anchor="w")
        ttk.Label(bottom, textvariable=self.status).pack(anchor="w", pady=(3, 8))
        actions = ttk.Frame(bottom)
        actions.pack(fill="x")
        ttk.Button(actions, text="Clear selection", command=self._clear).pack(side="left")
        ttk.Button(actions, text="Download region", command=self._download).pack(side="right", padx=(8, 0))
        ttk.Button(actions, text="Play", command=self._play).pack(side="right")

    def _draw_map(self):
        self.canvas.delete("tiles")
        self._images.clear()
        w, h = max(1, self.canvas.winfo_width()), max(1, self.canvas.winfo_height())
        cx, cy = self.origin
        left, top = cx - w / 2, cy - h / 2
        try:
            from PIL import Image, ImageTk
            import urllib.request
            min_tx, max_tx = int(left // TILE), int((left + w) // TILE)
            min_ty, max_ty = int(top // TILE), int((top + h) // TILE)
            count = 0
            for ty in range(min_ty, max_ty + 1):
                for tx in range(min_tx, max_tx + 1):
                    n = 2 ** self.zoom
                    if not (0 <= ty < n):
                        continue
                    url = f"https://tile.openstreetmap.org/{self.zoom}/{tx % n}/{ty}.png"
                    req = urllib.request.Request(url, headers={"User-Agent": "BeamNG.Earth desktop region selector"})
                    with urllib.request.urlopen(req, timeout=4) as response:
                        im = Image.open(response).convert("RGB")
                    photo = ImageTk.PhotoImage(im)
                    self._images.append(photo)
                    self.canvas.create_image(tx*TILE-left, ty*TILE-top, image=photo, anchor="nw", tags="tiles")
                    count += 1
                    if count >= 30:
                        break
                if count >= 30:
                    break
            self.canvas.tag_lower("tiles")
        except Exception:
            self.canvas.create_text(w/2, h/2, text="Map tiles unavailable. Check your internet connection.", fill="#263238", font=("Segoe UI", 12), tags="tiles")
        if self.selection:
            self._paint_selection()

    def _screen_to_world(self, x, y):
        return self.origin[0] + x - self.canvas.winfo_width()/2, self.origin[1] + y - self.canvas.winfo_height()/2

    def _start_select(self, event):
        self.drag_start = (event.x, event.y)
        if self.selection:
            self.canvas.delete("selection")
        self.selection = (event.x, event.y, event.x, event.y)
        self._paint_selection()

    def _move_select(self, event):
        if self.drag_start:
            self.selection = (*self.drag_start, event.x, event.y)
            self._paint_selection()

    def _finish_select(self, event):
        if not self.drag_start:
            return
        self.selection = (*self.drag_start, event.x, event.y)
        self.drag_start = None
        self._paint_selection()
        x1, y1, x2, y2 = self.selection
        if abs(x2-x1) < 8 or abs(y2-y1) < 8:
            self._clear()
            return
        a = geo_pixel(*self._screen_to_world(min(x1,x2), max(y1,y2)), self.zoom)
        b = geo_pixel(*self._screen_to_world(max(x1,x2), min(y1,y2)), self.zoom)
        south, west = min(a[0], b[0]), min(a[1], b[1])
        north, east = max(a[0], b[0]), max(a[1], b[1])
        self.region = {"south": south, "west": west, "north": north, "east": east}
        self.bounds.set(f"Selected: {south:.5f}, {west:.5f}  to  {north:.5f}, {east:.5f}")
        self.status.set("Region selected. Press Play to queue its offline download and start BeamNG.Earth.")

    def _paint_selection(self):
        self.canvas.delete("selection")
        if self.selection:
            x1,y1,x2,y2 = self.selection
            self.canvas.create_rectangle(x1,y1,x2,y2, outline="#ff5a36", width=3, fill="#ff5a36", stipple="gray25", tags="selection")

    def _clear(self):
        self.selection = None
        self.region = None
        self.drag_start = None
        self.canvas.delete("selection")
        self.bounds.set("No region selected")
        self.status.set("Drag on the map to select an area.")

    def _zoom_at(self, x, y, direction):
        if direction == 0:
            return
        before = self._screen_to_world(x, y)
        self.zoom = max(2, min(17, self.zoom + direction))
        after = world_pixel(*geo_pixel(*before, self.zoom - direction), self.zoom)
        self.origin = (self.origin[0] + after[0] - before[0], self.origin[1] + after[1] - before[1])
        self._draw_map()

    def _wheel(self, event):
        self._zoom_at(event.x, event.y, 1 if event.delta > 0 else -1)

    def _save_region(self):
        if not self.region:
            return False
        os.makedirs(os.path.dirname(self.region_file), exist_ok=True)
        with open(self.region_file, "w", encoding="utf-8") as f:
            json.dump(self.region, f, ensure_ascii=False, indent=2)
        return True

    def _launcher_command(self, *args):
        if getattr(sys, "frozen", False):
            return [sys.executable, *args]
        return [sys.executable, os.path.join(ROOT, "launcher.py"), *args]

    def _download(self):
        if not self._save_region():
            messagebox.showinfo("Select a region", "Drag a rectangle on the map first.")
            return
        if self.download_proc and self.download_proc.poll() is None:
            self.status.set("Offline download server is already running.")
            return
        try:
            flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0
            self.download_proc = subprocess.Popen(
                self._launcher_command("--no-desktop", "--no-game"), cwd=ROOT,
                creationflags=flags, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
            self.status.set("Offline download queued. Wait for it to finish, then press Play; downloads resume after restart.")
        except OSError as exc:
            self.download_proc = None
            messagebox.showerror("Could not start offline download", str(exc))

    def _stop_download_server(self):
        proc = self.download_proc
        if not proc or proc.poll() is not None:
            return
        try:
            if os.name == "nt":
                proc.send_signal(signal.CTRL_BREAK_EVENT)
            else:
                proc.terminate()
            proc.wait(timeout=12)
        except Exception:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
        self.download_proc = None

    def _play(self):
        try:
            # If Download region has not been used, pass the selection to the normal
            # launcher; its server queues it on startup. If it has, the persistent
            # Areas manager already owns the download and will resume after restart.
            queued = self.region_file + ".queued"
            if self.download_proc is None and not os.path.exists(queued):
                self._save_region()
            self._stop_download_server()
            subprocess.Popen(self._launcher_command("--no-desktop"), cwd=ROOT)
            self.root.destroy()
        except OSError as exc:
            messagebox.showerror("Could not start BeamNG.Earth", str(exc))


def main():
    root = tk.Tk()
    RegionLauncher(root)
    root.mainloop()


if __name__ == "__main__":
    main()
