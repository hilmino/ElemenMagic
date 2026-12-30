"""Lapisan database SQLite lengkap (Bahasa Indonesia) untuk ELEMENMAGIC.COM.

Skema tabel (14 tabel + 1 view ringkasan):
- pengguna           : Akun pelanggan & admin
- alamat_pengguna    : Daftar alamat pengiriman tersimpan per pengguna
- kategori           : Kategori produk streetwear
- produk             : Katalog utama produk
- varian_produk      : Stok & tambahan harga per ukuran (S/M/L/XL)
- keranjang          : Keranjang belanja pengguna per produk & ukuran
- voucher_diskon     : Kode voucher / promo diskon
- metode_pembayaran  : Daftar metode pembayaran (BRI Transfer, COD)
- pesanan            : Transaksi pesanan pelanggan
- detail_pesanan     : Rincian item setiap pesanan
- riwayat_pembayaran : Bukti & status pembayaran tiap pesanan
- pengiriman         : Data kurir, nomor resi, dan status pengiriman
- ulasan_produk      : Rating (1-5) dan ulasan pelanggan
- log_aktivitas      : Catatan audit aktivitas pengguna & sistem
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
from datetime import datetime
from typing import Optional

DIREKTORI_DASAR = os.path.dirname(os.path.abspath(__file__))
LOKASI_DB = os.path.join(DIREKTORI_DASAR, "elemenmagic.db")

BATAS_DISKON_OTOMATIS = 500_000
NOMINAL_DISKON_OTOMATIS = 75_000

DATA_AWAL_KATEGORI = [
    ("Seri RP", "seri-rp", "Koleksi kaos ikonik Republik Pengacara."),
    ("Kolaborasi", "kolaborasi", "Edisi kolaborasi spesial Element Magic."),
    ("Kaos Reguler", "kaos-reguler", "Kaos streetwear harian berbahan katun combed."),
]

DATA_AWAL_PRODUK = [
    (
        "Seri RP",
        "EM-RP-001",
        "RP seri 1 T-shirt",
        "Element Magic x RP seri 1",
        225_000,
        25,
        "S,M,L,XL",
        "Putih Tulang",
        250,
        "prod_rp_seri1.png",
        "seri1",
        0,
    ),
    (
        "Seri RP",
        "EM-RP-002B",
        "RP seri 2 black T-shirt",
        "Element Magic x RP seri 2 black",
        225_000,
        25,
        "S,M,L,XL",
        "Hitam",
        250,
        "prod_rp_seri2.png",
        "seri2_black",
        0,
    ),
    (
        "Seri RP",
        "EM-RP-002W",
        "RP seri 2 white T-shirt",
        "Element Magic x RP seri 2 white",
        225_000,
        25,
        "S,M,L,XL",
        "Putih",
        250,
        "prod_rp_seri2.png",
        "seri2_white",
        0,
    ),
    (
        "Kolaborasi",
        "EM-NOV-025",
        "Novastra 25 T-shirt",
        "Element Magic x Novastra 25",
        195_000,
        25,
        "S,M,L,XL",
        "Putih",
        250,
        "prod_novastra25.png",
        "novastra25",
        0,
    ),
    (
        "Seri RP",
        "EM-RP-OG",
        "RP OG T-shirt",
        "Element Magic x RP OG",
        215_000,
        25,
        "S,M,L,XL",
        "Krem",
        250,
        "prod_rp_og.png",
        "fit",
        0,
    ),
    (
        "Kolaborasi",
        "EM-SIC-025",
        "Sicarios 25 T-shirt",
        "Element Magic x Sicarios 25",
        210_000,
        25,
        "S,M,L,XL",
        "Putih",
        250,
        "prod_sicarios25.png",
        "fit",
        0,
    ),
]

DATA_AWAL_METODE_PEMBAYARAN = [
    (
        "BRI",
        "Transfer via BRI",
        "Transfer bank ke rekening resmi Bank BRI Element Magic.",
        "1234-01-009876-53-2",
        "ELEMENMAGIC STORE",
        0,
    ),
    (
        "COD",
        "Cash On Delivery",
        "Bayar tunai langsung kepada kurir saat pesanan diterima.",
        "",
        "",
        0,
    ),
]

DATA_AWAL_VOUCHER = [
    (
        "ELEMEN75",
        "Potongan Belanja Rp 75.000",
        "nominal",
        75_000,
        500_000,
        75_000,
        500,
        1,
        "2027-12-31",
    ),
    (
        "HEMAT10",
        "Diskon Member 10%",
        "persen",
        10,
        200_000,
        100_000,
        300,
        1,
        "2027-12-31",
    ),
]


def ambil_koneksi() -> sqlite3.Connection:
    """Membuka koneksi SQLite dengan Row factory & Foreign Keys aktif."""
    koneksi = sqlite3.connect(LOKASI_DB)
    koneksi.row_factory = sqlite3.Row
    koneksi.execute("PRAGMA foreign_keys = ON")
    return koneksi


def acak_kata_sandi(kata_sandi: str) -> str:
    """Menghasilkan hash kata sandi yang aman menggunakan PBKDF2-HMAC-SHA256."""
    garam = secrets.token_hex(16)
    hasil = hashlib.pbkdf2_hmac(
        "sha256", kata_sandi.encode("utf-8"), garam.encode("utf-8"), 100_000
    ).hex()
    return f"{garam}${hasil}"


def verifikasi_kata_sandi(kata_sandi: str, hash_tersimpan: str) -> bool:
    """Memverifikasi kecocokan kata sandi dengan hash tersimpan."""
    if "$" not in hash_tersimpan:
        return False
    garam, hash_diharapkan = hash_tersimpan.split("$", 1)
    hasil = hashlib.pbkdf2_hmac(
        "sha256", kata_sandi.encode("utf-8"), garam.encode("utf-8"), 100_000
    ).hex()
    return hmac.compare_digest(hasil, hash_diharapkan)


def catat_aktivitas(
    id_pengguna: Optional[int],
    aksi: str,
    keterangan: str = "",
    koneksi: Optional[sqlite3.Connection] = None,
) -> None:
    """Mencatat jejak aktivitas ke tabel log_aktivitas."""
    if koneksi is not None:
        koneksi.execute(
            """
            INSERT INTO log_aktivitas (id_pengguna, aksi, keterangan)
            VALUES (?, ?, ?)
            """,
            (id_pengguna, aksi, keterangan),
        )
        return
    with ambil_koneksi() as conn:
        conn.execute(
            """
            INSERT INTO log_aktivitas (id_pengguna, aksi, keterangan)
            VALUES (?, ?, ?)
            """,
            (id_pengguna, aksi, keterangan),
        )
        conn.commit()


def inisialisasi_db() -> None:
    """Membuat seluruh tabel, index, view, dan data awal jika belum tersedia."""
    with ambil_koneksi() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS pengguna (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nama_lengkap TEXT NOT NULL,
                no_hp TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                kata_sandi_hash TEXT NOT NULL,
                peran TEXT NOT NULL DEFAULT 'pelanggan'
                    CHECK (peran IN ('pelanggan', 'admin')),
                status_aktif INTEGER NOT NULL DEFAULT 1,
                dibuat_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                diperbarui_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS alamat_pengguna (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_pengguna INTEGER NOT NULL,
                label_alamat TEXT NOT NULL DEFAULT 'Rumah',
                nama_penerima TEXT NOT NULL,
                no_telpon TEXT NOT NULL,
                provinsi TEXT NOT NULL,
                kota_kabupaten TEXT NOT NULL,
                kecamatan TEXT NOT NULL DEFAULT '',
                kode_pos TEXT NOT NULL DEFAULT '',
                alamat_lengkap TEXT NOT NULL,
                adalah_utama INTEGER NOT NULL DEFAULT 1,
                dibuat_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (id_pengguna) REFERENCES pengguna(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS kategori (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nama TEXT UNIQUE NOT NULL,
                slug TEXT UNIQUE NOT NULL,
                deskripsi TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS produk (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_kategori INTEGER,
                kode_sku TEXT UNIQUE NOT NULL,
                nama TEXT UNIQUE NOT NULL,
                deskripsi TEXT NOT NULL,
                harga INTEGER NOT NULL CHECK (harga >= 0),
                stok INTEGER NOT NULL DEFAULT 25 CHECK (stok >= 0),
                ukuran_tersedia TEXT NOT NULL DEFAULT 'S,M,L,XL',
                warna TEXT NOT NULL DEFAULT 'Multi',
                berat_gram INTEGER NOT NULL DEFAULT 250,
                nama_file_gambar TEXT NOT NULL,
                mode_potong TEXT NOT NULL DEFAULT 'fit',
                adalah_artikel_baru INTEGER NOT NULL DEFAULT 0,
                status_aktif INTEGER NOT NULL DEFAULT 1,
                dibuat_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                diperbarui_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (id_kategori) REFERENCES kategori(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS varian_produk (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_produk INTEGER NOT NULL,
                ukuran TEXT NOT NULL CHECK (ukuran IN ('S', 'M', 'L', 'XL', 'XXL')),
                stok INTEGER NOT NULL DEFAULT 0 CHECK (stok >= 0),
                tambahan_harga INTEGER NOT NULL DEFAULT 0,
                UNIQUE(id_produk, ukuran),
                FOREIGN KEY (id_produk) REFERENCES produk(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS keranjang (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_pengguna INTEGER NOT NULL,
                id_produk INTEGER NOT NULL,
                ukuran TEXT NOT NULL DEFAULT 'L',
                jumlah INTEGER NOT NULL DEFAULT 1 CHECK (jumlah > 0),
                ditambahkan_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                diperbarui_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(id_pengguna, id_produk, ukuran),
                FOREIGN KEY (id_pengguna) REFERENCES pengguna(id) ON DELETE CASCADE,
                FOREIGN KEY (id_produk) REFERENCES produk(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS voucher_diskon (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kode TEXT UNIQUE NOT NULL,
                nama TEXT NOT NULL,
                jenis_diskon TEXT NOT NULL CHECK (jenis_diskon IN ('nominal', 'persen')),
                nilai_diskon INTEGER NOT NULL CHECK (nilai_diskon > 0),
                minimal_belanja INTEGER NOT NULL DEFAULT 0,
                maksimal_potongan INTEGER,
                kuota INTEGER NOT NULL DEFAULT 100 CHECK (kuota >= 0),
                digunakan INTEGER NOT NULL DEFAULT 0 CHECK (digunakan >= 0),
                aktif INTEGER NOT NULL DEFAULT 1,
                berlaku_sampai TEXT
            );

            CREATE TABLE IF NOT EXISTS metode_pembayaran (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kode TEXT UNIQUE NOT NULL,
                nama TEXT UNIQUE NOT NULL,
                deskripsi TEXT NOT NULL,
                nomor_rekening TEXT NOT NULL DEFAULT '',
                atas_nama TEXT NOT NULL DEFAULT '',
                biaya_admin INTEGER NOT NULL DEFAULT 0 CHECK (biaya_admin >= 0),
                aktif INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS pesanan (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nomor_pesanan TEXT UNIQUE NOT NULL,
                id_pengguna INTEGER NOT NULL,
                nama_lengkap TEXT NOT NULL,
                no_telpon TEXT NOT NULL,
                provinsi TEXT NOT NULL,
                kota_kabupaten TEXT NOT NULL,
                alamat_lengkap TEXT NOT NULL,
                metode_pembayaran TEXT NOT NULL,
                id_voucher INTEGER,
                kode_voucher TEXT NOT NULL DEFAULT '',
                subtotal INTEGER NOT NULL CHECK (subtotal >= 0),
                ongkir INTEGER NOT NULL DEFAULT 0 CHECK (ongkir >= 0),
                diskon INTEGER NOT NULL DEFAULT 0 CHECK (diskon >= 0),
                biaya_admin INTEGER NOT NULL DEFAULT 0 CHECK (biaya_admin >= 0),
                total INTEGER NOT NULL CHECK (total >= 0),
                catatan TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Diproses'
                    CHECK (status IN ('Menunggu Pembayaran', 'Diproses', 'Dikirim', 'Selesai', 'Dibatalkan')),
                dibuat_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                diperbarui_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (id_pengguna) REFERENCES pengguna(id) ON DELETE CASCADE,
                FOREIGN KEY (id_voucher) REFERENCES voucher_diskon(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS detail_pesanan (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_pesanan INTEGER NOT NULL,
                id_produk INTEGER NOT NULL,
                nama_produk TEXT NOT NULL,
                ukuran TEXT NOT NULL DEFAULT 'L',
                harga_satuan INTEGER NOT NULL CHECK (harga_satuan >= 0),
                jumlah INTEGER NOT NULL CHECK (jumlah > 0),
                subtotal_item INTEGER NOT NULL CHECK (subtotal_item >= 0),
                FOREIGN KEY (id_pesanan) REFERENCES pesanan(id) ON DELETE CASCADE,
                FOREIGN KEY (id_produk) REFERENCES produk(id) ON DELETE RESTRICT
            );

            CREATE TABLE IF NOT EXISTS riwayat_pembayaran (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_pesanan INTEGER NOT NULL,
                metode_pembayaran TEXT NOT NULL,
                jumlah_bayar INTEGER NOT NULL CHECK (jumlah_bayar >= 0),
                status_pembayaran TEXT NOT NULL DEFAULT 'Berhasil'
                    CHECK (status_pembayaran IN ('Menunggu', 'Berhasil', 'Gagal', 'Dikembalikan')),
                kode_referensi TEXT UNIQUE NOT NULL,
                dibayar_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (id_pesanan) REFERENCES pesanan(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS pengiriman (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_pesanan INTEGER UNIQUE NOT NULL,
                kurir TEXT NOT NULL DEFAULT 'JNE Reguler',
                nomor_resi TEXT NOT NULL DEFAULT '',
                status_pengiriman TEXT NOT NULL DEFAULT 'Disiapkan'
                    CHECK (status_pengiriman IN ('Disiapkan', 'Dikemas', 'Dikirim', 'Dalam Perjalanan', 'Diterima')),
                estimasi_tiba TEXT NOT NULL DEFAULT '2-4 hari kerja',
                diperbarui_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (id_pesanan) REFERENCES pesanan(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS ulasan_produk (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_produk INTEGER NOT NULL,
                id_pengguna INTEGER NOT NULL,
                rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
                komentar TEXT NOT NULL DEFAULT '',
                dibuat_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(id_produk, id_pengguna),
                FOREIGN KEY (id_produk) REFERENCES produk(id) ON DELETE CASCADE,
                FOREIGN KEY (id_pengguna) REFERENCES pengguna(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS log_aktivitas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_pengguna INTEGER,
                aksi TEXT NOT NULL,
                keterangan TEXT NOT NULL DEFAULT '',
                dibuat_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (id_pengguna) REFERENCES pengguna(id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_produk_kategori ON produk(id_kategori);
            CREATE INDEX IF NOT EXISTS idx_keranjang_pengguna ON keranjang(id_pengguna);
            CREATE INDEX IF NOT EXISTS idx_pesanan_pengguna ON pesanan(id_pengguna);
            CREATE INDEX IF NOT EXISTS idx_pesanan_status ON pesanan(status);
            CREATE INDEX IF NOT EXISTS idx_detail_pesanan_id ON detail_pesanan(id_pesanan);
            CREATE INDEX IF NOT EXISTS idx_log_pengguna ON log_aktivitas(id_pengguna);

            CREATE VIEW IF NOT EXISTS ringkasan_pesanan_lengkap AS
            SELECT
                p.id,
                p.nomor_pesanan,
                u.nama_lengkap AS nama_akun,
                u.email AS email_akun,
                p.nama_lengkap AS nama_penerima,
                p.no_telpon,
                p.provinsi,
                p.kota_kabupaten,
                p.alamat_lengkap,
                p.metode_pembayaran,
                p.kode_voucher,
                p.subtotal,
                p.ongkir,
                p.diskon,
                p.biaya_admin,
                p.total,
                p.status AS status_pesanan,
                rb.status_pembayaran,
                rb.kode_referensi AS referensi_pembayaran,
                pg.kurir,
                pg.nomor_resi,
                pg.status_pengiriman,
                p.dibuat_pada
            FROM pesanan p
            JOIN pengguna u ON u.id = p.id_pengguna
            LEFT JOIN riwayat_pembayaran rb ON rb.id_pesanan = p.id
            LEFT JOIN pengiriman pg ON pg.id_pesanan = p.id;
            """
        )

        # Seed kategori
        conn.executemany(
            "INSERT OR IGNORE INTO kategori (nama, slug, deskripsi) VALUES (?, ?, ?)",
            DATA_AWAL_KATEGORI,
        )
        peta_kategori = {
            r["nama"]: r["id"]
            for r in conn.execute("SELECT id, nama FROM kategori").fetchall()
        }

        # Seed produk + varian ukuran S, M, L, XL
        for (
            nama_kat,
            kode_sku,
            nama,
            deskripsi,
            harga,
            stok,
            ukuran_tersedia,
            warna,
            berat_gram,
            nama_file_gambar,
            mode_potong,
            adalah_artikel_baru,
        ) in DATA_AWAL_PRODUK:
            conn.execute(
                """
                INSERT OR IGNORE INTO produk (
                    id_kategori, kode_sku, nama, deskripsi, harga, stok,
                    ukuran_tersedia, warna, berat_gram, nama_file_gambar,
                    mode_potong, adalah_artikel_baru
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    peta_kategori.get(nama_kat),
                    kode_sku,
                    nama,
                    deskripsi,
                    harga,
                    stok,
                    ukuran_tersedia,
                    warna,
                    berat_gram,
                    nama_file_gambar,
                    mode_potong,
                    adalah_artikel_baru,
                ),
            )
            baris_produk = conn.execute(
                "SELECT id FROM produk WHERE kode_sku = ?", (kode_sku,)
            ).fetchone()
            if baris_produk:
                stok_per_varian = {"S": 5, "M": 7, "L": 8, "XL": 5}
                for uk, jml in stok_per_varian.items():
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO varian_produk
                            (id_produk, ukuran, stok, tambahan_harga)
                        VALUES (?, ?, ?, 0)
                        """,
                        (baris_produk["id"], uk, jml),
                    )

        # Seed metode pembayaran
        conn.executemany(
            """
            INSERT OR IGNORE INTO metode_pembayaran
                (kode, nama, deskripsi, nomor_rekening, atas_nama, biaya_admin)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            DATA_AWAL_METODE_PEMBAYARAN,
        )

        # Seed voucher diskon
        conn.executemany(
            """
            INSERT OR IGNORE INTO voucher_diskon (
                kode, nama, jenis_diskon, nilai_diskon, minimal_belanja,
                maksimal_potongan, kuota, aktif, berlaku_sampai
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            DATA_AWAL_VOUCHER,
        )

        # Seed akun demo + alamat + 3 item keranjang sesuai mockup Figma
        jumlah_pengguna = conn.execute("SELECT COUNT(*) FROM pengguna").fetchone()[0]
        if jumlah_pengguna == 0:
            cur = conn.execute(
                """
                INSERT INTO pengguna (nama_lengkap, no_hp, email, kata_sandi_hash, peran)
                VALUES (?, ?, ?, ?, 'pelanggan')
                """,
                (
                    "Muhammad Hidayatul Ilmi",
                    "082197923966",
                    "ilmi@elemenmagic.com",
                    acak_kata_sandi("123456"),
                ),
            )
            id_demo = cur.lastrowid

            conn.execute(
                """
                INSERT INTO alamat_pengguna (
                    id_pengguna, label_alamat, nama_penerima, no_telpon,
                    provinsi, kota_kabupaten, kecamatan, kode_pos,
                    alamat_lengkap, adalah_utama
                )
                VALUES (?, 'Rumah', ?, ?, 'Maluku', 'Ambon', 'Teluk Ambon', '97233',
                        'Jl. Poka Depok5 No. 10, Teluk Ambon', 1)
                """,
                (id_demo, "Muhammad Hidayatul Ilmi", "082197923966"),
            )

            produk_awal_keranjang = [
                "Novastra 25 T-shirt",
                "RP seri 2 black T-shirt",
                "RP seri 1 T-shirt",
            ]
            for nama_produk in produk_awal_keranjang:
                baris = conn.execute(
                    "SELECT id FROM produk WHERE nama = ?", (nama_produk,)
                ).fetchone()
                if baris:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO keranjang (id_pengguna, id_produk, ukuran, jumlah)
                        VALUES (?, ?, 'L', 1)
                        """,
                        (id_demo, baris["id"]),
                    )

            catat_aktivitas(
                id_demo,
                "INISIALISASI_DEMO",
                "Akun demo, alamat utama, dan keranjang awal dibuat.",
                koneksi=conn,
            )

        conn.commit()


# ---------------------------------------------------------------------------
# Manajemen Pengguna & Alamat
# ---------------------------------------------------------------------------


def daftar_pengguna(
    nama_lengkap: str, no_hp: str, email: str, kata_sandi: str
) -> tuple[bool, str, Optional[dict]]:
    """Mendaftarkan pengguna baru ke tabel pengguna."""
    nama_lengkap = nama_lengkap.strip()
    no_hp = no_hp.strip()
    email = email.strip().lower()

    if not nama_lengkap or not no_hp or not email or not kata_sandi:
        return False, "Semua kolom wajib diisi.", None
    if "@" not in email or "." not in email.split("@")[-1]:
        return False, "Format email tidak valid.", None
    if len(kata_sandi) < 6:
        return False, "Password minimal 6 karakter.", None

    try:
        with ambil_koneksi() as conn:
            cur = conn.execute(
                """
                INSERT INTO pengguna (nama_lengkap, no_hp, email, kata_sandi_hash, peran)
                VALUES (?, ?, ?, ?, 'pelanggan')
                """,
                (nama_lengkap, no_hp, email, acak_kata_sandi(kata_sandi)),
            )
            id_baru = cur.lastrowid
            catat_aktivitas(id_baru, "DAFTAR", f"Akun baru terdaftar: {email}", koneksi=conn)
            conn.commit()
            baris = conn.execute(
                "SELECT id, nama_lengkap, no_hp, email, peran FROM pengguna WHERE id = ?",
                (id_baru,),
            ).fetchone()
            return True, "Pendaftaran berhasil!", dict(baris)
    except sqlite3.IntegrityError:
        return False, "Email sudah terdaftar. Silakan gunakan email lain.", None


def masuk_pengguna(email: str, kata_sandi: str) -> tuple[bool, str, Optional[dict]]:
    """Autentikasi pengguna menggunakan email dan password."""
    email = email.strip().lower()
    if not email or not kata_sandi:
        return False, "Email dan password wajib diisi.", None

    with ambil_koneksi() as conn:
        baris = conn.execute(
            """
            SELECT id, nama_lengkap, no_hp, email, kata_sandi_hash, peran, status_aktif
            FROM pengguna WHERE email = ?
            """,
            (email,),
        ).fetchone()
        if not baris or not verifikasi_kata_sandi(kata_sandi, baris["kata_sandi_hash"]):
            return False, "Email atau password salah.", None
        if not baris["status_aktif"]:
            return False, "Akun Anda sedang dinonaktifkan.", None

        catat_aktivitas(baris["id"], "LOGIN", f"Pengguna masuk: {email}", koneksi=conn)
        conn.commit()
        data_pengguna = {
            "id": baris["id"],
            "nama_lengkap": baris["nama_lengkap"],
            "no_hp": baris["no_hp"],
            "email": baris["email"],
            "peran": baris["peran"],
        }
        return True, "Login berhasil!", data_pengguna


def ambil_pengguna_by_id(id_pengguna: int) -> Optional[dict]:
    with ambil_koneksi() as conn:
        baris = conn.execute(
            """
            SELECT id, nama_lengkap, no_hp, email, peran, status_aktif, dibuat_pada
            FROM pengguna WHERE id = ?
            """,
            (id_pengguna,),
        ).fetchone()
        return dict(baris) if baris else None


def perbarui_profil_pengguna(
    id_pengguna: int, nama_lengkap: str, no_hp: str
) -> tuple[bool, str]:
    nama_lengkap = nama_lengkap.strip()
    no_hp = no_hp.strip()
    if not nama_lengkap or not no_hp:
        return False, "Nama lengkap dan nomor HP wajib diisi."
    with ambil_koneksi() as conn:
        conn.execute(
            """
            UPDATE pengguna
            SET nama_lengkap = ?, no_hp = ?, diperbarui_pada = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (nama_lengkap, no_hp, id_pengguna),
        )
        catat_aktivitas(id_pengguna, "UBAH_PROFIL", "Memperbarui profil akun.", koneksi=conn)
        conn.commit()
    return True, "Profil berhasil diperbarui."


