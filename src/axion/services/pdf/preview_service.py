from __future__ import annotations

import hashlib
import json
from collections import OrderedDict
from copy import deepcopy
from io import BytesIO
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Signal, Slot

from axion.core.workspace.workspace import Workspace
from axion.engines.render_engine.pdf.builders.catalog_pdf_builder import CatalogPdfBuilder
from axion.engines.render_engine.pdf.engine.pdf_engine import PdfEngine


class _PreviewTaskSignals(QObject):
    ready = Signal(int, str, int, int, object)
    failed = Signal(int, str)


class _PreviewTask(QRunnable):
    def __init__(
        self,
        token: int,
        cache_key: str,
        workspace: Workspace,
        page_index: int,
        thumbnail_size: tuple[int, int],
    ) -> None:
        super().__init__()
        self.token = token
        self.cache_key = cache_key
        self.workspace = workspace
        self.page_index = page_index
        self.thumbnail_size = thumbnail_size
        self.signals = _PreviewTaskSignals()

    @Slot()
    def run(self) -> None:
        try:
            self._use_lightweight_images_for_preview()
            document = CatalogPdfBuilder().build_from_workspace(self.workspace)
            total_pages = max(1, len(document.pages))
            safe_index = max(0, min(self.page_index, total_pages - 1))
            image = PdfEngine().render_preview_page(document, safe_index)
            image.thumbnail(self.thumbnail_size)
            buffer = BytesIO()
            image.save(buffer, "PNG", optimize=True)
            try:
                self.signals.ready.emit(
                    self.token,
                    self.cache_key,
                    safe_index,
                    total_pages,
                    buffer.getvalue(),
                )
            except RuntimeError:
                return
        except Exception as exc:
            try:
                self.signals.failed.emit(self.token, str(exc))
            except RuntimeError:
                return

    def _use_lightweight_images_for_preview(self) -> None:
        """Use cached thumbnails during preview rendering.

        The exported PDF keeps using the original high-quality image paths.
        Only the cloned workspace used by PreviewService is modified here.
        """
        for page in self.workspace.pages:
            for card in page.get("cards", []):
                thumb = str(card.get("thumb_path") or "").strip()
                if thumb and Path(thumb).exists():
                    card["image_path"] = thumb



class PreviewService(QObject):
    preview_ready = Signal(int, object, int, bool)
    preview_failed = Signal(str)

    def __init__(
        self,
        parent: QObject | None = None,
        cache_size: int = 10,
        thumbnail_size: tuple[int, int] = (860, 1210),
    ) -> None:
        super().__init__(parent)
        self._pool = QThreadPool.globalInstance()
        self._cache: OrderedDict[str, tuple[int, int, bytes]] = OrderedDict()
        self._cache_size = max(2, cache_size)
        self._thumbnail_size = thumbnail_size
        self._token = 0

    def request_page(self, workspace: Workspace, page_index: int) -> None:
        self._token += 1
        token = self._token
        snapshot = deepcopy(workspace)
        cache_key = self._fingerprint(snapshot, page_index)
        cached = self._cache.get(cache_key)
        if cached:
            self._cache.move_to_end(cache_key)
            cached_index, total_pages, png_data = cached
            QTimer.singleShot(
                0,
                lambda: self.preview_ready.emit(
                    cached_index,
                    png_data,
                    total_pages,
                    True,
                ),
            )
            return

        task = _PreviewTask(
            token,
            cache_key,
            snapshot,
            page_index,
            self._thumbnail_size,
        )
        task.signals.ready.connect(self._on_ready)
        task.signals.failed.connect(self._on_failed)
        self._pool.start(task)

    def invalidate(self) -> None:
        self._cache.clear()

    @Slot(int, str, int, int, object)
    def _on_ready(
        self,
        token: int,
        cache_key: str,
        page_index: int,
        total_pages: int,
        png_data: object,
    ) -> None:
        if token != self._token:
            return
        data = bytes(png_data)
        self._cache[cache_key] = (page_index, total_pages, data)
        self._cache.move_to_end(cache_key)
        while len(self._cache) > self._cache_size:
            self._cache.popitem(last=False)
        self.preview_ready.emit(page_index, data, total_pages, False)

    @Slot(int, str)
    def _on_failed(self, token: int, message: str) -> None:
        if token == self._token:
            self.preview_failed.emit(message)

    @staticmethod
    def _fingerprint(workspace: Workspace, page_index: int) -> str:
        payload = workspace.to_dict()
        for key in (
            "preview_page_index",
            "ui_library_collapsed",
            "ui_inspector_collapsed",
        ):
            payload.get("settings", {}).pop(key, None)
        paths: set[str] = set()
        for page in workspace.pages:
            for card in page.get("cards", []):
                for field in ("image_path", "thumb_path"):
                    value = str(card.get(field) or "")
                    if value:
                        paths.add(value)
        for key in ("client_logo_path", "cover_custom_path", "institutional_custom_path"):
            value = str(workspace.settings.get(key) or "")
            if value:
                paths.add(value)
        for value in workspace.settings.get("institutional_custom_paths") or []:
            if value:
                paths.add(str(value))
        payload["asset_mtimes"] = {
            value: PreviewService._mtime(value)
            for value in sorted(paths)
        }
        encoded = json.dumps(
            {"workspace": payload, "page_index": int(page_index)},
            ensure_ascii=False,
            sort_keys=True,
            default=str,
        ).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    @staticmethod
    def _mtime(value: str) -> int:
        try:
            return Path(value).stat().st_mtime_ns
        except OSError:
            return 0
