import os
import atexit
import logging

from flask import (
    Flask,
    jsonify,
    render_template,
    request,
    Response
)

from prometheus_client import CONTENT_TYPE_LATEST

from monitoring.database import MonitorDatabase
from monitoring.monitor import APIMonitor
from monitoring.scheduler import MonitoringScheduler
from monitoring.metrics import generate_monitoring_metrics


app = Flask(__name__)

app.config.update(
    MAX_CONTENT_LENGTH=16 * 1024,
    JSON_SORT_KEYS=False
)


# Initialize application components.
database = MonitorDatabase()
monitor = APIMonitor(database=database)

monitoring_scheduler = MonitoringScheduler(
    monitor=monitor,
    interval_seconds=60
)


@app.route("/")
def home():

    return render_template("index.html")


@app.route("/metrics", methods=["GET"])
def prometheus_metrics():
    """Expose monitoring statistics for Prometheus."""

    metrics_data = generate_monitoring_metrics(database)

    return Response(
        metrics_data,
        content_type=CONTENT_TYPE_LATEST
    )


@app.route("/api/health", methods=["GET"])
def health():

    return jsonify({
        "success": True,
        "status": "online",
        "message": "API Performance Monitor is running."
    })


@app.route("/api/scheduler", methods=["GET"])
def scheduler_status():

    return jsonify({
        "success": True,
        "scheduler": monitoring_scheduler.get_status()
    })


@app.route("/api/endpoints", methods=["GET"])
def list_endpoints():

    endpoints = database.list_endpoints()

    for endpoint in endpoints:

        history = database.get_history(
            endpoint["id"],
            limit=1
        )

        endpoint["latest_check"] = (
            history[-1] if history else None
        )

    return jsonify({
        "success": True,
        "endpoints": endpoints
    })


@app.route("/api/endpoints", methods=["POST"])
def add_endpoint():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "success": False,
            "error": "A valid JSON request is required."
        }), 400

    name = data.get("name")
    url = data.get("url")
    method = data.get("method", "GET")
    expected_status = data.get("expected_status", 200)

    if not isinstance(name, str) or not name.strip():

        return jsonify({
            "success": False,
            "error": "A valid endpoint name is required."
        }), 400

    if len(name.strip()) > 100:

        return jsonify({
            "success": False,
            "error": "Endpoint name cannot exceed 100 characters."
        }), 400

    if not isinstance(url, str) or not url.strip():

        return jsonify({
            "success": False,
            "error": "A valid endpoint URL is required."
        }), 400

    if len(url.strip()) > 2048:

        return jsonify({
            "success": False,
            "error": "Endpoint URL is too long."
        }), 400

    method = method.upper() if isinstance(method, str) else ""

    if method not in {"GET", "HEAD"}:

        return jsonify({
            "success": False,
            "error": "Only GET and HEAD methods are supported."
        }), 400

    if (
        not isinstance(expected_status, int)
        or isinstance(expected_status, bool)
        or not 100 <= expected_status <= 599
    ):

        return jsonify({
            "success": False,
            "error": "Expected status must be between 100 and 599."
        }), 400

    try:

        monitor.validate_url(url.strip())

        endpoint_id = database.add_endpoint(
            name=name.strip(),
            url=url.strip(),
            method=method,
            expected_status=expected_status
        )

    except ValueError as error:

        return jsonify({
            "success": False,
            "error": str(error)
        }), 400

    return jsonify({
        "success": True,
        "message": "API endpoint registered successfully.",
        "endpoint_id": endpoint_id
    }), 201


@app.route(
    "/api/endpoints/<int:endpoint_id>",
    methods=["DELETE"]
)
def delete_endpoint(endpoint_id):

    deleted = database.delete_endpoint(endpoint_id)

    if not deleted:

        return jsonify({
            "success": False,
            "error": "Endpoint not found."
        }), 404

    return jsonify({
        "success": True,
        "message": "Endpoint deleted successfully."
    })


@app.route(
    "/api/endpoints/<int:endpoint_id>/toggle",
    methods=["PATCH"]
)
def toggle_endpoint(endpoint_id):

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "success": False,
            "error": "A valid JSON request is required."
        }), 400

    enabled = data.get("enabled")

    if not isinstance(enabled, bool):

        return jsonify({
            "success": False,
            "error": "Enabled must be true or false."
        }), 400

    updated = database.set_endpoint_enabled(
        endpoint_id,
        enabled
    )

    if not updated:

        return jsonify({
            "success": False,
            "error": "Endpoint not found."
        }), 404

    return jsonify({
        "success": True,
        "enabled": enabled,
        "message": "Endpoint status updated."
    })


@app.route(
    "/api/endpoints/<int:endpoint_id>/check",
    methods=["POST"]
)
def check_endpoint(endpoint_id):

    endpoint = database.get_endpoint(endpoint_id)

    if endpoint is None:

        return jsonify({
            "success": False,
            "error": "Endpoint not found."
        }), 404

    if not endpoint["enabled"]:

        return jsonify({
            "success": False,
            "error": "This endpoint is disabled."
        }), 409

    result = monitor.check_endpoint(endpoint_id)

    return jsonify({
        "success": True,
        "result": result
    })


@app.route("/api/monitor/check-all", methods=["POST"])
def check_all_endpoints():

    results = monitor.check_all()

    return jsonify({
        "success": True,
        "checked_count": len(results),
        "results": results
    })


@app.route("/api/summary", methods=["GET"])
def summary():

    return jsonify({
        "success": True,
        "summary": database.get_summary()
    })


@app.route("/api/checks", methods=["GET"])
def recent_checks():

    try:

        limit = int(request.args.get("limit", 100))

    except (TypeError, ValueError):

        return jsonify({
            "success": False,
            "error": "Limit must be a valid integer."
        }), 400

    if not 1 <= limit <= 500:

        return jsonify({
            "success": False,
            "error": "Limit must be between 1 and 500."
        }), 400

    return jsonify({
        "success": True,
        "checks": database.get_all_checks(limit)
    })


@app.route(
    "/api/endpoints/<int:endpoint_id>/history",
    methods=["GET"]
)
def endpoint_history(endpoint_id):

    endpoint = database.get_endpoint(endpoint_id)

    if endpoint is None:

        return jsonify({
            "success": False,
            "error": "Endpoint not found."
        }), 404

    history = database.get_history(
        endpoint_id,
        limit=100
    )

    return jsonify({
        "success": True,
        "endpoint": endpoint,
        "history": history
    })


@app.errorhandler(413)
def request_too_large(error):

    return jsonify({
        "success": False,
        "error": "Request is too large."
    }), 413


if __name__ == "__main__":

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )

    monitoring_scheduler.start()

    atexit.register(
        monitoring_scheduler.shutdown
    )

    debug_mode = os.environ.get(
        "FLASK_DEBUG", "0"
    ) == "1"

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=debug_mode,
        use_reloader=False
    )