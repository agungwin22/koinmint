"""
ui.py
=====
Modul Antarmuka Pengguna (Kivy) untuk aplikasi KoinMint.

Dirancang untuk Android (portrait) sekaligus dapat dijalankan di
Linux/Windows desktop untuk pengujian.

Fitur yang dipertahankan dari versi desktop:
    - Palet tema Fresh Greens (Light/Dark) dengan preferensi tersimpan.
    - Header ringkas: ikon, nama aplikasi, badge versi, tombol tema, menu.
    - Kartu ringkasan (Saldo, Pemasukan, Pengeluaran) mengikuti filter.
    - Form input transaksi (tanggal, deskripsi, kategori, jenis, jumlah).
    - Filter: pencarian, tahun, bulan, kategori, reset.
    - Daftar transaksi vertikal dengan tombol Edit/Hapus.
    - Impor/Ekspor CSV (utf-8-sig, alias header, pembersihan angka ID/EN).
"""

import csv
import io
import os
import sys
import uuid
from datetime import datetime

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.properties import ListProperty, StringProperty
from kivy.storage.jsonstore import JsonStore
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image as KivyImage
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from models import APP_AUTHOR, APP_NAME, APP_SLUG, APP_VERSION, Transaction
from store import TransactionStore


# ============================================================
# Helper: lingkungan & resource
# ============================================================
def _is_android() -> bool:
    return sys.platform == "android" or "ANDROID_ARGUMENT" in os.environ


def _resource_path(relative_path: str) -> str:
    base_path = getattr(
        sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))
    )
    return os.path.join(base_path, relative_path)


def _rgba(hex_color: str, alpha: float = 1.0):
    h = (hex_color or "").lstrip("#")
    if len(h) != 6:
        return (1.0, 1.0, 1.0, alpha)
    return (
        int(h[0:2], 16) / 255.0,
        int(h[2:4], 16) / 255.0,
        int(h[4:6], 16) / 255.0,
        float(alpha),
    )


MONTH_NAMES_ID = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]


def _format_rupiah(value: float) -> str:
    sign = "-" if value < 0 else ""
    return sign + "Rp " + f"{abs(value):,.0f}".replace(",", ".")


def _format_date_display(iso_date: str) -> str:
    try:
        d = datetime.strptime(iso_date, "%Y-%m-%d")
        return d.strftime("%d/%m/%Y")
    except (ValueError, TypeError):
        return iso_date or ""


def _parse_display_date(text: str):
    if not text:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y"):
        try:
            return datetime.strptime(text.strip(), fmt)
        except (ValueError, TypeError):
            continue
    return None


def _extract_year_month(iso_date: str):
    parts = (iso_date or "").split("-")
    year = parts[0] if len(parts) >= 1 else ""
    month = parts[1] if len(parts) >= 2 else ""
    if not (len(year) == 4 and year.isdigit()):
        year = ""
    if not (len(month) == 2 and month.isdigit()):
        month = ""
    return year, month


def _parse_amount(raw):
    """Parse string menjadi float. Mendukung format ID/EN + prefix Rp."""
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    s = s.replace("Rp", "").replace("rp", "").replace(" ", "")
    negative = s.startswith("-")
    s = s.lstrip("+-")
    cleaned = "".join(c for c in s if c.isdigit() or c in ".,")
    if not cleaned:
        return None

    if "." in cleaned and "," in cleaned:
        if cleaned.rfind(".") > cleaned.rfind(","):
            num_str = cleaned.replace(",", "")
        else:
            num_str = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        after = len(cleaned) - cleaned.rfind(",") - 1
        if cleaned.count(",") == 1 and after == 3:
            num_str = cleaned.replace(",", "")
        else:
            num_str = cleaned.replace(",", ".")
    elif "." in cleaned:
        after = len(cleaned) - cleaned.rfind(".") - 1
        if cleaned.count(".") == 1 and after == 3:
            num_str = cleaned.replace(".", "")
        else:
            num_str = cleaned
    else:
        num_str = cleaned

    try:
        val = float(num_str)
    except ValueError:
        return None
    if negative:
        val = -val
    return val


# ============================================================
# Palet Tema — Fresh Greens
# ============================================================
LIGHT_PALETTE = {
    "bg": "#d8f3dc",
    "card": "#ffffff",
    "card_border": "#95d5b2",
    "text": "#1b4332",
    "text_muted": "#2d6a4f",
    "text_title": "#081c15",
    "border": "#95d5b2",
    "border_focus": "#40916c",
    "primary": "#40916c",
    "primary_hover": "#2d6a4f",
    "primary_pressed": "#1b4332",
    "danger": "#c0392b",
    "danger_hover": "#a93226",
    "table_bg": "#ffffff",
    "table_alt": "#eefaf1",
    "table_header_bg": "#b7e4c7",
    "table_header_text": "#1b4332",
    "selection_bg": "#95d5b2",
    "selection_text": "#081c15",
    "menu_bg": "#ffffff",
    "menu_border": "#95d5b2",
    "version_bg": "#b7e4c7",
    "version_text": "#1b4332",
    "balance": "#081c15",
    "income": "#15803d",
    "expense": "#c0392b",
    "scrollbar_handle": "#95d5b2",
}

DARK_PALETTE = {
    "bg": "#081c15",
    "card": "#1b4332",
    "card_border": "#2d6a4f",
    "text": "#d8f3dc",
    "text_muted": "#95d5b2",
    "text_title": "#d8f3dc",
    "border": "#2d6a4f",
    "border_focus": "#74c69d",
    "primary": "#52b788",
    "primary_hover": "#74c69d",
    "primary_pressed": "#40916c",
    "danger": "#e05353",
    "danger_hover": "#c74242",
    "table_bg": "#1b4332",
    "table_alt": "#234e3c",
    "table_header_bg": "#2d6a4f",
    "table_header_text": "#b7e4c7",
    "selection_bg": "#40916c",
    "selection_text": "#d8f3dc",
    "menu_bg": "#1b4332",
    "menu_border": "#2d6a4f",
    "version_bg": "#2d6a4f",
    "version_text": "#95d5b2",
    "balance": "#d8f3dc",
    "income": "#74c69d",
    "expense": "#f87171",
    "scrollbar_handle": "#2d6a4f",
}


# ============================================================
# Widget dasar — warna reaktif via ListProperty
# ============================================================
class Card(BoxLayout):
    """BoxLayout dengan latar rounded (radius 10dp)."""

    bg_color = ListProperty([1, 1, 1, 1])

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            self._color = Color(*self.bg_color)
            self._rect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(10)]
            )
        self.bind(
            pos=self._update_geom,
            size=self._update_geom,
            bg_color=self._update_color,
        )

    def _update_geom(self, *args):
        self._rect.pos = self.pos
        self._rect.size = self.size

    def _update_color(self, *args):
        self._color.rgba = self.bg_color


class StyledButton(Button):
    """Tombol dengan latar rounded solid + state pressed (reaktif)."""

    bg_color = ListProperty([0.25, 0.57, 0.42, 1.0])
    bg_down_color = ListProperty([0.18, 0.42, 0.31, 1.0])

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        with self.canvas.before:
            self._bgcolor = Color(*self.bg_color)
            self._bgrect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(6)]
            )
        self.bind(
            pos=self._update_geom,
            size=self._update_geom,
            state=self._update_state,
            bg_color=self._update_state,
            bg_down_color=self._update_state,
        )

    def _update_geom(self, *args):
        self._bgrect.pos = self.pos
        self._bgrect.size = self.size

    def _update_state(self, *args):
        if self.state == "down":
            self._bgcolor.rgba = self.bg_down_color
        else:
            self._bgcolor.rgba = self.bg_color


