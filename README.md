# Overtime Tracker

Aplikasi web lokal untuk satu karyawan mencatat jam lembur dan menghitung estimasi upah lembur.

## Fitur
- Pengaturan gaji bulanan dan sistem 5/6 hari kerja.
- Input lembur manual, termasuk lembur melewati tengah malam.
- Tombol Mulai/Selesai dengan waktu laptop.
- Kalkulasi upah lembur.
- Riwayat, filter per bulan, hapus catatan.
- Rekap bulanan, grafik, ekspor CSV.
- Cetak halaman / Simpan sebagai PDF melalui browser.
- Peringatan jika akumulasi catatan melewati 4 jam per hari atau 18 jam per minggu.

## Menjalankan di Windows
1. Instal Python 3.10 atau lebih baru dan centang **Add Python to PATH**.
2. Ekstrak folder aplikasi.
3. Klik dua kali `jalankan.bat`.
4. Tunggu instalasi dependensi selesai. Browser akan membuka `http://127.0.0.1:8000`.
5. Untuk menghentikan aplikasi, tutup jendela terminal.

## Menjalankan manual
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Database dan cadangan
Database SQLite dibuat otomatis sebagai `overtime.db` di folder aplikasi. Untuk mencadangkan, hentikan aplikasi lalu salin file `overtime.db` ke lokasi aman. Jangan hapus file tersebut jika ingin mempertahankan riwayat.

## Pengujian
```bash
pip install pytest
pytest -q
```

## Catatan perhitungan
Upah sejam = gaji bulanan / 173. Hari kerja: jam pertama 1,5 kali dan jam berikutnya 2 kali. Hari libur: untuk sistem 6 hari kerja, 7 jam pertama 2 kali, jam ke-8 3 kali, sisanya 4 kali; untuk sistem 5 hari kerja, 8 jam pertama 2 kali, jam ke-9 3 kali, sisanya 4 kali.

Perhitungan ini merupakan implementasi rumus umum yang dirujuk pada PP 35 Tahun 2021. Aplikasi menganggap jenis hari dipilih manual dan menghitung durasi maksimum 24 jam per catatan. Peringatan 4 jam/hari dan 18 jam/minggu merupakan pengingat berdasarkan seluruh catatan yang dimasukkan; aplikasi bukan sistem absensi/payroll perusahaan dan bukan nasihat hukum. Pastikan penerapan sesuai kondisi kerja dan ketentuan yang berlaku.

## Keterbatasan
- Aplikasi berjalan lokal pada satu laptop, tidak tersinkron ke perangkat lain.
- Tidak ada akun/login karena dirancang untuk satu karyawan.
- Grafik memerlukan koneksi internet untuk memuat Chart.js dari CDN.
- Tombol timer menggunakan jam sistem laptop.
