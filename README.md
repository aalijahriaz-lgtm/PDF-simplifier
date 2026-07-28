# Plainly — Simplify My Docs (Gemini edition)

Upload a PDF, Word (.docx), PowerPoint (.pptx), or .txt file and get back a
plain-language version, powered by Google's **Gemini API**. Flask backend,
plain HTML/CSS/JS frontend — no build step needed.

## 1. Install dependencies

```bash
cd simplify-docs
python -m venv venv
source venv/bin/activate      # on Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Add your Gemini API key

Get a free key from https://aistudio.google.com/apikey, then either export it:

```bash
export GEMINI_API_KEY="your-key-here"
```

or create a `.env` file in this folder:

```
GEMINI_API_KEY=your-key-here
```

## 3. Run it

```bash
python app.py
```

Open **http://localhost:5000** in your browser.

## How it works

- `app.py` — Flask server. Extracts raw text from the uploaded file
  (`pdfplumber` for PDF, `python-docx` for Word, `python-pptx` for
  PowerPoint), then sends that text to **Gemini 2.0 Flash** with a system
  instruction asking it to rewrite the content in plain language while
  keeping every fact. Long documents are split into chunks so nothing
  gets cut off.
- `templates/index.html` + `static/style.css` + `static/script.js` — the
  upload page: drag-and-drop a file, animated loading state, then the
  simplified text with copy/download buttons.
- Uploaded files are saved briefly to `uploads/` while being processed and
  deleted immediately afterward — nothing is stored long-term.

## Notes

- **Model**: set in `app.py` as `MODEL_NAME = "gemini-2.0-flash"`. Swap
  for `gemini-2.0-pro` or a newer model name if you prefer.
- **File size limit**: 20MB, in `app.config["MAX_CONTENT_LENGTH"]`.
- **Chunk size**: `CHUNK_CHAR_LIMIT` in `app.py`.
- This is a local dev setup (`app.run(debug=True)`). For production, run
  behind `gunicorn` and turn `debug` off.
