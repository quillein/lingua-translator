import os
import time
import threading
import uuid
import re
import requests
from pathlib import Path
from flask import Flask, request, jsonify, send_file, render_template
from flask_cors import CORS
import pdfplumber
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
import math

app = Flask(__name__)
CORS(app)

UPLOAD_FOLDER = Path("uploads")
OUTPUT_FOLDER = Path("outputs")
UPLOAD_FOLDER.mkdir(exist_ok=True)
OUTPUT_FOLDER.mkdir(exist_ok=True)

jobs = {}

# ---------------------------------------------------------------------------
# DeepL helpers
# ---------------------------------------------------------------------------

DEEPL_FREE_URL = "https://api-free.deepl.com/v2"
DEEPL_PRO_URL  = "https://api.deepl.com/v2"

DEEPL_LANG_NAMES = {
    "AR":"Arabic","BG":"Bulgarian","CS":"Czech","DA":"Danish","DE":"German",
    "EL":"Greek","ES":"Spanish","ET":"Estonian","FI":"Finnish","FR":"French",
    "HU":"Hungarian","ID":"Indonesian","IT":"Italian","JA":"Japanese",
    "KO":"Korean","LT":"Lithuanian","LV":"Latvian","NB":"Norwegian",
    "NL":"Dutch","PL":"Polish","PT":"Portuguese","RO":"Romanian",
    "RU":"Russian","SK":"Slovak","SL":"Slovenian","SV":"Swedish",
    "TR":"Turkish","UK":"Ukrainian","ZH":"Chinese",
}


def deepl_base(api_key: str) -> str:
    return DEEPL_FREE_URL if api_key.strip().endswith(":fx") else DEEPL_PRO_URL


def detect_language(sample: str, api_key: str) -> tuple:
    """Detect language by asking DeepL to translate a tiny snippet."""
    url = f"{deepl_base(api_key)}/translate"
    try:
        r = requests.post(
            url,
            headers={"Authorization": f"DeepL-Auth-Key {api_key}"},
            json={"text": [sample[:300]], "target_lang": "EN-US"},
            timeout=30,
        )
        r.raise_for_status()
        code = r.json()["translations"][0].get("detected_source_language", "??")
        name = DEEPL_LANG_NAMES.get(code, code)
        return name, code
    except Exception as e:
        print(f"Language detection error: {e}")
        return "Unknown", ""


def translate_batch(texts: list, api_key: str, source_code: str = "") -> list:
    """Send up to 50 text items to DeepL; return translated list."""
    if not texts:
        return []
    url = f"{deepl_base(api_key)}/translate"
    payload = {
        "text": texts,
        "target_lang": "EN-US",
        "preserve_formatting": True,
    }
    if source_code:
        payload["source_lang"] = source_code

    r = requests.post(
        url,
        headers={"Authorization": f"DeepL-Auth-Key {api_key}"},
        json=payload,
        timeout=120,
    )
    if not r.ok:
        raise RuntimeError(f"DeepL {r.status_code}: {r.text[:300]}")
    return [t["text"] for t in r.json()["translations"]]


def check_usage(api_key: str) -> dict:
    url = f"{deepl_base(api_key)}/usage"
    try:
        r = requests.get(url, headers={"Authorization": f"DeepL-Auth-Key {api_key}"}, timeout=15)
        r.raise_for_status()
        return r.json()
    except Exception:
        return {}


# ---------------------------------------------------------------------------
# PDF extraction
# ---------------------------------------------------------------------------

def extract_page_data(pdf_path: str) -> list:
    pages = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page_num, page in enumerate(pdf.pages):
                text = page.extract_text(x_tolerance=3, y_tolerance=3) or ""
                chars = page.chars if hasattr(page, "chars") else []
                font_sizes = {}
                for ch in chars:
                    s = round(ch.get("size", 12))
                    font_sizes[s] = font_sizes.get(s, 0) + 1
                pages.append({
                    "page_num": page_num,
                    "text": text,
                    "width": page.width,
                    "height": page.height,
                    "font_sizes": font_sizes,
                    "dominant_font_size": max(font_sizes, key=font_sizes.get) if font_sizes else 12,
                    "word_count": len(page.extract_words()),
                })
    except Exception as e:
        print(f"PDF extraction error: {e}")
    return pages


def body_font_size(pages_data: list) -> int:
    all_sizes = {}
    for p in pages_data:
        for s, c in p.get("font_sizes", {}).items():
            all_sizes[s] = all_sizes.get(s, 0) + c
    if not all_sizes:
        return 11
    return max(all_sizes, key=all_sizes.get)


