"""
ScrollnScreenshot web UI.
"""

from __future__ import annotations

import json
import os
import time
from urllib.parse import quote

from flask import (
    Flask,
    Response,
    current_app,
    jsonify,
    render_template,
    request,
    send_from_directory,
    stream_with_context,
)

import pipeline


def sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"


def parse_dpi(value) -> int:
    try:
        dpi = int(value)
    except (TypeError, ValueError):
        dpi = 300
    return max(72, min(600, dpi))


def with_markdown_url(item: dict, book_name: str) -> dict:
    payload = dict(item)
    payload["markdown_url"] = f"/api/books/{quote(book_name)}/markdown" if item.get("has_md") else None
    return payload


def create_app(config_overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        CONFIG_PATH=pipeline.DEFAULT_CONFIG_PATH,
        OUTPUT_DIR=pipeline.DEFAULT_OUTPUT_DIR,
        INPUT_PDF_DIR=pipeline.DEFAULT_INPUT_PDF_DIR,
    )
    if config_overrides:
        app.config.update(config_overrides)

    pipeline.ensure_runtime_dirs(
        input_pdf_dir=app.config["INPUT_PDF_DIR"],
        output_dir=app.config["OUTPUT_DIR"],
    )

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/api/books")
    def api_books():
        books = pipeline.list_book_folders(current_app.config["OUTPUT_DIR"])
        return jsonify([with_markdown_url(book, book["name"]) for book in books])

    @app.route("/api/pdfs")
    def api_pdfs():
        pdfs = pipeline.list_pdf_files(
                current_app.config["INPUT_PDF_DIR"],
                current_app.config["OUTPUT_DIR"],
            )
        return jsonify([with_markdown_url(pdf, pdf["book_name"]) for pdf in pdfs])

    @app.route("/api/books/<path:book_name>/markdown")
    def api_download_markdown(book_name: str):
        output_dir = os.path.abspath(current_app.config["OUTPUT_DIR"])
        book_dir = os.path.abspath(os.path.join(output_dir, book_name))
        if os.path.commonpath([output_dir, book_dir]) != output_dir:
            return jsonify({"error": "Markdown file not found."}), 404

        filename = f"{os.path.basename(book_dir)}.md"
        file_path = os.path.join(book_dir, filename)
        if not os.path.isfile(file_path):
            return jsonify({"error": "Markdown file not found."}), 404

        return send_from_directory(
            book_dir,
            filename,
            as_attachment=True,
            download_name=filename,
            mimetype="text/markdown",
        )

    @app.route("/api/config")
    def api_config():
        config = pipeline.load_config(current_app.config["CONFIG_PATH"])
        return jsonify(
            {
                "server_url": config["server_url"],
                "max_tokens": config["max_tokens"],
                "temperature": config["temperature"],
            }
        )

    @app.route("/api/check-server")
    def api_check_server():
        config = pipeline.load_config(current_app.config["CONFIG_PATH"])
        server_url = config["server_url"]
        if pipeline.check_server(server_url):
            return jsonify({"status": "ok", "server_url": server_url})
        return jsonify({"status": "error", "server_url": server_url}), 503

    @app.route("/api/pdfs/upload", methods=["POST"])
    def api_upload_pdf():
        uploaded_file = request.files.get("file")
        if uploaded_file is None:
            return jsonify({"error": "Missing file upload."}), 400

        try:
            pdf_entry = pipeline.save_uploaded_pdf(
                uploaded_file,
                input_pdf_dir=current_app.config["INPUT_PDF_DIR"],
                output_dir=current_app.config["OUTPUT_DIR"],
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        return jsonify({"message": "PDF uploaded.", "pdf": pdf_entry}), 201

    @app.route("/api/split-pdf", methods=["POST"])
    def api_split_pdf():
        data = request.get_json(silent=True) or {}
        pdf_name = (data.get("pdf_name") or "").strip()
        dpi = parse_dpi(data.get("dpi"))
        pdf_path = os.path.join(current_app.config["INPUT_PDF_DIR"], pdf_name)

        if not pdf_name or not os.path.isfile(pdf_path):
            return jsonify({"error": f"PDF not found: {pdf_name}"}), 404

        book_name = os.path.splitext(pdf_name)[0]
        try:
            total = pipeline.count_pdf_pages(pdf_path)
        except Exception as exc:
            return jsonify({"error": str(exc)}), 400

        @stream_with_context
        def generate():
            yield sse({"type": "start", "stage": "split", "book": book_name, "total": total})
            try:
                for update in pipeline.iter_split_pdf(
                    pdf_path,
                    book_name,
                    dpi=dpi,
                    output_dir=current_app.config["OUTPUT_DIR"],
                ):
                    yield sse(
                        {
                            "type": "split_progress",
                            "current": update["current"],
                            "total": update["total"],
                        }
                    )
                yield sse({"type": "done", "stage": "split", "book": book_name, "total": total})
            except Exception as exc:
                yield sse({"type": "error", "stage": "split", "message": str(exc)})

        return Response(generate(), mimetype="text/event-stream")

    @app.route("/api/pdf-to-markdown", methods=["POST"])
    def api_pdf_to_markdown():
        data = request.get_json(silent=True) or {}
        pdf_name = (data.get("pdf_name") or "").strip()
        dpi = parse_dpi(data.get("dpi"))
        pdf_path = os.path.join(current_app.config["INPUT_PDF_DIR"], pdf_name)

        if not pdf_name or not os.path.isfile(pdf_path):
            return jsonify({"error": f"PDF not found: {pdf_name}"}), 404

        book_name = os.path.splitext(pdf_name)[0]
        try:
            total = pipeline.count_pdf_pages(pdf_path)
        except Exception as exc:
            return jsonify({"error": str(exc)}), 400

        config = pipeline.load_config(current_app.config["CONFIG_PATH"])

        @stream_with_context
        def generate():
            yield sse({"type": "start", "book": book_name, "total": total})
            yield sse(
                {
                    "type": "stage",
                    "stage": "split",
                    "label": "Splitting PDF into page images",
                    "total": total,
                }
            )

            try:
                for update in pipeline.iter_split_pdf(
                    pdf_path,
                    book_name,
                    dpi=dpi,
                    output_dir=current_app.config["OUTPUT_DIR"],
                ):
                    yield sse(
                        {
                            "type": "split_progress",
                            "current": update["current"],
                            "total": update["total"],
                        }
                    )
            except Exception as exc:
                yield sse({"type": "error", "stage": "split", "message": str(exc)})
                return

            pages = pipeline.get_page_files(book_name, current_app.config["OUTPUT_DIR"])
            if not pages:
                yield sse({"type": "error", "stage": "split", "message": "No page images found."})
                return

            yield sse(
                {
                    "type": "stage",
                    "stage": "ocr",
                    "label": "Running OCR and building markdown",
                    "total": len(pages),
                }
            )

            page_blocks = []
            for index, page_path in enumerate(pages, 1):
                page_name = os.path.basename(page_path)
                yield sse(
                    {
                        "type": "ocr_processing",
                        "current": index,
                        "total": len(pages),
                        "page": page_name,
                    }
                )

                start_time = time.time()
                try:
                    text = pipeline.ocr_single_image(page_path, config)
                    page_blocks.append(pipeline.format_page_markdown(index, text))
                    yield sse(
                        {
                            "type": "ocr_progress",
                            "current": index,
                            "total": len(pages),
                            "page": page_name,
                            "elapsed": round(time.time() - start_time, 1),
                        }
                    )
                except Exception as exc:
                    page_blocks.append(pipeline.format_ocr_error(page_name, str(exc)))
                    yield sse(
                        {
                            "type": "error",
                            "stage": "ocr",
                            "current": index,
                            "total": len(pages),
                            "page": page_name,
                            "message": str(exc),
                        }
                    )

            output_path = pipeline.write_book_markdown(
                book_name,
                page_blocks,
                current_app.config["OUTPUT_DIR"],
            )
            yield sse(
                {
                    "type": "done",
                    "stage": "ocr",
                    "book": book_name,
                    "total": len(pages),
                    "output": output_path,
                }
            )

        return Response(generate(), mimetype="text/event-stream")

    @app.route("/api/ocr", methods=["POST"])
    def api_ocr():
        data = request.get_json(silent=True) or {}
        book_name = (data.get("book_name") or "").strip()
        book_path = os.path.join(current_app.config["OUTPUT_DIR"], book_name)

        if not book_name or not os.path.isdir(book_path):
            return jsonify({"error": f"Book folder not found: {book_name}"}), 404

        pages = pipeline.get_page_files(book_name, current_app.config["OUTPUT_DIR"])
        if not pages:
            return jsonify({"error": "No page images found"}), 404

        config = pipeline.load_config(current_app.config["CONFIG_PATH"])

        @stream_with_context
        def generate():
            yield sse({"type": "start", "book": book_name, "total": len(pages)})

            page_blocks = []
            for index, page_path in enumerate(pages, 1):
                page_name = os.path.basename(page_path)
                yield sse(
                    {
                        "type": "processing",
                        "current": index,
                        "total": len(pages),
                        "page": page_name,
                    }
                )

                start_time = time.time()
                try:
                    text = pipeline.ocr_single_image(page_path, config)
                    page_blocks.append(pipeline.format_page_markdown(index, text))
                    yield sse(
                        {
                            "type": "progress",
                            "current": index,
                            "total": len(pages),
                            "elapsed": round(time.time() - start_time, 1),
                        }
                    )
                except Exception as exc:
                    page_blocks.append(pipeline.format_ocr_error(page_name, str(exc)))
                    yield sse(
                        {
                            "type": "error",
                            "current": index,
                            "total": len(pages),
                            "message": str(exc),
                        }
                    )

            output_path = pipeline.write_book_markdown(
                book_name,
                page_blocks,
                current_app.config["OUTPUT_DIR"],
            )
            yield sse(
                {
                    "type": "done",
                    "book": book_name,
                    "total": len(pages),
                    "output": output_path,
                }
            )

        return Response(generate(), mimetype="text/event-stream")

    @app.route("/api/monitors")
    def api_monitors():
        import mss

        with mss.mss() as sct:
            monitors = []
            for index, monitor in enumerate(sct.monitors):
                label = "All screens" if index == 0 else f"Monitor {index}"
                monitors.append(
                    {
                        "index": index,
                        "label": label,
                        "width": monitor["width"],
                        "height": monitor["height"],
                        "left": monitor["left"],
                        "top": monitor["top"],
                    }
                )
        return jsonify(monitors)

    return app


app = create_app()


if __name__ == "__main__":
    pipeline.ensure_runtime_dirs(
        input_pdf_dir=app.config["INPUT_PDF_DIR"],
        output_dir=app.config["OUTPUT_DIR"],
    )
    print("=== ScrollnScreenshot Web UI ===")
    print("Open: http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)
