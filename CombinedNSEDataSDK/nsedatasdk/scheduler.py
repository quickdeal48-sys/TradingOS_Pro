from __future__ import annotations

from dataclasses import dataclass

from .collector import IntelligenceDrivenCollector


@dataclass(slots=True)
class SchedulerConfig:
    interval_seconds: float = 30.0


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

