"""
Plainly — Flask backend (Gemini-powered)
-----------------------------------------
Upload a PDF, Word (.docx), PowerPoint (.pptx), or .txt file and get back a
plain-language rewrite, powered by Google's Gemini API.

Run locally:
    1. pip install -r requirements.txt
    2. Set your API key:  export GEMINI_API_KEY="your-key-here"
    3. python app.py
    4. Open http://localhost:5000
"""

import os
import uuid
import traceback

from flask import Flask, request, jsonify, render_template
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

import pdfplumber
from docx import Document
from pptx import Presentation

import google.generativeai as genai

load_dotenv()

# --------------------------------------------------------------------------
# Setup
# --------------------------------------------------------------------------

app = Flask(__name__)

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024  # 20 MB upload limit

ALLOWED_EXTENSIONS = {"pdf", "docx", "pptx", "txt"}

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

MODEL_NAME = "gemini-flash-latest"  # currently points to Gemini 3.6 Flash

# Gemini has a large context window, but we still chunk very long documents
# to keep responses fast and reliable.
CHUNK_CHAR_LIMIT = 12000


# --------------------------------------------------------------------------
# Text extraction helpers
# --------------------------------------------------------------------------

def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def extract_text_pdf(path: str) -> str:
    text_parts = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n\n".join(text_parts)


def extract_text_docx(path: str) -> str:
    doc = Document(path)
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    parts.append(cell.text)
    return "\n".join(parts)


def extract_text_pptx(path: str) -> str:
    prs = Presentation(path)
    parts = []
    for i, slide in enumerate(prs.slides, start=1):
        slide_lines = [f"--- Slide {i} ---"]
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    line = "".join(run.text for run in para.runs)
                    if line.strip():
                        slide_lines.append(line)
            if shape.has_table:
                for row in shape.table.rows:
                    for cell in row.cells:
                        if cell.text.strip():
                            slide_lines.append(cell.text)
        if len(slide_lines) > 1:
            parts.append("\n".join(slide_lines))
    return "\n\n".join(parts)


def extract_text_txt(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def extract_text(path: str, ext: str) -> str:
    if ext == "pdf":
        return extract_text_pdf(path)
    if ext == "docx":
        return extract_text_docx(path)
    if ext == "pptx":
        return extract_text_pptx(path)
    if ext == "txt":
        return extract_text_txt(path)
    raise ValueError(f"Unsupported file type: {ext}")


# --------------------------------------------------------------------------
# Simplification via Gemini API
# --------------------------------------------------------------------------

SYSTEM_PROMPT = (
    "You rewrite documents in simple, plain language. "
    "Keep every important fact, number, and step from the original. "
    "Use short sentences, everyday words, and clear structure (short "
    "paragraphs or bullet points where that helps). Do not add opinions, "
    "commentary, or information that wasn't in the original text. "
    "Do not mention that you are simplifying it — just output the simplified text."
)


def chunk_text(text: str, limit: int = CHUNK_CHAR_LIMIT):
    if len(text) <= limit:
        return [text]

    chunks = []
    current = []
    current_len = 0
    for para in text.split("\n\n"):
        para_len = len(para) + 2
        if current_len + para_len > limit and current:
            chunks.append("\n\n".join(current))
            current = [para]
            current_len = para_len
        else:
            current.append(para)
            current_len += para_len
    if current:
        chunks.append("\n\n".join(current))
    return chunks


def simplify_chunk(model, chunk: str) -> str:
    response = model.generate_content(chunk)
    return response.text


def simplify_text(text: str) -> str:
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set on the server.")

    model = genai.GenerativeModel(
        model_name=MODEL_NAME,
        system_instruction=SYSTEM_PROMPT,
    )

    chunks = chunk_text(text)
    simplified_parts = [simplify_chunk(model, c) for c in chunks if c.strip()]
    return "\n\n".join(simplified_parts)


# --------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/simplify", methods=["POST"])
def api_simplify():
    if "file" not in request.files:
        return jsonify({"error": "No file was uploaded."}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file was selected."}), 400

    if not allowed_file(file.filename):
        return jsonify({"error": "Unsupported file type. Please upload a PDF, DOCX, PPTX, or TXT file."}), 400

    ext = file.filename.rsplit(".", 1)[1].lower()
    safe_name = f"{uuid.uuid4().hex}_{secure_filename(file.filename)}"
    save_path = os.path.join(app.config["UPLOAD_FOLDER"], safe_name)
    file.save(save_path)

    try:
        raw_text = extract_text(save_path, ext)
        if not raw_text or not raw_text.strip():
            return jsonify({"error": "Couldn't find any readable text in that file."}), 400

        simplified = simplify_text(raw_text)

        return jsonify({
            "filename": file.filename,
            "original_length": len(raw_text),
            "simplified_text": simplified,
        })

    except Exception as exc:
        traceback.print_exc()
        return jsonify({"error": f"Something went wrong while processing the file: {exc}"}), 500

    finally:
        if os.path.exists(save_path):
            os.remove(save_path)


@app.route("/api/simplify-text", methods=["POST"])
def api_simplify_text():
    data = request.get_json(silent=True) or {}
    raw_text = (data.get("text") or "").strip()

    if not raw_text:
        return jsonify({"error": "Please paste some text first."}), 400

    if len(raw_text) > 100000:
        return jsonify({"error": "That text is too long (100,000 character limit)."}), 400

    try:
        simplified = simplify_text(raw_text)
        return jsonify({
            "filename": "Pasted text",
            "original_length": len(raw_text),
            "simplified_text": simplified,
        })
    except Exception as exc:
        traceback.print_exc()
        return jsonify({"error": f"Something went wrong: {exc}"}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)