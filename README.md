# MetaLens

MetaLens is a dark-mode Digital Forensics & OSINT dashboard for inspecting image metadata, capture coordinates, cryptographic hashes, Error Level Analysis (ELA), embedded thumbnails, and editing/AI provenance signals.

## Features

- Magic-byte validation and a 20 MB upload limit for JPG, PNG, WEBP, TIFF, and HEIC.
- ExifTool extraction when the system binary is available, with Pillow fallback for common formats.
- Categorized EXIF, IPTC, XMP, ICC, GPS, MakerNotes, Composite, and Raw metadata.
- MD5, SHA-1, and SHA-256 hashes; ELA visualization; embedded EXIF thumbnail extraction.
- Best-effort Nominatim reverse geocoding with OpenStreetMap and Google Maps links.
- Metadata stripping that re-encodes a clean image without EXIF/IPTC/XMP/ICC/comments.
- PDF, JSON, and CSV forensic report exports.
- React/Vite dashboard with Leaflet + OpenStreetMap tiles and a responsive mobile layout.

## Repository layout

```text
backend/       FastAPI service and forensic processing modules
frontend/      React + Vite dashboard
docker-compose.yml
```

## Run locally on Windows PowerShell

Install Python 3.10+ and Node.js 18+ first. ExifTool is optional locally; without it, the API uses Pillow's available metadata support.

### Backend

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The API is available at `http://localhost:8000`; interactive API documentation is at `http://localhost:8000/docs`.

### Frontend

Open a second PowerShell window:

```powershell
cd frontend
npm install
$env:VITE_API_URL = "http://localhost:8000"
npm run dev
```

Open `http://localhost:5173` in a browser. `VITE_API_URL` defaults to `http://localhost:8000` when it is not set.

## Run with Docker

```powershell
docker compose up --build
```

The frontend is served at `http://localhost:5173` and the backend at `http://localhost:8000`.

## API endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Service and ExifTool availability status |
| `POST` | `/api/analyze` | Analyze an image upload and return structured forensic JSON |
| `POST` | `/api/strip` | Download a re-encoded image with metadata removed |
| `POST` | `/api/report` | Generate PDF, JSON, or CSV from analysis JSON or an image upload |

## Privacy and operational notes

Uploads are read into memory and are not persisted by the application workflow. ExifTool uses a short-lived temporary file only when the binary is installed; it is deleted in a `finally` block. Reverse geocoding sends recovered coordinates to the public Nominatim service, so disable or replace that integration for environments where coordinates must remain strictly local.

ELA and software/AI signature matching are investigative aids, not conclusive proof of editing or authorship. Preserve the original evidence and interpret results with appropriate chain-of-custody controls.

## Verification commands

```powershell
cd frontend
npm run build

cd ..
docker build -t metalens-backend-check .\backend
docker run --rm metalens-backend-check python -c "from app.main import app; print('backend import ok')"
```

