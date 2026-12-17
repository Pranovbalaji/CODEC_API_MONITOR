import logging

from apscheduler.schedulers.background import BackgroundScheduler

logger = logging.getLogger(__name__)


class MonitoringScheduler:
    """Run API monitoring checks automatically at fixed intervals."""

    def __init__(self, monitor, interval_seconds=60):

        if (
            not isinstance(interval_seconds, int)
            or isinstance(interval_seconds, bool)
            or interval_seconds < 1
        ):
            raise ValueError("Interval must be a positive integer.")

        self.monitor = monitor
        self.interval_seconds = interval_seconds

        self.scheduler = BackgroundScheduler()

    def start(self):
        """Start automatic monitoring."""

        if self.scheduler.running:
            return

        self.scheduler.add_job(
            func=self.run_monitoring_cycle,
            trigger="interval",
            seconds=self.interval_seconds,
            id="api_monitoring_cycle",
            name="Automatic API Monitoring",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=30
        )

        self.scheduler.start()

        logger.info(
            "API monitoring scheduler started. "
            "Interval: %s seconds.",
            self.interval_seconds
        )

    def run_monitoring_cycle(self):
        """Check all enabled APIs and record their results."""

        try:

            results = self.monitor.check_all()

            successful = sum(
                1 for result in results
                if result.get("is_success")
            )

            failed = len(results) - successful

            logger.info(
                "Scheduled monitoring completed. "
                "Total: %s, Successful: %s, Failed: %s.",
                len(results),
                successful,
                failed
            )

            return results

        except Exception:

            logger.exception(
                "An error occurred during scheduled monitoring."
            )

            return []

    def get_status(self):
        """Return scheduler status."""

        job = self.scheduler.get_job(
            "api_monitoring_cycle"
        )

        next_run = (
            job.next_run_time.isoformat()
            if job and job.next_run_time
            else None
        )

        return {
            "running": self.scheduler.running,
            "interval_seconds": self.interval_seconds,
            "job_id": "api_monitoring_cycle",
            "next_run_time": next_run
        }

    def shutdown(self):
        """Stop the scheduler safely."""

        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)

            logger.info(
                "API monitoring scheduler stopped."
            )