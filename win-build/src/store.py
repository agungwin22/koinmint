"""
store.py
========
Modul Manajemen Data (Persistent Storage berbasis JSON).

Berisi:
    - Konstanta `DATA_DIR`, `DATA_FILE` (lokasi penyimpanan data user
      per platform: Windows %LOCALAPPDATA%, Linux XDG).
    - Konstanta `LEGACY_DATA_FILE` + helper `_legacy_data_candidates()`
      untuk migrasi otomatis sekali jalan dari lokasi lama.
    - Kelas `TransactionStore` yang menangani load/save transaksi
      ke berkas JSON secara persisten & atomik.

API publik kelas: add / update / remove / all / totals / path

Changelog:
    v0.3.0 — Tambah method `update()` untuk memperbarui transaksi
             berdasarkan id, dengan auto-save atomik.
    v0.5.0 — Rebranding: aplikasi menjadi "KoinMint". Data dipindah ke
             user data dir (XDG di Linux) agar aman saat di-package.
    v0.7.0+ Windows/Wine compatibility & bug fix:
             - `_user_data_dir()` bercabang per platform:
               * Windows → %LOCALAPPDATA%<slug>
               * Linux   → $XDG_DATA_HOME<slug> atau ~/.local/share/<slug>
               (memperbaiki bug sebelumnya yang menaruh data di
               ~/AppData/Local/koinmint/koinmint di Linux.)
             - `_migrate_legacy()` men-scan beberapa kandidat lokasi
               legacy (folder skrip dev + folder exe saat frozen) dan
               di-guard agar tidak mencoba migrasi dari direktori temp
               PyInstaller.
"""

import json
import os
import sys
from dataclasses import asdict
from typing import List, Tuple

from models import APP_SLUG, Transaction


# ============================================================
# Lokasi Penyimpanan Data — bercabang per platform
# ============================================================
def _user_data_dir(slug: str) -> str:
    """
    Direktori data pengguna per platform:

    Windows:
        %LOCALAPPDATA%\\<slug>
        Fallback: ~\\AppData\\Local\\<slug>

    Linux / lainnya (XDG Base Directory):
        $XDG_DATA_HOME/<slug>
        Fallback: ~/.local/share/<slug>
    """
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA")
        if not base:
            base = os.path.join(os.path.expanduser("~"), "AppData", "Local")
        return os.path.join(base, slug)

    # Linux / macOS / lainnya → XDG
    base = os.environ.get("XDG_DATA_HOME")
    if not base:
        base = os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, slug)


def _legacy_data_candidates() -> List[str]:
    """
    Daftar kandidat lokasi `transactions.json` lama untuk migrasi:

      1. Folder skrip `store.py` (mode dev / onefile extraction).
      2. Folder executable saat di-frozen PyInstaller (next to .exe).
         Ini penting di Windows/Wine — pengguna biasanya menaruh file
         lama di sebelah KoinMint.exe saat upgrade dari versi dev.
    """
    candidates: List[str] = []

    # 1) Folder skrip (dev mode)
    try:
        candidates.append(os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "transactions.json",
        ))
    except NameError:
        pass

    # 2) Folder executable saat frozen (Windows/Wine-friendly)
    if getattr(sys, "frozen", False):
        try:
            candidates.append(os.path.join(
                os.path.dirname(os.path.abspath(sys.executable)),
                "transactions.json",
            ))
        except Exception:
            pass

    # Dedupe dengan urutan tetap
    seen = set()
    unique: List[str] = []
    for path in candidates:
        key = os.path.abspath(path)
        if key not in seen:
            seen.add(key)
            unique.append(path)
    return unique


DATA_DIR = _user_data_dir(APP_SLUG)                    # per-platform
DATA_FILE = os.path.join(DATA_DIR, "transactions.json")

# Kandidat legacy (urutan prioritas); `LEGACY_DATA_FILE` untuk backward compat.
_LEGACY_CANDIDATES = _legacy_data_candidates()
LEGACY_DATA_FILE = _LEGACY_CANDIDATES[0] if _LEGACY_CANDIDATES else ""