def simpan_alamat_pengguna(
    id_pengguna: int, data_alamat: dict, jadikan_utama: bool = True
) -> int:
    with ambil_koneksi() as conn:
        if jadikan_utama:
            conn.execute(
                "UPDATE alamat_pengguna SET adalah_utama = 0 WHERE id_pengguna = ?",
                (id_pengguna,),
            )
        cur = conn.execute(
            """
            INSERT INTO alamat_pengguna (
                id_pengguna, label_alamat, nama_penerima, no_telpon,
                provinsi, kota_kabupaten, kecamatan, kode_pos,
                alamat_lengkap, adalah_utama
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                id_pengguna,
                str(data_alamat.get("label_alamat", "Rumah")).strip() or "Rumah",
                str(data_alamat.get("nama_lengkap", "")).strip(),
                str(data_alamat.get("no_telpon", "")).strip(),
                str(data_alamat.get("provinsi", "")).strip(),
                str(data_alamat.get("kota_kabupaten", "")).strip(),
                str(data_alamat.get("kecamatan", "")).strip(),
                str(data_alamat.get("kode_pos", "")).strip(),
                str(data_alamat.get("alamat_lengkap", "")).strip(),
                1 if jadikan_utama else 0,
            ),
        )
        conn.commit()
        return cur.lastrowid


def ambil_alamat_pengguna(id_pengguna: int) -> list[dict]:
    with ambil_koneksi() as conn:
        baris = conn.execute(
            """
            SELECT * FROM alamat_pengguna
            WHERE id_pengguna = ?
            ORDER BY adalah_utama DESC, id DESC
            """,
            (id_pengguna,),
        ).fetchall()
        return [dict(b) for b in baris]


def ambil_alamat_utama(id_pengguna: int) -> Optional[dict]:
    with ambil_koneksi() as conn:
        baris = conn.execute(
            """
            SELECT * FROM alamat_pengguna
            WHERE id_pengguna = ?
            ORDER BY adalah_utama DESC, id DESC
            LIMIT 1
            """,
            (id_pengguna,),
        ).fetchone()
        return dict(baris) if baris else None


# ---------------------------------------------------------------------------
# Kategori, Produk, Varian & Ulasan
# ---------------------------------------------------------------------------


def ambil_semua_kategori() -> list[dict]:
    with ambil_koneksi() as conn:
        baris = conn.execute("SELECT * FROM kategori ORDER BY id ASC").fetchall()
        return [dict(b) for b in baris]


def ambil_semua_produk(
    id_kategori: Optional[int] = None, kata_kunci: str = ""
) -> list[dict]:
    kueri = """
        SELECT
            p.*,
            k.nama AS nama_kategori,
            COALESCE((SELECT ROUND(AVG(rating), 1) FROM ulasan_produk u WHERE u.id_produk = p.id), 0) AS rata_rating,
            COALESCE((SELECT COUNT(*) FROM ulasan_produk u WHERE u.id_produk = p.id), 0) AS jumlah_ulasan
        FROM produk p
        LEFT JOIN kategori k ON k.id = p.id_kategori
        WHERE p.status_aktif = 1
    """
    parameter: list = []
    if id_kategori is not None:
        kueri += " AND p.id_kategori = ?"
        parameter.append(id_kategori)
    if kata_kunci.strip():
        pola = f"%{kata_kunci.strip()}%"
        kueri += " AND (p.nama LIKE ? OR p.deskripsi LIKE ? OR p.kode_sku LIKE ?)"
        parameter.extend([pola, pola, pola])
    kueri += " ORDER BY p.id ASC"

    with ambil_koneksi() as conn:
        baris = conn.execute(kueri, parameter).fetchall()
        return [dict(b) for b in baris]


def ambil_produk_by_id(id_produk: int) -> Optional[dict]:
    with ambil_koneksi() as conn:
        baris = conn.execute(
            """
            SELECT p.*, k.nama AS nama_kategori
            FROM produk p
            LEFT JOIN kategori k ON k.id = p.id_kategori
            WHERE p.id = ?
            """,
            (id_produk,),
        ).fetchone()
        return dict(baris) if baris else None


def ambil_varian_produk(id_produk: int) -> list[dict]:
    with ambil_koneksi() as conn:
        baris = conn.execute(
            """
            SELECT * FROM varian_produk
            WHERE id_produk = ?
            ORDER BY CASE ukuran
                WHEN 'S' THEN 1
                WHEN 'M' THEN 2
                WHEN 'L' THEN 3
                WHEN 'XL' THEN 4
                WHEN 'XXL' THEN 5
                ELSE 6
            END
            """,
            (id_produk,),
        ).fetchall()
        return [dict(b) for b in baris]


def tambah_produk(
    kode_sku: str,
    nama: str,
    deskripsi: str,
    harga: int,
    stok: int,
    nama_file_gambar: str,
    id_kategori: Optional[int] = None,
    warna: str = "Multi",
    berat_gram: int = 250,
    mode_potong: str = "fit",
) -> tuple[bool, str, Optional[int]]:
    if harga < 0 or stok < 0:
        return False, "Harga dan stok tidak boleh bernilai negatif.", None
    try:
        with ambil_koneksi() as conn:
            cur = conn.execute(
                """
                INSERT INTO produk (
                    id_kategori, kode_sku, nama, deskripsi, harga, stok,
                    warna, berat_gram, nama_file_gambar, mode_potong
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    id_kategori,
                    kode_sku.strip().upper(),
                    nama.strip(),
                    deskripsi.strip(),
                    int(harga),
                    int(stok),
                    warna.strip(),
                    int(berat_gram),
                    nama_file_gambar.strip(),
                    mode_potong.strip(),
                ),
            )
            conn.commit()
            return True, "Produk berhasil ditambahkan.", cur.lastrowid
    except sqlite3.IntegrityError:
        return False, "Kode SKU atau nama produk sudah digunakan.", None


