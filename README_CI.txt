QRMobile — GitHub Actions Windows Build Kit
=================================================

Что внутри:
- app/app_gui.py — GUI со сканом QR (камера/файл/экран) и открытием в «мобильном» браузере.
- requirements.txt — зависимости (opencv-python, pillow, numpy, playwright).
- .github/workflows/build-exe-windows.yml — GitHub Actions для сборки one-file EXE c Playwright (Chromium) внутри.

Как использовать:
1) Создайте репозиторий и положите эти файлы в корень (с сохранением структуры папок).
2) Закоммитьте и запушьте.
3) В GitHub → Actions → build-exe-windows → Run workflow → выберите нужную ветку.
4) По завершении в артефактах будет «QRMobile-exe» → скачайте `dist/QRMobile.exe`.

Примечания:
- EXE получится большим: внутри Chromium, это нормально.
- При первом запуске на Windows SmartScreen может ругаться («More info» → «Run anyway»).
- Если камера не работает, поменяйте индекс (0→1/2) в функции scan_from_webcam.
