"""Flask local web dashboard for Buscador de Vacantes BIM."""

from __future__ import annotations

import threading
import webbrowser
from typing import Any

from flask import Flask, jsonify, render_template, request

import database as db
import scraper

app = Flask(__name__)

_scrape_lock = threading.Lock()
_scrape_state: dict[str, Any] = {
    "running": False,
    "stage": "Inactivo",
    "detail": "",
    "scanned": 0,
    "saved": 0,
    "last_result": None,
}


def _progress_callback(stage: str, detail: str, scanned: int, saved: int) -> None:
    _scrape_state["stage"] = stage
    _scrape_state["detail"] = detail
    _scrape_state["scanned"] = scanned
    _scrape_state["saved"] = saved


def _background_scrape_worker() -> None:
    try:
        result = scraper.run_scrape(progress_cb=_progress_callback)
        _scrape_state["last_result"] = result
    finally:
        with _scrape_lock:
            _scrape_state["running"] = False


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/jobs", methods=["GET"])
def api_list_jobs():
    modality = request.args.get("modality", "").strip()
    language = request.args.get("language", "").strip()
    tool = request.args.get("tool", "").strip()
    status = request.args.get("status", "").strip()
    region = request.args.get("region", "").strip()
    search = request.args.get("search", "").strip()
    sort_by = request.args.get("sort_by", "affinity_date").strip()
    include_discarded = request.args.get("include_discarded", "0") == "1"
    try:
        min_affinity = int(request.args.get("min_affinity", "0") or 0)
    except ValueError:
        min_affinity = 0

    jobs = db.list_jobs(
        modality=modality,
        language=language,
        tool=tool,
        status=status,
        region=region,
        search=search,
        min_affinity=min_affinity,
        sort_by=sort_by,
        include_discarded=include_discarded,
    )
    stats = db.get_stats()
    return jsonify({"jobs": jobs, "stats": stats})


@app.route("/api/jobs/<int:job_id>/status", methods=["POST"])
def api_update_status(job_id: int):
    payload = request.get_json(silent=True) or {}
    new_status = str(payload.get("status", "")).strip().lower()
    if new_status not in db.VALID_STATUSES:
        return jsonify({"ok": False, "error": "Estado inválido"}), 400
    ok = db.update_job_status(job_id, new_status)
    if not ok:
        return jsonify({"ok": False, "error": "Vacante no encontrada"}), 404
    return jsonify({"ok": True, "id": job_id, "status": new_status, "stats": db.get_stats()})


@app.route("/api/scrape", methods=["POST"])
def api_trigger_scrape():
    with _scrape_lock:
        if _scrape_state["running"]:
            return jsonify({"ok": False, "message": "Ya hay un rastreo en curso.", "state": _scrape_state}), 200
        _scrape_state.update(
            {
                "running": True,
                "stage": "Iniciando",
                "detail": "Preparando motor de búsqueda en segundo plano...",
                "scanned": 0,
                "saved": 0,
            }
        )
        t = threading.Thread(target=_background_scrape_worker, daemon=True)
        t.start()
    return jsonify({"ok": True, "message": "Rastreo iniciado en segundo plano.", "state": _scrape_state})


@app.route("/api/scrape/status", methods=["GET"])
def api_scrape_status():
    return jsonify(_scrape_state)


def create_app() -> Flask:
    db.init_db()
    return app


if __name__ == "__main__":
    db.init_db()
    host = "127.0.0.1"
    port = 5050
    url = f"http://{host}:{port}"
    print(f"Dashboard BIM disponible en {url}")
    threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    app.run(host=host, port=port, debug=False, use_reloader=False)
