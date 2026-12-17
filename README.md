
# CODEC API Performance Monitor

A Python Flask application that monitors API availability and response times, stores check history in SQLite, and exports monitoring metrics for Prometheus and Grafana.

## Features

- Register and manage multiple HTTP/HTTPS API endpoints.
- Check APIs manually or automatically every 60 seconds.
- Track HTTP status codes, response times, and check results.
- View API uptime, successful checks, failed checks, and monitoring history.
- Enable, disable, and delete monitored endpoints.
- Display monitoring data in a web dashboard with response-time charts.
- Export Prometheus metrics through the `/metrics` endpoint.
- Visualize monitoring metrics using Grafana.

## Technology Stack

- Python 3.12
- Flask
- Requests
- SQLite
- APScheduler
- Prometheus Client
- HTML, CSS, and JavaScript
- Prometheus
- Grafana

## Project Structure

```text
CODEC_API_MONITOR/
├── app.py
├── requirements.txt
├── monitoring/
│   ├── database.py
│   ├── metrics.py
│   ├── monitor.py
│   └── scheduler.py
├── static/
│   ├── css/
│   └── js/
├── templates/
├── tests/
│   └── test_monitor.py
├── .gitignore
└── README.md
```

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/CODEC_API_MONITOR.git
cd CODEC_API_MONITOR
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

### 3. Activate the environment

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

## Run the Application

```bash
python app.py
```

Open the dashboard:

http://127.0.0.1:5000

The application automatically creates its SQLite database.

## Run Tests

```bash
python -m unittest discover -s tests -v
```

## Prometheus Integration

The application exports monitoring metrics at:

http://localhost:5000/metrics

Example Prometheus configuration:

```yaml
scrape_configs:
  - job_name: "codec-api-monitor"
    metrics_path: "/metrics"
    scrape_interval: 15s
    static_configs:
      - targets: ["localhost:5000"]
```

## Metrics Exported

- `api_monitor_total_checks`
- `api_monitor_successful_checks`
- `api_monitor_failed_checks`
- `api_monitor_uptime_percentage`
- `api_monitor_average_response_time_ms`
- `api_endpoint_enabled`
- `api_endpoint_last_check_success`
- `api_endpoint_response_time_ms`
- `api_endpoint_http_status_code`
- `api_endpoint_last_check_timestamp_seconds`

## Grafana Dashboard

Connect Grafana to Prometheus and visualize:

1. Total API Checks
2. Successful API Checks
3. Failed API Checks
4. API Uptime (%)
5. Average Response Time (ms)
6. Individual API Response Time

## Security Notes

- Only HTTP and HTTPS URLs are accepted.
- Localhost and private or reserved IP addresses are rejected.
- Redirects are disabled during API checks.
- Response bodies are limited to reduce unnecessary resource consumption.
- DNS rebinding is not fully mitigated by the current URL validation.

## Project Purpose

This project demonstrates:

- Python backend development
- REST API monitoring
- SQLite database integration
- Automated scheduling
- Unit testing
- Prometheus metrics collection
- Grafana dashboard visualization

---

**Developed as part of the Codec Technologies Python Developer Internship.**
