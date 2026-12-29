# Mulai cepat · 3 langkah

Satu koordinator dan 2–5 agent AI di satu grup Telegram, masing-masing dengan bot sendiri.
Yang dibutuhkan: server Linux (VPS kecil cukup, atau WSL2) yang bisa diakses lewat SSH, Telegram, dan akun model
(Claude Pro/Max, OpenRouter, Gemini, dan lain-lain).

## 1 · Hermes

Pasang Hermes Agent di server:

```bash
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash
source ~/.bashrc
hermes --version
```

Tidak perlu `hermes setup` atau memilih model di sini; model dipilih di langkah 3.

## 2 · Telegram

1. Buat satu grup Telegram untuk tim.
2. Untuk setiap anggota (koordinator dan tiap agent), di chat dengan **@BotFather**:
   - `/newbot` → nama tampilan (misalnya `Agent Banjir (Banyu)`) → username berakhiran `bot`
   - simpan **token**-nya untuk langkah 3 (token = kata sandi, jangan dikirim ke chat atau screenshot)
   - `/setprivacy` → pilih bot → **Disable**
   - **baru setelah itu** masukkan bot ke grup

Urutan ini penting: kalau bot masuk grup sebelum privacy dimatikan, keluarkan lalu masukkan lagi.

## 3 · Setup Hermes

```bash
git clone https://github.com/nanangfajaru/hermes-multiagent-telegram.git
cd hermes-multiagent-telegram
./setup.sh
```

Wizard hanya menanyakan empat hal:

| Pertanyaan | Yang Anda lakukan |
|---|---|
| **Tim** | nama tim, bahasa, koordinator, 2–5 agent (nama, peran, emoji, fokus) |
| **Token bot** | tempel token dari langkah 2 (tidak tampil di layar) |
| **Grup** | kirim `/hello@<bot_koordinator>` di grup; ID grup dan ID Anda terdeteksi otomatis |
| **Model** | pilih model untuk tiap anggota (misalnya Claude untuk koordinator, model lebih cepat untuk agent) |

Sisanya otomatis: profil Hermes per anggota, aturan grup, gateway, dan pengecekan akhir.

**Selesai kalau** Anda menulis `halo semua` di grup dan semua bot membalas.

## Setelah jalan

| Anda tulis di grup | Yang menjawab |
|---|---|
| `halo semua` | semua bot, satu baris masing-masing |
| `Banyu, sungai aman?` | hanya Banyu |
| pertanyaan umum | koordinator bertanya ke agent terkait, lalu merangkum |
| `Aang, rapatkan kondisi hari ini` atau `/meeting <topik>` | rapat tim |

Ulang satu bagian kapan saja: `./setup.sh --only <team|bots|ids|install|models|rules|gateway|check>`.
Panduan lengkap (bahasa Inggris): [01 Hermes](01-hermes.md) · [02 Telegram](02-telegram.md) · [03 Setup Hermes](03-setup-hermes.md) · [04 Cara kerja](04-how-it-works.md) · [05 Pengembangan](05-extending.md) · [06 Masalah umum](06-troubleshooting.md)