def perbarui_stok_produk(
    id_produk: int, stok_baru: int, ukuran: Optional[str] = None
) -> tuple[bool, str]:
    if stok_baru < 0:
        return False, "Stok tidak boleh negatif."
    with ambil_koneksi() as conn:
        if ukuran:
            conn.execute(
                """
                UPDATE varian_produk SET stok = ?
                WHERE id_produk = ? AND ukuran = ?
                """,
                (int(stok_baru), id_produk, ukuran),
            )
            total_stok = conn.execute(
                "SELECT COALESCE(SUM(stok), 0) FROM varian_produk WHERE id_produk = ?",
                (id_produk,),
            ).fetchone()[0]
            conn.execute(
                "UPDATE produk SET stok = ?, diperbarui_pada = CURRENT_TIMESTAMP WHERE id = ?",
                (int(total_stok), id_produk),
            )
        else:
            conn.execute(
                "UPDATE produk SET stok = ?, diperbarui_pada = CURRENT_TIMESTAMP WHERE id = ?",
                (int(stok_baru), id_produk),
            )
        conn.commit()
    return True, "Stok produk berhasil diperbarui."


def tambah_ulasan(
    id_produk: int, id_pengguna: int, rating: int, komentar: str = ""
) -> tuple[bool, str]:
    if not (1 <= int(rating) <= 5):
        return False, "Rating harus berada di antara 1 sampai 5."
    with ambil_koneksi() as conn:
        conn.execute(
            """
            INSERT INTO ulasan_produk (id_produk, id_pengguna, rating, komentar)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(id_produk, id_pengguna) DO UPDATE SET
                rating = excluded.rating,
                komentar = excluded.komentar,
                dibuat_pada = CURRENT_TIMESTAMP
            """,
            (id_produk, id_pengguna, int(rating), komentar.strip()),
        )
        conn.commit()
    return True, "Ulasan berhasil disimpan."