class GhostButton(StyledButton):
    """Tombol transparan dengan border tipis (secondary, reaktif)."""

    border_color = ListProperty([0.58, 0.83, 0.70, 1.0])

    def __init__(self, **kwargs):
        kwargs.setdefault("bg_color", [0.0, 0.0, 0.0, 0.0])
        kwargs.setdefault("bg_down_color", [0.5, 0.5, 0.5, 0.25])
        super().__init__(**kwargs)
        with self.canvas.after:
            self._bcolor = Color(*self.border_color)
            self._bline = Line(
                rounded_rectangle=(
                    self.pos[0], self.pos[1],
                    self.size[0], self.size[1], dp(6),
                ),
                width=1.1,
            )
        self.bind(
            pos=self._update_border_geom,
            size=self._update_border_geom,
            border_color=self._update_border_color,
        )

    def _update_border_geom(self, *args):
        self._bline.rounded_rectangle = (
            self.pos[0], self.pos[1], self.size[0], self.size[1], dp(6)
        )

    def _update_border_color(self, *args):
        self._bcolor.rgba = self.border_color


class DangerButton(StyledButton):
    """Tombol aksi destruktif (merah, reaktif)."""

    bg_color = ListProperty([0.75, 0.22, 0.17, 1.0])
    bg_down_color = ListProperty([0.66, 0.20, 0.15, 1.0])


class StyledTextInput(TextInput):
    """TextInput dengan latar rounded & border fokus (reaktif penuh)."""

    bg_color = ListProperty([1, 1, 1, 1])
    border_color = ListProperty([0.58, 0.83, 0.70, 1.0])
    border_focus = ListProperty([0.25, 0.57, 0.42, 1.0])
    fg_color = ListProperty([0.11, 0.26, 0.20, 1.0])

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_active = ""
        self.background_color = (0, 0, 0, 0)
        self.multiline = False
        self.padding = (dp(10), dp(10))
        self._apply_fg()

        with self.canvas.before:
            self._bgcolor = Color(*self.bg_color)
            self._bgrect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(6)]
            )
            self._bcolor = Color(
                *(self.border_focus if self.focus else self.border_color)
            )
            self._bline = Line(
                rounded_rectangle=(
                    self.pos[0], self.pos[1],
                    self.size[0], self.size[1], dp(6),
                ),
                width=1.1,
            )
        self.bind(
            pos=self._update_geom,
            size=self._update_geom,
            focus=self._update_focus,
            bg_color=self._update_bg,
            border_color=self._update_border,
            border_focus=self._update_border,
            fg_color=self._update_fg,
        )

    def _update_geom(self, *args):
        self._bgrect.pos = self.pos
        self._bgrect.size = self.size
        self._bline.rounded_rectangle = (
            self.pos[0], self.pos[1], self.size[0], self.size[1], dp(6)
        )

    def _update_bg(self, *args):
        self._bgcolor.rgba = self.bg_color

    def _update_border(self, *args):
        if self.focus:
            self._bcolor.rgba = self.border_focus
        else:
            self._bcolor.rgba = self.border_color

    def _update_focus(self, instance, focused):
        if focused:
            self._bcolor.rgba = self.border_focus
        else:
            self._bcolor.rgba = self.border_color

    def _update_fg(self, *args):
        self._apply_fg()

    def _apply_fg(self):
        fc = list(self.fg_color)
        self.foreground_color = fc
        self.cursor_color = fc
        self.hint_text_color = (fc[0], fc[1], fc[2], 0.55)


class StyledSpinner(Spinner):
    """Spinner dengan latar rounded & border fokus (reaktif penuh)."""

    bg_color = ListProperty([1, 1, 1, 1])
    border_color = ListProperty([0.58, 0.83, 0.70, 1.0])
    border_focus = ListProperty([0.25, 0.57, 0.42, 1.0])
    fg_color = ListProperty([0.11, 0.26, 0.20, 1.0])

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.color = list(self.fg_color)

        with self.canvas.before:
            self._bgcolor = Color(*self.bg_color)
            self._bgrect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(6)]
            )
            self._bcolor = Color(
                *(self.border_focus if self.is_open else self.border_color)
            )
            self._bline = Line(
                rounded_rectangle=(
                    self.pos[0], self.pos[1],
                    self.size[0], self.size[1], dp(6),
                ),
                width=1.1,
            )
        self.bind(
            pos=self._update_geom,
            size=self._update_geom,
            is_open=self._update_open,
            bg_color=self._update_bg,
            border_color=self._update_border,
            border_focus=self._update_border,
            fg_color=self._update_fg,
        )

    def _update_geom(self, *args):
        self._bgrect.pos = self.pos
        self._bgrect.size = self.size
        self._bline.rounded_rectangle = (
            self.pos[0], self.pos[1], self.size[0], self.size[1], dp(6)
        )

    def _update_bg(self, *args):
        self._bgcolor.rgba = self.bg_color

    def _update_border(self, *args):
        if self.is_open:
            self._bcolor.rgba = self.border_focus
        else:
            self._bcolor.rgba = self.border_color

    def _update_open(self, instance, is_open):
        if is_open:
            self._bcolor.rgba = self.border_focus
        else:
            self._bcolor.rgba = self.border_color

    def _update_fg(self, *args):
        self.color = list(self.fg_color)


class BadgeLabel(Label):
    """Label dengan latar rounded kecil (untuk badge versi, reaktif)."""

    bg_color = ListProperty([0.72, 0.89, 0.78, 1.0])

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            self._bgcolor = Color(*self.bg_color)
            self._bgrect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(10)]
            )
        self.bind(
            pos=self._update_geom,
            size=self._update_geom,
            bg_color=self._update_bg,
        )

    def _update_geom(self, *args):
        self._bgrect.pos = self.pos
        self._bgrect.size = self.size

    def _update_bg(self, *args):
        self._bgcolor.rgba = self.bg_color


# ============================================================
# Helper: membuat Popup berpigmen (dipakai oleh semua popup)
# ============================================================
def _style_popup(popup: Popup, palette: dict) -> None:
    """Terapkan warna latar & judul popup agar kontras di kedua tema."""
    popup.title_color = _rgba(palette["text_title"])
    popup.separator_color = _rgba(palette["border"])
    popup.background = ""
    popup.background_color = _rgba(palette["card"])


def _make_field_label(palette: dict, text: str) -> Label:
    lbl = Label(
        text=text,
        font_size=sp(11),
        color=_rgba(palette["text_muted"]),
        size_hint_y=None,
        height=dp(18),
        halign="left",
        valign="middle",
    )
    lbl.bind(size=lambda l, s: setattr(l, "text_size", (l.width, None)))
    return lbl


