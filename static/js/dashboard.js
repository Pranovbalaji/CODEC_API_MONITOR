document.addEventListener("DOMContentLoaded", () => {

    const endpointForm = document.getElementById("endpointForm");
    const endpointsList = document.getElementById("endpointsList");
    const activityList = document.getElementById("activityList");

    const refreshButton = document.getElementById("refreshButton");
    const checkAllButton = document.getElementById("checkAllButton");

    const statusMessage = document.getElementById("statusMessage");

    let endpoints = [];
    let checks = [];

    function showMessage(message, type = "success") {
        statusMessage.textContent = message;
        statusMessage.className = `status-message ${type}`;
    }

    async function apiRequest(url, options = {}) {

        const response = await fetch(url, {
            ...options,
            headers: {
                "Content-Type": "application/json",
                ...(options.headers || {})
            }
        });

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(
                data.error || "The request could not be completed."
            );
        }

        return data;
    }

    function createElement(tag, className, text = "") {

        const element = document.createElement(tag);

        if (className) {
            element.className = className;
        }

        element.textContent = text;

        return element;
    }

    function formatTime(value) {

        if (!value) {
            return "Not checked";
        }

        const date = new Date(value);

        if (Number.isNaN(date.getTime())) {
            return "Unknown time";
        }

        return date.toLocaleString();
    }

    function updateSummary(summary) {

        document.getElementById("totalApis").textContent =
            endpoints.length;

        document.getElementById("uptime").textContent =
            `${Number(summary.uptime_percentage).toFixed(2)}%`;

        document.getElementById("avgResponse").textContent =
            Number(summary.average_response_time).toFixed(2);

        document.getElementById("failedChecks").textContent =
            summary.failed_checks;
    }

    function getEndpointStatus(endpoint) {

        if (!endpoint.enabled) {
            return {
                label: "Paused",
                className: "status-paused"
            };
        }

        const latest = endpoint.latest_check;

        if (!latest) {
            return {
                label: "Not checked",
                className: "status-pending"
            };
        }

        if (latest.is_success) {
            return {
                label: "Operational",
                className: "status-success"
            };
        }

        return {
            label: "Failure",
            className: "status-failure"
        };
    }

    function createEndpointCard(endpoint) {

        const card = createElement("article", "endpoint-card");

        const top = createElement("div", "endpoint-top");

        const details = createElement("div");

        const name = createElement(
            "div",
            "endpoint-name",
            endpoint.name
        );

        const url = createElement(
            "div",
            "endpoint-url",
            endpoint.url
        );

        details.append(name, url);

        const status = getEndpointStatus(endpoint);

        const badge = createElement(
            "span",
            `endpoint-status ${status.className}`,
            status.label
        );

        top.append(details, badge);

        const metrics = createElement("div", "endpoint-metrics");

        const latest = endpoint.latest_check;

        const responseText = latest &&
            latest.response_time_ms !== null
            ? `${Number(latest.response_time_ms).toFixed(2)} ms`
            : "No data";

        const statusText = latest && latest.status_code
            ? `HTTP ${latest.status_code}`
            : "No status code";

        const methodText = `${endpoint.method} · Expected HTTP ${endpoint.expected_status}`;

        metrics.append(
            createElement("span", "", `Response: ${responseText}`),
            createElement("span", "", statusText),
            createElement("span", "", methodText)
        );

        const actions = createElement("div", "endpoint-actions");

        const checkButton = createElement(
            "button",
            "small-button",
            "Check now"
        );

        checkButton.type = "button";
        checkButton.disabled = !endpoint.enabled;

        checkButton.addEventListener("click", async () => {

            checkButton.disabled = true;
            showMessage(`Checking ${endpoint.name}...`);

            try {

                const data = await apiRequest(
                    `/api/endpoints/${endpoint.id}/check`,
                    { method: "POST" }
                );

                const result = data.result;

                showMessage(
                    `${endpoint.name}: ${
                        result.is_success
                            ? "API is operational."
                            : "API check failed."
                    }`
                );

                await refreshDashboard();

            } catch (error) {

                showMessage(error.message, "error");

            } finally {

                checkButton.disabled = false;
            }

        });


        const toggleButton = createElement(
            "button",
            "small-button",
            endpoint.enabled ? "Pause" : "Enable"
        );

        toggleButton.type = "button";

        toggleButton.addEventListener("click", async () => {

            toggleButton.disabled = true;

            try {

                await apiRequest(
                    `/api/endpoints/${endpoint.id}/toggle`,
                    {
                        method: "PATCH",
                        body: JSON.stringify({
                            enabled: !Boolean(endpoint.enabled)
                        })
                    }
                );

                showMessage(
                    endpoint.enabled
                        ? "Endpoint paused."
                        : "Endpoint enabled."
                );

                await refreshDashboard();

            } catch (error) {

                showMessage(error.message, "error");

            } finally {

                toggleButton.disabled = false;
            }

        });


        const deleteButton = createElement(
            "button",
            "small-button delete",
            "Delete"
        );

        deleteButton.type = "button";

        deleteButton.addEventListener("click", async () => {

            const confirmed = window.confirm(
                `Delete ${endpoint.name} and its monitoring history?`
            );

            if (!confirmed) {
                return;
            }

            deleteButton.disabled = true;

            try {

                await apiRequest(
                    `/api/endpoints/${endpoint.id}`,
                    { method: "DELETE" }
                );

                showMessage("Endpoint deleted successfully.");

                await refreshDashboard();

            } catch (error) {

                showMessage(error.message, "error");

            } finally {

                deleteButton.disabled = false;
            }

        });


        actions.append(
            checkButton,
            toggleButton,
            deleteButton
        );

        card.append(
            top,
            metrics,
            actions
        );

        if (latest && latest.error_message) {

            card.appendChild(
                createElement(
                    "div",
                    "activity-description",
                    `Latest error: ${latest.error_message}`
                )
            );
        }

        return card;
    }

    function renderEndpoints() {

        endpointsList.replaceChildren();

        document.getElementById("endpointCount").textContent =
            `${endpoints.length} APIs`;

        if (endpoints.length === 0) {

            endpointsList.appendChild(
                createElement(
                    "div",
                    "empty-state",
                    "No API endpoints registered yet. Add your first endpoint above."
                )
            );

            return;
        }

        endpoints.forEach(endpoint => {

            endpointsList.appendChild(
                createEndpointCard(endpoint)
            );

        });
    }

    function renderActivity() {

        activityList.replaceChildren();

        if (checks.length === 0) {

            activityList.appendChild(
                createElement(
                    "div",
                    "empty-state",
                    "No monitoring activity yet. Run an API check to see results."
                )
            );

            return;
        }

        checks.forEach(check => {

            const item = createElement(
                "div",
                "activity-item"
            );

            const indicator = createElement(
                "span",
                `activity-indicator ${
                    check.is_success ? "success" : "failure"
                }`
            );

            const details = createElement(
                "div",
                "activity-details"
            );

            const title = createElement(
                "div",
                "activity-title",
                check.endpoint_name || "Unknown API"
            );

            const status = check.status_code
                ? `HTTP ${check.status_code}`
                : "No HTTP response";

            const responseTime =
                check.response_time_ms !== null
                    ? `${Number(check.response_time_ms).toFixed(2)} ms`
                    : "N/A";

            const description = createElement(
                "div",
                "activity-description",
                `${status} · ${responseTime} · ${formatTime(check.checked_at)}`
            );

            details.append(title, description);

            if (check.error_message) {

                details.appendChild(
                    createElement(
                        "div",
                        "activity-description",
                        check.error_message
                    )
                );
            }

            item.append(indicator, details);

            activityList.appendChild(item);

        });
    }

    function drawChart() {

        const canvas = document.getElementById("responseChart");
        const empty = document.getElementById("chartEmpty");

        const rect = canvas.getBoundingClientRect();

        if (!rect.width || !rect.height) {
            return;
        }

        const ratio = window.devicePixelRatio || 1;

        canvas.width = Math.round(rect.width * ratio);
        canvas.height = Math.round(rect.height * ratio);

        const context = canvas.getContext("2d");

        context.setTransform(ratio, 0, 0, ratio, 0, 0);

        const width = rect.width;
        const height = rect.height;

        context.clearRect(0, 0, width, height);

        const validChecks = [...checks]
            .reverse()
            .filter(
                check =>
                    check.response_time_ms !== null &&
                    Number.isFinite(Number(check.response_time_ms))
            );

        if (validChecks.length === 0) {
            empty.hidden = false;
            return;
        }

        empty.hidden = true;

        const left = 55;
        const right = 15;
        const top = 15;
        const bottom = 35;

        const chartWidth = width - left - right;
        const chartHeight = height - top - bottom;

        const values = validChecks.map(
            check => Number(check.response_time_ms)
        );

        const maxValue = Math.max(...values, 10);
        const yMaximum = Math.ceil(maxValue * 1.2 / 10) * 10 || 10;

        context.font = "10px Segoe UI";
        context.textAlign = "right";
        context.textBaseline = "middle";

        for (let i = 0; i <= 4; i++) {

            const y = top + (chartHeight / 4) * i;
            const label = (yMaximum * (4 - i) / 4).toFixed(0);

            context.beginPath();
            context.strokeStyle = "#edf0f5";
            context.lineWidth = 1;
            context.moveTo(left, y);
            context.lineTo(width - right, y);
            context.stroke();

            context.fillStyle = "#8b94a6";
            context.fillText(label, left - 9, y);
        }

        const pointX = index => {

            if (values.length === 1) {
                return left + chartWidth / 2;
            }

            return left +
                (chartWidth * index) / (values.length - 1);
        };

        const pointY = value => {

            return top +
                chartHeight -
                (value / yMaximum) * chartHeight;
        };

        context.beginPath();

        values.forEach((value, index) => {

            const x = pointX(index);
            const y = pointY(value);

            if (index === 0) {
                context.moveTo(x, y);
            } else {
                context.lineTo(x, y);
            }

        });

        context.strokeStyle = "#5266df";
        context.lineWidth = 2.5;
        context.lineJoin = "round";
        context.lineCap = "round";
        context.stroke();

        values.forEach((value, index) => {

            const x = pointX(index);
            const y = pointY(value);

            context.beginPath();
            context.arc(x, y, 3.5, 0, Math.PI * 2);
            context.fillStyle = "#5266df";
            context.fill();

        });

        context.textAlign = "center";
        context.textBaseline = "top";
        context.fillStyle = "#8b94a6";

        const firstTime = new Date(
            validChecks[0].checked_at
        );

        const lastTime = new Date(
            validChecks[validChecks.length - 1].checked_at
        );

        context.fillText(
            Number.isNaN(firstTime.getTime())
                ? "First"
                : firstTime.toLocaleTimeString(),
            left,
            height - 21
        );

        context.fillText(
            Number.isNaN(lastTime.getTime())
                ? "Latest"
                : lastTime.toLocaleTimeString(),
            width - right,
            height - 21
        );

    }

    async function refreshDashboard() {

        refreshButton.disabled = true;

        try {

            const [summaryData, endpointData, checkData] =
                await Promise.all([

                    apiRequest("/api/summary"),

                    apiRequest("/api/endpoints"),

                    apiRequest("/api/checks?limit=30")

                ]);

            endpoints = endpointData.endpoints;
            checks = checkData.checks;

            updateSummary(summaryData.summary);

            renderEndpoints();
            renderActivity();

            requestAnimationFrame(drawChart);

        } catch (error) {

            showMessage(error.message, "error");

        } finally {

            refreshButton.disabled = false;
        }
    }

    endpointForm.addEventListener("submit", async event => {

        event.preventDefault();

        const name =
            document.getElementById("endpointName").value.trim();

        const url =
            document.getElementById("endpointUrl").value.trim();

        const method =
            document.getElementById("endpointMethod").value;

        const expectedStatus = Number(
            document.getElementById("expectedStatus").value
        );

        const submitButton =
            endpointForm.querySelector('button[type="submit"]');

        submitButton.disabled = true;

        try {

            await apiRequest("/api/endpoints", {

                method: "POST",

                body: JSON.stringify({
                    name,
                    url,
                    method,
                    expected_status: expectedStatus
                })

            });

            endpointForm.reset();

            document.getElementById("expectedStatus").value = 200;

            showMessage("API endpoint registered successfully.");

            await refreshDashboard();

        } catch (error) {

            showMessage(error.message, "error");

        } finally {

            submitButton.disabled = false;
        }

    });

    checkAllButton.addEventListener("click", async () => {

        checkAllButton.disabled = true;

        showMessage("Checking all enabled APIs...");

        try {

            const data = await apiRequest(
                "/api/monitor/check-all",
                { method: "POST" }
            );

            showMessage(
                `Completed ${data.checked_count} API checks.`
            );

            await refreshDashboard();

        } catch (error) {

            showMessage(error.message, "error");

        } finally {

            checkAllButton.disabled = false;
        }

    });

    refreshButton.addEventListener(
        "click",
        refreshDashboard
    );

    window.addEventListener("resize", drawChart);

    refreshDashboard();

});