def ambil_ulasan_produk(id_produk: int) -> list[dict]:
    with ambil_koneksi() as conn:
        baris = conn.execute(
            """
            SELECT u.*, pg.nama_lengkap
            FROM ulasan_produk u
            JOIN pengguna pg ON pg.id = u.id_pengguna
            WHERE u.id_produk = ?
            ORDER BY u.dibuat_pada DESC
            """,
            (id_produk,),
        ).fetchall()
        return [dict(b) for b in baris]


# ---------------------------------------------------------------------------
# Keranjang Belanja
# ---------------------------------------------------------------------------


def ambil_item_keranjang(id_pengguna: int) -> list[dict]:
    with ambil_koneksi() as conn:
        baris = conn.execute(
            """
            SELECT
                k.id AS id_keranjang,
                k.id_pengguna,
                k.id_produk,
                k.ukuran,
                k.jumlah,
                p.kode_sku,
                p.nama,
                p.deskripsi,
                p.harga,
                p.stok,
                p.nama_file_gambar,
                p.mode_potong,
                p.berat_gram
            FROM keranjang k
            JOIN produk p ON p.id = k.id_produk
            WHERE k.id_pengguna = ?
            ORDER BY k.id ASC
            """,
            (id_pengguna,),
        ).fetchall()
        return [dict(b) for b in baris]