# ---------------------------------------------------------------------------
# PDF reconstruction
# ---------------------------------------------------------------------------

CHAPTER_RE = re.compile(
    r"^(chapter|CHAPTER|Chapter|part|PART|Part)\s+\w+|^\d+\.$|^[IVXLCDM]+\.$"
)


def heading_type(line: str):
    line = line.strip()
    if not line:
        return None
    if CHAPTER_RE.match(line):
        return "chapter"
    if len(line) < 60 and line.isupper():
        return "h1"
    if len(line) < 50 and not line.endswith((".", ",")):
        return "h2"
    return None


def safe_xml(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def create_translated_pdf(pages_data, translated_texts, output_path, source_info):
    bs = max(9, min(13, body_font_size(pages_data)))

    page_size = A4
    if pages_data:
        w, h = pages_data[0]["width"], pages_data[0]["height"]
        if abs(w - 612) < 20 and abs(h - 792) < 20:
            page_size = letter

    doc = SimpleDocTemplate(
        str(output_path), pagesize=page_size,
        rightMargin=72, leftMargin=72, topMargin=72, bottomMargin=72,
        title=f"Translated: {source_info.get('title', 'Document')}",
        author="Lingua PDF Translator — DeepL",
    )

    styles = getSampleStyleSheet()
    body   = ParagraphStyle("Body",    parent=styles["Normal"],  fontSize=bs,     leading=bs*1.45, spaceAfter=6,  alignment=TA_JUSTIFY)
    h1     = ParagraphStyle("H1",      parent=styles["Heading1"],fontSize=bs+6,   leading=(bs+6)*1.3, spaceBefore=18, spaceAfter=12, alignment=TA_CENTER)
    h2     = ParagraphStyle("H2",      parent=styles["Heading2"],fontSize=bs+3,   leading=(bs+3)*1.3, spaceBefore=14, spaceAfter=8)
    chap   = ParagraphStyle("Chapter", parent=styles["Heading1"],fontSize=bs+8,   leading=(bs+8)*1.3, spaceBefore=24, spaceAfter=18, alignment=TA_CENTER, textColor=colors.HexColor("#1a1a1a"))

    STYLE = {"chapter": chap, "h1": h1, "h2": h2, None: body}

    story = []
    for idx, (page_info, translated) in enumerate(zip(pages_data, translated_texts)):
        if idx > 0:
            story.append(PageBreak())
        if not translated or not translated.strip():
            continue
        buf = []
        for line in translated.split("\n"):
            if not line.strip():
                if buf:
                    para = safe_xml(" ".join(buf).strip())
                    story.append(Paragraph(para, STYLE[heading_type(para)]))
                    buf = []
                story.append(Spacer(1, 6))
            else:
                buf.append(line.strip())
        if buf:
            para = safe_xml(" ".join(buf).strip())
            story.append(Paragraph(para, STYLE[heading_type(para)]))

    if not story:
        story.append(Paragraph("Translation complete.", styles["Normal"]))
    doc.build(story)


# ---------------------------------------------------------------------------
# Main translation pipeline
# ---------------------------------------------------------------------------

CHARS_PER_BATCH = 4500   # safe margin under DeepL's 128 kB payload limit


def process_translation_job(job_id: str, pdf_path: str, api_key: str):
    job = jobs[job_id]
    try:
        # 1 — Extract
        job.update(status="extracting", message="Extracting text from PDF…", progress=5)
        pages_data = extract_page_data(pdf_path)
        total_pages = len(pages_data)

        if total_pages == 0:
            job.update(status="error", message="No extractable text. The PDF may be scanned/image-only.")
            return

        job["total_pages"] = total_pages
        job["message"] = f"Extracted {total_pages} pages. Detecting language…"
        job["progress"] = 10

        # 2 — Detect language
        sample = "".join(p["text"][:150] for p in pages_data[:3])
        lang_name, lang_code = detect_language(sample, api_key)
        job["source_language"] = lang_name
        job["message"] = f"Language: {lang_name}. Translating with DeepL…"
        job["progress"] = 15

        if lang_code in ("EN", "EN-US", "EN-GB"):
            job.update(status="error", message="Document already appears to be in English.")
            return

        # 3 — Build batches grouped by character budget
        page_texts = [p["text"] for p in pages_data]
        translated_pages = [""] * total_pages

        batches = []          # list of lists of page indices
        cur_batch, cur_chars = [], 0
        for i, text in enumerate(page_texts):
            if cur_chars + len(text) > CHARS_PER_BATCH and cur_batch:
                batches.append(cur_batch)
                cur_batch, cur_chars = [i], len(text)
            else:
                cur_batch.append(i)
                cur_chars += len(text)
        if cur_batch:
            batches.append(cur_batch)

        total_batches = len(batches)

        for b_idx, b_pages in enumerate(batches):
            last_page = b_pages[-1] + 1
            job["message"] = (
                f"Translating pages {b_pages[0]+1}–{last_page} of {total_pages} "
                f"(batch {b_idx+1}/{total_batches})…"
            )

            # Only send non-empty pages to DeepL
            non_empty = [(i, page_texts[i]) for i in b_pages if page_texts[i].strip()]
            if non_empty:
                idxs, txts = zip(*non_empty)
                results = translate_batch(list(txts), api_key, lang_code)
                for i, tr in zip(idxs, results):
                    translated_pages[i] = tr

            job["progress"] = 15 + int((last_page / total_pages) * 70)
            job["translated_pages"] = last_page
            time.sleep(0.1)

        # 4 — Build PDF
        job.update(status="building", message="Building translated PDF…", progress=88)
        out_name = f"translated_{job_id}.pdf"
        out_path = OUTPUT_FOLDER / out_name
        create_translated_pdf(pages_data, translated_pages, out_path,
                              {"title": Path(pdf_path).stem, "language": lang_name})

        job.update(
            status="complete",
            message=f"Done! {total_pages} pages translated from {lang_name} to English.",
            progress=100,
            output_file=out_name,
            download_url=f"/download/{out_name}",
        )

    except Exception as e:
        import traceback; traceback.print_exc()
        job.update(status="error", message=f"Error: {e}")




# ---------------------------------------------------------------------------
# Periodic cleanup — remove old files to avoid filling Render's disk
# ---------------------------------------------------------------------------

import atexit
from apscheduler.schedulers.background import BackgroundScheduler

def cleanup_old_files():
    """Delete upload/output files older than 1 hour."""
    cutoff = time.time() - 3600
    for folder in (UPLOAD_FOLDER, OUTPUT_FOLDER):
        for f in folder.iterdir():
            try:
                if f.is_file() and f.stat().st_mtime < cutoff:
                    f.unlink()
            except Exception:
                pass

try:
    from apscheduler.schedulers.background import BackgroundScheduler
    scheduler = BackgroundScheduler()
    scheduler.add_job(cleanup_old_files, "interval", minutes=30)
    scheduler.start()
    atexit.register(lambda: scheduler.shutdown())
except ImportError:
    pass  # apscheduler optional

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/health")
def health():
    return "ok", 200


@app.route("/usage")
def usage():
    api_key = request.headers.get("X-API-Key", "").strip()
    if not api_key:
        return jsonify({"error": "No API key"}), 400
    return jsonify(check_usage(api_key))


@app.route("/upload", methods=["POST"])
def upload():
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400
    file = request.files["file"]
    if not file.filename.lower().endswith(".pdf"):
        return jsonify({"error": "Only PDF files are supported"}), 400

    api_key = (
        request.headers.get("X-API-Key")
        or request.form.get("api_key")
        or os.environ.get("DEEPL_API_KEY", "")
    ).strip()

    if not api_key:
        return jsonify({"error": "DeepL API key is required."}), 400

    # Check file size — warn if over 80MB (Render free tier struggles beyond that)
    file.seek(0, 2)
    file_size = file.tell()
    file.seek(0)
    if file_size > 120 * 1024 * 1024:
        return jsonify({"error": "File exceeds 120MB. Please use a smaller PDF."}), 400

    job_id   = str(uuid.uuid4())[:8]
    filename = f"{job_id}_{file.filename}"
    filepath = UPLOAD_FOLDER / filename
    file.save(str(filepath))

    jobs[job_id] = {
        "id": job_id, "status": "queued",
        "message": "Upload received, starting…", "progress": 0,
        "filename": file.filename, "total_pages": 0,
        "translated_pages": 0, "source_language": "Detecting…",
    }

    t = threading.Thread(target=process_translation_job,
                         args=(job_id, str(filepath), api_key))
    t.daemon = True
    t.start()
    return jsonify({"job_id": job_id})


@app.route("/status/<job_id>")
def status(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    return jsonify(job)


@app.route("/download/<filename>")
def download(filename):
    fp = OUTPUT_FOLDER / filename
    if not fp.exists():
        return jsonify({"error": "File not found"}), 404
    return send_file(str(fp), as_attachment=True,
                     download_name=f"translated_{filename}")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"🌐  Lingua PDF Translator (DeepL) → http://localhost:{port}")
    app.run(debug=False, host="0.0.0.0", port=port)
