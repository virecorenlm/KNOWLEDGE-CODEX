"""
File watcher — monitors input_data/ for new and modified files.

Uses watchdog for filesystem events. When a file is created or modified,
it's queued for processing. A small settling delay prevents processing
files that are still being written (e.g. large PDFs being copied in).

On startup, also scans the entire folder for any existing files
that haven't been ingested yet — handles the case where files were
added while the container was down.
"""
from __future__ import annotations
import asyncio
import logging
import os
from pathlib import Path
from typing import Optional

from watchdog.events import FileCreatedEvent, FileModifiedEvent, FileSystemEventHandler
from watchdog.observers import Observer

from ingest.parsers.file_parser import SUPPORTED_EXTENSIONS
from ingest.watchers.processor import FileProcessor

log = logging.getLogger(__name__)

SETTLE_DELAY = 2.0  # seconds to wait after last event before processing


class CodexEventHandler(FileSystemEventHandler):
    """
    Watchdog event handler — queues files for async processing.
    """

    def __init__(self, queue: asyncio.Queue, loop: asyncio.AbstractEventLoop):
        self.queue = queue
        self.loop = loop
        self._pending: dict[str, asyncio.TimerHandle] = {}

    def on_created(self, event):
        if not event.is_directory:
            self._schedule(event.src_path)

    def on_modified(self, event):
        if not event.is_directory:
            self._schedule(event.src_path)

    def _schedule(self, path_str: str):
        """
        Debounce — cancel previous timer for this path and reschedule.
        Prevents double-processing files still being written.
        """
        path = Path(path_str)
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            return

        # Cancel existing timer for this path
        handle = self._pending.get(path_str)
        if handle:
            handle.cancel()

        # Schedule with settle delay
        handle = self.loop.call_later(
            SETTLE_DELAY,
            lambda: self.loop.create_task(self._enqueue(path_str)),
        )
        self._pending[path_str] = handle

    async def _enqueue(self, path_str: str):
        path = Path(path_str)
        if path.exists() and path.is_file():
            await self.queue.put(path)
            log.debug(f"Queued: {path.name}")


class FileWatcher:
    """
    Orchestrates startup scan + continuous watching.
    """

    def __init__(
        self,
        watch_folder: str,
        processor: FileProcessor,
        watch_mode: bool = True,
    ):
        self.watch_folder = Path(watch_folder)
        self.processor = processor
        self.watch_mode = watch_mode
        self.queue: asyncio.Queue[Path] = asyncio.Queue()
        self._observer: Optional[Observer] = None

    async def run(self):
        """
        Main entry point.
        1. Scan existing files
        2. Start watchdog observer (if watch_mode=True)
        3. Process queue forever
        """
        # Ensure watch folder exists
        self.watch_folder.mkdir(parents=True, exist_ok=True)

        log.info(f"Watch folder: {self.watch_folder.resolve()}")

        # Startup scan — pick up anything already in the folder
        await self._startup_scan()

        if self.watch_mode:
            self._start_observer()
            log.info("👁  Watching for new files... (drop files into input_data/)")
            await self._process_queue_forever()
        else:
            # One-shot mode — process queue then exit
            log.info("Running in one-shot mode (WATCH_MODE=false)")
            await self._drain_queue()
            log.info("One-shot ingest complete.")

    async def _startup_scan(self):
        """
        Scan input_data/ recursively and queue any files not yet ingested.
        """
        files = [
            p for p in self.watch_folder.rglob("*")
            if p.is_file()
            and p.suffix.lower() in SUPPORTED_EXTENSIONS
            and not p.name.startswith(".")
        ]

        if not files:
            log.info("No existing files found in input_data/ — waiting for new ones")
            return

        log.info(f"Startup scan: found {len(files)} file(s) to check")
        for f in sorted(files):
            await self.queue.put(f)

    def _start_observer(self):
        """Start watchdog filesystem observer in a background thread."""
        loop = asyncio.get_event_loop()
        handler = CodexEventHandler(self.queue, loop)

        self._observer = Observer()
        self._observer.schedule(handler, str(self.watch_folder), recursive=True)
        self._observer.start()
        log.info("Watchdog observer started")

    async def _process_queue_forever(self):
        """Pull files from queue and process them, forever."""
        while True:
            try:
                path = await asyncio.wait_for(self.queue.get(), timeout=30.0)
                await self._process_one(path)
                self.queue.task_done()
            except asyncio.TimeoutError:
                continue  # Just a heartbeat — keep going
            except Exception as e:
                log.error(f"Queue processing error: {e}")

    async def _drain_queue(self):
        """Process all queued files then return."""
        while not self.queue.empty():
            path = await self.queue.get()
            await self._process_one(path)
            self.queue.task_done()

    async def _process_one(self, path: Path):
        try:
            await self.processor.process(path)
        except Exception as e:
            log.error(f"Unhandled error processing {path.name}: {e}")

    def stop(self):
        if self._observer:
            self._observer.stop()
            self._observer.join()
            log.info("Watchdog observer stopped")
