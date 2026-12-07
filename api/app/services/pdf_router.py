"""Routage PDF (texte vs scanné vs mixte) et prétraitement d'images."""

import io
from typing import Literal

import pymupdf as fitz
from PIL import Image, ImageOps

from app.core.config import get_settings


def preprocess_image(image_bytes: bytes, max_side: int = 2048) -> bytes:
    """Normalise l'orientation EXIF, le contraste et la taille d'une image pour le VLM."""
    with Image.open(io.BytesIO(image_bytes)) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode != "RGB":
            img = img.convert("RGB")
        if max(img.size) > max_side:
            img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        img = ImageOps.autocontrast(img, cutoff=1)
        out = io.BytesIO()
        img.save(out, format="PNG", optimize=True)
        return out.getvalue()


def analyze_pdf(path: str) -> dict:
    """Inspecte un PDF avec PyMuPDF et détermine s'il est texte, scanné ou mixte."""
    settings = get_settings()
    doc = fitz.open(path)
    try:
        if doc.is_encrypted or doc.needs_pass:
            raise ValueError("Les PDF chiffrés ou protégés par mot de passe ne sont pas acceptés.")
        if doc.page_count == 0:
            raise ValueError("Le document PDF ne contient aucune page.")
        if doc.page_count > settings.PDF_MAX_PAGES:
            raise ValueError(f"PDF trop long (maximum {settings.PDF_MAX_PAGES} pages).")

        pages: list[dict] = []
        for idx, page in enumerate(doc):
            # blocks donne un meilleur ordre de lecture sur les annonces en colonnes
            blocks = page.get_text("blocks") or []
            if blocks:
                blocks_sorted = sorted(blocks, key=lambda b: (round(b[1], 1), round(b[0], 1)))
                text = "\n".join(str(b[4]).strip() for b in blocks_sorted if len(b) > 4 and str(b[4]).strip())
            else:
                text = page.get_text().strip()

            has_text = len(text.strip()) >= settings.PDF_MIN_CHARS_PER_PAGE
            pages.append({"index": idx, "page_number": idx + 1, "text": text.strip(), "has_text": has_text})

        n_text = sum(1 for p in pages if p["has_text"])
        kind: Literal["text", "scanned", "mixed"]
        if n_text == len(pages):
            kind = "text"
        elif n_text == 0:
            kind = "scanned"
        else:
            kind = "mixed"

        return {
            "kind": kind,
            "pages": pages,
            "page_count": len(pages),
        }
    finally:
        doc.close()


def pdf_pages_to_images(path: str, page_indexes: list[int], dpi: int | None = None) -> list[tuple[int, bytes]]:
    """Convertit les pages PDF demandées en PNG prétraités, en retournant (page_number_1based, png_bytes)."""
    settings = get_settings()
    render_dpi = dpi or settings.PDF_DPI
    doc = fitz.open(path)
    images: list[tuple[int, bytes]] = []
    try:
        for idx in page_indexes:
            if idx < 0 or idx >= doc.page_count:
                continue
            pix = doc[idx].get_pixmap(dpi=render_dpi)
            raw_png = pix.tobytes("png")
            images.append((idx + 1, preprocess_image(raw_png)))
        return images
    finally:
        doc.close()