def hitung_jumlah_keranjang(id_pengguna: Optional[int]) -> int:
    if not id_pengguna:
        return 0
    with ambil_koneksi() as conn:
        baris = conn.execute(
            "SELECT COALESCE(SUM(jumlah), 0) AS total_jumlah FROM keranjang WHERE id_pengguna = ?",
            (id_pengguna,),
        ).fetchone()
        return int(baris["total_jumlah"]) if baris else 0


def tambah_ke_keranjang(
    id_pengguna: int, id_produk: int, jumlah: int = 1, ukuran: str = "L"
) -> tuple[bool, str]:
    ukuran = ukuran.strip().upper() or "L"
    with ambil_koneksi() as conn:
        produk = conn.execute(
            "SELECT id, nama, stok FROM produk WHERE id = ? AND status_aktif = 1",
            (id_produk,),
        ).fetchone()
        if not produk:
            return False, "Produk tidak ditemukan."
        if produk["stok"] <= 0:
            return False, f"Stok {produk['nama']} sedang habis."

        ada = conn.execute(
            """
            SELECT id, jumlah FROM keranjang
            WHERE id_pengguna = ? AND id_produk = ? AND ukuran = ?
            """,
            (id_pengguna, id_produk, ukuran),
        ).fetchone()
        if ada:
            jumlah_baru = min(ada["jumlah"] + max(1, jumlah), int(produk["stok"]))
            conn.execute(
                """
                UPDATE keranjang
                SET jumlah = ?, diperbarui_pada = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (jumlah_baru, ada["id"]),
            )
        else:
            jumlah_baru = min(max(1, jumlah), int(produk["stok"]))
            conn.execute(
                """
                INSERT INTO keranjang (id_pengguna, id_produk, ukuran, jumlah)
                VALUES (?, ?, ?, ?)
                """,
                (id_pengguna, id_produk, ukuran, jumlah_baru),
            )
        catat_aktivitas(
            id_pengguna,
            "TAMBAH_KERANJANG",
            f"{produk['nama']} (Ukuran {ukuran}) +{jumlah}",
            koneksi=conn,
        )
        conn.commit()
        return True, f"{produk['nama']} ditambahkan ke keranjang."


def ubah_jumlah_keranjang(
    id_pengguna: int,
    id_produk: int,
    nilai: int,
    adalah_selisih: bool = True,
    ukuran: str = "L",
) -> int:
    """Ubah jumlah item di keranjang. Mengembalikan jumlah baru (0 jika terhapus)."""
    with ambil_koneksi() as conn:
        baris = conn.execute(
            """
            SELECT k.id, k.jumlah, p.stok
            FROM keranjang k
            JOIN produk p ON p.id = k.id_produk
            WHERE k.id_pengguna = ? AND k.id_produk = ? AND k.ukuran = ?
            """,
            (id_pengguna, id_produk, ukuran),
        ).fetchone()
        if not baris:
            return 0

        jumlah_baru = baris["jumlah"] + nilai if adalah_selisih else nilai
        if jumlah_baru <= 0:
            conn.execute("DELETE FROM keranjang WHERE id = ?", (baris["id"],))
            conn.commit()
            return 0

        jumlah_baru = min(jumlah_baru, int(baris["stok"]))
        conn.execute(
            """
            UPDATE keranjang
            SET jumlah = ?, diperbarui_pada = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (jumlah_baru, baris["id"]),
        )
        conn.commit()
        return jumlah_baru


