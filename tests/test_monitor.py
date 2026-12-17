import socket
import unittest

from unittest.mock import patch, MagicMock

import requests

from app import app, database, monitor


class APIMonitorTests(unittest.TestCase):

    def setUp(self):

        app.config.update(
            TESTING=True,
            SECRET_KEY="test-secret"
        )

        self.client = app.test_client()

        # Use a simulated public DNS result for deterministic tests.
        self.dns_patcher = patch(
            "monitoring.monitor.socket.getaddrinfo",
            return_value=[
                (
                    socket.AF_INET,
                    socket.SOCK_STREAM,
                    6,
                    "",
                    ("93.184.216.34", 443)
                )
            ]
        )

        self.dns_patcher.start()
        self.addCleanup(self.dns_patcher.stop)

        self.endpoint_id = database.add_endpoint(
            name="Automated Test API",
            url="https://example.com",
            method="GET",
            expected_status=200
        )

    def tearDown(self):
        database.delete_endpoint(self.endpoint_id)

    def test_health_endpoint(self):
        response = self.client.get("/api/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "online")

    def test_scheduler_status(self):
        response = self.client.get("/api/scheduler")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json["scheduler"]["interval_seconds"],
            60
        )

    def test_add_endpoint(self):
        response = self.client.post(
            "/api/endpoints",
            json={
                "name": "New Test API",
                "url": "https://example.org",
                "method": "GET",
                "expected_status": 200
            }
        )

        self.assertEqual(response.status_code, 201)

        database.delete_endpoint(response.json["endpoint_id"])

    def test_reject_invalid_url(self):
        response = self.client.post(
            "/api/endpoints",
            json={
                "name": "Invalid API",
                "url": "ftp://example.com"
            }
        )

        self.assertEqual(response.status_code, 400)

    def test_list_endpoints(self):
        response = self.client.get("/api/endpoints")

        self.assertEqual(response.status_code, 200)

        ids = [
            endpoint["id"]
            for endpoint in response.json["endpoints"]
        ]

        self.assertIn(self.endpoint_id, ids)

    def test_successful_api_check(self):

        fake_response = MagicMock()
        fake_response.status_code = 200
        fake_response.iter_content.return_value = [b"API working"]
        fake_response.__enter__.return_value = fake_response

        with patch(
            "monitoring.monitor.requests.Session.request",
            return_value=fake_response
        ):

            response = self.client.post(
                f"/api/endpoints/{self.endpoint_id}/check"
            )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["result"]["is_success"])

    def test_failed_api_check(self):

        with patch(
            "monitoring.monitor.requests.Session.request",
            side_effect=requests.Timeout("Connection timed out")
        ):

            response = self.client.post(
                f"/api/endpoints/{self.endpoint_id}/check"
            )

        result = response.json["result"]

        self.assertFalse(result["is_success"])
        self.assertIn("Timeout", result["error_message"])

    def test_api_check_history(self):

        fake_response = MagicMock()
        fake_response.status_code = 200
        fake_response.iter_content.return_value = [b"Test"]
        fake_response.__enter__.return_value = fake_response

        with patch(
            "monitoring.monitor.requests.Session.request",
            return_value=fake_response
        ):

            self.client.post(
                f"/api/endpoints/{self.endpoint_id}/check"
            )

        response = self.client.get(
            f"/api/endpoints/{self.endpoint_id}/history"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json["history"]), 1)

    def test_disable_endpoint(self):

        response = self.client.patch(
            f"/api/endpoints/{self.endpoint_id}/toggle",
            json={"enabled": False}
        )

        self.assertEqual(response.status_code, 200)

        endpoint = database.get_endpoint(self.endpoint_id)

        self.assertEqual(endpoint["enabled"], 0)

    def test_disabled_endpoint_cannot_be_checked(self):

        database.set_endpoint_enabled(
            self.endpoint_id,
            False
        )

        response = self.client.post(
            f"/api/endpoints/{self.endpoint_id}/check"
        )

        self.assertEqual(response.status_code, 409)

    def test_delete_endpoint(self):

        response = self.client.delete(
            f"/api/endpoints/{self.endpoint_id}"
        )

        self.assertEqual(response.status_code, 200)

        self.assertIsNone(
            database.get_endpoint(self.endpoint_id)
        )

    def test_summary_endpoint(self):

        response = self.client.get("/api/summary")

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "uptime_percentage",
            response.json["summary"]
        )

    def test_invalid_check_limit(self):

        response = self.client.get(
            "/api/checks?limit=invalid"
        )

        self.assertEqual(response.status_code, 400)

    def test_missing_endpoint(self):

        response = self.client.post(
            "/api/endpoints/999999/check"
        )

        self.assertEqual(response.status_code, 404)

    # New security tests

    def test_reject_localhost(self):

        with self.assertRaises(ValueError):
            monitor.validate_url("http://localhost:5000")

    def test_reject_private_ip(self):

        with self.assertRaises(ValueError):
            monitor.validate_url("http://127.0.0.1")

    def test_reject_public_hostname_resolving_to_private_ip(self):

        with patch(
            "monitoring.monitor.socket.getaddrinfo",
            return_value=[
                (
                    socket.AF_INET,
                    socket.SOCK_STREAM,
                    6,
                    "",
                    ("192.168.1.10", 443)
                )
            ]
        ):

            with self.assertRaises(ValueError):
                monitor.validate_url("https://internal.example.com")


if __name__ == "__main__":
    unittest.main(verbosity=2)