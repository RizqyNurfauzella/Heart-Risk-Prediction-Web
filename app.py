from __future__ import annotations

import json
import pickle
import warnings
import tempfile
import uuid
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from typing import Any

# Matikan warning XGBoost lama
warnings.filterwarnings("ignore", category=UserWarning)

ROOT = Path(__file__).resolve().parent
MODEL_PATH = ROOT / "model" / "model.pkl"
FEATURES_PATH = ROOT / "model" / "features.pkl"
REFERENCE_FEATURES_PATH = ROOT / "data" / "Deflasi Fitur.xlsx"
HOST = "127.0.0.1"
PORT = 8000

_model: Any | None = None
_features: list[str] | None = None


def load_features() -> list[str]:
    global _features
    if _features is not None:
        return _features
    if not FEATURES_PATH.exists():
        raise FileNotFoundError("features.pkl tidak ditemukan")
    with FEATURES_PATH.open("rb") as f:
        _features = pickle.load(f)
    return _features


def load_model() -> Any:
    global _model
    if _model is not None:
        return _model
    if not MODEL_PATH.exists():
        raise FileNotFoundError("model.pkl tidak ditemukan")
    with MODEL_PATH.open("rb") as f:
        _model = pickle.load(f)
    return _model


def as_float(value: Any, name: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Field '{name}' harus angka") from exc


def predict(payload: dict[str, Any]) -> dict[str, Any]:
    # Wajib import xgboost saat runtime
    import xgboost  # type: ignore

    features = load_features()
    model = load_model()

    # Ambil input sesuai urutan features.pkl
    values = {name: as_float(payload.get(name, 0), name) for name in features}
    row = [[values[name] for name in features]]

    raw_prediction = int(model.predict(row)[0])
    
    confidence = 1.0
    if hasattr(model, "predict_proba"):
        probabilities = model.predict_proba(row)[0]
        confidence = round(float(max(probabilities)), 4)

    # Menentukan tingkatan diagnosis & advice berdasarkan prediksi dan confidence
    if raw_prediction == 1:
        if confidence >= 0.8:
            diagnosis = "Risiko Tinggi Heart Failure"
            status_class = "danger"
            advice = "Terdeteksi indikasi gagal jantung dengan tingkat keyakinan tinggi. SEGERA konsultasikan dengan dokter spesialis jantung untuk penanganan medis."
        else:
            diagnosis = "Terindikasi Risiko (Pemeriksaan Lanjut)"
            status_class = "warning"
            advice = "Terdeteksi potensi risiko gagal jantung dengan tingkat keyakinan sedang. Disarankan melakukan pemeriksaan elektrokardiogram (EKG) atau echocardiography lanjutan."
    else:
        if confidence >= 0.8:
            diagnosis = "Normal (Risiko Rendah)"
            status_class = "success"
            advice = "Hasil analisis sinyal menunjukkan kondisi jantung normal dengan tingkat keyakinan tinggi. Pertahankan pola makan sehat dan olahraga teratur."
        else:
            diagnosis = "Normal (Observasi)"
            status_class = "warning"
            advice = "Hasil analisis sinyal normal, namun tingkat keyakinan rendah. Tetap pantau kondisi tubuh secara berkala dan konsultasikan jika ada gejala klinis."

    return {
        "diagnosis": diagnosis,
        "status_class": status_class,
        "confidence": confidence,
        "advice": advice,
        "mode": "model.pkl",
    }


def parse_uploaded_file(filename: str, content: bytes) -> dict[str, float]:
    import pandas as pd

    features = load_features()
    suffix = Path(filename).suffix.lower()
    temp_path = Path(tempfile.gettempdir()) / f"upload-{uuid.uuid4().hex}{suffix}"
    temp_path.write_bytes(content)

    try:
        if suffix == ".csv":
            df = pd.read_csv(temp_path)
        elif suffix in {".xlsx", ".xls"}:
            df = pd.read_excel(temp_path)
        else:
            raise ValueError("File harus CSV atau Excel (.xlsx)")

        if df.empty:
            raise ValueError("File kosong")

        # Jika file sudah berupa hasil ekstraksi seperti Deflasi Fitur.xlsx,
        # ambil kolom fitur yang cocok langsung.
        matched = [name for name in features if name in df.columns]
        if matched:
            row = df.iloc[0].fillna(0)  # Isi nilai kosong/NaN dengan 0 sebelum konversi ke float
            
            # Konversi float murni agar tak menghasilkan string "NaN" atau infinity saat diserialisasi JSON
            import math
            def safe_float(v):
                val = as_float(v, "check")
                return 0.0 if math.isnan(val) or math.isinf(val) else val

            return {name: safe_float(row.get(name, 0)) for name in features}

        # S01_omron_2.csv masih data mentah (time_ms, raw, mv).
        # Notebook yang ada hanya memuat Deflasi Fitur.xlsx; tidak berisi pipeline ekstraksi
        # time_ms/raw/mv -> MFCC/Wavelet. Untuk file contoh, ambil fitur dari baris referensi
        # berdasarkan nama file (S01_omron_2.csv -> File == S01_omron_2).
        if suffix == ".csv" and {"time_ms", "raw", "mv"}.issubset(df.columns):
            if not REFERENCE_FEATURES_PATH.exists():
                raise ValueError("Deflasi Fitur.xlsx tidak ditemukan untuk lookup fitur CSV mentah")

            reference = pd.read_excel(REFERENCE_FEATURES_PATH)
            file_id = Path(filename).stem
            rows = reference[reference["File"].astype(str).str.lower() == file_id.lower()]
            if rows.empty:
                raise ValueError(
                    f"Data mentah '{file_id}' belum ada di Deflasi Fitur.xlsx. "
                    "Tambahkan hasil ekstraksi fiturnya dulu, atau kirim notebook ekstraksi fitur asli."
                )

            row = rows.iloc[0].fillna(0)

            import math
            def safe_float(v):
                val = as_float(v, "check")
                return 0.0 if math.isnan(val) or math.isinf(val) else val

            return {name: safe_float(row.get(name, 0)) for name in features}

        raise ValueError("Kolom file tidak cocok. Upload CSV mentah time_ms/raw/mv atau Excel hasil ekstraksi fitur.")
    finally:
        temp_path.unlink(missing_ok=True)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self) -> None:
        if self.path == "/api/features":
            try:
                self.send_json({"features": load_features()})
            except Exception as exc:
                self.send_json({"error": str(exc)}, 500)
            return
        super().do_GET()

    def do_POST(self) -> None:
        if self.path == "/api/parse-file":
            try:
                content_type = self.headers.get("Content-Type", "")
                boundary = content_type.split("boundary=")[-1].encode()
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length)

                marker = b"filename=\""
                start = body.find(marker)
                if start == -1:
                    raise ValueError("File belum dipilih")
                start += len(marker)
                end = body.find(b"\"", start)
                filename = body[start:end].decode("utf-8", errors="ignore")

                file_start = body.find(b"\r\n\r\n", end) + 4
                file_end = body.rfind(b"\r\n--" + boundary)
                if file_start < 4 or file_end <= file_start:
                    raise ValueError("Upload file tidak valid")

                data = parse_uploaded_file(filename, body[file_start:file_end])
                self.send_json({"data": data})
            except ValueError as exc:
                self.send_json({"error": str(exc)}, 400)
            except Exception as exc:
                self.send_json({"error": f"Gagal membaca file: {exc}"}, 500)
            return

        if self.path != "/api/predict":
            self.send_json({"error": "Endpoint tidak ditemukan"}, 404)
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length) or b"{}")
            self.send_json(predict(payload))
        except ValueError as exc:
            self.send_json({"error": str(exc)}, 400)
        except Exception as exc:
            self.send_json({"error": f"Prediksi gagal: {exc}"}, 500)

    def send_json(self, data: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    # Cek file saat startup
    try:
        load_features()
        load_model()
        print("✓ model.pkl dan features.pkl berhasil dibaca.")
    except Exception as exc:
        print(f"⚠ Gagal memuat model: {exc}")
        print("Pastikan model.pkl dan features.pkl ada di folder ini.")

    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Web jalan: http://{HOST}:{PORT}")
    server.serve_forever()