# ============================================================
# Popup: form Tambah / Edit Transaksi
# ============================================================
class TransactionFormPopup(Popup):
    """Popup form tambah/edit transaksi."""

    def __init__(
        self,
        palette: dict,
        on_submit,
        transaction: Transaction = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._palette = palette
        self._on_submit = on_submit
        self._editing = transaction is not None
        self._existing_id = transaction.id if transaction is not None else None

        self.title = "Edit Transaksi" if self._editing else "Tambah Transaksi"
        _style_popup(self, palette)
        self.size_hint = (0.94, None)
        self.height = min(dp(580), Window.height * 0.92)

        root = BoxLayout(
            orientation="vertical",
            padding=(dp(14), dp(10), dp(14), dp(10)),
            spacing=dp(8),
        )

        scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        form = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(8),
            padding=(0, dp(4), 0, dp(4)),
        )
        form.bind(minimum_height=form.setter("height"))

        # Tanggal
        form.add_widget(_make_field_label(palette, "Tanggal (dd/mm/yyyy)"))
        self.input_date = StyledTextInput(
            bg_color=_rgba(palette["card"]),
            border_color=_rgba(palette["border"]),
            border_focus=_rgba(palette["border_focus"]),
            fg_color=_rgba(palette["text"]),
            font_size=sp(14),
            size_hint_y=None,
            height=dp(42),
            input_type="text",
        )
        default_date = (
            _format_date_display(transaction.date)
            if self._editing and transaction.date
            else datetime.today().strftime("%d/%m/%Y")
        )
        self.input_date.text = default_date
        form.add_widget(self.input_date)

        # Deskripsi
        form.add_widget(_make_field_label(palette, "Deskripsi transaksi"))
        self.input_desc = StyledTextInput(
            bg_color=_rgba(palette["card"]),
            border_color=_rgba(palette["border"]),
            border_focus=_rgba(palette["border_focus"]),
            fg_color=_rgba(palette["text"]),
            font_size=sp(14),
            size_hint_y=None,
            height=dp(42),
        )
        if self._editing:
            self.input_desc.text = transaction.description or ""
        form.add_widget(self.input_desc)

        # Kategori
        form.add_widget(_make_field_label(palette, "Kategori (default: Umum)"))
        self.input_category = StyledTextInput(
            bg_color=_rgba(palette["card"]),
            border_color=_rgba(palette["border"]),
            border_focus=_rgba(palette["border_focus"]),
            fg_color=_rgba(palette["text"]),
            font_size=sp(14),
            size_hint_y=None,
            height=dp(42),
        )
        self.input_category.text = (
            (transaction.category or "Umum") if self._editing else "Umum"
        )
        form.add_widget(self.input_category)

        # Jenis
        form.add_widget(_make_field_label(palette, "Jenis"))
        self.input_kind = StyledSpinner(
            text="Pengeluaran",
            values=("Pengeluaran", "Pemasukan"),
            bg_color=_rgba(palette["card"]),
            border_color=_rgba(palette["border"]),
            border_focus=_rgba(palette["border_focus"]),
            fg_color=_rgba(palette["text"]),
            font_size=sp(14),
            size_hint_y=None,
            height=dp(42),
        )
        if self._editing and transaction.kind == "income":
            self.input_kind.text = "Pemasukan"
        form.add_widget(self.input_kind)

        # Jumlah
        form.add_widget(_make_field_label(palette, "Jumlah (Rp)"))
        self.input_amount = StyledTextInput(
            bg_color=_rgba(palette["card"]),
            border_color=_rgba(palette["border"]),
            border_focus=_rgba(palette["border_focus"]),
            fg_color=_rgba(palette["text"]),
            font_size=sp(14),
            size_hint_y=None,
            height=dp(42),
            input_type="number",
        )
        if self._editing:
            self.input_amount.text = (
                f"{transaction.amount:,.0f}".replace(",", ".")
            )
        form.add_widget(self.input_amount)

        scroll.add_widget(form)
        root.add_widget(scroll)

        # Baris tombol Batal / Simpan
        btn_row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(46),
            spacing=dp(8),
        )
        cancel_btn = GhostButton(
            text="Batal",
            border_color=_rgba(palette["border"]),
            size_hint_x=0.5,
            font_size=sp(14),
        )
        cancel_btn.color = _rgba(palette["text"])
        cancel_btn.bind(on_release=lambda *_: self.dismiss())
        save_btn = StyledButton(
            text="Simpan",
            bg_color=_rgba(palette["primary"]),
            bg_down_color=_rgba(palette["primary_pressed"]),
            size_hint_x=0.5,
            font_size=sp(14),
        )
        save_btn.color = (1.0, 1.0, 1.0, 1.0)
        save_btn.bind(on_release=lambda *_: self._submit())
        btn_row.add_widget(cancel_btn)
        btn_row.add_widget(save_btn)
        root.add_widget(btn_row)

        self.content = root

    def _submit(self):
        parsed_date = _parse_display_date(self.input_date.text)
        if parsed_date is None:
            self._alert("Format tanggal tidak valid. Gunakan dd/mm/yyyy.")
            return
        date_iso = parsed_date.strftime("%Y-%m-%d")

        desc = (self.input_desc.text or "").strip()
        if not desc:
            self._alert("Deskripsi tidak boleh kosong.")
            return

        amount = _parse_amount(self.input_amount.text)
        if amount is None or amount <= 0:
            self._alert("Jumlah harus berupa angka lebih dari 0.")
            return

        category = (self.input_category.text or "").strip() or "Umum"
        kind = "income" if self.input_kind.text == "Pemasukan" else "expense"

        # KUNCI PERBAIKAN: pertahankan id asli saat mode edit agar
        # store.update() menemukan transaksi yang benar.
        txn_id = self._existing_id if self._editing else str(uuid.uuid4())

        self._on_submit(
            Transaction(
                id=txn_id,
                date=date_iso,
                description=desc,
                category=category,
                kind=kind,
                amount=float(amount),
            )
        )
        self.dismiss()

    def _alert(self, message: str):
        AlertPopup(self._palette, "Validasi", message).open()


# ============================================================
# Popup: Konfirmasi Hapus
# ============================================================
class ConfirmPopup(Popup):
    def __init__(
        self,
        palette: dict,
        title: str,
        message: str,
        on_confirm,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._palette = palette
        self._on_confirm = on_confirm
        self.title = title
        _style_popup(self, palette)
        self.size_hint = (0.9, None)
        self.height = dp(220)

        root = BoxLayout(
            orientation="vertical",
            padding=(dp(16), dp(14), dp(16), dp(14)),
            spacing=dp(12),
        )

        msg = Label(
            text=message,
            font_size=sp(13),
            color=_rgba(palette["text"]),
            halign="left",
            valign="middle",
        )
        msg.bind(size=lambda l, s: setattr(l, "text_size", (l.width, None)))
        root.add_widget(msg)

        btn_row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(44),
            spacing=dp(8),
        )
        cancel = GhostButton(
            text="Batal",
            border_color=_rgba(palette["border"]),
            size_hint_x=0.5,
            font_size=sp(14),
        )
        cancel.color = _rgba(palette["text"])
        cancel.bind(on_release=lambda *_: self.dismiss())
        ok = DangerButton(
            text="Hapus",
            size_hint_x=0.5,
            font_size=sp(14),
        )
        ok.color = (1.0, 1.0, 1.0, 1.0)
        ok.bind(on_release=lambda *_: self._confirm())
        btn_row.add_widget(cancel)
        btn_row.add_widget(ok)
        root.add_widget(btn_row)

        self.content = root

    def _confirm(self):
        try:
            self._on_confirm()
        finally:
            self.dismiss()


