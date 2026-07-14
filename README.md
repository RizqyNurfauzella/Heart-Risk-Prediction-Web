# Web Machine Learning Diagnosis Kesehatan

Web lokal untuk menampilkan hasil prediksi model machine learning (XGBoost/Random Forest). Mendukung upload data pasien mentah (CSV) atau fitur terekstraksi (Excel).

## Struktur Folder

```text
Web Machine Learning/
├── app.py                  # Backend server + API prediksi
├── index.html              # Halaman utama
├── app.js                  # Logic frontend
├── style.css               # Tampilan web
├── favicon.ico             # Icon tab browser
├── requirements.txt        # Daftar library Python
├── model/
│   ├── model.pkl           # Model machine learning
│   └── features.pkl        # Urutan 64 fitur untuk model
├── data/
│   ├── Deflasi Fitur.xlsx  # Data fitur rujukan
│   └── S01_omron_2.csv     # Contoh CSV mentah
└── notebooks/
    └── ML_Classification.ipynb
```

## Cara Menjalankan

1. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Jalankan server**
   ```bash
   python app.py
   ```

3. **Buka di browser**
   ```text
   http://127.0.0.1:8000
   ```

## Cara Menggunakan Web

1. Buka web di browser.
2. Klik **Pilih File Data**.
3. Pilih salah satu format:
   - **Excel (.xlsx)**: file berisi fitur yang sudah diekstraksi, seperti `data/Deflasi Fitur.xlsx`.
   - **CSV (.csv)**: file sinyal mentah, seperti `data/S01_omron_2.csv`.
4. Klik **Prediksi**.

## Catatan CSV Mentah

CSV mentah belum diekstrak langsung oleh web. Untuk sementara, web mencocokkan nama file CSV dengan kolom `File` di `data/Deflasi Fitur.xlsx`.

Contoh:
- Upload `S01_omron_2.csv`
- Web mencari `S01_omron_2` di `Deflasi Fitur.xlsx`
- Jika ketemu, 64 fitur diambil dari Excel
- Jika tidak ketemu, web menampilkan error

Agar semua CSV mentah baru bisa diprediksi, perlu notebook/script ekstraksi fitur asli yang mengubah `time_ms/raw/mv` menjadi 64 fitur model.

## Catatan untuk XGBoost

Jika `model.pkl` bermasalah saat dibuka di laptop lain karena beda versi XGBoost, lebih aman ekspor dari Colab dalam format native:

```python
xgb_model.save_model("model.json")
```

Lalu sesuaikan loader di `app.py`.
