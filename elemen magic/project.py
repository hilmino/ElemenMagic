"""Aplikasi desktop Tkinter ELEMENMAGIC.COM terhubung ke SQLite (db.py).

Implementasi 6 halaman dari desain Figma:
1. halaman_login       (Desktop - 1)
2. halaman_daftar      (Desktop - 2)
3. halaman_beranda     (Desktop - 3)
4. halaman_keranjang   (Desktop - 4)
5. halaman_pembayaran  (Desktop - 5)
6. halaman_berhasil    (Desktop - 6)
"""

from __future__ import annotations

import os
import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox
from typing import Callable, Optional

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageTk

import db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")

# Dimensi desain Figma (4116 x 2927) diskalakan proporsional ke 1024 x 728
DESIGN_W = 4116
DESIGN_H = 2927
WIN_W = 1024
WIN_H = 728
SCALE = WIN_W / DESIGN_W

# Palet warna persis dari Figma
COLOR_BAR = "#404040"
COLOR_WHITE = "#ffffff"
COLOR_FOOTER = "#fffafa"
COLOR_CARD = "#d9d9d9"
COLOR_PANEL_INNER = "#9e9e9e"
COLOR_BTN_DARK = "#574b4b"
COLOR_BTN_TEXT = "#d0d0d0"
COLOR_GOLD_LINK = "#d2a23c"
COLOR_GOLD_CRUMB = "#c8a60e"
COLOR_GOLD_PRICE = "#c7a200"
COLOR_MAROON = "#310406"
COLOR_RED = "#d90000"
COLOR_RED_BRIGHT = "#fc0000"
COLOR_CART_PILL = "#9c968b"  # #2e2107 @ 45% di atas header #d9d9d9
COLOR_BLACK = "#000000"
COLOR_BORDER_ALT = "#0b0b0b"

# Rasio crop sumber gambar dari spesifikasi Figma (normalized u0, v0, u1, v1)
CROP_SPECS = {
    "seri1": (0.1080, 0.4672, 0.8932, 0.8826),
    "seri2_black": (0.1397, 0.0550, 0.8603, 0.4360),
    "seri2_white": (0.0912, 0.4750, 0.9093, 0.9075),
    "novastra25": (0.0974, 0.1642, 0.9029, 0.7648),
}


def px(val: float) -> int:
    """Konversi koordinat Figma ke piksel layar."""
    return int(round(val * SCALE))


def format_rp(amount: int) -> str:
    """Format angka integer menjadi 'Rp 195.000'."""
    return f"Rp {int(amount):,}".replace(",", ".")


def load_pil_font(filename_candidates: list[str], size: int) -> ImageFont.FreeTypeFont:
    fonts_dir = r"C:\Windows\Fonts"
    for name in filename_candidates:
        path = os.path.join(fonts_dir, name)
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                pass
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Helper gambar & rendering anti-alias berbasis Pillow
# ---------------------------------------------------------------------------


def make_newspaper_bg(width: int, height: int) -> ImageTk.PhotoImage:
    """Buat latar belakang tekstur koran opacity 16% di atas putih."""
    path = os.path.join(ASSETS_DIR, "bg_newspaper.png")
    bg = Image.new("RGBA", (width, height), (255, 255, 255, 255))
    if os.path.exists(path):
        src = Image.open(path).convert("RGBA")
        # Sesuaikan ukuran proporsional (cover)
        fitted = ImageOps.fit(src, (width, height), method=Image.Resampling.LANCZOS)
        r, g, b, a = fitted.split()
        a = a.point(lambda x: int(x * 0.16))
        fitted = Image.merge("RGBA", (r, g, b, a))
        bg.alpha_composite(fitted)
    return ImageTk.PhotoImage(bg)


def make_circle_image(
    filename: str, width: int, height: int, keep_alpha: bool = True
) -> ImageTk.PhotoImage:
    path = os.path.join(ASSETS_DIR, filename)
    src = Image.open(path).convert("RGBA")
    resized = src.resize((width, height), Image.Resampling.LANCZOS)
    if not keep_alpha:
        mask = Image.new("L", (width * 2, height * 2), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, width * 2 - 1, height * 2 - 1), fill=255)
        mask = mask.resize((width, height), Image.Resampling.LANCZOS)
        resized.putalpha(mask)
    return ImageTk.PhotoImage(resized)


def make_opacity_image(
    filename: str, width: int, height: int, opacity: float = 1.0
) -> ImageTk.PhotoImage:
    path = os.path.join(ASSETS_DIR, filename)
    src = Image.open(path).convert("RGBA").resize(
        (width, height), Image.Resampling.LANCZOS
    )
    if opacity < 1.0:
        r, g, b, a = src.split()
        a = a.point(lambda x: int(x * opacity))
        src = Image.merge("RGBA", (r, g, b, a))
    return ImageTk.PhotoImage(src)


