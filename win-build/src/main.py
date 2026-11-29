"""
main.py
=======
Entry Point Aplikasi KoinMint.

Tanggung jawab modul ini murni:
    - (Windows) Set AppUserModelID agar ikon Taskbar dikenali.
    - Aktifkan High-DPI attribute SEBELUM QApplication dibuat.
    - Terapkan base QFont dengan fallback lintas platform
      (Segoe UI → Liberation Sans → DejaVu Sans → Noto Sans → Arial).
    - Inisialisasi QApplication + stylesheet default.
    - Tampilkan MainWindow & jalankan event loop.

Semua logika bisnis & UI berada di modul lain
(models.py, store.py, ui.py).

Changelog v0.7.0+:
    - High-DPI attributes dipasang sebelum QApplication.
    - Base font QFont dipilih via QFontDatabase (fallback aman di Wine).
    - AppUserModelID untuk Windows Taskbar.
"""

import ctypes
import sys

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QFontDatabase
from PyQt5.QtWidgets import QApplication

from models import APP_NAME, APP_SLUG, APP_VERSION
from ui import MainWindow, STYLESHEET


# ============================================================
# High-DPI attributes — WAJIB di-set SEBELUM QApplication dibuat
# ============================================================
QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)


# ============================================================
# Windows Taskbar AppUserModelID — agar ikon .ico tampil benar
# ============================================================
def _set_windows_app_id() -> None:
    """
    Khusus Windows: tanpa AppUserModelID, ikon Taskbar sering jatuh
    ke default python.exe / tidak terbaca. Di Linux / Wine call ini
    di-skip total. Kegagalan (mis. Wine tanpa shell32 lengkap) ditelan.
    """
    if not sys.platform.startswith("win"):
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            f"{APP_SLUG}.{APP_SLUG}.1"
        )
    except Exception:
        # Wine / sandbox / shell32 tidak lengkap → abaikan
        pass


# ============================================================
# Base Font — fallback lintas platform (Windows, Wine, Linux)
# ============================================================
def _apply_base_font(app: QApplication) -> None:
    """
    Set font dasar QApplication dengan fallback family yang aman.
    QSS `font-family` tetap menang untuk widget yang cocok selector,
    ini hanya jaring pengaman untuk widget internal (QFileDialog,
    QMessageBox, popup QMenu) yang kadang tidak mewarisi font QSS.
    """
    preferred = [
        "Segoe UI",        # Windows 10/11
        "Liberation Sans", # Linux Mint / Debian / Ubuntu
        "DejaVu Sans",     # Linux universal (default Qt)
        "Noto Sans",       # Linux modern
        "Arial",           # Windows fallback
    ]
    available = set(QFontDatabase().families())

    chosen_family = None
    for family in preferred:
        if family in available:
            chosen_family = family
            break

    font = QFont()
    if chosen_family:
        font.setFamily(chosen_family)
    font.setPixelSize(13)  # konsisten dengan `font-size: 13px` di QSS
    font.setStyleStrategy(QFont.PreferAntialias)
    app.setFont(font)


# ============================================================
# Entry point
# ============================================================
def main() -> None:
    _set_windows_app_id()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)

    # Base font dulu, lalu stylesheet (QSS override untuk widget umum)
    _apply_base_font(app)
    app.setStyleSheet(STYLESHEET)

    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()