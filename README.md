# Bot Dukungan KoinKilat

Bot Discord untuk layanan top-up game **KoinKilat**. Bot menjawab FAQ otomatis dan meneruskan masalah ke spesialis jika belum selesai.

## Fitur
* **Jawab FAQ Otomatis:** Menjawab pertanyaan umum pelanggan.
* **Kirim ke Spesialis:**
  * **Programmer:** Masalah website atau pembayaran.
  * **Layanan Produk:** Masalah paket top-up, salah ID game, atau voucher.
* **Simpan ke Database:** Menyimpan pertanyaan ke spesialis ke tabel SQLite (`tickets`).
* **Pesan Teks (Opsional Suara):** Memproses pesan teks, dan bisa ditambah pesan suara.
* **Tampilan Jelas:** Pakai Embed dan tombol di Discord.

## Menjalankan Bot
1. Pasang library:
   `pip install -r requirements.txt`
2. Salin `.env.example` menjadi `.env`, lalu isi `DISCORD_TOKEN` dengan token bot kamu.
3. Jalankan:
   `python bot.py`

## Panduan Admin
* **Lihat Laporan:** Gunakan `/tickets` atau cek tabel `tickets` di database `koinkilat.db`.
* **Tandai Selesai:** Gunakan `/selesai` untuk mengubah status tiket jadi `resolved` setelah beres.
* **Tambah FAQ:** Edit `faq.json`, lalu nyalakan ulang bot.