class TransactionStore:
    """
    Penyimpanan transaksi persisten ke berkas JSON.

    Setiap `add()` / `update()` / `remove()` otomatis memicu `_save()`.
    Data lama otomatis dimuat lewat `_load()` pada saat inisialisasi.

    Jika `transactions.json` lama masih ada di folder skrip (dev) atau
    di sebelah executable (frozen), otomatis dimigrasikan sekali ke
    lokasi baru dengan backup yang aman (`*.migrated`).
    """

    def __init__(self, path: str = DATA_FILE) -> None:
        self._path = path
        self._items: List[Transaction] = []
        self._ensure_data_dir()
        # Migrasi hanya untuk lokasi default agar tidak mengganggu
        # penggunaan custom path (mis. unit-test dengan tempdir).
        if os.path.abspath(self._path) == os.path.abspath(DATA_FILE):
            self._migrate_legacy()
        self._load()

    # ---------- Public API ----------
    def add(self, transaction: Transaction) -> None:
        self._items.append(transaction)
        self._save()

    def update(self, updated_transaction: Transaction) -> bool:
        """
        Perbarui transaksi yang sudah ada berdasarkan `id`.

        Mengembalikan:
            True  → jika transaksi dengan id tersebut ditemukan & diperbarui.
            False → jika id tidak ditemukan (tidak ada perubahan disimpan).
        """
        for index, current in enumerate(self._items):
            if current.id == updated_transaction.id:
                self._items[index] = updated_transaction
                self._save()
                return True
        return False

    def remove(self, transaction_id: str) -> None:
        self._items = [t for t in self._items if t.id != transaction_id]
        self._save()

    def all(self) -> List[Transaction]:
        # Urutkan dari tanggal terbaru (tanggal ISO terurut secara leksikografis)
        return sorted(self._items, key=lambda t: t.date, reverse=True)

    def totals(self) -> Tuple[float, float]:
        income = sum(t.amount for t in self._items if t.kind == "income")
        expense = sum(t.amount for t in self._items if t.kind == "expense")
        return income, expense

    @property
    def path(self) -> str:
        return self._path

    # ---------- Persistence (private) ----------
    def _ensure_data_dir(self) -> None:
        """Pastikan direktori induk dari `self._path` sudah ada."""
        parent = os.path.dirname(self._path)
        if not parent:
            return
        try:
            os.makedirs(parent, exist_ok=True)
        except OSError as exc:
            print(
                f"[ERROR] Gagal membuat direktori data {parent}: {exc}",
                file=sys.stderr,
            )

    def _migrate_legacy(self) -> None:
        """
        Salin `transactions.json` lama ke lokasi baru jika:
          (a) file baru belum ada, dan
          (b) salah satu kandidat legacy masih tersedia.

        Aman di Windows/Wine maupun Linux:
          - Jika tidak ada kandidat valid → no-op (tidak crash).
          - Saat frozen (PyInstaller), kandidat temp-dir akan diabaikan
            karena file tidak akan ada di sana (safety net ekstra).
          - File lama di-rename ke `*.migrated` (bukan dihapus) agar
            user dapat memverifikasi.
        """
        if os.path.exists(self._path):
            return  # data baru sudah ada — jangan timpa

        for legacy_path in _LEGACY_CANDIDATES:
            if not legacy_path or not os.path.exists(legacy_path):
                continue

            # Skip bila legacy path == self._path (same file)
            if os.path.abspath(legacy_path) == os.path.abspath(self._path):
                continue

            # Skip direktori temporary PyInstaller (_MEIxxxxx)
            meipass = getattr(sys, "_MEIPASS", None)
            if meipass and os.path.abspath(legacy_path).startswith(
                os.path.abspath(meipass)
            ):
                continue

            try:
                with open(legacy_path, "r", encoding="utf-8") as src:
                    content = src.read()
                with open(self._path, "w", encoding="utf-8") as dst:
                    dst.write(content)

                migrated_marker = legacy_path + ".migrated"
                if not os.path.exists(migrated_marker):
                    try:
                        os.replace(legacy_path, migrated_marker)
                    except OSError:
                        pass  # Windows file lock — biarkan marker ditunda

                print(
                    f"[INFO] Migrasi data: {legacy_path} → {self._path}",
                    file=sys.stderr,
                )
                return  # cukup satu sumber migrasi
            except OSError as exc:
                print(
                    f"[WARN] Migrasi data lama gagal ({legacy_path}): {exc}",
                    file=sys.stderr,
                )
                # Lanjut ke kandidat berikutnya

    def _load(self) -> None:
        """Muat data dari JSON. Jika korup, backup ke *.corrupt lalu mulai kosong."""
        if not os.path.exists(self._path):
            self._items = []
            return

        try:
            with open(self._path, "r", encoding="utf-8") as f:
                raw = json.load(f)

            if not isinstance(raw, list):
                raise ValueError("Root JSON bukan list.")

            self._items = [
                Transaction(
                    id=str(row["id"]),
                    date=str(row["date"]),
                    description=str(row["description"]),
                    category=str(row.get("category", "Umum")),
                    kind=str(row["kind"]),
                    amount=float(row["amount"]),
                )
                for row in raw
            ]
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            # Backup file yang rusak agar tidak menimpa data user
            backup_path = self._path + ".corrupt"
            try:
                os.replace(self._path, backup_path)
                print(
                    f"[WARN] Data JSON rusak ({exc}). "
                    f"Backup disimpan di: {backup_path}",
                    file=sys.stderr,
                )
            except OSError:
                pass
            self._items = []

    def _save(self) -> None:
        """Simpan data ke JSON secara atomik (tulis ke .tmp lalu replace)."""
        tmp_path = self._path + ".tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(
                    [asdict(t) for t in self._items],
                    f,
                    indent=2,
                    ensure_ascii=False,
                )
            os.replace(tmp_path, self._path)
        except OSError as exc:
            print(f"[ERROR] Gagal menyimpan data: {exc}", file=sys.stderr)