def hapus_dari_keranjang(
    id_pengguna: int, id_produk: int, ukuran: str = "L"
) -> bool:
    with ambil_koneksi() as conn:
        cur = conn.execute(
            """
            DELETE FROM keranjang
            WHERE id_pengguna = ? AND id_produk = ? AND ukuran = ?
            """,
            (id_pengguna, id_produk, ukuran),
        )
        conn.commit()
        return cur.rowcount > 0


def kosongkan_keranjang(id_pengguna: int) -> None:
    with ambil_koneksi() as conn:
        conn.execute("DELETE FROM keranjang WHERE id_pengguna = ?", (id_pengguna,))
        conn.commit()


# ---------------------------------------------------------------------------
# Voucher, Metode Pembayaran, dan Kalkulasi Harga
# ---------------------------------------------------------------------------


def ambil_metode_pembayaran_aktif() -> list[dict]:
    with ambil_koneksi() as conn:
        baris = conn.execute(
            "SELECT * FROM metode_pembayaran WHERE aktif = 1 ORDER BY id ASC"
        ).fetchall()
        return [dict(b) for b in baris]


def validasi_voucher(
    kode_voucher: str, subtotal: int
) -> tuple[bool, str, int, Optional[int]]:
    """Validasi kode voucher. Return: (valid, pesan, nominal_diskon, id_voucher)."""
    kode = kode_voucher.strip().upper()
    if not kode:
        return False, "Kode voucher kosong.", 0, None

    with ambil_koneksi() as conn:
        v = conn.execute(
            "SELECT * FROM voucher_diskon WHERE kode = ? AND aktif = 1", (kode,)
        ).fetchone()
        if not v:
            return False, "Kode voucher tidak ditemukan atau tidak aktif.", 0, None
        if v["digunakan"] >= v["kuota"]:
            return False, "Kuota voucher sudah habis.", 0, None
        if v["berlaku_sampai"]:
            hari_ini = datetime.now().strftime("%Y-%m-%d")
            if hari_ini > v["berlaku_sampai"]:
                return False, "Voucher sudah kedaluwarsa.", 0, None
        if subtotal < int(v["minimal_belanja"]):
            return (
                False,
                f"Minimal belanja Rp {int(v['minimal_belanja']):,}".replace(",", "."),
                0,
                None,
            )

        if v["jenis_diskon"] == "nominal":
            potongan = int(v["nilai_diskon"])
        else:
            potongan = int(subtotal * int(v["nilai_diskon"]) / 100)
            if v["maksimal_potongan"]:
                potongan = min(potongan, int(v["maksimal_potongan"]))
        potongan = min(potongan, subtotal)
        return True, f"Voucher {kode} berhasil diterapkan!", potongan, v["id"]