# ============================================================
# Popup: Alert sederhana
# ============================================================
class AlertPopup(Popup):
    def __init__(self, palette: dict, title: str, message: str, **kwargs):
        super().__init__(**kwargs)
        self.title = title
        _style_popup(self, palette)
        self.size_hint = (0.9, None)
        self.height = dp(210)

        root = BoxLayout(
            orientation="vertical",
            padding=(dp(16), dp(14), dp(16), dp(14)),
            spacing=dp(12),
        )

        msg = Label(
            text=message,
            font_size=sp(13),
            color=_rgba(palette["text"]),
            halign="left",
            valign="middle",
        )
        msg.bind(size=lambda l, s: setattr(l, "text_size", (l.width, None)))
        root.add_widget(msg)

        ok = StyledButton(
            text="OK",
            bg_color=_rgba(palette["primary"]),
            bg_down_color=_rgba(palette["primary_pressed"]),
            size_hint_y=None,
            height=dp(42),
            font_size=sp(14),
        )
        ok.color = (1.0, 1.0, 1.0, 1.0)
        ok.bind(on_release=lambda *_: self.dismiss())
        root.add_widget(ok)

        self.content = root


# ============================================================
# Popup: Tentang
# ============================================================
class AboutPopup(Popup):
    def __init__(self, palette: dict, data_path: str, **kwargs):
        super().__init__(**kwargs)
        self.title = f"Tentang {APP_NAME}"
        _style_popup(self, palette)
        self.size_hint = (0.92, None)
        self.height = min(dp(400), Window.height * 0.85)

        root = BoxLayout(
            orientation="vertical",
            padding=(dp(16), dp(14), dp(16), dp(14)),
            spacing=dp(10),
        )

        title_lbl = Label(
            text=f"[b]{APP_NAME}[/b]",
            font_size=sp(20),
            markup=True,
            color=_rgba(palette["text_title"]),
            size_hint_y=None,
            height=dp(30),
            halign="left",
            valign="middle",
        )
        title_lbl.bind(
            size=lambda l, s: setattr(l, "text_size", (l.width, None))
        )
        root.add_widget(title_lbl)

        body_scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        body = Label(
            text=(
                f"Versi: {APP_VERSION}\n\n"
                "Aplikasi pencatatan pemasukan & pengeluaran harian "
                "untuk Android dan desktop.\n\n"
                f"Lokasi data:\n{data_path}\n\n"
                f"{APP_AUTHOR}"
            ),
            font_size=sp(12),
            color=_rgba(palette["text"]),
            halign="left",
            valign="top",
            size_hint_y=None,
        )
        body.bind(
            size=lambda l, s: setattr(l, "text_size", (l.width, None)),
            texture_size=lambda l, ts: setattr(l, "height", ts[1]),
        )
        body_scroll.add_widget(body)
        root.add_widget(body_scroll)

        ok = StyledButton(
            text="Tutup",
            bg_color=_rgba(palette["primary"]),
            bg_down_color=_rgba(palette["primary_pressed"]),
            size_hint_y=None,
            height=dp(42),
            font_size=sp(14),
        )
        ok.color = (1.0, 1.0, 1.0, 1.0)
        ok.bind(on_release=lambda *_: self.dismiss())
        root.add_widget(ok)

        self.content = root


# ============================================================
# Popup: Menu (Tema, Impor, Ekspor, Tentang)
# ============================================================
class MenuPopup(Popup):
    def __init__(
        self,
        palette: dict,
        current_theme: str,
        on_toggle_theme,
        on_import,
        on_export,
        on_about,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.title = "Menu"
        _style_popup(self, palette)
        self.size_hint = (0.88, None)
        self.height = dp(370)

        root = BoxLayout(
            orientation="vertical",
            padding=(dp(14), dp(12), dp(14), dp(12)),
            spacing=dp(8),
        )

        def make_btn(text, on_release, is_primary=False):
            btn = StyledButton(
                text=text,
                bg_color=_rgba(
                    palette["primary"] if is_primary else palette["card"]
                ),
                bg_down_color=_rgba(
                    palette["primary_pressed"] if is_primary
                    else palette["border"]
                ),
                size_hint_y=None,
                height=dp(44),
                font_size=sp(14),
            )
            btn.color = (
                (1.0, 1.0, 1.0, 1.0) if is_primary
                else _rgba(palette["text"])
            )
            btn.bind(on_release=lambda *_: on_release())
            return btn

        theme_text = (
            "Ganti ke Tema Terang"
            if current_theme == "dark"
            else "Ganti ke Tema Gelap"
        )
        root.add_widget(make_btn(theme_text, on_toggle_theme, is_primary=True))
        root.add_widget(make_btn("Impor CSV", on_import))
        root.add_widget(make_btn("Ekspor CSV", on_export))
        root.add_widget(make_btn("Tentang", on_about))
        root.add_widget(make_btn("Tutup", self.dismiss))

        self.content = root


# ============================================================
# Popup: FileChooser (Impor / Ekspor CSV)
# ============================================================
class FileOpenPopup(Popup):
    """Pilih file CSV untuk diimpor."""

    def __init__(self, palette: dict, start_dir: str, on_open, **kwargs):
        super().__init__(**kwargs)
        self.title = "Impor dari CSV"
        _style_popup(self, palette)
        self.size_hint = (0.95, 0.9)
        self._palette = palette
        self._on_open = on_open

        root = BoxLayout(
            orientation="vertical",
            padding=(dp(10), dp(8), dp(10), dp(8)),
            spacing=dp(8),
        )

        self.chooser = FileChooserListView(
            path=start_dir,
            filters=["*.csv"],
            size_hint=(1, 1),
        )
        root.add_widget(self.chooser)

        btn_row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(44),
            spacing=dp(8),
        )
        cancel = GhostButton(
            text="Batal",
            border_color=_rgba(palette["border"]),
            size_hint_x=0.5,
            font_size=sp(14),
        )
        cancel.color = _rgba(palette["text"])
        cancel.bind(on_release=lambda *_: self.dismiss())
        imp = StyledButton(
            text="Impor",
            bg_color=_rgba(palette["primary"]),
            bg_down_color=_rgba(palette["primary_pressed"]),
            size_hint_x=0.5,
            font_size=sp(14),
        )
        imp.color = (1.0, 1.0, 1.0, 1.0)
        imp.bind(on_release=lambda *_: self._do_open())
        btn_row.add_widget(cancel)
        btn_row.add_widget(imp)
        root.add_widget(btn_row)

        self.content = root

    def _do_open(self):
        selection = getattr(self.chooser, "selection", None) or []
        if not selection:
            return
        path = selection[0]
        try:
            self._on_open(path)
        finally:
            self.dismiss()


