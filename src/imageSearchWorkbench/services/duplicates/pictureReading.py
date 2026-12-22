"""Reading many pictures once, several at a time, and keeping what was worked out from each.

Reading is what takes the time in a search by how pictures look: a hard drive
gives a few dozen a second. So what each gives is kept in a store with its
file's modified time and size, and the next search reads only new or changed
files. A search that is stopped keeps what it has read by then.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Protocol

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.imageIndex import FileStamp
from imageSearchWorkbench.services.imageIndex.imageFiles import fileKey

logger = logging.getLogger(__name__)

progressSeconds = 0.25  # how often onProgress hears how the reading goes
saveEvery = 200  # pictures kept between saves: a crash loses no more


class PictureStore[Value](Protocol):
    """What was worked out from each picture, kept on disk; None for a file that is not one."""

    def known(self, stamps: list[FileStamp]) -> dict[str, Value | None]: ...
    def put(self, stamp: FileStamp, value: Value | None) -> None: ...
    def save(self) -> None: ...


def keptOrRead[Value](
    stamps: list[FileStamp], store: PictureStore[Value], read: Callable[[Path], Value | None],
    shouldStop: Callable[[], bool], onProgress: Callable[[str], None],
) -> dict[str, Value | None] | None:
    """Each file's value by fileKey (None: not a picture), read where not kept; None if stopped."""
    values = store.known(stamps)
    toRead = [stamp for stamp in stamps if fileKey(stamp.path) not in values]
    if not toRead:
        return values
    lastNews = 0.0
    with ThreadPoolExecutor(max_workers=appConfig.indexThreads) as pool:
        futures: dict[Future[Value | None], FileStamp] = {
            pool.submit(read, stamp.path): stamp for stamp in toRead}
        for done, future in enumerate(as_completed(futures), start=1):
            if shouldStop():
                pool.shutdown(cancel_futures=True)
                store.save()
                return None
            stamp = futures[future]
            try:
                value = future.result()
            except Exception:  # noqa: BLE001 - one bad file must not end the search
                logger.exception("Could not read %s", stamp.path)
                continue  # not kept, so it is tried again next time
            values[fileKey(stamp.path)] = value
            store.put(stamp, value)
            if done % saveEvery == 0:
                store.save()
            if time.monotonic() - lastNews >= progressSeconds or done == len(toRead):
                lastNews = time.monotonic()
                onProgress(f"Reading images: {done:,} of {len(toRead):,}")
    return values