def hitung_ringkasan_pesanan(
    item_keranjang: list[dict], kode_voucher: str = "", biaya_admin: int = 0
) -> dict:
    """Hitung subtotal, ongkir, diskon (voucher/otomatis), biaya admin, dan total."""
    subtotal = sum(int(item["harga"]) * int(item["jumlah"]) for item in item_keranjang)
    ongkir = 0
    diskon = 0
    id_voucher: Optional[int] = None
    kode_dipakai = ""

    if kode_voucher.strip():
        valid, _, potongan, id_v = validasi_voucher(kode_voucher, subtotal)
        if valid:
            diskon = potongan
            id_voucher = id_v
            kode_dipakai = kode_voucher.strip().upper()
    elif subtotal >= BATAS_DISKON_OTOMATIS:
        diskon = NOMINAL_DISKON_OTOMATIS
        kode_dipakai = "ELEMEN75"

    total = max(0, subtotal - diskon + ongkir + int(biaya_admin))
    return {
        "subtotal": subtotal,
        "ongkir": ongkir,
        "diskon": diskon,
        "biaya_admin": int(biaya_admin),
        "total": total,
        "id_voucher": id_voucher,
        "kode_voucher": kode_dipakai,
    }


# ---------------------------------------------------------------------------
# Pesanan, Riwayat Pembayaran, & Pengiriman
# ---------------------------------------------------------------------------


def _buat_nomor_pesanan(conn: sqlite3.Connection) -> str:
    tanggal = datetime.now().strftime("%Y%m%d")
    jumlah_hari_ini = conn.execute(
        "SELECT COUNT(*) FROM pesanan WHERE nomor_pesanan LIKE ?",
        (f"EM-{tanggal}-%",),
    ).fetchone()[0]
    return f"EM-{tanggal}-{jumlah_hari_ini + 1:04d}"


