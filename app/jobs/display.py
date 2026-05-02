from __future__ import annotations

from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TaskID,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)


class BatchDisplay:
    """Rich live progress display for batch processing."""

    def __init__(self, total: int) -> None:
        self.console = Console()
        self.progress = Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            MofNCompleteColumn(),
            TextColumn("•"),
            TimeElapsedColumn(),
            TextColumn("•"),
            TimeRemainingColumn(),
            console=self.console,
        )
        self._main_task: TaskID = self.progress.add_task(
            "[cyan]Processing videos...", total=total
        )
        self._vid_tasks: dict[int, TaskID] = {}
        self._total = total
        self._done = 0

    def start(self) -> None:
        self.progress.start()

    def stop(self) -> None:
        self.progress.stop()

    def on_video_start(self, db_id: int, title: str) -> None:
        short = title[:40] + "..." if len(title) > 40 else title
        tid = self.progress.add_task(f"[dim]{short}", total=None)
        self._vid_tasks[db_id] = tid

    def on_video_stage(self, db_id: int, stage: str) -> None:
        if db_id in self._vid_tasks:
            self.progress.update(
                self._vid_tasks[db_id],
                description=f"[dim]{stage}[/dim]",
            )

    def on_video_done(self, db_id: int) -> None:
        if db_id in self._vid_tasks:
            self.progress.remove_task(self._vid_tasks.pop(db_id))
        self._done += 1
        self.progress.update(self._main_task, advance=1)

    def update_status(self, text: str) -> None:
        self.progress.update(self._main_task, description=f"[cyan]{text}")
