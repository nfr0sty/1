# app/app_gui.py
# GUI: скан QR (камера/файл/экран) + открытие URL в "мобильном" браузере (Playwright).
# Зависимости: opencv-python, pillow, numpy, playwright
# После установки зависимостей один раз нужно:  python -m playwright install chromium

import os
import re
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import cv2
import numpy as np
from PIL import ImageGrab
from playwright.sync_api import sync_playwright
from pathlib import Path

# --- Playwright внутри PyInstaller onefile ---
def _resource_path(*parts):
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return str(base.joinpath(*parts))

# Путь для встроенных браузеров, которые мы упакуем внутрь EXE в папку pw_browsers
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", _resource_path("pw_browsers"))
# Отключаем валидацию хостовых требований внутри PyInstaller onefile
os.environ.setdefault("PLAYWRIGHT_SKIP_VALIDATE_HOST_REQUIREMENTS", "1")
# ---------------------------------------------

URL_RE = re.compile(r'^(https?://|www\.)', re.IGNORECASE)
DEVICES = ["iPhone 13 Pro", "Pixel 5", "Galaxy S9+"]
ENGINES = ["chromium"]  # можно добавить "firefox", "webkit" если нужно

def is_url(text: str) -> bool:
    return bool(URL_RE.match(text.strip()))

def open_mobile(url: str, device_name: str, engine: str):
    with sync_playwright() as p:
        browser_type = {"chromium": p.chromium, "firefox": p.firefox, "webkit": p.webkit}[engine]
        device = p.devices.get(device_name, p.devices["iPhone 13 Pro"])
        browser = browser_type.launch(headless=False)
        context = browser.new_context(**device)
        page = context.new_page()
        page.goto(url, wait_until="domcontentloaded")
        # окно остаётся открытым; закрытие вручную пользователем
        page.wait_for_timeout(10_000)

def decode_qr_bgr(img_bgr) -> str | None:
    data, pts, _ = cv2.QRCodeDetector().detectAndDecode(img_bgr)
    return data.strip() if data else None

def scan_from_webcam(index: int = 0) -> str | None:
    cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        raise RuntimeError(f"Не удалось открыть камеру index={index}")
    detector = cv2.QRCodeDetector()
    found = None
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            data, pts, _ = detector.detectAndDecode(frame)
            if data:
                found = data.strip()
                if pts is not None and len(pts) > 0:
                    pts = pts.astype(int)
                    for i in range(len(pts)):
                        cv2.line(frame, tuple(pts[i][0]), tuple(pts[(i+1)%len(pts)][0]), (0,255,0), 2)
                cv2.putText(frame, "FOUND", (10,30), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0,255,0), 2)
                cv2.imshow("Webcam QR", frame); cv2.waitKey(500)
                break
            cv2.imshow("Webcam QR", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()
    return found

def scan_from_file(path: str) -> str | None:
    img = cv2.imread(path)
    if img is None:
        raise RuntimeError(f"Не удалось открыть файл изображения: {path}")
    return decode_qr_bgr(img)

def scan_from_screen_once() -> str | None:
    pil = ImageGrab.grab()  # RGB
    arr = np.array(pil)     # HxWx3 RGB
    img_bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
    return decode_qr_bgr(img_bgr)

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("QRMobile — сканер + мобильное открытие")
        self.geometry("560x270")

        self.device_var = tk.StringVar(value=DEVICES[0])
        self.engine_var = tk.StringVar(value=ENGINES[0])
        self.last_qr = tk.StringVar(value="—")

        row = 0
        ttk.Label(self, text="Устройство (эмуляция):").grid(row=row, column=0, sticky="w", padx=8, pady=6)
        ttk.Combobox(self, values=DEVICES, textvariable=self.device_var, state="readonly", width=24)\
            .grid(row=row, column=1, sticky="w", padx=8, pady=6)

        row += 1
        ttk.Label(self, text="Движок:").grid(row=row, column=0, sticky="w", padx=8, pady=6)
        ttk.Combobox(self, values=ENGINES, textvariable=self.engine_var, state="readonly", width=24)\
            .grid(row=row, column=1, sticky="w", padx=8, pady=6)

        row += 1
        fm = ttk.Frame(self); fm.grid(row=row, column=0, columnspan=2, sticky="w", padx=8, pady=6)
        ttk.Button(fm, text="Скан с веб-камеры", command=self.do_scan_webcam).grid(row=0, column=0, padx=4)
        ttk.Button(fm, text="Скан из файла…",   command=self.do_scan_file).grid(row=0, column=1, padx=4)
        ttk.Button(fm, text="Скан с экрана",    command=self.do_scan_screen).grid(row=0, column=2, padx=4)

        row += 1
        ttk.Label(self, text="Последний QR:").grid(row=row, column=0, sticky="w", padx=8, pady=6)
        ttk.Label(self, textvariable=self.last_qr, wraplength=420).grid(row=row, column=1, sticky="w", padx=8, pady=6)

        row += 1
        ttk.Button(self, text="Открыть как «мобильный»", command=self.do_open_mobile)\
            .grid(row=row, column=1, sticky="e", padx=8, pady=12)

    def info(self, msg): messagebox.showinfo("QRMobile", msg)
    def warn(self, msg): messagebox.showwarning("QRMobile", msg)
    def err (self, msg): messagebox.showerror("QRMobile", msg)

    def do_scan_webcam(self):
        def worker():
            try:
                data = scan_from_webcam(0)
                if data: self.last_qr.set(data); self.info(f"QR найден:\n{data}")
                else:    self.warn("QR не найден (камера).")
            except Exception as e:
                self.err(f"Ошибка камеры: {e}")
        threading.Thread(target=worker, daemon=True).start()

    def do_scan_file(self):
        path = filedialog.askopenfilename(title="Выберите изображение с QR",
                                          filetypes=[("Images","*.png;*.jpg;*.jpeg;*.bmp;*.webp;*.tif;*.tiff"),
                                                     ("All files","*.*")])
        if not path: return
        try:
            data = scan_from_file(path)
            if data: self.last_qr.set(data); self.info(f"QR найден:\n{data}")
            else:    self.warn("QR не найден в файле.")
        except Exception as e:
            self.err(f"Ошибка чтения файла: {e}")

    def do_scan_screen(self):
        try:
            data = scan_from_screen_once()
            if data: self.last_qr.set(data); self.info(f"QR с экрана:\n{data}")
            else:    self.warn("QR на экране не найден.")
        except Exception as e:
            self.err(f"Ошибка захвата экрана: {e}\n(на macOS требуется разрешение Screen Recording)")

    def do_open_mobile(self):
        data = self.last_qr.get().strip()
        if not data:        return self.warn("Сначала отсканируйте QR.")
        if not is_url(data):return self.warn("Это не URL. Открывать нечего.")
        device = self.device_var.get(); engine = self.engine_var.get()
        def worker():
            try: open_mobile(data, device, engine)
            except Exception as e: self.err(f"Ошибка эмуляции: {e}")
        threading.Thread(target=worker, daemon=True).start()

if __name__ == "__main__":
    App().mainloop()
