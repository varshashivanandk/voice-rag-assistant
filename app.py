import logging
import os
import re
import threading
import uuid

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.utils import secure_filename

import analytics
import config
import database
import seed
import vector_store
from agents import llm, memory_agent
from agents.orchestrator import handle_query
from config import ALLOWED_EXTENSIONS, BASE_DIR, UPLOAD_DIR
from ingestion import file_to_chunks
from security import admin_protected, admin_required, is_admin, rate_limited

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")

FRONTEND_DIST = os.path.join(BASE_DIR, "frontend", "dist")
VOICE_EVENTS = {"success", "low_confidence", "no_speech", "error", "unsupported"}
MAX_QUESTION_CHARS = 1000

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_MB * 1024 * 1024

if config.TRUST_PROXY:
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
if config.CORS_ORIGINS:
    from flask_cors import CORS
    CORS(app, resources={r"/api/*": {"origins": config.CORS_ORIGINS}},
         allow_headers=["Content-Type", "Authorization", "X-Admin-Token"])


# Errors
@app.errorhandler(HTTPException)
def http_error(error):
    return jsonify({"error": error.description}), error.code


@app.errorhandler(Exception)
def unexpected_error(error):
    log.exception("Unhandled error")
    return jsonify({"error": "Something went wrong on the server."}), 500


# Helpers
def ingest_file(filename, file_bytes, domain):
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Only PDF, DOCX, TXT and CSV files are allowed")

    chunks = file_to_chunks(filename, file_bytes)
    if not chunks:
        raise ValueError("No text could be extracted from this file")

    doc_id = uuid.uuid4().hex[:8]
    safe_name = secure_filename(filename) or f"document.{extension}"
    with open(os.path.join(UPLOAD_DIR, f"{doc_id}_{safe_name}"), "wb") as f:
        f.write(file_bytes)

    vector_store.add_chunks(doc_id, filename, domain, chunks)
    database.add_document(doc_id, filename, extension, domain, len(chunks))
    return {"id": doc_id, "filename": filename, "domain": domain, "num_chunks": len(chunks)}


def clean_domain(value):
    domain = re.sub(r"[^a-z0-9_]", "", (value or "general").strip().lower().replace(" ", "_"))
    return domain[:40] or "general"


def number(value, default, low, high, cast=float):
    try:
        return min(high, max(low, cast(value)))
    except (TypeError, ValueError):
        return default


def analytics_filters():
    keys = ("domain", "query_type", "status", "resolution", "confidence", "input_mode", "theme",
            "clarification_kind", "flag_reason", "period", "date_from", "date_to", "q")
    filters = {k: request.args.get(k, "").strip() for k in keys if request.args.get(k, "").strip()}
    if request.args.get("flagged") in ("1", "true"):
        filters["flagged"] = True
    return filters


# Pages and health
@app.route("/")
def home():
    if os.path.isfile(os.path.join(FRONTEND_DIST, "index.html")):
        return send_from_directory(FRONTEND_DIST, "index.html")
    return jsonify({"message": "API is running. Open the React frontend at http://localhost:5173"})


@app.route("/<path:path>")
def frontend_files(path):
    if path.startswith("api/"):
        return jsonify({"error": "Not found"}), 404
    if os.path.isfile(os.path.join(FRONTEND_DIST, path)):
        return send_from_directory(FRONTEND_DIST, path)
    if os.path.isfile(os.path.join(FRONTEND_DIST, "index.html")):
        return send_from_directory(FRONTEND_DIST, "index.html")
    return jsonify({"error": "Not found"}), 404


@app.route("/api/health")
def health():
    return jsonify({
        "status": "ok",
        "version": config.APP_VERSION,
        "documents": len(database.list_documents()),
        "chunks": vector_store.count(),
        "llm_configured": llm.is_available(),
        "admin_protected": admin_protected(),
        "seeding": seed.state["running"],
    })


@app.route("/api/admin/check")
def admin_check():
    return jsonify({"protected": admin_protected(), "authorized": is_admin()})


# Documents
@app.route("/api/upload", methods=["POST"])
@admin_required
def upload():
    domain = clean_domain(request.form.get("domain"))
    results = []
    for file in request.files.getlist("files"):
        try:
            results.append({"ok": True, **ingest_file(file.filename or "", file.read(), domain)})
        except ValueError as error:
            results.append({"ok": False, "filename": file.filename, "error": str(error)})
        except Exception as error:
            log.exception("Ingestion failed for %s", file.filename)
            results.append({"ok": False, "filename": file.filename, "error": "This file could not be read."})
    return jsonify(results)


@app.route("/api/documents")
def documents():
    return jsonify(database.list_documents())


@app.route("/api/documents/<doc_id>", methods=["DELETE"])
@admin_required
def delete_document(doc_id):
    document = database.get_document(doc_id)
    if not document:
        return jsonify({"error": "Document not found"}), 404
    vector_store.delete_document(doc_id)
    database.delete_document(doc_id)
    for name in os.listdir(UPLOAD_DIR):
        if name.startswith(f"{doc_id}_"):
            os.remove(os.path.join(UPLOAD_DIR, name))
    return jsonify({"deleted": doc_id, "filename": document["filename"]})