class FileSavePopup(Popup):
    """Pilih folder + nama file untuk ekspor CSV."""

    def __init__(
        self,
        palette: dict,
        start_dir: str,
        default_name: str,
        on_save,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.title = "Ekspor CSV"
        _style_popup(self, palette)
        self.size_hint = (0.95, 0.92)
        self._palette = palette
        self._on_save = on_save

        root = BoxLayout(
            orientation="vertical",
            padding=(dp(10), dp(8), dp(10), dp(8)),
            spacing=dp(8),
        )

        self.chooser = FileChooserListView(
            path=start_dir,
            dirselect=True,
            size_hint=(1, 1),
        )
        root.add_widget(self.chooser)

        name_row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(44),
            spacing=dp(8),
        )
        name_lbl = Label(
            text="Nama file:",
            font_size=sp(12),
            color=_rgba(palette["text"]),
            size_hint_x=None,
            width=dp(80),
            halign="left",
            valign="middle",
        )
        name_lbl.bind(
            size=lambda l, s: setattr(l, "text_size", (l.width, None))
        )
        name_row.add_widget(name_lbl)
        self.filename_input = StyledTextInput(
            text=default_name,
            bg_color=_rgba(palette["card"]),
            border_color=_rgba(palette["border"]),
            border_focus=_rgba(palette["border_focus"]),
            fg_color=_rgba(palette["text"]),
            font_size=sp(13),
        )
        name_row.add_widget(self.filename_input)
        root.add_widget(name_row)

        btn_row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(44),
            spacing=dp(8),
        )
        cancel = GhostButton(
            text="Batal",
            border_color=_rgba(palette["border"]),
            size_hint_x=0.5,
            font_size=sp(14),
        )
        cancel.color = _rgba(palette["text"])
        cancel.bind(on_release=lambda *_: self.dismiss())
        save = StyledButton(
            text="Simpan",
            bg_color=_rgba(palette["primary"]),
            bg_down_color=_rgba(palette["primary_pressed"]),
            size_hint_x=0.5,
            font_size=sp(14),
        )
        save.color = (1.0, 1.0, 1.0, 1.0)
        save.bind(on_release=lambda *_: self._do_save())
        btn_row.add_widget(cancel)
        btn_row.add_widget(save)
        root.add_widget(btn_row)

        self.content = root

    def _do_save(self):
        name = (self.filename_input.text or "").strip()
        if not name:
            return
        if not name.lower().endswith(".csv"):
            name += ".csv"
        full_path = os.path.join(self.chooser.path or "", name)
        try:
            self._on_save(full_path)
        finally:
            self.dismiss()


# ============================================================
# Widget: Baris transaksi vertikal
# ============================================================
class TransactionRow(Card):
    def __init__(
        self,
        palette: dict,
        transaction: Transaction,
        on_edit,
        on_delete,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._palette = palette
        self._transaction = transaction
        self.bg_color = _rgba(palette["card"])
        self.orientation = "vertical"
        self.size_hint = (1, None)
        self.height = dp(126)
        self.padding = (dp(12), dp(10), dp(12), dp(10))
        self.spacing = dp(6)

        # Baris atas: tanggal + nominal
        top = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(22),
            spacing=dp(6),
        )
        date_lbl = Label(
            text=_format_date_display(transaction.date),
            font_size=sp(11),
            color=_rgba(palette["text_muted"]),
            size_hint_x=0.6,
            halign="left",
            valign="middle",
        )
        date_lbl.bind(
            size=lambda l, s: setattr(l, "text_size", (l.width, None))
        )
        top.add_widget(date_lbl)

        sign = "+" if transaction.kind == "income" else "-"
        amount_color = (
            palette["income"] if transaction.kind == "income"
            else palette["expense"]
        )
        amount_lbl = Label(
            text=f"{sign}{_format_rupiah(transaction.amount)}",
            font_size=sp(13),
            bold=True,
            color=_rgba(amount_color),
            size_hint_x=0.4,
            halign="right",
            valign="middle",
        )
        amount_lbl.bind(
            size=lambda l, s: setattr(l, "text_size", (l.width, None))
        )
        top.add_widget(amount_lbl)
        self.add_widget(top)

        # Deskripsi
        desc_lbl = Label(
            text=transaction.description or "",
            font_size=sp(13),
            color=_rgba(palette["text"]),
            size_hint_y=None,
            height=dp(24),
            halign="left",
            valign="middle",
            shorten=True,
            shorten_from="right",
        )
        desc_lbl.bind(
            size=lambda l, s: setattr(l, "text_size", (l.width, None))
        )
        self.add_widget(desc_lbl)

        # Baris bawah: kategori, jenis, tombol aksi
        bottom = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(40),
            spacing=dp(6),
        )

        tag = Label(
            text=transaction.category or "Umum",
            font_size=sp(11),
            color=_rgba(palette["text_muted"]),
            size_hint=(None, 1),
            width=dp(90),
            halign="left",
            valign="middle",
            shorten=True,
            shorten_from="right",
        )
        tag.bind(
            size=lambda l, s: setattr(l, "text_size", (l.width, None))
        )
        bottom.add_widget(tag)

        kind_lbl = Label(
            text=(
                "Pemasukan" if transaction.kind == "income"
                else "Pengeluaran"
            ),
            font_size=sp(11),
            color=_rgba(amount_color),
            size_hint=(None, 1),
            width=dp(90),
            halign="left",
            valign="middle",
        )
        kind_lbl.bind(
            size=lambda l, s: setattr(l, "text_size", (l.width, None))
        )
        bottom.add_widget(kind_lbl)

        bottom.add_widget(Widget())

        edit_btn = GhostButton(
            text="Edit",
            border_color=_rgba(palette["border"]),
            size_hint=(None, 1),
            width=dp(64),
            font_size=sp(12),
        )
        edit_btn.color = _rgba(palette["text"])
        edit_btn.bind(on_release=lambda *_: on_edit(transaction.id))
        bottom.add_widget(edit_btn)

        del_btn = DangerButton(
            text="Hapus",
            size_hint=(None, 1),
            width=dp(70),
            font_size=sp(12),
        )
        del_btn.color = (1.0, 1.0, 1.0, 1.0)
        del_btn.bind(on_release=lambda *_: on_delete(transaction.id))
        bottom.add_widget(del_btn)

        self.add_widget(bottom)


