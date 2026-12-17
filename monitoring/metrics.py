from datetime import datetime

from prometheus_client import (
    CollectorRegistry,
    Gauge,
    generate_latest
)


def generate_monitoring_metrics(database):
    """Export SQLite monitoring data as Prometheus metrics."""

    registry = CollectorRegistry()

    # Overall monitoring statistics.
    total_checks = Gauge(
        "api_monitor_total_checks",
        "Total number of API checks",
        registry=registry
    )

    successful_checks = Gauge(
        "api_monitor_successful_checks",
        "Total successful API checks",
        registry=registry
    )

    failed_checks = Gauge(
        "api_monitor_failed_checks",
        "Total failed API checks",
        registry=registry
    )

    uptime = Gauge(
        "api_monitor_uptime_percentage",
        "Overall API uptime percentage",
        registry=registry
    )

    average_response = Gauge(
        "api_monitor_average_response_time_ms",
        "Average API response time in milliseconds",
        registry=registry
    )

    summary = database.get_summary()

    total_checks.set(summary["total_checks"])
    successful_checks.set(summary["successful_checks"])
    failed_checks.set(summary["failed_checks"])
    uptime.set(summary["uptime_percentage"])
    average_response.set(summary["average_response_time"])

    # Individual endpoint statistics.
    endpoint_enabled = Gauge(
        "api_endpoint_enabled",
        "Whether the monitored API endpoint is enabled",
        ["endpoint_id", "name"],
        registry=registry
    )

    endpoint_success = Gauge(
        "api_endpoint_last_check_success",
        "Whether the latest API check was successful",
        ["endpoint_id", "name"],
        registry=registry
    )

    endpoint_response = Gauge(
        "api_endpoint_response_time_ms",
        "Latest API response time in milliseconds",
        ["endpoint_id", "name"],
        registry=registry
    )

    endpoint_status = Gauge(
        "api_endpoint_http_status_code",
        "HTTP status code from the latest API check",
        ["endpoint_id", "name"],
        registry=registry
    )

    endpoint_last_check = Gauge(
        "api_endpoint_last_check_timestamp_seconds",
        "Unix timestamp of the latest API check",
        ["endpoint_id", "name"],
        registry=registry
    )

    endpoints = database.list_endpoints()

    for endpoint in endpoints:

        labels = {
            "endpoint_id": str(endpoint["id"]),
            "name": endpoint["name"]
        }

        endpoint_enabled.labels(**labels).set(
            endpoint["enabled"]
        )

        history = database.get_history(
            endpoint["id"],
            limit=1
        )

        if not history:
            continue

        latest = history[-1]

        endpoint_success.labels(**labels).set(
            latest["is_success"]
        )

        if latest["response_time_ms"] is not None:

            endpoint_response.labels(**labels).set(
                latest["response_time_ms"]
            )

        if latest["status_code"] is not None:

            endpoint_status.labels(**labels).set(
                latest["status_code"]
            )

        timestamp = latest["checked_at"]

        try:

            parsed_timestamp = datetime.fromisoformat(
                timestamp.replace("Z", "+00:00")
            )

            endpoint_last_check.labels(**labels).set(
                parsed_timestamp.timestamp()
            )

        except (ValueError, AttributeError):

            pass

    return generate_latest(registry)