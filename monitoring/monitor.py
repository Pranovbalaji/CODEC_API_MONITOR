import time
import socket
import ipaddress

from urllib.parse import urlsplit

import requests

from monitoring.database import MonitorDatabase


class APIMonitor:
    """Monitor API availability and performance safely."""

    def __init__(
        self,
        database=None,
        timeout=(3.05, 5),
        max_response_bytes=1024 * 1024
    ):
        self.database = database or MonitorDatabase()
        self.timeout = timeout
        self.max_response_bytes = max_response_bytes

    @staticmethod
    def validate_url(url):
        """Validate URL scheme, hostname and resolved IP addresses."""

        if not isinstance(url, str) or not url.strip():
            raise ValueError("A valid URL is required.")

        try:
            parsed = urlsplit(url.strip())
        except ValueError as error:
            raise ValueError("Invalid URL.") from error

        if parsed.scheme not in {"http", "https"}:
            raise ValueError(
                "Only HTTP and HTTPS URLs are supported."
            )

        hostname = parsed.hostname

        if not hostname:
            raise ValueError("A valid hostname is required.")

        if parsed.username or parsed.password:
            raise ValueError(
                "URLs containing credentials are not allowed."
            )

        hostname = hostname.lower().rstrip(".")

        blocked_suffixes = (
            ".localhost",
            ".local",
            ".internal",
            ".home",
            ".lan",
            ".test"
        )

        if (
            hostname == "localhost"
            or hostname.endswith(blocked_suffixes)
            or "." not in hostname and not ":" in hostname
        ):
            raise ValueError("Local hostnames are not allowed.")

        try:
            port = parsed.port or (
                443 if parsed.scheme == "https" else 80
            )
        except ValueError as error:
            raise ValueError("Invalid URL port.") from error

        # Handle IP addresses directly.
        try:
            direct_ip = ipaddress.ip_address(hostname)
            addresses = [direct_ip]

        except ValueError:

            # Resolve DNS names and inspect every returned address.
            try:
                records = socket.getaddrinfo(
                    hostname,
                    port,
                    type=socket.SOCK_STREAM
                )

            except OSError as error:
                raise ValueError(
                    "The hostname could not be resolved."
                ) from error

            addresses = []

            for record in records:

                address = record[4][0]

                try:
                    parsed_ip = ipaddress.ip_address(address)
                except ValueError:
                    continue

                if parsed_ip not in addresses:
                    addresses.append(parsed_ip)

        if not addresses:
            raise ValueError(
                "The hostname did not resolve to an IP address."
            )

        for address in addresses:

            if not address.is_global:
                raise ValueError(
                    "Private, loopback, reserved and non-public "
                    "IP addresses are not allowed."
                )

        return True

    def check_endpoint(self, endpoint_id):
        """Perform one performance check on a registered API."""

        endpoint = self.database.get_endpoint(endpoint_id)

        if endpoint is None:
            raise ValueError("API endpoint was not found.")

        if not endpoint["enabled"]:
            return {
                "endpoint_id": endpoint_id,
                "is_success": False,
                "skipped": True,
                "error_message": "Endpoint is disabled."
            }

        response_time = None
        status_code = None
        response_size = 0
        error_message = None
        is_success = False

        start_time = time.perf_counter()

        try:

            self.validate_url(endpoint["url"])

            with requests.Session() as http_session:

                # Ignore system proxy variables in the monitoring worker.
                http_session.trust_env = False

                with http_session.request(
                    method=endpoint["method"],
                    url=endpoint["url"],
                    timeout=self.timeout,
                    allow_redirects=False,
                    stream=True,
                    headers={
                        "User-Agent": (
                            "Codec-API-Performance-Monitor/1.0"
                        )
                    }
                ) as response:

                    status_code = response.status_code

                    # Measure time to receive the HTTP response headers.
                    response_time = (
                        time.perf_counter() - start_time
                    ) * 1000

                    # Read only a limited amount of response content.
                    for chunk in response.iter_content(
                        chunk_size=8192
                    ):

                        if not chunk:
                            continue

                        remaining = (
                            self.max_response_bytes - response_size
                        )

                        response_size += min(
                            len(chunk),
                            remaining
                        )

                        if response_size >= self.max_response_bytes:
                            break

                    is_success = (
                        status_code == endpoint["expected_status"]
                    )

                    if not is_success:
                        error_message = (
                            f"Expected HTTP "
                            f"{endpoint['expected_status']}, "
                            f"received HTTP {status_code}."
                        )

        except (
            requests.RequestException,
            ValueError
        ) as error:

            response_time = (
                time.perf_counter() - start_time
            ) * 1000

            error_message = (
                f"{type(error).__name__}: {error}"
            )

        check_id = self.database.save_check(
            endpoint_id=endpoint_id,
            response_time_ms=round(response_time, 2),
            status_code=status_code,
            is_success=is_success,
            error_message=error_message,
            response_size_bytes=response_size
        )

        return {
            "check_id": check_id,
            "endpoint_id": endpoint_id,
            "name": endpoint["name"],
            "url": endpoint["url"],
            "method": endpoint["method"],
            "response_time_ms": round(response_time, 2),
            "status_code": status_code,
            "is_success": is_success,
            "error_message": error_message,
            "response_size_bytes": response_size,
            "skipped": False
        }

    def check_all(self):
        """Check every enabled API endpoint."""

        endpoints = self.database.list_endpoints(
            enabled_only=True
        )

        results = []

        for endpoint in endpoints:

            result = self.check_endpoint(endpoint["id"])

            results.append(result)

        return results