# ============================================================
# Main Screen (root widget)
# ============================================================
class MainScreen(BoxLayout):
    """Root UI vertikal: header, kartu, filter, daftar transaksi."""

    def __init__(self, app, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self.app = app
        self.store = app.store
        self._bg_bound = False
        self._build_ui()
        Clock.schedule_once(lambda dt: self._refresh(), 0.05)

    # ---------- Palette helper ----------
    def _p(self) -> dict:
        return self.app.get_palette()

    # ---------- Build ----------
    def _build_ui(self):
        p = self._p()
        self.clear_widgets()

        self.canvas.before.clear()
        with self.canvas.before:
            self._bg_color = Color(*_rgba(p["bg"]))
            self._bg_rect = Rectangle(pos=self.pos, size=self.size)
        if not self._bg_bound:
            self.bind(pos=self._update_bg, size=self._update_bg)
            self._bg_bound = True

        self.add_widget(self._build_header(p))
        self.add_widget(self._build_cards(p))

        # Tombol "+ Tambah Transaksi"
        add_btn = StyledButton(
            text="+  Tambah Transaksi",
            bg_color=_rgba(p["primary"]),
            bg_down_color=_rgba(p["primary_pressed"]),
            size_hint_y=None,
            height=dp(48),
            font_size=sp(15),
            bold=True,
        )
        add_btn.color = (1.0, 1.0, 1.0, 1.0)
        add_btn.bind(on_release=lambda *_: self._open_add_form())
        wrapper = BoxLayout(
            size_hint_y=None,
            height=dp(58),
            padding=(dp(12), dp(4), dp(12), dp(6)),
        )
        wrapper.add_widget(add_btn)
        self.add_widget(wrapper)

        self.add_widget(self._build_filters(p))

        # Daftar transaksi scrollable
        scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        self.list_container = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(8),
            padding=(dp(12), dp(8), dp(12), dp(16)),
        )
        self.list_container.bind(
            minimum_height=self.list_container.setter("height")
        )
        scroll.add_widget(self.list_container)
        self.add_widget(scroll)

    def _update_bg(self, *args):
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size

    def _build_header(self, p: dict) -> BoxLayout:
        header = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(72),
            padding=(dp(12), dp(8), dp(12), dp(8)),
            spacing=dp(8),
        )

        icon_path = _resource_path(os.path.join("assets", "koinmint.png"))
        if os.path.exists(icon_path):
            icon = KivyImage(
                source=icon_path, size_hint=(None, 1), width=dp(40)
            )
            header.add_widget(icon)

        title_col = BoxLayout(
            orientation="vertical",
            size_hint_x=1,
            spacing=dp(2),
        )

        title_lbl = Label(
            text=APP_NAME,
            font_size=sp(18),
            bold=True,
            color=_rgba(p["text_title"]),
            halign="left",
            valign="bottom",
            shorten=True,
            shorten_from="right",
        )
        title_lbl.bind(
            size=lambda l, s: setattr(l, "text_size", (l.width, None))
        )
        title_col.add_widget(title_lbl)

        badge_row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(20),
            spacing=dp(4),
        )
        version_badge = BadgeLabel(
            text=APP_VERSION,
            font_size=sp(10),
            bold=True,
            color=_rgba(p["version_text"]),
            bg_color=_rgba(p["version_bg"]),
            size_hint=(None, None),
            size=(dp(66), dp(20)),
            halign="center",
            valign="middle",
        )
        version_badge.bind(
            size=lambda l, s: setattr(l, "text_size", (l.width, None))
        )
        badge_row.add_widget(version_badge)
        badge_row.add_widget(Widget())
        title_col.add_widget(badge_row)

        header.add_widget(title_col)

        theme_btn = GhostButton(
            text="Tema",
            border_color=_rgba(p["border"]),
            size_hint=(None, 1),
            width=dp(58),
            font_size=sp(12),
        )
        theme_btn.color = _rgba(p["text"])
        theme_btn.bind(on_release=lambda *_: self.app.toggle_theme())
        header.add_widget(theme_btn)

        menu_btn = GhostButton(
            text="Menu",
            border_color=_rgba(p["border"]),
            size_hint=(None, 1),
            width=dp(62),
            font_size=sp(12),
        )
        menu_btn.color = _rgba(p["text"])
        menu_btn.bind(on_release=lambda *_: self._open_menu())
        header.add_widget(menu_btn)

        return header

    def _build_cards(self, p: dict) -> BoxLayout:
        row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(88),
            padding=(dp(12), dp(4), dp(12), dp(4)),
            spacing=dp(8),
        )
        self._card_balance_lbl = self._make_summary_card(
            row, "SALDO", "Rp 0", p["balance"], p
        )
        self._card_income_lbl = self._make_summary_card(
            row, "MASUK", "Rp 0", p["income"], p
        )
        self._card_expense_lbl = self._make_summary_card(
            row, "KELUAR", "Rp 0", p["expense"], p
        )
        return row

    def _make_summary_card(
        self,
        parent: BoxLayout,
        title: str,
        value_text: str,
        value_color_hex: str,
        p: dict,
    ) -> Label:
        card = Card(
            bg_color=_rgba(p["card"]),
            orientation="vertical",
            size_hint=(1, 1),
            padding=(dp(8), dp(8), dp(8), dp(8)),
            spacing=dp(2),
        )

        title_lbl = Label(
            text=title,
            font_size=sp(9),
            bold=True,
            color=_rgba(p["text_muted"]),
            size_hint_y=None,
            height=dp(14),
            halign="left",
            valign="middle",
        )
        title_lbl.bind(
            size=lambda l, s: setattr(l, "text_size", (l.width, None))
        )
        card.add_widget(title_lbl)

        value_lbl = Label(
            text=value_text,
            font_size=sp(13),
            bold=True,
            color=_rgba(value_color_hex),
            halign="left",
            valign="middle",
            shorten=True,
            shorten_from="right",
        )
        value_lbl.bind(
            size=lambda l, s: setattr(l, "text_size", (l.width, None))
        )
        card.add_widget(value_lbl)

        parent.add_widget(card)
        return value_lbl

    def _build_filters(self, p: dict) -> BoxLayout:
        container = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            height=dp(160),
            padding=(dp(12), dp(4), dp(12), dp(4)),
            spacing=dp(6),
        )

        self.search_input = StyledTextInput(
            hint_text="Cari deskripsi atau kategori...",
            bg_color=_rgba(p["card"]),
            border_color=_rgba(p["border"]),
            border_focus=_rgba(p["border_focus"]),
            fg_color=_rgba(p["text"]),
            font_size=sp(13),
            size_hint_y=None,
            height=dp(44),
        )
        self.search_input.bind(text=self._on_search_changed)
        container.add_widget(self.search_input)

        grid = GridLayout(
            cols=2,
            spacing=dp(6),
            size_hint_y=None,
            height=dp(102),
            row_default_height=dp(44),
            row_force_default=True,
        )

        year_values = ["Semua Tahun"]
        month_values = ["Semua Bulan"]
        for i, name in enumerate(MONTH_NAMES_ID, start=1):
            month_values.append(f"{i:02d} - {name}")

        self.filter_year = self._make_spinner(
            p, year_values, "Semua Tahun"
        )
        self.filter_year.bind(text=self._on_filter_changed)
        grid.add_widget(self.filter_year)

        self.filter_month = self._make_spinner(
            p, month_values, "Semua Bulan"
        )
        self.filter_month.bind(text=self._on_filter_changed)
        grid.add_widget(self.filter_month)

        self.filter_category = self._make_spinner(
            p, ["Semua Kategori"], "Semua Kategori"
        )
        self.filter_category.bind(text=self._on_filter_changed)
        grid.add_widget(self.filter_category)

        reset_btn = GhostButton(
            text="Reset Filter",
            border_color=_rgba(p["border"]),
            size_hint_y=None,
            height=dp(44),
            font_size=sp(13),
        )
        reset_btn.color = _rgba(p["text"])
        reset_btn.bind(on_release=lambda *_: self._reset_filters())
        grid.add_widget(reset_btn)

        container.add_widget(grid)
        return container

    def _make_spinner(self, p: dict, values, initial: str) -> StyledSpinner:
        return StyledSpinner(
            text=initial,
            values=values,
            bg_color=_rgba(p["card"]),
            border_color=_rgba(p["border"]),
            border_focus=_rgba(p["border_focus"]),
            fg_color=_rgba(p["text"]),
            font_size=sp(13),
            size_hint_y=None,
            height=dp(44),
        )

    # ---------- Actions ----------
    def _open_add_form(self):
        popup = TransactionFormPopup(
            palette=self._p(),
            on_submit=lambda txn: self._add_transaction(txn),
        )
        popup.open()

    def _open_edit_form(self, transaction_id: str):
        current = next(
            (t for t in self.store.all() if t.id == transaction_id), None
        )
        if current is None:
            AlertPopup(
                self._p(), "Error",
                "Transaksi tidak ditemukan di penyimpanan.",
            ).open()
            return
        popup = TransactionFormPopup(
            palette=self._p(),
            on_submit=lambda txn: self._apply_update(txn),
            transaction=current,
        )
        popup.open()

    def _open_delete_confirm(self, transaction_id: str):
        ConfirmPopup(
            palette=self._p(),
            title="Hapus Transaksi",
            message="Hapus transaksi ini? Tindakan tidak dapat dibatalkan.",
            on_confirm=lambda: self._apply_delete(transaction_id),
        ).open()

    def _open_menu(self):
        MenuPopup(
            palette=self._p(),
            current_theme=self.app.current_theme,
            on_toggle_theme=self.app.toggle_theme,
            on_import=self._open_import,
            on_export=self._open_export,
            on_about=self._open_about,
        ).open()

    def _open_about(self):
        AboutPopup(self._p(), self.store.path).open()

    # ---------- CRUD handlers ----------
    def _add_transaction(self, txn: Transaction):
        self.store.add(txn)
        self._refresh()

    def _apply_update(self, updated: Transaction):
        if not self.store.update(updated):
            AlertPopup(
                self._p(), "Error",
                "Gagal memperbarui transaksi (id tidak ditemukan).",
            ).open()
            return
        self._refresh()

    def _apply_delete(self, transaction_id: str):
        self.store.remove(transaction_id)
        self._refresh()

    # ---------- Import / Export CSV ----------
    def _default_start_dir(self) -> str:
        candidates = []
        if _is_android():
            candidates.extend([
                "/storage/emulated/0/Download",
                "/storage/emulated/0",
                "/sdcard/Download",
                "/sdcard",
            ])
        candidates.append(os.path.expanduser("~"))
        candidates.append(os.getcwd())
        for c in candidates:
            try:
                if os.path.isdir(c):
                    return c
            except Exception:
                continue
        return "/"

    def _open_import(self):
        FileOpenPopup(
            palette=self._p(),
            start_dir=self._default_start_dir(),
            on_open=self._do_import,
        ).open()

    def _open_export(self):
        default_name = datetime.now().strftime("transaksi_%Y%m%d_%H%M%S.csv")
        FileSavePopup(
            palette=self._p(),
            start_dir=self._default_start_dir(),
            default_name=default_name,
            on_save=self._do_export,
        ).open()

    @classmethod
    def _map_import_headers(cls, header_row):
        aliases = {
            "date": {"tanggal", "date", "tgl"},
            "description": {
                "deskripsi", "description", "desc", "keterangan", "uraian",
            },
            "category": {"kategori", "category", "cat"},
            "kind": {"jenis", "kind", "type", "tipe"},
            "amount": {
                "jumlah", "jumlah (rp)", "amount", "amount (rp)",
                "nominal", "nilai",
            },
        }
        col_map = {}
        for idx, cell in enumerate(header_row):
            key = (cell or "").strip().lower()
            if not key:
                continue
            for canonical, names in aliases.items():
                if key in names and canonical not in col_map:
                    col_map[canonical] = idx
                    break
        return col_map

    @staticmethod
    def _parse_import_date(raw):
        s = (raw or "").strip()
        if not s:
            return None
        for fmt in (
            "%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d",
            "%d/%m/%y", "%d-%m-%Y", "%d-%m-%y",
        ):
            try:
                return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue
        return None

    @staticmethod
    def _parse_import_kind(raw, was_negative):
        s = (raw or "").strip().lower()
        if s in ("pemasukan", "income", "masuk", "in", "pemasukkan"):
            return "income"
        if s in ("pengeluaran", "expense", "keluar", "out", "pengeluar"):
            return "expense"
        return "expense"

    def _do_import(self, filepath: str):
        text = None
        for enc in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                with open(filepath, "r", encoding=enc, newline="") as f:
                    text = f.read()
                break
            except UnicodeDecodeError:
                continue
            except OSError as exc:
                AlertPopup(
                    self._p(), "Impor Gagal",
                    f"Gagal membaca berkas:\n{exc}",
                ).open()
                return

        if text is None:
            AlertPopup(
                self._p(), "Impor Gagal",
                "Gagal membaca berkas (encoding tidak dikenal).",
            ).open()
            return

        try:
            rows = list(csv.reader(io.StringIO(text)))
        except csv.Error as exc:
            AlertPopup(
                self._p(), "Impor Gagal",
                f"Format CSV tidak valid:\n{exc}",
            ).open()
            return

        if not rows:
            AlertPopup(self._p(), "Impor", "Berkas CSV kosong.").open()
            return

        col_map = self._map_import_headers(rows[0])
        if "date" not in col_map or "amount" not in col_map:
            AlertPopup(
                self._p(), "Impor Gagal",
                "Header kolom tidak dikenali.\n"
                "Pastikan CSV memiliki kolom 'Tanggal' dan 'Jumlah'.",
            ).open()
            return

        imported = 0
        skipped = 0

        def cell(row, canonical):
            idx = col_map.get(canonical)
            if idx is None or idx >= len(row):
                return ""
            return (row[idx] or "").strip()

        for row in rows[1:]:
            if not row or not any((c or "").strip() for c in row):
                continue
            try:
                date_str = self._parse_import_date(cell(row, "date"))
                raw_amount = cell(row, "amount")
                amount_val = _parse_amount(raw_amount)
                desc = cell(row, "description")
                if not date_str or amount_val is None or not desc:
                    skipped += 1
                    continue
                was_neg = amount_val < 0
                kind = self._parse_import_kind(
                    cell(row, "kind"), was_neg
                )
                category = cell(row, "category") or "Umum"

                self.store.add(
                    Transaction(
                        id=str(uuid.uuid4()),
                        date=date_str,
                        description=desc,
                        category=category,
                        kind=kind,
                        amount=abs(amount_val),
                    )
                )
                imported += 1
            except Exception:
                skipped += 1
                continue

        if imported == 0:
            AlertPopup(
                self._p(), "Impor",
                f"Tidak ada transaksi valid yang diimpor.\n"
                f"{skipped} baris dilewati.",
            ).open()
            return

        self._refresh()
        msg = f"{imported} transaksi berhasil diimpor."
        if skipped > 0:
            msg += f"\n{skipped} baris dilewati (data tidak valid)."
        AlertPopup(self._p(), "Impor Berhasil", msg).open()

    def _do_export(self, filepath: str):
        transactions = self._get_filtered_transactions()
        if not transactions:
            AlertPopup(
                self._p(), "Ekspor",
                "Tidak ada data untuk diekspor.\n"
                "(Filter aktif tidak menyisakan transaksi.)",
            ).open()
            return

        try:
            with open(filepath, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(
                    ["Tanggal", "Deskripsi", "Kategori", "Jenis",
                     "Jumlah (Rp)"]
                )
                for t in transactions:
                    signed = t.amount if t.kind == "income" else -t.amount
                    amount_out = (
                        int(signed)
                        if float(signed).is_integer() else signed
                    )
                    writer.writerow([
                        t.date,
                        t.description,
                        t.category,
                        "Pemasukan" if t.kind == "income" else "Pengeluaran",
                        amount_out,
                    ])
        except OSError as exc:
            AlertPopup(
                self._p(), "Ekspor Gagal",
                f"Gagal menulis berkas:\n{exc}",
            ).open()
            return

        AlertPopup(
            self._p(), "Ekspor Berhasil",
            f"{len(transactions)} transaksi berhasil diekspor ke:\n"
            f"{filepath}",
        ).open()

    # ---------- Filter handlers ----------
    def _on_search_changed(self, instance, value):
        Clock.unschedule(self._debounced_refresh)
        Clock.schedule_once(self._debounced_refresh, 0.25)

    def _debounced_refresh(self, dt):
        self._refresh()

    def _on_filter_changed(self, instance, value):
        self._refresh()

    def _reset_filters(self):
        self.search_input.unbind(text=self._on_search_changed)
        for w in (
            self.filter_year, self.filter_month, self.filter_category,
        ):
            w.unbind(text=self._on_filter_changed)

        self.search_input.text = ""
        self.filter_year.text = "Semua Tahun"
        self.filter_month.text = "Semua Bulan"
        self.filter_category.text = "Semua Kategori"

        self.search_input.bind(text=self._on_search_changed)
        for w in (
            self.filter_year, self.filter_month, self.filter_category,
        ):
            w.bind(text=self._on_filter_changed)

        self._refresh()

    def _get_filtered_transactions(self):
        keyword = (self.search_input.text or "").strip().lower()
        cat_filter = self.filter_category.text or "Semua Kategori"
        apply_cat = cat_filter and cat_filter != "Semua Kategori"

        year_value = (
            None if self.filter_year.text == "Semua Tahun"
            else self.filter_year.text
        )
        month_value = None
        if self.filter_month.text and self.filter_month.text != "Semua Bulan":
            month_value = self.filter_month.text.split(" ")[0]

        result = []
        for t in self.store.all():
            if keyword and (
                keyword not in (t.description or "").lower()
                and keyword not in (t.category or "").lower()
            ):
                continue
            if apply_cat and t.category != cat_filter:
                continue
            t_year, t_month = _extract_year_month(t.date)
            if year_value and t_year != year_value:
                continue
            if month_value and t_month != month_value:
                continue
            result.append(t)
        return result

    # ---------- Refresh ----------
    def _refresh(self):
        self._refresh_year_filter()
        self._refresh_category_filter()

        filtered = self._get_filtered_transactions()
        self._update_summary_cards(filtered)
        self._fill_list(filtered)

    def _update_summary_cards(self, transactions):
        income = sum(t.amount for t in transactions if t.kind == "income")
        expense = sum(t.amount for t in transactions if t.kind == "expense")
        balance = income - expense

        if hasattr(self, "_card_balance_lbl"):
            self._card_balance_lbl.text = _format_rupiah(balance)
        if hasattr(self, "_card_income_lbl"):
            self._card_income_lbl.text = _format_rupiah(income)
        if hasattr(self, "_card_expense_lbl"):
            self._card_expense_lbl.text = _format_rupiah(expense)

    def _refresh_year_filter(self):
        current = self.filter_year.text
        years = set()
        for t in self.store.all():
            year, _ = _extract_year_month(t.date)
            if year:
                years.add(year)
        values = ["Semua Tahun"] + sorted(years, reverse=True)

        self.filter_year.unbind(text=self._on_filter_changed)
        self.filter_year.values = values
        if current in values:
            self.filter_year.text = current
        else:
            self.filter_year.text = "Semua Tahun"
        self.filter_year.bind(text=self._on_filter_changed)

    def _refresh_category_filter(self):
        current = self.filter_category.text
        categories = sorted({
            t.category for t in self.store.all() if t.category
        })
        values = ["Semua Kategori"] + categories

        self.filter_category.unbind(text=self._on_filter_changed)
        self.filter_category.values = values
        if current in values:
            self.filter_category.text = current
        else:
            self.filter_category.text = "Semua Kategori"
        self.filter_category.bind(text=self._on_filter_changed)

    def _fill_list(self, transactions):
        self.list_container.clear_widgets()
        p = self._p()

        if not transactions:
            empty = Label(
                text="Belum ada transaksi.\n"
                     "Tekan 'Tambah Transaksi' untuk mulai mencatat.",
                font_size=sp(13),
                color=_rgba(p["text_muted"]),
                size_hint_y=None,
                height=dp(80),
                halign="center",
                valign="middle",
            )
            empty.bind(
                size=lambda l, s: setattr(l, "text_size", (l.width, None))
            )
            self.list_container.add_widget(empty)
            return

        for t in transactions:
            row = TransactionRow(
                palette=p,
                transaction=t,
                on_edit=self._open_edit_form,
                on_delete=self._open_delete_confirm,
            )
            self.list_container.add_widget(row)

    # ---------- Rebuild untuk pergantian tema ----------
    def rebuild(self):
        state = {
            "search": (
                self.search_input.text
                if hasattr(self, "search_input") else ""
            ),
            "year": (
                self.filter_year.text
                if hasattr(self, "filter_year") else "Semua Tahun"
            ),
            "month": (
                self.filter_month.text
                if hasattr(self, "filter_month") else "Semua Bulan"
            ),
            "category": (
                self.filter_category.text
                if hasattr(self, "filter_category") else "Semua Kategori"
            ),
        }
        self._build_ui()
        self._refresh()

        try:
            if hasattr(self, "search_input"):
                self.search_input.text = state["search"]
            if (hasattr(self, "filter_year")
                    and state["year"] in (self.filter_year.values or [])):
                self.filter_year.text = state["year"]
            if (hasattr(self, "filter_month")
                    and state["month"] in (self.filter_month.values or [])):
                self.filter_month.text = state["month"]
            if (hasattr(self, "filter_category")
                    and state["category"] in (self.filter_category.values or [])):
                self.filter_category.text = state["category"]
        except Exception:
            pass
        self._refresh()


# ============================================================
# App
# ============================================================
class KoinMintApp(App):
    """Entry point Kivy untuk KoinMint."""

    title = f"{APP_NAME} - {APP_VERSION}"
    current_theme = StringProperty("light")

    def build(self):
        self.name = APP_SLUG
        self.store = TransactionStore()

        self._settings = None
        try:
            settings_path = os.path.join(
                self.user_data_dir, "settings.json"
            )
            os.makedirs(self.user_data_dir, exist_ok=True)
            self._settings = JsonStore(settings_path)
            if self._settings.exists("prefs"):
                theme = self._settings.get("prefs").get("theme", "light")
                if theme in ("light", "dark"):
                    self.current_theme = theme
        except Exception:
            self._settings = None

        if _is_android():
            Window.softinput_mode = "below_target"
        else:
            Window.size = (420, 820)

        self.screen = MainScreen(self)
        return self.screen

    def get_palette(self) -> dict:
        return (
            DARK_PALETTE if self.current_theme == "dark"
            else LIGHT_PALETTE
        )

    def toggle_theme(self):
        self.current_theme = (
            "dark" if self.current_theme == "light" else "light"
        )
        if self._settings is not None:
            try:
                self._settings.put("prefs", theme=self.current_theme)
            except Exception:
                pass
        self.screen.rebuild()


if __name__ == "__main__":
    KoinMintApp().run()