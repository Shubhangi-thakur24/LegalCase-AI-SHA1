from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image
import pymupdf

from backend.core.config import get_settings
from backend.document_intelligence.canonical_schema import BoundingBox, Block

logger = logging.getLogger(__name__)

DEFAULT_RENDER_DPI = 96
MIN_CROP_DIMENSION_PX = 4


@dataclass
class ROICrop:
    crop_id: str
    crop_type: str
    document_id: str
    page_number: int
    source_bbox: BoundingBox
    crop_width_px: int
    crop_height_px: int
    render_dpi: int
    parent_block_id: str | None = None
    parent_entity_id: str | None = None
    storage_path: str | None = None
    storage_name: str | None = None
    sha256: str | None = None
    padding_px: int = 0
    clamped: bool = False


class ROIService:
    def __init__(self, *, settings: Any | None = None, storage_dir: Path | None = None) -> None:
        self.settings = settings or get_settings()
        self.enabled = bool(getattr(self.settings, "roi_enabled", True))
        self.padding_px = int(getattr(self.settings, "roi_padding_px", 6))
        self.max_crops = int(getattr(self.settings, "roi_max_crops_per_document", 200))
        self.render_dpi = int(getattr(self.settings, "colpali_render_dpi", DEFAULT_RENDER_DPI))
        self.storage_dir = storage_dir or (Path(__file__).resolve().parents[2] / "private_storage" / "rois")
        self.storage_dir.mkdir(parents=True, exist_ok=True)

    def _clamp_to_page(self, box: BoundingBox, page_width: float, page_height: float):
        x0 = max(0.0, min(box.x0, page_width))
        y0 = max(0.0, min(box.y0, page_height))
        x1 = max(x0, min(box.x1, page_width))
        y1 = max(y0, min(box.y1, page_height))
        clamped = (x0 != box.x0 or y0 != box.y0 or x1 != box.x1 or y1 != box.y1)
        return BoundingBox(x0=x0, y0=y0, x1=x1, y1=y1), clamped

    def _points_to_pixels(self, box: BoundingBox, page_width: float, page_height: float, dpi: int):
        scale = dpi / 72.0
        return round(box.x0 * scale), round(box.y0 * scale), round(box.x1 * scale), round(box.y1 * scale)

    def _deduplicate_key(self, page_number: int, box: BoundingBox, crop_type: str) -> str:
        raw = f"{page_number}|{crop_type}|{box.x0:.2f}|{box.y0:.2f}|{box.x1:.2f}|{box.y1:.2f}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def crop_region(self, *, document_id: str, page_image: Image.Image, page_number: int, page_width: float, page_height: float, box: BoundingBox, crop_type: str = "other", parent_block_id: str | None = None, parent_entity_id: str | None = None, padding_px: int | None = None, dpi: int | None = None):
        if not self.enabled:
            return None
        if box.x1 <= box.x0 or box.y1 <= box.y0:
            logger.warning("ROI rejected: zero-area box on page %s", page_number)
            return None
        pad = self.padding_px if padding_px is None else padding_px
        render_dpi = dpi or self.render_dpi
        clamped_box, was_clamped = self._clamp_to_page(box, page_width, page_height)
        if clamped_box.x1 <= clamped_box.x0 or clamped_box.y1 <= clamped_box.y0:
            logger.warning("ROI rejected: box collapses after clamping on page %s", page_number)
            return None
        x0, y0, x1, y1 = self._points_to_pixels(clamped_box, page_width, page_height, render_dpi)
        img_w, img_h = page_image.size
        x0 = max(0, x0 - pad)
        y0 = max(0, y0 - pad)
        x1 = min(img_w, x1 + pad)
        y1 = min(img_h, y1 + pad)
        if x1 <= x0 or y1 <= y0:
            logger.warning("ROI rejected: zero-area crop after padding on page %s", page_number)
            return None
        crop = page_image.crop((x0, y0, x1, y1))
        if crop.width < MIN_CROP_DIMENSION_PX or crop.height < MIN_CROP_DIMENSION_PX:
            logger.warning("ROI rejected: crop below minimum dimension on page %s", page_number)
            return None
        crop_id = hashlib.sha256(f"{document_id}|{page_number}|{crop_type}|{clamped_box.x0:.2f}|{clamped_box.y0:.2f}|{clamped_box.x1:.2f}|{clamped_box.y1:.2f}|{render_dpi}".encode("utf-8")).hexdigest()[:24]
        storage_name = f"{crop_id}.png"
        storage_path = self.storage_dir / storage_name
        try:
            crop.save(storage_path, format="PNG")
        except Exception:
            logger.exception("Failed to persist ROI crop %s", storage_name)
            return None
        digest = hashlib.sha256(storage_path.read_bytes()).hexdigest()
        return ROICrop(crop_id=crop_id, crop_type=crop_type, document_id=document_id, page_number=page_number, source_bbox=clamped_box, crop_width_px=crop.width, crop_height_px=crop.height, render_dpi=render_dpi, parent_block_id=parent_block_id, parent_entity_id=parent_entity_id, storage_path=str(storage_path), storage_name=storage_name, sha256=digest, padding_px=pad, clamped=was_clamped)

    def crop_entities(self, *, document_id: str, page_image: Image.Image, page_number: int, page_width: float, page_height: float, entities: list[dict[str, Any]], dpi: int | None = None) -> list[ROICrop]:
        crops: list[ROICrop] = []
        seen: set[str] = set()
        for entity in entities:
            if len(crops) >= self.max_crops:
                break
            box_raw = entity.get("bbox")
            if not isinstance(box_raw, dict):
                continue
            try:
                box = BoundingBox(x0=float(box_raw["x0"]), y0=float(box_raw["y0"]), x1=float(box_raw["x1"]), y1=float(box_raw["y1"]))
            except (KeyError, TypeError, ValueError):
                continue
            dedup = self._deduplicate_key(page_number, box, "entity")
            if dedup in seen:
                continue
            seen.add(dedup)
            crop = self.crop_region(document_id=document_id, page_image=page_image, page_number=page_number, page_width=page_width, page_height=page_height, box=box, crop_type="entity", parent_entity_id=str(entity.get("entity_id") or entity.get("block_id") or ""), dpi=dpi)
            if crop is not None:
                crops.append(crop)
        return crops

    def crop_blocks(self, *, document_id: str, page_image: Image.Image, page_number: int, page_width: float, page_height: float, blocks: list[Block], crop_types: set[str] | None = None, dpi: int | None = None) -> list[ROICrop]:
        if crop_types is None:
            crop_types = {"heading", "title", "table"}
        crops: list[ROICrop] = []
        seen: set[str] = set()
        for block in blocks:
            if len(crops) >= self.max_crops:
                break
            if block.block_type.value not in crop_types:
                continue
            if block.bbox is None:
                continue
            dedup = self._deduplicate_key(page_number, block.bbox, block.block_type.value)
            if dedup in seen:
                continue
            seen.add(dedup)
            crop = self.crop_region(document_id=document_id, page_image=page_image, page_number=page_number, page_width=page_width, page_height=page_height, box=block.bbox, crop_type=block.block_type.value, parent_block_id=block.block_id, dpi=dpi)
            if crop is not None:
                crops.append(crop)
        return crops

    def render_page_image(self, file_path: str | Path, page_number: int, dpi: int | None = None):
        render_dpi = dpi or self.render_dpi
        try:
            with pymupdf.open(str(file_path)) as pdf:
                if page_number < 1 or page_number > len(pdf):
                    return None
                page = pdf.load_page(page_number - 1)
                rect = page.rect
                width_px = rect.width * (render_dpi / 72.0)
                height_px = rect.height * (render_dpi / 72.0)
                if width_px * height_px > 40_000_000:
                    logger.warning("Render dimensions exceed safe 40MP limit: %sx%s", width_px, height_px)
                    return None
                pix = page.get_pixmap(dpi=render_dpi, colorspace=pymupdf.csGRAY, alpha=False)
                image = Image.frombytes("L", (pix.width, pix.height), pix.samples)
                return image, float(rect.width), float(rect.height)
        except Exception:
            logger.exception("Failed to render page %s of %s", page_number, file_path)
            return None

    def to_storage_dict(self, crop: ROICrop) -> dict[str, Any]:
        return {"crop_id": crop.crop_id, "crop_type": crop.crop_type, "document_id": crop.document_id, "page_number": crop.page_number, "source_bbox": {"x0": crop.source_bbox.x0, "y0": crop.source_bbox.y0, "x1": crop.source_bbox.x1, "y1": crop.source_bbox.y1}, "crop_width_px": crop.crop_width_px, "crop_height_px": crop.crop_height_px, "render_dpi": crop.render_dpi, "parent_block_id": crop.parent_block_id, "parent_entity_id": crop.parent_entity_id, "storage_name": crop.storage_name, "sha256": crop.sha256, "padding_px": crop.padding_px, "clamped": crop.clamped}


__all__ = ["ROICrop", "ROIService"]

