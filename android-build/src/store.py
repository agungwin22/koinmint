"""
store.py
========
Modul Manajemen Data (Persistent Storage berbasis JSON) — KoinMint.

Target platform:
    - Android  : Kivy / python-for-android / Buildozer
    - Linux    : XDG Base Directory (Linux Mint dll.)
    - Windows  : %LOCALAPPDATA% (fallback)

API publik kelas `TransactionStore`:
    - add(transaction: Transaction) -> None
    - update(updated_transaction: Transaction) -> bool
    - remove(transaction_id: str) -> None
    - all() -> List[Transaction]
    - totals() -> Tuple[float, float]
    - path -> str

Penyimpanan bersifat atomik (tulis ke `.tmp` lalu `os.replace`),
dan bila file JSON korup maka otomatis dibackup ke `*.corrupt`
sebelum memulai dengan data kosong (tidak crash).
"""

import json
import os
import sys
from dataclasses import asdict
from typing import List, Optional, Tuple

from models import APP_SLUG, Transaction


# ============================================================
# Deteksi platform
# ============================================================
def _is_android() -> bool:
    """
    Deteksi apakah kode berjalan di atas Android (python-for-android).

    Tanda-tanda yang dicek:
        - `sys.platform == "android"` (di-set oleh p4a modern).
        - `ANDROID_ARGUMENT` / `ANDROID_BOOTLOGO` / `ANDROID_PRIVATE`
          (environment variable yang di-inject oleh bootstrap p4a).
    """
    if sys.platform == "android":
        return True
    for marker in ("ANDROID_ARGUMENT", "ANDROID_BOOTLOGO", "ANDROID_PRIVATE"):
        if marker in os.environ:
            return True
    return False


def _is_windows() -> bool:
    return sys.platform.startswith("win")


# ============================================================
# Resolusi direktori data per platform
# ============================================================
def _xdg_user_data_dir(slug: str) -> str:
    """Lokasi data XDG: `$XDG_DATA_HOME/<slug>` atau `~/.local/share/<slug>`."""
    base = os.environ.get("XDG_DATA_HOME")
    if not base:
        base = os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, slug)


def _android_user_data_dir(slug: str) -> str:
    """
    Direktori data di Android, dengan urutan prioritas:

      1. `kivy.app.App.get_running_app().user_data_dir`
         (sudah berada di dalam sandbox aplikasi, sudah include nama app).
      2. `android.storage.app_storage_path()` + `/<slug>`
         (fallback bila atribut Kivy tidak tersedia).
      3. `~/.local/share/<slug>` (fallback terakhir bila dipanggil
         sebelum App aktif — mis. pada unit-test di desktop).
    """
    # (1) Kivy App.user_data_dir — lazy import agar Kivy tidak wajib ada
    try:
        from kivy.app import App  # type: ignore
        app = App.get_running_app()
        if app is not None:
            user_data_dir = getattr(app, "user_data_dir", None)
            if isinstance(user_data_dir, str) and user_data_dir:
                return user_data_dir
    except Exception:
        pass

    # (2) android.storage.app_storage_path
    try:
        from android.storage import app_storage_path  # type: ignore
        base = app_storage_path()
        if base:
            return os.path.join(base, slug)
    except Exception:
        pass

    # (3) fallback XDG (mis. saat import-time sebelum App aktif)
    return _xdg_user_data_dir(slug)


def _user_data_dir(slug: str) -> str:
    """
    Direktori data pengguna per platform:

        Android -> `_android_user_data_dir(slug)`
        Windows -> `%LOCALAPPDATA%\\<slug>`
        Linux   -> `$XDG_DATA_HOME/<slug>` atau `~/.local/share/<slug>`
    """
    if _is_android():
        return _android_user_data_dir(slug)

    if _is_windows():
        base = os.environ.get("LOCALAPPDATA")
        if not base:
            base = os.path.join(os.path.expanduser("~"), "AppData", "Local")
        return os.path.join(base, slug)

    return _xdg_user_data_dir(slug)


def _resolve_data_file() -> str:
    """
    Hitung path `transactions.json` *secara segar* pada saat dipanggil.

    Penting untuk Android: `kivy.app.App.get_running_app()` baru valid
    setelah App berjalan. Jika `store.py` di-import di level atas
    `main.py`, pemanggilan `_user_data_dir()` di import-time akan
    jatuh ke fallback. Pemanggilan ulang di dalam `__init__`
    `TransactionStore` memastikan path final benar.
    """
    return os.path.join(_user_data_dir(APP_SLUG), "transactions.json")


# ============================================================
# Keamanan lokasi legacy (migrasi)
# ============================================================
def _is_unsafe_legacy_path(path: str) -> bool:
    """
    True bila `path` tidak boleh dijadikan sumber migrasi, mis. berada di:
        - `_MEIPASS` (temp extraction PyInstaller),
        - direktori internal APK Android (`/data/data/...`, `/data/app/...`).
    """
    if not path:
        return True

    try:
        ap = os.path.abspath(path)
    except Exception:
        return True

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        try:
            if ap.startswith(os.path.abspath(meipass)):
                return True
        except Exception:
            pass

    if _is_android():
        unsafe_prefixes = (
            "/data/data/",
            "/data/user/",
            "/data/app/",
            "/system/",
        )
        for prefix in unsafe_prefixes:
            if ap.startswith(prefix):
                return True

    return False


