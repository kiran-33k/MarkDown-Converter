"""Thin HTTP wrapper around microsoft/markitdown.

All PDF parsing and Markdown generation is done by MarkItDown itself
(MarkItDown.convert_stream). This file only receives the upload and
returns result.markdown.
"""
import io
import os

from flask import Flask, jsonify, request, send_from_directory
from markitdown import MarkItDown, StreamInfo
from flask_cors import CORS

MAX_BYTES = 50 * 1024 * 1024  # keep in sync with MAX_BYTES in index.html
HERE = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = MAX_BYTES
CORS(app, resources={r"/api/*": {"origins": ["https://kiran-33k.github.io"]}})

# Plugins stay off (the README's default); built-in PDF converter only.
converter = MarkItDown(enable_plugins=False)


@app.get("/")
def index():
    return send_from_directory(HERE, "index.html")


@app.post("/api/convert")
def convert():
    upload = request.files.get("file")
    if upload is None:
        return jsonify(error="No file was received."), 400

    data = upload.read()
    if not data.startswith(b"%PDF-"):
        return jsonify(error="This file is not a valid PDF."), 415

    try:
        # Narrowest API for the job, as the README's Security section advises.
        result = converter.convert_stream(
            io.BytesIO(data),
            stream_info=StreamInfo(extension=".pdf", mimetype="application/pdf"),
        )
    except Exception as exc:  # MarkItDown raises its own conversion errors
        app.logger.exception("Conversion failed")
        return jsonify(error=f"MarkItDown could not convert this PDF ({type(exc).__name__})."), 422

    markdown = result.markdown or ""
    if not markdown.strip():
        return jsonify(
            error="No text was found. The PDF may be scanned images; the built-in converter does not run OCR."
        ), 422

    return jsonify(markdown=markdown)


@app.errorhandler(413)
def too_large(_):
    return jsonify(error="File is larger than the 50 MB limit."), 413


if __name__ == "__main__":
    # Localhost only: MarkItDown runs with this process's privileges.
    app.run(host="127.0.0.1", port=8000)
