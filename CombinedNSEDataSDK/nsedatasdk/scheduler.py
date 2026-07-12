from __future__ import annotations

from dataclasses import dataclass

from .collector import IntelligenceDrivenCollector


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


        import time


        self.statistics = SchedulerStatistics(
            started_at=time.time(),
        )


    def run(
        self,
        endpoints: list[str] | None = None,
        *,
        use_cache: bool | None = None,
    ) -> None:

        import time

        print("Starting scheduler...")
        print("Press Ctrl+C to stop.")
        print()

        try:

            while True:

                started = time.strftime(
                    "%Y-%m-%d %H:%M:%S"
                )

                print(
                    f"[{started}] Starting collection cycle"
                )

                summary = self.collector.collect_once(
                    endpoints=endpoints,
                    use_cache=use_cache,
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


                print(
                    f"Completed: "
                    f"{summary.successful}/{summary.total} successful, "
                    f"{summary.failed} failed "
                    f"in {summary.duration_seconds:.2f}s"
                )

                print(
                    f"Sleeping {self.config.interval_seconds} seconds..."
                )

                print()

                time.sleep(
                    self.config.interval_seconds
                )

        except KeyboardInterrupt:

            print()
            print("Scheduler stopped by user.")

    def print_statistics(self) -> None:

        import time

        runtime = time.time() - self.statistics.started_at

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

        print(f"Runtime          : {runtime:.1f} sec")
        print(f"Cycles           : {self.statistics.cycles}")
        print(f"Requests         : {self.statistics.requests}")
        print(f"Successful       : {self.statistics.successful}")
        print(f"Failed           : {self.statistics.failed}")
        print(f"Success Rate     : {success_rate:.2f}%")
        print(f"Average Cycle    : {average_cycle:.2f} sec")
        print(f"Last Cycle       : {self.statistics.last_cycle_time:.2f} sec")

        print("=" * 60)