def _legacy_data_candidates() -> List[str]:
    """
    Kandidat `transactions.json` lama untuk dimigrasikan.

    Android:
        -> selalu `[]`. File di sisi paket Android bersifat read-only
           dan tidak ada "next to APK" yang bisa dibaca; migrasi hanya
           berisiko error izin. Data pengguna otomatis berada di
           `App.user_data_dir` sejak versi pertama.

    Desktop (Linux / Windows):
        -> folder skrip (`store.py`) untuk mode dev,
           dan folder `sys.executable` saat di-frozen PyInstaller.
    """
    if _is_android():
        return []

    candidates: List[str] = []

    # (1) Folder skrip — mode dev
    try:
        candidates.append(os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "transactions.json",
        ))
    except NameError:
        pass

    # (2) Folder executable saat frozen (Windows / Wine)
    if getattr(sys, "frozen", False):
        try:
            candidates.append(os.path.join(
                os.path.dirname(os.path.abspath(sys.executable)),
                "transactions.json",
            ))
        except Exception:
            pass

    # Dedupe + buang path berbahaya
    seen = set()
    unique: List[str] = []
    for candidate in candidates:
        if _is_unsafe_legacy_path(candidate):
            continue
        key = os.path.abspath(candidate)
        if key not in seen:
            seen.add(key)
            unique.append(candidate)
    return unique


# ============================================================
# Konstanta modul (untuk backward compatibility)
# ============================================================
# `DATA_DIR` / `DATA_FILE` dihitung saat import (best-effort).
# Untuk Android, pemanggilan `App.get_running_app()` di sini mungkin
# belum valid; `TransactionStore()` akan me-resolve ulang path final
# lewat `_resolve_data_file()` pada saat instansiasi.
DATA_DIR = _user_data_dir(APP_SLUG)
DATA_FILE = os.path.join(DATA_DIR, "transactions.json")

_LEGACY_CANDIDATES = _legacy_data_candidates()
LEGACY_DATA_FILE = _LEGACY_CANDIDATES[0] if _LEGACY_CANDIDATES else ""


# ============================================================
# Kelas penyimpanan transaksi
# ============================================================
class TransactionStore:
    """
    Penyimpanan transaksi persisten ke berkas JSON.

    Setiap `add()` / `update()` / `remove()` otomatis memicu `_save()`.
    Data lama otomatis dimuat lewat `_load()` pada saat inisialisasi.

    Jika `transactions.json` lama masih ada di folder skrip (dev) atau
    di sebelah executable (frozen), otomatis dimigrasikan sekali ke
    lokasi baru dengan backup yang aman (`*.migrated`).

    Catatan Android:
        - `path=None` (default) -> me-resolve `_resolve_data_file()`
          secara segar saat `__init__`, sehingga `App.user_data_dir`
          yang benar dipakai meskipun modul sudah di-import lebih dulu.
        - Migrasi legacy otomatis dinonaktifkan (`_LEGACY_CANDIDATES`
          kosong di Android), sehingga tidak ada akses filesystem
          berisiko ke direktori internal APK.
    """

    def __init__(self, path: Optional[str] = None) -> None:
        default_path = _resolve_data_file()
        if not path:
            path = default_path

        self._path = path
        self._items: List[Transaction] = []

        self._ensure_data_dir()

        # Migrasi hanya untuk lokasi default agar tidak mengganggu
        # penggunaan custom path (mis. unit-test dengan tempdir).
        try:
            same_as_default = (
                os.path.abspath(self._path) == os.path.abspath(default_path)
            )
        except Exception:
            same_as_default = False
        if same_as_default:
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
            True  -> jika transaksi dengan id tersebut ditemukan & diperbarui.
            False -> jika id tidak ditemukan (tidak ada perubahan disimpan).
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
        # Urutkan dari tanggal terbaru (format ISO terurut leksikografis)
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
        Salin `transactions.json` lama ke lokasi baru bila:
            (a) file baru belum ada, dan
            (b) salah satu kandidat legacy masih tersedia & aman.

        Di Android, `_LEGACY_CANDIDATES` kosong sehingga method ini
        langsung no-op — tidak ada akses filesystem berisiko.
        """
        if not _LEGACY_CANDIDATES:
            return

        if os.path.exists(self._path):
            return  # data baru sudah ada — jangan timpa

        for legacy_path in _LEGACY_CANDIDATES:
            if not legacy_path or not os.path.exists(legacy_path):
                continue

            if _is_unsafe_legacy_path(legacy_path):
                continue

            try:
                if os.path.abspath(legacy_path) == os.path.abspath(self._path):
                    continue
            except Exception:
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
                    f"[INFO] Migrasi data: {legacy_path} -> {self._path}",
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
        """Muat data dari JSON. Jika korup, backup ke `*.corrupt` lalu mulai kosong."""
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
        """Simpan data ke JSON secara atomik (tulis ke `.tmp` lalu `os.replace`)."""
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