@app.route("/api/domains")
def domains():
    return jsonify(database.list_domains())


# Search and questions
@app.route("/api/search", methods=["POST"])
def search():
    data = request.get_json(silent=True) or {}
    question = str(data.get("question", "")).strip()[:MAX_QUESTION_CHARS]
    if not question:
        return jsonify({"error": "Question is required"}), 400
    hits = vector_store.search(question, number(data.get("top_k"), 5, 1, 20, int), data.get("domain") or None)
    return jsonify(hits)


@app.route("/api/ask", methods=["POST"])
@rate_limited
def ask():
    data = request.get_json(silent=True) or {}
    result = handle_query(
        str(data.get("question", ""))[:MAX_QUESTION_CHARS],
        domain=data.get("domain") or None,
        top_k=number(data.get("top_k"), config.TOP_K, 1, 10, int),
        min_score=number(data.get("min_score"), config.MIN_SCORE, 0.0, 1.0),
        session_id=data.get("session_id"),
        clarification_reply=bool(data.get("clarification_reply")),
        input_mode="voice" if data.get("input_mode") == "voice" else "text",
    )
    return jsonify(result)


@app.route("/api/session/<session_id>", methods=["GET"])
def session_history(session_id):
    return jsonify(memory_agent.get_history(session_id))


@app.route("/api/session/<session_id>/restore", methods=["POST"])
@rate_limited
def restore_session(session_id):
    turns = (request.get_json(silent=True) or {}).get("turns", [])
    return jsonify({"restored": memory_agent.restore(session_id, turns)})


@app.route("/api/session/<session_id>", methods=["DELETE"])
def clear_session(session_id):
    memory_agent.clear(session_id)
    return jsonify({"cleared": session_id})


# Analytics
@app.route("/api/analytics/voice-event", methods=["POST"])
@rate_limited
def voice_event():
    data = request.get_json(silent=True) or {}
    event = data.get("event")
    if event not in VOICE_EVENTS:
        return jsonify({"error": "Unknown voice event"}), 400
    confidence = data.get("confidence")
    analytics.record_voice_event(
        event,
        str(data.get("error_code") or "")[:40] or None,
        str(data.get("lang") or "")[:12] or None,
        number(confidence, None, 0.0, 1.0) if confidence is not None else None,
    )
    return jsonify({"recorded": True})


@app.route("/api/analytics/overview")
@admin_required
def analytics_overview():
    filters = analytics_filters()
    bucket = "hour" if filters.get("period") == "24h" else "day"
    return jsonify({
        "summary": analytics.summary(filters),
        "trend": analytics.trend(filters, bucket),
        "bucket": bucket,
        "by_type": analytics.grouped("query_type", filters),
        "by_domain": analytics.grouped("domain", filters),
        "by_resolution": analytics.grouped("resolution", filters),
        "by_confidence": analytics.grouped("confidence_level", filters),
        "themes": analytics.themes(filters),
        "frequent": analytics.frequent_questions(filters),
        "gaps": analytics.gaps(filters),
        "voice": analytics.voice_summary(filters),
    })


@app.route("/api/analytics/group")
@admin_required
def analytics_group():
    try:
        return jsonify(analytics.grouped(request.args.get("by", "domain"), analytics_filters()))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400


@app.route("/api/analytics/queries")
@admin_required
def analytics_queries():
    limit = number(request.args.get("limit"), 25, 1, 200, int)
    offset = number(request.args.get("offset"), 0, 0, 10 ** 9, int)
    return jsonify(analytics.list_queries(analytics_filters(), limit, offset))


@app.route("/api/analytics/queries/<query_id>")
@admin_required
def analytics_query(query_id):
    row = analytics.get_query(query_id)
    return (jsonify(row), 200) if row else (jsonify({"error": "Query not found"}), 404)


@app.route("/api/analytics/gaps")
@admin_required
def analytics_gaps():
    return jsonify(analytics.gaps(analytics_filters()))


@app.route("/api/analytics/gaps/recheck", methods=["POST"])
@admin_required
def analytics_recheck():
    return jsonify(analytics.recheck_gaps(vector_store.search, analytics_filters()))


@app.route("/api/analytics/export")
@admin_required
def analytics_export():
    return app.response_class(analytics.export_csv(analytics_filters()), mimetype="text/csv",
                              headers={"Content-Disposition": "attachment; filename=query_analytics.csv"})


@app.route("/api/analytics", methods=["DELETE"])
@admin_required
def analytics_clear():
    analytics.clear()
    return jsonify({"cleared": True})


if config.SEED_SAMPLE_DOCS:
    threading.Thread(target=seed.seed_if_empty, args=(ingest_file,), daemon=True).start()


if __name__ == "__main__":
    app.run(debug=True, port=5000)
