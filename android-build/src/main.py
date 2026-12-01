"""
main.py
=======
Entry point Kivy untuk aplikasi KoinMint.

Tanggung jawab murni:
    - (Opsional) Menyetel Config Kivy sebelum modul kivy lain di-import.
    - Mengimpor `KoinMintApp` dari `ui`.
    - Menjalankan aplikasi.

Semua logika UI & bisnis berada di modul lain (models.py, store.py, ui.py).
Tidak ada ketergantungan pada PyQt5.
"""

from kivy.config import Config

# Konfigurasi awal Kivy (harus diset sebelum kivy.core.window dibuat).
# Ini mempengaruhi pratinjau di desktop; di Android diabaikan oleh OS.
Config.set("graphics", "width", "420")
Config.set("graphics", "height", "820")
Config.set("graphics", "resizable", "0")
Config.set("input", "mouse", "mouse,multitouch_on_demand")

from ui import KoinMintApp  # noqa: E402


if __name__ == "__main__":
    KoinMintApp().run()