def make_rounded_rect(
    width: int,
    height: int,
    radius: int,
    fill: str,
    outline: Optional[str] = None,
    border: int = 0,
    opacity: float = 1.0,
) -> ImageTk.PhotoImage:
    """Gambar rounded rectangle anti-alias (4x supersampled)."""
    ss = 4
    w, h = max(1, width * ss), max(1, height * ss)
    r = max(0, min(radius * ss, min(w, h) // 2))
    bw = max(0, border * ss)

    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    fill_rgba = _hex_to_rgba(fill, opacity)
    outline_rgba = _hex_to_rgba(outline, 1.0 if outline else 0.0) if outline else None

    if bw > 0 and outline_rgba:
        inset = bw / 2
        draw.rounded_rectangle(
            (inset, inset, w - inset - 1, h - inset - 1),
            radius=r,
            fill=fill_rgba,
            outline=outline_rgba,
            width=bw,
        )
    else:
        draw.rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=fill_rgba)

    img = img.resize((width, height), Image.Resampling.LANCZOS)
    return ImageTk.PhotoImage(img)


def make_rounded_product_image(
    filename: str,
    crop_mode: str,
    width: int,
    height: int,
    radius: int = 14,
    border: int = 2,
    border_color: str = "#000000",
) -> ImageTk.PhotoImage:
    """Potong gambar produk sesuai spesifikasi Figma dan beri mask + border rounded."""
    path = os.path.join(ASSETS_DIR, filename)
    src = Image.open(path).convert("RGBA")
    sw, sh = src.size

    if crop_mode in CROP_SPECS:
        u0, v0, u1, v1 = CROP_SPECS[crop_mode]
        box = (
            max(0, int(sw * u0)),
            max(0, int(sh * v0)),
            min(sw, int(sw * u1)),
            min(sh, int(sh * v1)),
        )
        cropped = src.crop(box)
        cropped = ImageOps.fit(
            cropped, (width, height), method=Image.Resampling.LANCZOS
        )
    else:
        cropped = ImageOps.fit(src, (width, height), method=Image.Resampling.LANCZOS)

    ss = 4
    w, h = width * ss, height * ss
    r = max(0, min(radius * ss, min(w, h) // 2))
    bw = max(0, border * ss)

    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=255)
    mask = mask.resize((width, height), Image.Resampling.LANCZOS)

    out = Image.new("RGBA", (width, height), (255, 255, 255, 0))
    out.paste(cropped, (0, 0), mask)

    if bw > 0:
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        inset = bw / 2
        ImageDraw.Draw(overlay).rounded_rectangle(
            (inset, inset, w - inset - 1, h - inset - 1),
            radius=r,
            outline=_hex_to_rgba(border_color, 1.0),
            width=bw,
        )
        overlay = overlay.resize((width, height), Image.Resampling.LANCZOS)
        out.alpha_composite(overlay)

    return ImageTk.PhotoImage(out)


def make_new_artikel_banner_text(width: int, height: int) -> ImageTk.PhotoImage:
    """Render teks italic transparan 'NEW ARTIKEL!!' persis di atas banner #574b4b."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = load_pil_font(["segoeuiz.ttf", "arialbi.ttf", "impact.ttf"], int(height * 0.62))
    text = "NEW ARTIKEL!!"
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x = (width - tw) // 2 - bbox[0]
    y = (height - th) // 2 - bbox[1]
    # Coral #fe8062 @ 32% opacity (kontras halus seperti screenshot Figma)
    draw.text((x, y), text, font=font, fill=(254, 128, 98, 82))
    return ImageTk.PhotoImage(img)


def make_icon_mail(size: int = 22) -> ImageTk.PhotoImage:
    ss = 4
    s = size * ss
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lw = max(2, int(s * 0.065))
    pad_x, pad_y = int(s * 0.1), int(s * 0.2)
    d.rounded_rectangle(
        (pad_x, pad_y, s - pad_x, s - pad_y),
        radius=int(s * 0.08),
        outline=(20, 20, 20, 255),
        width=lw,
    )
    d.line(
        [(pad_x + lw, pad_y + lw), (s // 2, int(s * 0.54)), (s - pad_x - lw, pad_y + lw)],
        fill=(20, 20, 20, 255),
        width=lw,
        joint="curve",
    )
    return ImageTk.PhotoImage(img.resize((size, size), Image.Resampling.LANCZOS))


def make_icon_phone(size: int = 22) -> ImageTk.PhotoImage:
    ss = 4
    s = size * ss
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lw = max(2, int(s * 0.065))
    pts = [
        (s * 0.28, s * 0.16),
        (s * 0.18, s * 0.25),
        (s * 0.22, s * 0.44),
        (s * 0.36, s * 0.64),
        (s * 0.56, s * 0.78),
        (s * 0.75, s * 0.82),
        (s * 0.84, s * 0.72),
        (s * 0.72, s * 0.58),
        (s * 0.60, s * 0.64),
        (s * 0.46, s * 0.54),
        (s * 0.36, s * 0.40),
        (s * 0.42, s * 0.28),
    ]
    d.polygon([(int(x), int(y)) for x, y in pts], outline=(20, 20, 20, 255), width=lw)
    return ImageTk.PhotoImage(img.resize((size, size), Image.Resampling.LANCZOS))


def make_icon_eye(size: int = 22, hidden: bool = True) -> ImageTk.PhotoImage:
    ss = 4
    s = size * ss
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lw = max(2, int(s * 0.065))
    # Lengkung mata atas dan bawah
    d.arc((s * 0.08, s * 0.18, s * 0.92, s * 0.88), start=195, end=345, fill=(20, 20, 20, 255), width=lw)
    d.arc((s * 0.08, s * 0.12, s * 0.92, s * 0.82), start=15, end=165, fill=(20, 20, 20, 255), width=lw)
    r = s * 0.12
    cx, cy = s / 2, s / 2
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(20, 20, 20, 255), width=lw)
    if hidden:
        d.line((s * 0.16, s * 0.16, s * 0.84, s * 0.84), fill=(20, 20, 20, 255), width=lw)
    return ImageTk.PhotoImage(img.resize((size, size), Image.Resampling.LANCZOS))


def make_icon_cart(size: int = 24) -> ImageTk.PhotoImage:
    ss = 4
    s = size * ss
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lw = max(2, int(s * 0.07))
    # Pegangan & badan keranjang
    d.line(
        [
            (s * 0.08, s * 0.18),
            (s * 0.22, s * 0.18),
            (s * 0.32, s * 0.62),
            (s * 0.78, s * 0.62),
            (s * 0.88, s * 0.28),
            (s * 0.25, s * 0.28),
        ],
        fill=(15, 15, 15, 255),
        width=lw,
        joint="curve",
    )
    # Roda
    wr = s * 0.065
    for cx in (s * 0.38, s * 0.72):
        cy = s * 0.79
        d.ellipse((cx - wr, cy - wr, cx + wr, cy + wr), outline=(15, 15, 15, 255), width=lw)
    return ImageTk.PhotoImage(img.resize((size, size), Image.Resampling.LANCZOS))


def _hex_to_rgba(hex_color: str, opacity: float = 1.0) -> tuple[int, int, int, int]:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (r, g, b, int(max(0.0, min(1.0, opacity)) * 255))


# ---------------------------------------------------------------------------
# Kelas Utama Aplikasi
# ---------------------------------------------------------------------------


class ElemenMagicApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("ELEMENMAGIC.COM — Streetwear Store")
        self.root.geometry(f"{WIN_W}x{WIN_H}")
        self.root.resizable(False, False)
        self.root.configure(bg=COLOR_WHITE)

        # Tengah layar
        self.root.update_idletasks()
        sx = max(0, (self.root.winfo_screenwidth() - WIN_W) // 2)
        sy = max(0, (self.root.winfo_screenheight() - WIN_H) // 2 - 20)
        self.root.geometry(f"{WIN_W}x{WIN_H}+{sx}+{sy}")

        # Inisialisasi database SQLite (skema Bahasa Indonesia)
        db.inisialisasi_db()

        # State aplikasi
        self.current_user: Optional[dict] = None
        self.last_order: Optional[dict] = None
        self.checkout_draft: dict[str, str] = {}
        self.selected_payment: str = "Transfer via BRI"

        # Referensi gambar & timer (mencegah GC & bocor callback)
        self._images: list[ImageTk.PhotoImage] = []
        self._after_ids: list[str] = []

        # Pilih keluarga font terbaik yang tersedia
        available = set(tkfont.families(self.root))
        self.font_ui = "Poppins" if "Poppins" in available else "Segoe UI"
        self.font_display = "Racing Sans One" if "Racing Sans One" in available else "Segoe UI"
        self.font_heading = "Prosto One" if "Prosto One" in available else "Bahnschrift"

        # Pre-generate background koran (dipakai di semua halaman)
        self._bg_img = make_newspaper_bg(WIN_W, px(2800))

        # Container halaman aktif
        self.page_frame = tk.Frame(self.root, width=WIN_W, height=WIN_H, bg=COLOR_WHITE)
        self.page_frame.pack(fill="both", expand=True)

        # Mulai dari Halaman Login (Desktop - 1)
        halaman_login(self)

    def keep_img(self, img: ImageTk.PhotoImage) -> ImageTk.PhotoImage:
        self._images.append(img)
        return img

    def schedule(self, ms: int, callback: Callable[[], None]) -> str:
        aid = self.root.after(ms, callback)
        self._after_ids.append(aid)
        return aid

    def clear_page(self) -> tk.Canvas:
        """Hapus halaman sebelumnya, hentikan timer, dan buat canvas dasar."""
        for aid in self._after_ids:
            try:
                self.root.after_cancel(aid)
            except Exception:
                pass
        self._after_ids.clear()
        self._images.clear()

        for widget in self.page_frame.winfo_children():
            widget.destroy()

        canvas = tk.Canvas(
            self.page_frame,
            width=WIN_W,
            height=WIN_H,
            bg=COLOR_WHITE,
            highlightthickness=0,
            bd=0,
        )
        canvas.place(x=0, y=0)

        # Background tekstur koran (y=62..2862)
        canvas.create_image(0, px(62), image=self._bg_img, anchor="nw")
        # Top bar #404040
        canvas.create_rectangle(0, 0, WIN_W, px(65), fill=COLOR_BAR, outline="")
        return canvas

    def draw_footer(self, canvas: tk.Canvas, show_logout: bool = False) -> None:
        """Gambar footer standar ELEMENMAGIC.COM + bottom bar #404040."""
        fy = px(2473)
        canvas.create_rectangle(0, fy, WIN_W, px(2862), fill=COLOR_FOOTER, outline="")
        canvas.create_line(0, fy, WIN_W, fy, fill=COLOR_BLACK, width=3)
        canvas.create_text(
            WIN_W // 2,
            px(2668),
            text="ELEMENMAGIC.COM",
            fill=COLOR_BLACK,
            font=(self.font_ui, -18),
        )
        if show_logout and self.current_user:
            user_text = f"{self.current_user['nama_lengkap']}"
            canvas.create_text(
                px(120),
                px(2668),
                text=user_text,
                fill="#555555",
                font=(self.font_ui, -12),
                anchor="w",
            )
            logout_id = canvas.create_text(
                WIN_W - px(120),
                px(2668),
                text="Keluar",
                fill=COLOR_RED,
                font=(self.font_ui, -14, "bold"),
                anchor="e",
            )
            canvas.tag_bind(logout_id, "<Button-1>", lambda _e: self.logout())
            canvas.tag_bind(logout_id, "<Enter>", lambda _e: canvas.config(cursor="hand2"))
            canvas.tag_bind(logout_id, "<Leave>", lambda _e: canvas.config(cursor=""))

        canvas.create_rectangle(0, px(2862), WIN_W, WIN_H + 2, fill=COLOR_BAR, outline="")

    def draw_header(self, canvas: tk.Canvas, active: str = "beranda") -> None:
        """Gambar header navigasi (Desktop 3, 4, 5, 6)."""
        header_bottom = px(342)
        canvas.create_rectangle(0, px(65), WIN_W, header_bottom, fill=COLOR_CARD, outline="")
        # Re-draw top dark bar agar tetap di atas
        canvas.create_rectangle(0, 0, WIN_W, px(65), fill=COLOR_BAR, outline="")
        canvas.create_line(0, header_bottom, WIN_W, header_bottom, fill=COLOR_BLACK, width=2)

        # Logo bundar + nama brand
        logo_size = px(200)
        logo_img = self.keep_img(make_circle_image("logo_header.png", logo_size, logo_size))
        logo_id = canvas.create_image(px(63), px(65) + 4, image=logo_img, anchor="nw")
        brand_id = canvas.create_text(
            px(302),
            px(210),
            text="ELEMENMAGIC.COM",
            fill=COLOR_BLACK,
            font=(self.font_ui, -18, "bold"),
            anchor="w",
        )
        for item in (logo_id, brand_id):
            canvas.tag_bind(item, "<Button-1>", lambda _e: halaman_beranda(self))
            canvas.tag_bind(item, "<Enter>", lambda _e: canvas.config(cursor="hand2"))
            canvas.tag_bind(item, "<Leave>", lambda _e: canvas.config(cursor=""))

        # Nav: Beranda & Koleksi
        beranda_id = canvas.create_text(
            px(1555),
            px(274),
            text="Beranda",
            fill=COLOR_BLACK,
            font=(self.font_ui, -16),
        )
        if active == "beranda":
            canvas.create_line(px(1415), px(312), px(1690), px(312), fill=COLOR_BLACK, width=1.5)

        koleksi_id = canvas.create_text(
            px(2355),
            px(274),
            text="Koleksi",
            fill=COLOR_BLACK,
            font=(self.font_ui, -16),
        )
        for item in (beranda_id, koleksi_id):
            canvas.tag_bind(item, "<Button-1>", lambda _e: halaman_beranda(self))
            canvas.tag_bind(item, "<Enter>", lambda _e: canvas.config(cursor="hand2"))
            canvas.tag_bind(item, "<Leave>", lambda _e: canvas.config(cursor=""))

        # Tombol pill Keranjang + icon + badge jumlah item dari DB
        pill_x, pill_y = px(3156), px(127)
        pill_w, pill_h = px(848), px(147)
        pill_img = self.keep_img(
            make_rounded_rect(
                pill_w, pill_h, radius=pill_h // 2, fill=COLOR_CART_PILL, outline=COLOR_BLACK, border=2
            )
        )
        pill_bg = canvas.create_image(pill_x, pill_y, image=pill_img, anchor="nw")

        # Oval icon background di kiri pill
        ov_x, ov_y, ov_w, ov_h = px(3202), px(144), px(176), px(112)
        oval_id = canvas.create_oval(
            ov_x, ov_y, ov_x + ov_w, ov_y + ov_h, fill="#b7ae9f", outline=COLOR_BLACK, width=1.5
        )
        cart_icon = self.keep_img(make_icon_cart(px(108)))
        icon_id = canvas.create_image(
            ov_x + ov_w // 2, ov_y + ov_h // 2, image=cart_icon, anchor="center"
        )
        cart_lbl = canvas.create_text(
            px(3430),
            pill_y + pill_h // 2,
            text="Keranjang",
            fill=COLOR_BLACK,
            font=(self.font_ui, -18, "bold"),
            anchor="w",
        )

        # Badge live count jika ada item di keranjang
        count = db.hitung_jumlah_keranjang(self.current_user["id"] if self.current_user else None)
        clickable_items = [pill_bg, oval_id, icon_id, cart_lbl]
        if count > 0:
            bx, by, br = pill_x + pill_w - 8, pill_y + 4, 11
            b_oval = canvas.create_oval(
                bx - br, by - br, bx + br, by + br, fill=COLOR_RED, outline=COLOR_WHITE, width=1.5
            )
            b_txt = canvas.create_text(
                bx, by, text=str(count), fill=COLOR_WHITE, font=(self.font_ui, -11, "bold")
            )
            clickable_items.extend([b_oval, b_txt])

        for item in clickable_items:
            canvas.tag_bind(item, "<Button-1>", lambda _e: halaman_keranjang(self))
            canvas.tag_bind(item, "<Enter>", lambda _e: canvas.config(cursor="hand2"))
            canvas.tag_bind(item, "<Leave>", lambda _e: canvas.config(cursor=""))

    def make_rounded_entry(
        self,
        canvas: tk.Canvas,
        x: int,
        y: int,
        width: int,
        height: int,
        radius: int = 16,
        border: int = 2,
        border_color: str = COLOR_BLACK,
        show: str = "",
        initial_value: str = "",
        font_size: int = -15,
        icon_img: Optional[ImageTk.PhotoImage] = None,
        toggle_password: bool = False,
    ) -> tk.Entry:
        """Buat kotak input rounded putih dengan tk.Entry transparan di dalamnya."""
        bg_img = self.keep_img(
            make_rounded_rect(width, height, radius=radius, fill=COLOR_WHITE, outline=border_color, border=border)
        )
        canvas.create_image(x, y, image=bg_img, anchor="nw")

        right_pad = 40 if (icon_img or toggle_password) else 16
        entry = tk.Entry(
            canvas,
            font=(self.font_ui, font_size if font_size < 0 else -font_size),
            bg=COLOR_WHITE,
            fg=COLOR_BLACK,
            insertbackground=COLOR_BLACK,
            relief="flat",
            bd=0,
            highlightthickness=0,
            show=show,
        )
        if initial_value:
            entry.insert(0, initial_value)
        canvas.create_window(
            x + 16, y + height // 2, width=width - 16 - right_pad, height=height - 10, window=entry, anchor="w"
        )

        if toggle_password:
            state = {"hidden": True}
            eye_closed = self.keep_img(make_icon_eye(22, hidden=True))
            eye_open = self.keep_img(make_icon_eye(22, hidden=False))
            icon_id = canvas.create_image(x + width - 26, y + height // 2, image=eye_closed, anchor="center")

            def _toggle(_e=None):
                state["hidden"] = not state["hidden"]
                entry.config(show="•" if state["hidden"] else "")
                canvas.itemconfig(icon_id, image=eye_closed if state["hidden"] else eye_open)

            canvas.tag_bind(icon_id, "<Button-1>", _toggle)
            canvas.tag_bind(icon_id, "<Enter>", lambda _e: canvas.config(cursor="hand2"))
            canvas.tag_bind(icon_id, "<Leave>", lambda _e: canvas.config(cursor=""))
        elif icon_img is not None:
            canvas.create_image(x + width - 26, y + height // 2, image=icon_img, anchor="center")

        return entry

    def make_rounded_button(
        self,
        canvas: tk.Canvas,
        x: int,
        y: int,
        width: int,
        height: int,
        text: str,
        command: Callable[[], None],
        radius: int = 16,
        fill: str = COLOR_BTN_DARK,
        text_color: str = COLOR_WHITE,
        outline: Optional[str] = COLOR_BLACK,
        border: int = 2,
        font_spec: Optional[tuple] = None,
    ) -> list[int]:
        """Gambar tombol pill/rounded anti-alias dengan efek hover."""
        normal_img = self.keep_img(
            make_rounded_rect(width, height, radius=radius, fill=fill, outline=outline, border=border)
        )
        hover_img = self.keep_img(
            make_rounded_rect(width, height, radius=radius, fill="#6a5c5c", outline=outline, border=border)
        )
        bg_id = canvas.create_image(x, y, image=normal_img, anchor="nw")
        lbl_id = canvas.create_text(
            x + width // 2,
            y + height // 2,
            text=text,
            fill=text_color,
            font=font_spec or (self.font_display, 14, "bold italic"),
        )
        for item in (bg_id, lbl_id):
            canvas.tag_bind(item, "<Button-1>", lambda _e: command())
            canvas.tag_bind(item, "<Enter>", lambda _e: (canvas.config(cursor="hand2"), canvas.itemconfig(bg_id, image=hover_img)))
            canvas.tag_bind(item, "<Leave>", lambda _e: (canvas.config(cursor=""), canvas.itemconfig(bg_id, image=normal_img)))
        return [bg_id, lbl_id]

    def logout(self) -> None:
        self.current_user = None
        self.last_order = None
        self.checkout_draft.clear()
        halaman_login(self)


# ---------------------------------------------------------------------------
# HALAMAN 1: LOGIN (Desktop - 1)
# ---------------------------------------------------------------------------


def halaman_login(app: ElemenMagicApp) -> None:
    canvas = app.clear_page()
    app.draw_footer(canvas, show_logout=False)

    # Kartu abu-abu rounded di tengah
    cx, cy, cw, ch = px(1269), px(549), px(1578), px(1775)
    card_img = app.keep_img(make_rounded_rect(cw, ch, radius=px(65), fill=COLOR_CARD))
    canvas.create_image(cx, cy, image=card_img, anchor="nw")

    # Logo bulat di atas kartu
    lw, lh = px(478), px(436)
    logo_img = app.keep_img(make_circle_image("logo_login.png", lw, lh))
    canvas.create_image(px(1819), px(671), image=logo_img, anchor="nw")

    # Field Email
    canvas.create_text(
        px(1515), px(1158), text="Email", fill=COLOR_BLACK, font=(app.font_ui, -16), anchor="w"
    )
    mail_icon = app.keep_img(make_icon_mail(22))
    email_entry = app.make_rounded_entry(
        canvas,
        x=px(1462),
        y=px(1216),
        width=px(1191),
        height=px(169),
        radius=px(60),
        border=2,
        icon_img=mail_icon,
    )

    # Field Password
    canvas.create_text(
        px(1515), px(1495), text="Password", fill=COLOR_BLACK, font=(app.font_ui, -16), anchor="w"
    )
    pass_entry = app.make_rounded_entry(
        canvas,
        x=px(1462),
        y=px(1551),
        width=px(1191),
        height=px(169),
        radius=px(60),
        border=2,
        show="•",
        toggle_password=True,
    )

    def do_login() -> None:
        ok, msg, user = db.masuk_pengguna(email_entry.get(), pass_entry.get())
        if not ok:
            messagebox.showerror("Login Gagal", msg, parent=app.root)
            return
        app.current_user = user
        app.checkout_draft.clear()
        halaman_beranda(app)

    # Tombol MASUK SEKARANG
    app.make_rounded_button(
        canvas,
        x=px(1462),
        y=px(1887),
        width=px(1191),
        height=px(169),
        text="MASUK SEKARANG",
        command=do_login,
        radius=px(70),
        fill=COLOR_BTN_DARK,
        text_color=COLOR_WHITE,
        outline=COLOR_BLACK,
        border=2,
        font_spec=(app.font_display, -18, "bold italic"),
    )

    # Link Daftar Sekarang (terpusat rapi tanpa tabrakan)
    canvas.create_text(
        px(2050),
        px(2175),
        text="Belum punya akun?",
        fill=COLOR_BLACK,
        font=(app.font_ui, -15),
        anchor="e",
    )
    daftar_link = canvas.create_text(
        px(2078),
        px(2175),
        text="Daftar Sekarang",
        fill=COLOR_GOLD_LINK,
        font=(app.font_ui, -15, "bold"),
        anchor="w",
    )
    canvas.tag_bind(daftar_link, "<Button-1>", lambda _e: halaman_daftar(app))
    canvas.tag_bind(daftar_link, "<Enter>", lambda _e: canvas.config(cursor="hand2"))
    canvas.tag_bind(daftar_link, "<Leave>", lambda _e: canvas.config(cursor=""))

    # Submit dengan tombol Enter
    email_entry.bind("<Return>", lambda _e: pass_entry.focus_set())
    pass_entry.bind("<Return>", lambda _e: do_login())
    email_entry.focus_set()


# ---------------------------------------------------------------------------
# HALAMAN 2: DAFTAR / REGISTER (Desktop - 2)
# ---------------------------------------------------------------------------


def halaman_daftar(app: ElemenMagicApp) -> None:
    canvas = app.clear_page()
    app.draw_footer(canvas, show_logout=False)

    # Kartu abu-abu rounded tinggi
    card_img = app.keep_img(make_rounded_rect(px(1763), px(2125), radius=px(65), fill=COLOR_CARD))
    canvas.create_image(px(1305), px(192), image=card_img, anchor="nw")

    # Logo bulat di kanan atas kartu
    logo_img = app.keep_img(make_circle_image("logo_register.png", px(313), px(300)))
    canvas.create_image(px(2691), px(256), image=logo_img, anchor="nw")

    # Inputs
    canvas.create_text(
        px(1454), px(530), text="Nama Lengkap", fill=COLOR_BLACK, font=(app.font_ui, -16), anchor="w"
    )
    nama_entry = app.make_rounded_entry(
        canvas, x=px(1385), y=px(596), width=px(1571), height=px(169), radius=px(60), border=2
    )

    canvas.create_text(
        px(1454), px(866), text="No. Hp", fill=COLOR_BLACK, font=(app.font_ui, -16), anchor="w"
    )
    phone_icon = app.keep_img(make_icon_phone(21))
    hp_entry = app.make_rounded_entry(
        canvas,
        x=px(1385),
        y=px(933),
        width=px(1571),
        height=px(169),
        radius=px(60),
        border=2,
        icon_img=phone_icon,
    )

    canvas.create_text(
        px(1454), px(1196), text="Email", fill=COLOR_BLACK, font=(app.font_ui, -16), anchor="w"
    )
    mail_icon = app.keep_img(make_icon_mail(22))
    email_entry = app.make_rounded_entry(
        canvas,
        x=px(1385),
        y=px(1263),
        width=px(1571),
        height=px(169),
        radius=px(60),
        border=2,
        icon_img=mail_icon,
    )

    canvas.create_text(
        px(1454), px(1542), text="Password", fill=COLOR_BLACK, font=(app.font_ui, -16), anchor="w"
    )
    pass_entry = app.make_rounded_entry(
        canvas,
        x=px(1385),
        y=px(1609),
        width=px(1571),
        height=px(169),
        radius=px(60),
        border=2,
        border_color=COLOR_BORDER_ALT,
        show="•",
        toggle_password=True,
    )

    def do_register() -> None:
        ok, msg, user = db.daftar_pengguna(
            nama_entry.get(), hp_entry.get(), email_entry.get(), pass_entry.get()
        )
        if not ok:
            messagebox.showerror("Pendaftaran Gagal", msg, parent=app.root)
            return
        app.current_user = user
        app.checkout_draft.clear()
        messagebox.showinfo("Berhasil", "Akun berhasil dibuat! Selamat berbelanja.", parent=app.root)
        halaman_beranda(app)

    # Tombol DAFTAR
    app.make_rounded_button(
        canvas,
        x=px(1401),
        y=px(1916),
        width=px(1571),
        height=px(169),
        text="DAFTAR",
        command=do_register,
        radius=px(65),
        fill=COLOR_BTN_DARK,
        text_color=COLOR_WHITE,
        outline=COLOR_BLACK,
        border=2,
        font_spec=(app.font_display, -22, "bold italic"),
    )

    # Link Login (terpusat rapi tanpa tabrakan)
    canvas.create_text(
        px(2140),
        px(2192),
        text="Sudah punya akun?",
        fill=COLOR_BLACK,
        font=(app.font_ui, -15),
        anchor="e",
    )
    login_link = canvas.create_text(
        px(2170),
        px(2192),
        text="Login",
        fill=COLOR_GOLD_LINK,
        font=(app.font_ui, -15, "bold"),
        anchor="w",
    )
    canvas.tag_bind(login_link, "<Button-1>", lambda _e: halaman_login(app))
    canvas.tag_bind(login_link, "<Enter>", lambda _e: canvas.config(cursor="hand2"))
    canvas.tag_bind(login_link, "<Leave>", lambda _e: canvas.config(cursor=""))

    pass_entry.bind("<Return>", lambda _e: do_register())
    nama_entry.focus_set()


# ---------------------------------------------------------------------------
# HALAMAN 3: BERANDA / KATALOG (Desktop - 3)
# ---------------------------------------------------------------------------


def halaman_beranda(app: ElemenMagicApp) -> None:
    canvas = app.clear_page()

    # Hero banner gelap di belakang header bawah & di belakang lingkaran El-patron
    bx, by, bw, bh = px(1244), px(404), px(2872), px(530)
    canvas.create_rectangle(bx, by, bx + bw, by + bh, fill=COLOR_BTN_DARK, outline="")

    # Garis putih horizontal dalam banner
    canvas.create_line(px(1289), px(522), WIN_W, px(522), fill=COLOR_WHITE, width=2)
    canvas.create_line(px(1289), px(804), WIN_W, px(804), fill=COLOR_WHITE, width=2)

    # Teks italic translucent "NEW ARTIKEL!!"
    new_art_img = app.keep_img(make_new_artikel_banner_text(px(2660), px(272)))
    canvas.create_image(px(1400), px(528), image=new_art_img, anchor="nw")

    # Teks marquee berjalan di atas & bawah banner
    marquee_str = "EL-PATRON T-SHIRT - " * 12
    top_mq = canvas.create_text(
        px(1289),
        px(462),
        text=marquee_str,
        fill=COLOR_WHITE,
        font=(app.font_heading, -13, "bold"),
        anchor="w",
    )
    bot_mq = canvas.create_text(
        px(1289),
        px(864),
        text=marquee_str,
        fill=COLOR_WHITE,
        font=(app.font_heading, -13, "bold"),
        anchor="w",
    )
    mq_state = {"offset": 0}

    def animate_marquee() -> None:
        if not canvas.winfo_exists():
            return
        mq_state["offset"] = (mq_state["offset"] + 1) % 168
        canvas.coords(top_mq, px(1289) - mq_state["offset"], px(462))
        canvas.coords(bot_mq, px(1289) - mq_state["offset"], px(864))
        app.schedule(45, animate_marquee)

    app.schedule(60, animate_marquee)

    # Gambar lingkaran hero El-patron di kiri (menimpa banner)
    hero_w, hero_h = px(1656), px(1507)
    hero_img = app.keep_img(make_circle_image("hero_elpatron.png", hero_w, hero_h))
    canvas.create_image(px(-273), px(0), image=hero_img, anchor="nw")

    # Header & Footer digambar setelah hero agar header menutup bagian atas lingkaran persis Figma
    app.draw_header(canvas, active="beranda")
    app.draw_footer(canvas, show_logout=True)

    # Tooltip hover harga/stok produk di bawah grid
    tooltip_id = canvas.create_text(
        WIN_W // 2,
        px(2418),
        text="Klik produk untuk menambahkan ke keranjang",
        fill="#666666",
        font=(app.font_ui, -11),
    )

    # 6 Kartu produk diambil langsung dari database SQLite (tabel produk)
    products = db.ambil_semua_produk()
    card_positions = [px(251), px(863), px(1475), px(2087), px(2699), px(3311)]
    card_y = px(1818)
    card_w, card_h = px(520), px(485)

    def on_pick_product(product: dict) -> None:
        if not app.current_user:
            halaman_login(app)
            return
        ok, msg = db.tambah_ke_keranjang(
            app.current_user["id"], product["id"], jumlah=1, ukuran="L"
        )
        if not ok:
            messagebox.showwarning("Stok", msg, parent=app.root)
            return
        halaman_keranjang(app)

    for idx, prod in enumerate(products[:6]):
        x = card_positions[idx]
        normal_card = app.keep_img(
            make_rounded_product_image(
                prod["nama_file_gambar"],
                prod["mode_potong"],
                card_w,
                card_h,
                radius=px(60),
                border=2,
                border_color=COLOR_BLACK,
            )
        )
        hover_card = app.keep_img(
            make_rounded_product_image(
                prod["nama_file_gambar"],
                prod["mode_potong"],
                card_w,
                card_h,
                radius=px(60),
                border=3,
                border_color=COLOR_GOLD_CRUMB,
            )
        )
        img_id = canvas.create_image(x, card_y, image=normal_card, anchor="nw")
        name_id = canvas.create_text(
            x + card_w // 2,
            px(2348),
            text=prod["nama"],
            fill=COLOR_BLACK,
            font=(app.font_heading, -11),
        )

        def bind_card(p=prod, iid=img_id, nid=name_id, nc=normal_card, hc=hover_card) -> None:
            info = f"{p['nama']}  •  {format_rp(p['harga'])}  •  Stok: {p['stok']}  (Klik untuk tambah ke keranjang)"
            for item in (iid, nid):
                canvas.tag_bind(item, "<Button-1>", lambda _e, prod_obj=p: on_pick_product(prod_obj))
                canvas.tag_bind(
                    item,
                    "<Enter>",
                    lambda _e: (
                        canvas.config(cursor="hand2"),
                        canvas.itemconfig(iid, image=hc),
                        canvas.itemconfig(tooltip_id, text=info, fill=COLOR_BLACK),
                    ),
                )
                canvas.tag_bind(
                    item,
                    "<Leave>",
                    lambda _e: (
                        canvas.config(cursor=""),
                        canvas.itemconfig(iid, image=nc),
                        canvas.itemconfig(
                            tooltip_id,
                            text="Klik produk untuk menambahkan ke keranjang",
                            fill="#666666",
                        ),
                    ),
                )

        bind_card()


# ---------------------------------------------------------------------------
# HALAMAN 4: KERANJANG BELANJA (Desktop - 4)
# ---------------------------------------------------------------------------


def halaman_keranjang(app: ElemenMagicApp) -> None:
    if not app.current_user:
        halaman_login(app)
        return

    canvas = app.clear_page()
    app.draw_header(canvas, active="keranjang")
    app.draw_footer(canvas, show_logout=True)

    # Breadcrumb emas
    bc_beranda = canvas.create_text(
        px(163), px(418), text="Beranda", fill=COLOR_GOLD_CRUMB, font=(app.font_ui, -14), anchor="w"
    )
    canvas.tag_bind(bc_beranda, "<Button-1>", lambda _e: halaman_beranda(app))
    canvas.tag_bind(bc_beranda, "<Enter>", lambda _e: canvas.config(cursor="hand2"))
    canvas.tag_bind(bc_beranda, "<Leave>", lambda _e: canvas.config(cursor=""))

    canvas.create_text(
        px(492),
        px(418),
        text="Keranjang Belanja",
        fill=COLOR_GOLD_CRUMB,
        font=(app.font_ui, -14),
        anchor="w",
    )
    canvas.create_line(px(492), px(462), px(997), px(462), fill=COLOR_GOLD_CRUMB, width=1.5)

    # Judul Halaman
    canvas.create_text(
        px(148),
        px(555),
        text="Keranjang Belanja",
        fill=COLOR_BLACK,
        font=(app.font_heading, -20, "bold"),
        anchor="w",
    )

    items = db.ambil_item_keranjang(app.current_user["id"])
    summary = db.hitung_ringkasan_pesanan(items)

    # Area daftar item keranjang (kiri)
    list_x, list_y = px(87), px(661)
    list_w, list_h = px(2690), px(1589)

    if not items:
        empty_card = app.keep_img(
            make_rounded_rect(list_w, px(760), radius=px(40), fill=COLOR_CARD, outline=COLOR_BLACK, border=1, opacity=0.9)
        )
        canvas.create_image(list_x, list_y, image=empty_card, anchor="nw")
        canvas.create_text(
            list_x + list_w // 2,
            list_y + px(280),
            text="Keranjang belanja Anda masih kosong.",
            fill=COLOR_BLACK,
            font=(app.font_heading, -18, "bold"),
        )
        app.make_rounded_button(
            canvas,
            x=list_x + (list_w - px(800)) // 2,
            y=list_y + px(420),
            width=px(800),
            height=px(140),
            text="MULAI BELANJA",
            command=lambda: halaman_beranda(app),
            radius=px(45),
            fill=COLOR_BTN_DARK,
            text_color=COLOR_BTN_TEXT,
            outline=COLOR_BLACK,
            border=2,
            font_spec=(app.font_ui, -14, "bold"),
        )
    else:
        # Gunakan frame scrollable hanya jika > 3 item; jika <= 3 gambar langsung di canvas agar transparan
        item_slots_y = [px(661), px(1224), px(1760)]
        card_h = px(476)

        if len(items) <= 3:
            for idx, item in enumerate(items):
                _render_cart_item_row(app, canvas, item, list_x, item_slots_y[idx], list_w, card_h)
        else:
            list_canvas = tk.Canvas(
                canvas,
                width=list_w,
                height=list_h,
                bg=COLOR_WHITE,
                highlightthickness=0,
                bd=0,
            )
            inner_h = len(items) * (card_h + 14)
            list_canvas.configure(scrollregion=(0, 0, list_w, inner_h))
            sb = tk.Scrollbar(canvas, orient="vertical", command=list_canvas.yview)
            list_canvas.configure(yscrollcommand=sb.set)
            canvas.create_window(list_x, list_y, window=list_canvas, width=list_w, height=list_h, anchor="nw")
            canvas.create_window(list_x + list_w + 2, list_y, window=sb, width=12, height=list_h, anchor="nw")

            for idx, item in enumerate(items):
                _render_cart_item_row(app, list_canvas, item, 0, idx * (card_h + 14), list_w - 4, card_h)

            def _on_wheel(e):
                list_canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")

            list_canvas.bind("<MouseWheel>", _on_wheel)

    # Panel Ringkasan Pesanan (kanan)
    rx, ry, rw, rh = px(2932), px(661), px(981), px(1040)
    sum_img = app.keep_img(
        make_rounded_rect(rw, rh, radius=px(40), fill=COLOR_CARD, outline=COLOR_BLACK, border=1)
    )
    canvas.create_image(rx, ry, image=sum_img, anchor="nw")

    canvas.create_text(
        rx + px(37), ry + px(70), text="Ringkasan Pesanan", fill=COLOR_BLACK, font=(app.font_heading, -16, "bold"), anchor="w"
    )

    row_specs = [
        ("Subtotal", format_rp(summary["subtotal"]), ry + px(176), False),
        ("Ongkir", "GRATIS", ry + px(270), False),
        (
            "Diskon",
            f"-{format_rp(summary['diskon'])}" if summary["diskon"] > 0 else "Rp 0",
            ry + px(366),
            False,
        ),
        ("Total", format_rp(summary["total"]), ry + px(550), True),
    ]
    for label, val, y_pos, is_bold in row_specs:
        fnt = (app.font_ui, -15, "bold") if is_bold else (app.font_ui, -14)
        canvas.create_text(rx + px(50), y_pos, text=label, fill=COLOR_BLACK, font=fnt, anchor="w")
        canvas.create_text(rx + rw - px(50), y_pos, text=val, fill=COLOR_BLACK, font=fnt, anchor="e")

    if summary["subtotal"] > 0 and summary["subtotal"] < db.BATAS_DISKON_OTOMATIS:
        sisa = db.BATAS_DISKON_OTOMATIS - summary["subtotal"]
        canvas.create_text(
            rx + rw // 2,
            ry + px(640),
            text=f"Tambah {format_rp(sisa)} utk diskon {format_rp(db.NOMINAL_DISKON_OTOMATIS)}",
            fill="#555555",
            font=(app.font_ui, -10),
        )

    # Garis pemisah
    canvas.create_line(rx + 2, ry + px(697), rx + rw - 2, ry + px(697), fill=COLOR_BLACK, width=1.5)

    def go_checkout() -> None:
        if not items:
            messagebox.showinfo("Keranjang Kosong", "Tambahkan produk terlebih dahulu.", parent=app.root)
            return
        halaman_pembayaran(app)

    # Tombol LANJUT PEMBAYARAN
    app.make_rounded_button(
        canvas,
        x=rx + (rw - px(840)) // 2,
        y=px(1407),
        width=px(840),
        height=px(132),
        text="LANJUT PEMBAYARAN",
        command=go_checkout,
        radius=px(44),
        fill=COLOR_BTN_DARK,
        text_color=COLOR_BTN_TEXT,
        outline=None,
        border=0,
        font_spec=(app.font_ui, -13, "bold"),
    )

    # Link -Lanjut Belanja
    lanjut_lbl = canvas.create_text(
        rx + rw - px(45),
        px(1595),
        text="-Lanjut Belanja",
        fill=COLOR_BLACK,
        font=(app.font_ui, -13),
        anchor="e",
    )
    canvas.tag_bind(lanjut_lbl, "<Button-1>", lambda _e: halaman_beranda(app))
    canvas.tag_bind(lanjut_lbl, "<Enter>", lambda _e: canvas.config(cursor="hand2"))
    canvas.tag_bind(lanjut_lbl, "<Leave>", lambda _e: canvas.config(cursor=""))


def _render_cart_item_row(
    app: ElemenMagicApp,
    canvas: tk.Canvas,
    item: dict,
    x: int,
    y: int,
    w: int,
    h: int,
) -> None:
    row_img = app.keep_img(
        make_rounded_rect(w, h, radius=px(40), fill=COLOR_CARD, outline=COLOR_BLACK, border=1, opacity=0.88)
    )
    canvas.create_image(x, y, image=row_img, anchor="nw")

    # Thumbnail produk rounded
    tw, th = px(416), px(418)
    thumb = app.keep_img(
        make_rounded_product_image(
            item["nama_file_gambar"],
            item["mode_potong"],
            tw,
            th,
            radius=px(60),
            border=2,
            border_color=COLOR_BLACK,
        )
    )
    canvas.create_image(x + px(76), y + (h - th) // 2, image=thumb, anchor="nw")

    tx = x + px(520)
    canvas.create_text(
        tx, y + px(75), text=item["nama"], fill=COLOR_BLACK, font=(app.font_heading, -17, "bold"), anchor="w"
    )
    canvas.create_text(
        tx,
        y + px(170),
        text=f"{item['deskripsi']}  •  Ukuran {item['ukuran']}",
        fill=COLOR_BLACK,
        font=(app.font_ui, -15),
        anchor="w",
    )
    canvas.create_text(
        tx + px(45),
        y + px(270),
        text=format_rp(item["harga"]),
        fill=COLOR_GOLD_PRICE,
        font=(app.font_heading, -17, "bold"),
        anchor="w",
    )

    # Stepper qty: [ - ] [ qty ] [ + ]
    sy = y + px(338)
    bw, bh = px(105), px(83)
    qx = tx + px(76)

    minus_bg = canvas.create_rectangle(qx, sy, qx + bw, sy + bh, fill=COLOR_MAROON, outline="")
    minus_txt = canvas.create_text(
        qx + bw // 2, sy + bh // 2, text="—", fill=COLOR_WHITE, font=(app.font_ui, -12, "bold")
    )
    canvas.create_rectangle(qx + bw, sy, qx + bw * 2, sy + bh, fill="#ececec", outline=COLOR_BLACK, width=1)
    canvas.create_text(
        qx + bw + bw // 2,
        sy + bh // 2,
        text=str(item["jumlah"]),
        fill=COLOR_BLACK,
        font=(app.font_heading, -15, "bold"),
    )
    plus_bg = canvas.create_rectangle(qx + bw * 2, sy, qx + bw * 3, sy + bh, fill=COLOR_MAROON, outline="")
    plus_txt = canvas.create_text(
        qx + bw * 2 + bw // 2, sy + bh // 2, text="+", fill=COLOR_WHITE, font=(app.font_ui, -16, "bold")
    )

    def change_qty(delta: int, pid: int = item["id_produk"], uk: str = item["ukuran"]) -> None:
        db.ubah_jumlah_keranjang(app.current_user["id"], pid, delta, adalah_selisih=True, ukuran=uk)
        halaman_keranjang(app)

    for w_id in (minus_bg, minus_txt):
        canvas.tag_bind(w_id, "<Button-1>", lambda _e: change_qty(-1))
        canvas.tag_bind(w_id, "<Enter>", lambda _e: canvas.config(cursor="hand2"))
        canvas.tag_bind(w_id, "<Leave>", lambda _e: canvas.config(cursor=""))
    for w_id in (plus_bg, plus_txt):
        canvas.tag_bind(w_id, "<Button-1>", lambda _e: change_qty(1))
        canvas.tag_bind(w_id, "<Enter>", lambda _e: canvas.config(cursor="hand2"))
        canvas.tag_bind(w_id, "<Leave>", lambda _e: canvas.config(cursor=""))

    # Tombol X Hapus
    del_id = canvas.create_text(
        x + w - px(95),
        y + h // 2,
        text="X Hapus",
        fill=COLOR_RED,
        font=(app.font_heading, -13, "bold"),
        anchor="e",
    )

    def remove_item(pid: int = item["id_produk"], uk: str = item["ukuran"]) -> None:
        db.hapus_dari_keranjang(app.current_user["id"], pid, ukuran=uk)
        halaman_keranjang(app)

    canvas.tag_bind(del_id, "<Button-1>", lambda _e: remove_item())
    canvas.tag_bind(del_id, "<Enter>", lambda _e: canvas.config(cursor="hand2"))
    canvas.tag_bind(del_id, "<Leave>", lambda _e: canvas.config(cursor=""))


# ---------------------------------------------------------------------------
# HALAMAN 5: PEMBAYARAN / CHECKOUT (Desktop - 5)
# ---------------------------------------------------------------------------


def halaman_pembayaran(app: ElemenMagicApp) -> None:
    if not app.current_user:
        halaman_login(app)
        return

    canvas = app.clear_page()
    app.draw_header(canvas, active="pembayaran")
    app.draw_footer(canvas, show_logout=True)

    # Breadcrumb emas
    bc_beranda = canvas.create_text(
        px(163), px(418), text="Beranda", fill=COLOR_GOLD_CRUMB, font=(app.font_ui, -14), anchor="w"
    )
    bc_cart = canvas.create_text(
        px(492), px(418), text="Keranjang Belanja", fill=COLOR_GOLD_CRUMB, font=(app.font_ui, -14), anchor="w"
    )
    for b_id, target in ((bc_beranda, halaman_beranda), (bc_cart, halaman_keranjang)):
        canvas.tag_bind(b_id, "<Button-1>", lambda _e, fn=target: fn(app))
        canvas.tag_bind(b_id, "<Enter>", lambda _e: canvas.config(cursor="hand2"))
        canvas.tag_bind(b_id, "<Leave>", lambda _e: canvas.config(cursor=""))

    canvas.create_text(
        px(148), px(555), text="Pembayaran", fill=COLOR_BLACK, font=(app.font_heading, -20, "bold"), anchor="w"
    )

    # Outer container kiri (#d9d9d9)
    outer_img = app.keep_img(
        make_rounded_rect(px(2690), px(1589), radius=px(40), fill=COLOR_CARD, outline=COLOR_BLACK, border=1, opacity=0.88)
    )
    canvas.create_image(px(87), px(661), image=outer_img, anchor="nw")

    # Panel 1: Informasi Pengiriman (#9e9e9e)
    p1_img = app.keep_img(
        make_rounded_rect(px(2624), px(911), radius=px(18), fill=COLOR_PANEL_INNER, outline=COLOR_BLACK, border=1)
    )
    canvas.create_image(px(118), px(705), image=p1_img, anchor="nw")
    canvas.create_oval(px(154), px(731), px(243), px(820), fill=COLOR_BLACK, outline="")
    canvas.create_text(px(198), px(776), text="1", fill=COLOR_WHITE, font=(app.font_heading, -14, "bold"))
    canvas.create_text(
        px(263), px(776), text="Informasi Pengiriman", fill=COLOR_BLACK, font=(app.font_heading, -15, "bold"), anchor="w"
    )

    # Nilai default form (dari draft, alamat utama tersimpan di DB, atau profil akun)
    d = app.checkout_draft
    alamat_tersimpan = db.ambil_alamat_utama(app.current_user["id"]) or {}
    default_nama = d.get(
        "nama_lengkap",
        alamat_tersimpan.get("nama_penerima", app.current_user.get("nama_lengkap", "")),
    )
    default_hp = d.get(
        "no_telpon",
        alamat_tersimpan.get("no_telpon", app.current_user.get("no_hp", "")),
    )
    default_prov = d.get("provinsi", alamat_tersimpan.get("provinsi", ""))
    default_kota = d.get("kota_kabupaten", alamat_tersimpan.get("kota_kabupaten", ""))
    default_alamat = d.get("alamat_lengkap", alamat_tersimpan.get("alamat_lengkap", ""))

    field_entries: dict[str, tk.Entry] = {}

    def add_field(key: str, label: str, x: int, y: int, w: int, initial: str) -> None:
        canvas.create_text(x + px(38), y - px(48), text=label, fill=COLOR_BLACK, font=(app.font_ui, -14), anchor="w")
        field_entries[key] = app.make_rounded_entry(
            canvas,
            x=x,
            y=y,
            width=w,
            height=px(114),
            radius=px(35),
            border=1,
            initial_value=initial,
            font_size=-13,
        )

    add_field("nama_lengkap", "NAMA LENGKAP", px(162), px(919), px(1249), default_nama)
    add_field("no_telpon", "NO. TELPON", px(1434), px(919), px(1249), default_hp)
    add_field("provinsi", "Provinsi", px(163), px(1172), px(1248), default_prov)
    add_field("kota_kabupaten", "KOTA/KABUPATEN", px(1432), px(1172), px(1248), default_kota)
    add_field("alamat_lengkap", "ALAMAT LENGKAP", px(162), px(1421), px(1249), default_alamat)

    def save_draft() -> None:
        for k, entry in field_entries.items():
            app.checkout_draft[k] = entry.get()

    # Panel 2: Metode Pembayaran (#9e9e9e)
    p2_img = app.keep_img(
        make_rounded_rect(px(2617), px(449), radius=px(18), fill=COLOR_PANEL_INNER, outline=COLOR_BLACK, border=1)
    )
    canvas.create_image(px(125), px(1656), image=p2_img, anchor="nw")
    canvas.create_oval(px(148), px(1684), px(237), px(1773), fill=COLOR_BLACK, outline="")
    canvas.create_text(px(192), px(1729), text="2", fill=COLOR_WHITE, font=(app.font_heading, -14, "bold"))
    canvas.create_text(
        px(257), px(1729), text="Metode Pembayaran", fill=COLOR_BLACK, font=(app.font_heading, -15, "bold"), anchor="w"
    )

    # Pill Radio Options diambil langsung dari tabel metode_pembayaran di DB
    metode_db = db.ambil_metode_pembayaran_aktif()
    if metode_db:
        pay_options = [
            (m["nama"], px(162), px(1816 + idx * 140), px(720))
            for idx, m in enumerate(metode_db[:2])
        ]
        nama_metode = [m["nama"] for m in metode_db]
        if app.selected_payment not in nama_metode:
            app.selected_payment = nama_metode[0]
    else:
        pay_options = [
            ("Transfer via BRI", px(162), px(1816), px(720)),
            ("Cash On Delivery", px(163), px(1956), px(720)),
        ]
    pay_bg_ids: dict[str, int] = {}
    pay_dot_ids: dict[str, int] = {}
    unselected_imgs: dict[str, ImageTk.PhotoImage] = {}
    selected_imgs: dict[str, ImageTk.PhotoImage] = {}

    def refresh_payment_ui() -> None:
        for label, *_ in pay_options:
            active = app.selected_payment == label
            canvas.itemconfig(pay_bg_ids[label], image=selected_imgs[label] if active else unselected_imgs[label])
            canvas.itemconfig(
                pay_dot_ids[label],
                fill=COLOR_GOLD_CRUMB if active else COLOR_WHITE,
                outline=COLOR_BLACK,
            )

    for label, ox, oy, ow in pay_options:
        oh = px(114)
        u_img = app.keep_img(make_rounded_rect(ow, oh, radius=px(35), fill=COLOR_WHITE, outline=COLOR_BLACK, border=1))
        s_img = app.keep_img(
            make_rounded_rect(ow, oh, radius=px(35), fill="#fff8dc", outline=COLOR_GOLD_CRUMB, border=2)
        )
        unselected_imgs[label] = u_img
        selected_imgs[label] = s_img

        bid = canvas.create_image(ox, oy, image=u_img, anchor="nw")
        dot = canvas.create_oval(ox + 12, oy + oh // 2 - 6, ox + 24, oy + oh // 2 + 6, fill=COLOR_WHITE, outline=COLOR_BLACK, width=1.5)
        txt = canvas.create_text(ox + 34, oy + oh // 2, text=label, fill=COLOR_BLACK, font=(app.font_ui, -14), anchor="w")
        pay_bg_ids[label] = bid
        pay_dot_ids[label] = dot

        def select_opt(_e=None, chosen=label) -> None:
            app.selected_payment = chosen
            refresh_payment_ui()

        for item in (bid, dot, txt):
            canvas.tag_bind(item, "<Button-1>", select_opt)
            canvas.tag_bind(item, "<Enter>", lambda _e: canvas.config(cursor="hand2"))
            canvas.tag_bind(item, "<Leave>", lambda _e: canvas.config(cursor=""))

    refresh_payment_ui()

    # Panel Kanan: Ringkasan Pesanan + mini daftar produk
    rx, ry, rw, rh = px(2932), px(661), px(1072), px(1589)
    right_img = app.keep_img(
        make_rounded_rect(rw, rh, radius=px(40), fill=COLOR_CARD, outline=COLOR_BLACK, border=1)
    )
    canvas.create_image(rx, ry, image=right_img, anchor="nw")

    items = db.ambil_item_keranjang(app.current_user["id"])
    summary = db.hitung_ringkasan_pesanan(items)

    # Mini list produk (maks 3 langsung di canvas; >3 pakai canvas scrollable)
    mini_y_start = ry + px(44)
    mini_w = px(1005)
    mini_h = px(296)
    mini_x = rx + (rw - mini_w) // 2

    def on_remove_mini(pid: int, uk: str) -> None:
        save_draft()
        db.hapus_dari_keranjang(app.current_user["id"], pid, ukuran=uk)
        halaman_pembayaran(app)

    if len(items) <= 3:
        for idx, item in enumerate(items):
            _render_checkout_mini_card(app, canvas, item, mini_x, mini_y_start + idx * (mini_h + px(24)), mini_w, mini_h, on_remove_mini)
    else:
        mc = tk.Canvas(canvas, width=mini_w, height=px(980), bg=COLOR_CARD, highlightthickness=0, bd=0)
        mc.configure(scrollregion=(0, 0, mini_w, len(items) * (mini_h + 6)))
        canvas.create_window(mini_x, mini_y_start, window=mc, width=mini_w, height=px(980), anchor="nw")
        for idx, item in enumerate(items):
            _render_checkout_mini_card(app, mc, item, 0, idx * (mini_h + 6), mini_w, mini_h, on_remove_mini)
        mc.bind("<MouseWheel>", lambda e: mc.yview_scroll(int(-1 * (e.delta / 120)), "units"))

    # Garis pemisah & ringkasan angka
    canvas.create_line(rx + 2, px(1693), rx + rw - 2, px(1693), fill=COLOR_BLACK, width=1.5)
    rows = [
        ("Subtotal", format_rp(summary["subtotal"]), px(1736), False),
        ("Ongkir", "GRATIS", px(1800), False),
        ("Diskon", format_rp(summary["diskon"]) if summary["diskon"] else "Rp 0", px(1864), False),
    ]
    for lbl, val, yy, _ in rows:
        canvas.create_text(rx + px(55), yy, text=lbl, fill=COLOR_BLACK, font=(app.font_ui, -13), anchor="w")
        canvas.create_text(rx + rw - px(55), yy, text=val, fill=COLOR_BLACK, font=(app.font_ui, -13), anchor="e")

    canvas.create_line(rx + 2, px(1917), rx + rw - 2, px(1917), fill=COLOR_BLACK, width=1.5)
    canvas.create_text(rx + px(50), px(1980), text="Total", fill=COLOR_BLACK, font=(app.font_ui, -16, "bold"), anchor="w")
    canvas.create_text(
        rx + rw - px(50),
        px(1980),
        text=format_rp(summary["total"]),
        fill=COLOR_BLACK,
        font=(app.font_ui, -16, "bold"),
        anchor="e",
    )

    def confirm_payment() -> None:
        save_draft()
        shipping = {k: entry.get().strip() for k, entry in field_entries.items()}
        ok, msg, order = db.buat_pesanan(app.current_user["id"], shipping, app.selected_payment)
        if not ok:
            messagebox.showerror("Konfirmasi Gagal", msg, parent=app.root)
            return
        app.last_order = order
        app.checkout_draft.clear()
        halaman_berhasil(app)

    # Tombol KONFIRMASI PEMBAYARAN
    app.make_rounded_button(
        canvas,
        x=rx + (rw - px(930)) // 2,
        y=px(2071),
        width=px(930),
        height=px(139),
        text="KONFIRMASI PEMBAYARAN",
        command=confirm_payment,
        radius=px(60),
        fill=COLOR_BTN_DARK,
        text_color=COLOR_BTN_TEXT,
        outline=COLOR_BLACK,
        border=2,
        font_spec=(app.font_ui, -13, "bold"),
    )


def _render_checkout_mini_card(
    app: ElemenMagicApp,
    canvas: tk.Canvas,
    item: dict,
    x: int,
    y: int,
    w: int,
    h: int,
    on_remove: Callable[[int, str], None],
) -> None:
    bg_img = app.keep_img(make_rounded_rect(w, h, radius=px(40), fill=COLOR_CARD, outline=COLOR_BLACK, border=1))
    canvas.create_image(x, y, image=bg_img, anchor="nw")

    tw, th = px(256), px(244)
    thumb = app.keep_img(
        make_rounded_product_image(
            item["nama_file_gambar"], item["mode_potong"], tw, th, radius=px(52), border=2, border_color=COLOR_BLACK
        )
    )
    canvas.create_image(x + px(30), y + (h - th) // 2, image=thumb, anchor="nw")

    tx = x + px(320)
    title = f"{item['nama']} x{item['jumlah']}" if item["jumlah"] > 1 else item["nama"]
    canvas.create_text(
        tx,
        y + px(85),
        text=title,
        fill=COLOR_BLACK,
        font=(app.font_heading, -11),
        anchor="w",
        width=w - px(430),
    )
    canvas.create_text(
        tx,
        y + px(195),
        text=format_rp(item["harga"] * item["jumlah"]),
        fill=COLOR_GOLD_PRICE,
        font=(app.font_heading, -15, "bold"),
        anchor="w",
    )

    x_btn = canvas.create_text(
        x + w - px(42), y + px(48), text="X", fill=COLOR_RED_BRIGHT, font=(app.font_ui, -13, "bold")
    )
    canvas.tag_bind(
        x_btn,
        "<Button-1>",
        lambda _e, pid=item["id_produk"], uk=item["ukuran"]: on_remove(pid, uk),
    )
    canvas.tag_bind(x_btn, "<Enter>", lambda _e: canvas.config(cursor="hand2"))
    canvas.tag_bind(x_btn, "<Leave>", lambda _e: canvas.config(cursor=""))


# ---------------------------------------------------------------------------
# HALAMAN 6: PEMBAYARAN BERHASIL (Desktop - 6)
# ---------------------------------------------------------------------------


def halaman_berhasil(app: ElemenMagicApp) -> None:
    canvas = app.clear_page()
    app.draw_header(canvas, active="berhasil")
    app.draw_footer(canvas, show_logout=True)

    # Ikon centang hijau sukses (opacity 0.78 persis Figma)
    icon_size = px(500)
    icon_img = app.keep_img(make_opacity_image("icon_success.png", icon_size, icon_size, opacity=0.78))
    canvas.create_image(WIN_W // 2, px(975), image=icon_img, anchor="center")

    canvas.create_text(
        WIN_W // 2,
        px(1295),
        text="Pembayaran Berhasil!",
        fill=COLOR_BLACK,
        font=(app.font_heading, -28, "bold"),
    )
    canvas.create_text(
        WIN_W // 2,
        px(1435),
        text="Terima kasih telah berbelanja di element magic.",
        fill=COLOR_BLACK,
        font=(app.font_ui, -15),
    )
    canvas.create_text(
        WIN_W // 2,
        px(1515),
        text="Pesanan anda sedang diproses dan akan segera dikirim.",
        fill=COLOR_BLACK,
        font=(app.font_ui, -15),
    )

    if app.last_order:
        o = app.last_order
        nomor = o.get("nomor_pesanan") or f"#{o['id']}"
        info_resi = f"  •  Resi: {o['nomor_resi']}" if o.get("nomor_resi") else ""
        canvas.create_text(
            WIN_W // 2,
            px(1585),
            text=f"{nomor}  •  {o['metode_pembayaran']}  •  {format_rp(o['total'])}{info_resi}",
            fill="#555555",
            font=(app.font_ui, -12),
        )

    # Tombol KEMBALI BELANJA
    app.make_rounded_button(
        canvas,
        x=(WIN_W - px(960)) // 2,
        y=px(1680),
        width=px(960),
        height=px(208),
        text="KEMBALI BELANJA",
        command=lambda: halaman_beranda(app),
        radius=px(52),
        fill=COLOR_BTN_DARK,
        text_color=COLOR_BTN_TEXT,
        outline=COLOR_BLACK,
        border=3,
        font_spec=(app.font_ui, -19, "bold"),
    )


def main() -> None:
    try:
        import ctypes

        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass
    root = tk.Tk()
    ElemenMagicApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