def buat_pesanan(
    id_pengguna: int,
    info_pengiriman: dict,
    metode_pembayaran: str,
    kode_voucher: str = "",
    catatan: str = "",
) -> tuple[bool, str, Optional[dict]]:
    """Proses checkout lengkap dalam satu transaksi atomik SQLite."""
    kolom_wajib = [
        ("nama_lengkap", "Nama Lengkap"),
        ("no_telpon", "No. Telpon"),
        ("provinsi", "Provinsi"),
        ("kota_kabupaten", "Kota/Kabupaten"),
        ("alamat_lengkap", "Alamat Lengkap"),
    ]
    data_bersih: dict[str, str] = {}
    for kunci, label in kolom_wajib:
        nilai = str(info_pengiriman.get(kunci, "")).strip()
        if not nilai:
            return False, f"{label} wajib diisi.", None
        data_bersih[kunci] = nilai

    metode_pembayaran = metode_pembayaran.strip()
    if not metode_pembayaran:
        return False, "Silakan pilih metode pembayaran.", None

    with ambil_koneksi() as conn:
        baris_item = conn.execute(
            """
            SELECT k.id_produk, k.ukuran, k.jumlah, p.nama, p.harga, p.stok
            FROM keranjang k
            JOIN produk p ON p.id = k.id_produk
            WHERE k.id_pengguna = ?
            """,
            (id_pengguna,),
        ).fetchall()
        if not baris_item:
            return False, "Keranjang belanja kosong.", None

        for it in baris_item:
            if it["jumlah"] > it["stok"]:
                return (
                    False,
                    f"Stok {it['nama']} tidak mencukupi (sisa {it['stok']}).",
                    None,
                )

        # Ambil biaya admin metode pembayaran dari DB
        mp = conn.execute(
            "SELECT * FROM metode_pembayaran WHERE nama = ? AND aktif = 1",
            (metode_pembayaran,),
        ).fetchone()
        biaya_admin = int(mp["biaya_admin"]) if mp else 0

        ringkasan = hitung_ringkasan_pesanan(
            [dict(i) for i in baris_item],
            kode_voucher=kode_voucher,
            biaya_admin=biaya_admin,
        )
        nomor_pesanan = _buat_nomor_pesanan(conn)

        cur = conn.execute(
            """
            INSERT INTO pesanan (
                nomor_pesanan, id_pengguna, nama_lengkap, no_telpon, provinsi,
                kota_kabupaten, alamat_lengkap, metode_pembayaran, id_voucher,
                kode_voucher, subtotal, ongkir, diskon, biaya_admin, total,
                catatan, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Diproses')
            """,
            (
                nomor_pesanan,
                id_pengguna,
                data_bersih["nama_lengkap"],
                data_bersih["no_telpon"],
                data_bersih["provinsi"],
                data_bersih["kota_kabupaten"],
                data_bersih["alamat_lengkap"],
                metode_pembayaran,
                ringkasan["id_voucher"],
                ringkasan["kode_voucher"],
                ringkasan["subtotal"],
                ringkasan["ongkir"],
                ringkasan["diskon"],
                ringkasan["biaya_admin"],
                ringkasan["total"],
                catatan.strip(),
            ),
        )
        id_pesanan = cur.lastrowid

        # Simpan detail pesanan & kurangi stok produk serta varian
        for it in baris_item:
            subtotal_item = int(it["harga"]) * int(it["jumlah"])
            conn.execute(
                """
                INSERT INTO detail_pesanan (
                    id_pesanan, id_produk, nama_produk, ukuran,
                    harga_satuan, jumlah, subtotal_item
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    id_pesanan,
                    it["id_produk"],
                    it["nama"],
                    it["ukuran"],
                    it["harga"],
                    it["jumlah"],
                    subtotal_item,
                ),
            )
            conn.execute(
                "UPDATE produk SET stok = stok - ?, diperbarui_pada = CURRENT_TIMESTAMP WHERE id = ?",
                (it["jumlah"], it["id_produk"]),
            )
            conn.execute(
                """
                UPDATE varian_produk
                SET stok = MAX(0, stok - ?)
                WHERE id_produk = ? AND ukuran = ?
                """,
                (it["jumlah"], it["id_produk"], it["ukuran"]),
            )

        # Catat voucher terpakai jika ada
        if ringkasan["id_voucher"]:
            conn.execute(
                "UPDATE voucher_diskon SET digunakan = digunakan + 1 WHERE id = ?",
                (ringkasan["id_voucher"],),
            )

        # Catat riwayat pembayaran
        kode_ref = f"PAY-{nomor_pesanan}-{secrets.token_hex(3).upper()}"
        status_bayar = "Menunggu" if "COD" in metode_pembayaran.upper() or "Delivery" in metode_pembayaran else "Berhasil"
        conn.execute(
            """
            INSERT INTO riwayat_pembayaran (
                id_pesanan, metode_pembayaran, jumlah_bayar,
                status_pembayaran, kode_referensi
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (id_pesanan, metode_pembayaran, ringkasan["total"], status_bayar, kode_ref),
        )

        # Catat data pengiriman awal
        resi_awal = f"EMRS{datetime.now().strftime('%y%m%d')}{id_pesanan:04d}"
        conn.execute(
            """
            INSERT INTO pengiriman (
                id_pesanan, kurir, nomor_resi, status_pengiriman, estimasi_tiba
            )
            VALUES (?, 'JNE Reguler', ?, 'Disiapkan', '2-4 hari kerja')
            """,
            (id_pesanan, resi_awal),
        )

        # Perbarui alamat utama pengguna agar otomatis terisi di transaksi berikutnya
        conn.execute(
            "UPDATE alamat_pengguna SET adalah_utama = 0 WHERE id_pengguna = ?",
            (id_pengguna,),
        )
        conn.execute(
            """
            INSERT INTO alamat_pengguna (
                id_pengguna, label_alamat, nama_penerima, no_telpon,
                provinsi, kota_kabupaten, alamat_lengkap, adalah_utama
            )
            VALUES (?, 'Pengiriman Terakhir', ?, ?, ?, ?, ?, 1)
            """,
            (
                id_pengguna,
                data_bersih["nama_lengkap"],
                data_bersih["no_telpon"],
                data_bersih["provinsi"],
                data_bersih["kota_kabupaten"],
                data_bersih["alamat_lengkap"],
            ),
        )

        # Kosongkan keranjang pengguna
        conn.execute("DELETE FROM keranjang WHERE id_pengguna = ?", (id_pengguna,))
        catat_aktivitas(
            id_pengguna,
            "CHECKOUT",
            f"Pesanan {nomor_pesanan} dibuat ({metode_pembayaran}, Rp {ringkasan['total']:,})".replace(",", "."),
            koneksi=conn,
        )
        conn.commit()

        baris_pesanan = conn.execute(
            "SELECT * FROM ringkasan_pesanan_lengkap WHERE id = ?", (id_pesanan,)
        ).fetchone()
        return True, "Pembayaran berhasil dikonfirmasi!", dict(baris_pesanan)


def ambil_pesanan_pengguna(id_pengguna: int) -> list[dict]:
    with ambil_koneksi() as conn:
        baris = conn.execute(
            """
            SELECT p.*, pg.kurir, pg.nomor_resi, pg.status_pengiriman,
                   rb.status_pembayaran, rb.kode_referensi AS referensi_pembayaran
            FROM pesanan p
            LEFT JOIN pengiriman pg ON pg.id_pesanan = p.id
            LEFT JOIN riwayat_pembayaran rb ON rb.id_pesanan = p.id
            WHERE p.id_pengguna = ?
            ORDER BY p.dibuat_pada DESC, p.id DESC
            """,
            (id_pengguna,),
        ).fetchall()
        return [dict(b) for b in baris]


def ambil_detail_pesanan(id_pesanan: int) -> Optional[dict]:
    with ambil_koneksi() as conn:
        header = conn.execute(
            "SELECT * FROM ringkasan_pesanan_lengkap WHERE id = ?", (id_pesanan,)
        ).fetchone()
        if not header:
            return None
        items = conn.execute(
            "SELECT * FROM detail_pesanan WHERE id_pesanan = ? ORDER BY id ASC",
            (id_pesanan,),
        ).fetchall()
        hasil = dict(header)
        hasil["item"] = [dict(i) for i in items]
        return hasil


def ubah_status_pesanan(
    id_pesanan: int, status_baru: str, id_pengguna_aktor: Optional[int] = None
) -> tuple[bool, str]:
    status_valid = {"Menunggu Pembayaran", "Diproses", "Dikirim", "Selesai", "Dibatalkan"}
    if status_baru not in status_valid:
        return False, "Status pesanan tidak valid."
    with ambil_koneksi() as conn:
        conn.execute(
            """
            UPDATE pesanan
            SET status = ?, diperbarui_pada = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (status_baru, id_pesanan),
        )
        peta_kirim = {
            "Diproses": "Dikemas",
            "Dikirim": "Dikirim",
            "Selesai": "Diterima",
        }
        if status_baru in peta_kirim:
            conn.execute(
                """
                UPDATE pengiriman
                SET status_pengiriman = ?, diperbarui_pada = CURRENT_TIMESTAMP
                WHERE id_pesanan = ?
                """,
                (peta_kirim[status_baru], id_pesanan),
            )
        catat_aktivitas(
            id_pengguna_aktor,
            "UBAH_STATUS_PESANAN",
            f"Pesanan #{id_pesanan} diubah ke '{status_baru}'",
            koneksi=conn,
        )
        conn.commit()
    return True, f"Status pesanan diperbarui menjadi '{status_baru}'."


def ambil_riwayat_aktivitas(
    id_pengguna: Optional[int] = None, batas: int = 50
) -> list[dict]:
    with ambil_koneksi() as conn:
        if id_pengguna is not None:
            baris = conn.execute(
                """
                SELECT * FROM log_aktivitas
                WHERE id_pengguna = ?
                ORDER BY id DESC LIMIT ?
                """,
                (id_pengguna, int(batas)),
            ).fetchall()
        else:
            baris = conn.execute(
                "SELECT * FROM log_aktivitas ORDER BY id DESC LIMIT ?", (int(batas),)
            ).fetchall()
        return [dict(b) for b in baris]


def ambil_statistik_toko() -> dict:
    """Statistik ringkas toko untuk keperluan laporan / dashboard admin."""
    with ambil_koneksi() as conn:
        total_pengguna = conn.execute("SELECT COUNT(*) FROM pengguna").fetchone()[0]
        total_produk = conn.execute("SELECT COUNT(*) FROM produk WHERE status_aktif = 1").fetchone()[0]
        total_pesanan = conn.execute("SELECT COUNT(*) FROM pesanan").fetchone()[0]
        total_omzet = conn.execute(
            "SELECT COALESCE(SUM(total), 0) FROM pesanan WHERE status != 'Dibatalkan'"
        ).fetchone()[0]
        stok_menipis = conn.execute(
            "SELECT COUNT(*) FROM produk WHERE stok <= 5 AND status_aktif = 1"
        ).fetchone()[0]
        return {
            "total_pengguna": int(total_pengguna),
            "total_produk": int(total_produk),
            "total_pesanan": int(total_pesanan),
            "total_omzet": int(total_omzet),
            "stok_menipis": int(stok_menipis),
        }


if __name__ == "__main__":
    inisialisasi_db()
    print("Database ELEMENMAGIC.COM berhasil diinisialisasi:", LOKASI_DB)
    print("Statistik awal:", ambil_statistik_toko())
