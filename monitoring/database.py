import sqlite3
from pathlib import Path
from datetime import datetime, timezone


class MonitorDatabase:
    """Manage API endpoints and their performance records."""

    def __init__(self, database_path=None):
        self.project_dir = Path(__file__).resolve().parent.parent

        self.database_path = (
            Path(database_path)
            if database_path
            else self.project_dir / "database" / "monitor.db"
        )

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self.initialize()

    def _connect(self):
        """Create a SQLite database connection."""

        connection = sqlite3.connect(
            str(self.database_path),
            timeout=10
        )

        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")

        return connection

    def initialize(self):
        """Create database tables and indexes."""

        with self._connect() as connection:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS monitored_apis (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    url TEXT NOT NULL,
                    method TEXT NOT NULL DEFAULT 'GET',
                    expected_status INTEGER NOT NULL DEFAULT 200,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS api_checks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    endpoint_id INTEGER NOT NULL,
                    checked_at TEXT NOT NULL,
                    response_time_ms REAL,
                    status_code INTEGER,
                    is_success INTEGER NOT NULL,
                    error_message TEXT,
                    response_size_bytes INTEGER,
                    FOREIGN KEY (endpoint_id)
                        REFERENCES monitored_apis(id)
                        ON DELETE CASCADE
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_api_checks_endpoint
                ON api_checks(endpoint_id, id)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_api_checks_date
                ON api_checks(checked_at)
            """)

    def add_endpoint(
        self,
        name,
        url,
        method="GET",
        expected_status=200
    ):
        """Register a new API endpoint."""

        name = str(name).strip()
        url = str(url).strip()
        method = str(method).upper()

        if not name:
            raise ValueError("Endpoint name cannot be empty.")

        if not url:
            raise ValueError("Endpoint URL cannot be empty.")

        if method not in {"GET", "HEAD"}:
            raise ValueError("Only GET and HEAD methods are supported.")

        if (
            not isinstance(expected_status, int)
            or isinstance(expected_status, bool)
            or not 100 <= expected_status <= 599
        ):
            raise ValueError("Invalid expected HTTP status code.")

        created_at = datetime.now(timezone.utc).isoformat()

        with self._connect() as connection:

            cursor = connection.execute(
                """
                INSERT INTO monitored_apis
                (name, url, method, expected_status, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    name,
                    url,
                    method,
                    expected_status,
                    created_at
                )
            )

            return cursor.lastrowid

    def get_endpoint(self, endpoint_id):
        """Retrieve one endpoint."""

        with self._connect() as connection:

            row = connection.execute(
                """
                SELECT *
                FROM monitored_apis
                WHERE id = ?
                """,
                (endpoint_id,)
            ).fetchone()

            return dict(row) if row else None

    def list_endpoints(self, enabled_only=False):
        """Retrieve all registered endpoints."""

        query = "SELECT * FROM monitored_apis"

        if enabled_only:
            query += " WHERE enabled = 1"

        query += " ORDER BY id DESC"

        with self._connect() as connection:

            rows = connection.execute(query).fetchall()

            return [dict(row) for row in rows]

    def delete_endpoint(self, endpoint_id):
        """Delete an endpoint and its monitoring history."""

        with self._connect() as connection:

            cursor = connection.execute(
                """
                DELETE FROM monitored_apis
                WHERE id = ?
                """,
                (endpoint_id,)
            )

            return cursor.rowcount

    def set_endpoint_enabled(self, endpoint_id, enabled):
        """Enable or disable an endpoint."""

        with self._connect() as connection:

            cursor = connection.execute(
                """
                UPDATE monitored_apis
                SET enabled = ?
                WHERE id = ?
                """,
                (int(bool(enabled)), endpoint_id)
            )

            return cursor.rowcount

    def save_check(
        self,
        endpoint_id,
        response_time_ms,
        status_code,
        is_success,
        error_message=None,
        response_size_bytes=None
    ):
        """Save one API performance measurement."""

        checked_at = datetime.now(timezone.utc).isoformat()

        with self._connect() as connection:

            cursor = connection.execute(
                """
                INSERT INTO api_checks (
                    endpoint_id,
                    checked_at,
                    response_time_ms,
                    status_code,
                    is_success,
                    error_message,
                    response_size_bytes
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    endpoint_id,
                    checked_at,
                    response_time_ms,
                    status_code,
                    int(bool(is_success)),
                    error_message,
                    response_size_bytes
                )
            )

            return cursor.lastrowid

    def get_history(self, endpoint_id, limit=100):
        """Retrieve monitoring history for an endpoint."""

        if not isinstance(limit, int) or limit < 1:
            raise ValueError("Limit must be a positive integer.")

        with self._connect() as connection:

            rows = connection.execute(
                """
                SELECT *
                FROM api_checks
                WHERE endpoint_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (endpoint_id, limit)
            ).fetchall()

            return [dict(row) for row in reversed(rows)]

    def get_all_checks(self, limit=100):
        """Retrieve recent checks across all endpoints."""

        if not isinstance(limit, int) or limit < 1:
            raise ValueError("Limit must be a positive integer.")

        with self._connect() as connection:

            rows = connection.execute(
                """
                SELECT
                    checks.*,
                    endpoints.name AS endpoint_name,
                    endpoints.url AS endpoint_url
                FROM api_checks AS checks
                JOIN monitored_apis AS endpoints
                    ON checks.endpoint_id = endpoints.id
                ORDER BY checks.id DESC
                LIMIT ?
                """,
                (limit,)
            ).fetchall()

            return [dict(row) for row in rows]

    def get_summary(self):
        """Calculate overall monitoring statistics."""

        with self._connect() as connection:

            result = connection.execute(
                """
                SELECT
                    COUNT(*) AS total_checks,
                    SUM(is_success) AS successful_checks,
                    AVG(response_time_ms) AS average_response_time,
                    SUM(
                        CASE WHEN is_success = 0
                        THEN 1 ELSE 0 END
                    ) AS failed_checks
                FROM api_checks
                """
            ).fetchone()

            total = result["total_checks"]
            successful = result["successful_checks"] or 0
            failed = result["failed_checks"] or 0

            uptime = (
                (successful / total) * 100
                if total > 0
                else 0
            )

            return {
                "total_checks": total,
                "successful_checks": successful,
                "failed_checks": failed,
                "average_response_time": (
                    result["average_response_time"] or 0
                ),
                "uptime_percentage": round(uptime, 2)
            }