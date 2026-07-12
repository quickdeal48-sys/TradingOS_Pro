from __future__ import annotations

from dataclasses import dataclass

from .collector import IntelligenceDrivenCollector
from .logging_utils import get_logger


@dataclass(slots=True)
class SchedulerConfig:
    interval_seconds: float = 30.0


@dataclass(slots=True)
class SchedulerStatistics:
    """
    Runtime statistics for the scheduler.
    """

    started_at: float
    cycles: int = 0
    requests: int = 0
    successful: int = 0
    failed: int = 0
    total_cycle_time: float = 0.0
    last_cycle_time: float = 0.0


class CollectionScheduler:
    """
    Runs the collector continuously.

    Version 1:
        - Fixed interval
        - Graceful shutdown
        - Uses collect_once()
    """

    def __init__(
        self,
        collector: IntelligenceDrivenCollector,
        config: SchedulerConfig | None = None,
    ) -> None:

        self.collector = collector
        self.config = config or SchedulerConfig()


        self.logger = get_logger("scheduler")

        self.next_run_time: dict[str, float] = {}

        import time


        self.statistics = SchedulerStatistics(
            started_at=time.time(),
        )

    def should_collect(
        self,
        endpoint: str,
        now: float,
    ) -> bool:

        next_allowed = self.next_run_time.get(endpoint)

        if next_allowed is None:
            return True

        return now >= next_allowed

    def schedule_next_run(
        self,
        endpoint: str,
        interval_seconds: float,
        now: float,
    ) -> None:

        self.next_run_time[endpoint] = (
            now + interval_seconds
        )

    def _get_runnable_endpoints(
        self,
        endpoints: list[str] | None,
        now: float,
    ) -> list[str]:

        endpoint_list = (
            endpoints
            if endpoints is not None
            else [
                item["path"]
                for item in self.collector.endpoints
            ]
        )

        runnable: list[str] = []

        for endpoint in endpoint_list:

            if self.should_collect(
                endpoint,
                now,
            ):
                runnable.append(endpoint)
            else:
                remaining = (
                    self.next_run_time[endpoint]
                    - now
                )

                self.logger.debug(
                    "Skipping %s (next run in %.1fs)",
                    endpoint,
                    remaining,
                )

        return runnable

    def _get_endpoint_ttl(
        self,
        endpoint: str,
    ) -> float:

        info = self.collector.find_endpoint(
            endpoint,
        )

        if info is None:
            return self.config.interval_seconds

        ttl = info.get(
            "cache_ttl_seconds",
        )

        if ttl is None:
            return self.config.interval_seconds

        try:
            return float(ttl)
        except (TypeError, ValueError):
            return self.config.interval_seconds

    def run(
        self,
        endpoints: list[str] | None = None,
        *,
        use_cache: bool | None = None,
    ) -> None:

        import time

        self.logger.info("Starting scheduler")
        self.logger.info("Press Ctrl+C to stop")

        try:

            while True:

                started = time.strftime(
                    "%Y-%m-%d %H:%M:%S"
                )

                self.logger.info(
                    "Starting collection cycle at %s",
                    started,
                )

                now = time.time()

                runnable = self._get_runnable_endpoints(
                    endpoints,
                    now,
                )

                summary = self.collector.collect_once(
                    endpoints=runnable,
                    use_cache=use_cache,
                )

                for endpoint in runnable:

                    self.schedule_next_run(
                        endpoint,
                        self._get_endpoint_ttl(
                            endpoint,
                        ),
                        now,
                    )

                self.statistics.cycles += 1
                self.statistics.requests += summary.total
                self.statistics.successful += summary.successful
                self.statistics.failed += summary.failed

                self.statistics.last_cycle_time = (
                    summary.duration_seconds
                )

                self.statistics.total_cycle_time += (
                    summary.duration_seconds
                )

                self.logger.info(
                    "Completed: %s/%s successful, %s failed in %.2fs",
                    summary.successful,
                    summary.total,
                    summary.failed,
                    summary.duration_seconds,
                )

                self.logger.info(
                    "Sleeping %.1f seconds",
                    self.config.interval_seconds,
                )


                time.sleep(
                    self.config.interval_seconds
                )

        except KeyboardInterrupt:

            print()

            self.logger.info(
                "Scheduler stopped by user"
            )

    def print_statistics(self) -> None:

        import time

        runtime = time.time() - self.statistics.started_at
        runtime_seconds = int(runtime)

        hours = runtime_seconds // 3600
        minutes = (runtime_seconds % 3600) // 60
        seconds = runtime_seconds % 60

        if hours:
            runtime_text = (
                f"{hours}h {minutes:02d}m {seconds:02d}s"
            )
        elif minutes:
            runtime_text = (
                f"{minutes}m {seconds:02d}s"
            )
        else:
            runtime_text = (
                f"{seconds}s"
            )


        success_rate = (
            100.0 * self.statistics.successful
            / self.statistics.requests
            if self.statistics.requests
            else 0.0
        )

        average_cycle = (
            self.statistics.total_cycle_time
            / self.statistics.cycles
            if self.statistics.cycles
            else 0.0
        )

        print()
        print("=" * 60)
        print("NSE SDK Runtime Statistics")
        print("=" * 60)
        print(f"Runtime          : {runtime_text}")
        print(f"Cycles           : {self.statistics.cycles}")
        print(f"Requests         : {self.statistics.requests}")
        print(f"Successful       : {self.statistics.successful}")
        print(f"Failed           : {self.statistics.failed}")
        print(f"Success Rate     : {success_rate:.2f}%")
        print(f"Average Cycle    : {average_cycle:.2f} sec")
        print(f"Last Cycle       : {self.statistics.last_cycle_time:.2f} sec")

        print("=" * 60)

