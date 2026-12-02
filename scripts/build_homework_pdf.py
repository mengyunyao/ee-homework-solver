#!/usr/bin/env python3
"""Compile a Typst homework document in an isolated staging root and run PyMuPDF QA."""

from __future__ import annotations

import argparse
import math
import re
import shutil
import sys
import tempfile
from pathlib import Path

import pymupdf
import typst

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


# Match Typst asset/import calls: image("..."), import "...", include "...", read("...")
_ASSET_PATTERNS = [
    re.compile(r'\bimage\(\s*"([^"\r\n]+)"'),
    re.compile(r'\bread\(\s*"([^"\r\n]+)"'),
    re.compile(r'\b(?:import|include)\s+"([^"\r\n]+)"'),
]


def parse_page_spec(spec: str, max_pages: int) -> list[int]:
    """Parse 1-based page specification like '2' or '3-5,8' into ordered unique page numbers."""
    pages: list[int] = []
    seen: set[int] = set()

    for token in spec.split(","):
        part = token.strip()
        if not part:
            continue
        if "-" in part:
            bounds = part.split("-", 1)
            if len(bounds) != 2 or not bounds[0].strip().isdigit() or not bounds[1].strip().isdigit():
                raise ValueError(f"Invalid page range: '{part}'")
            start, end = int(bounds[0].strip()), int(bounds[1].strip())
            if start > end:
                raise ValueError(f"Reversed page range: '{part}'")
            for p in range(start, end + 1):
                if not (1 <= p <= max_pages):
                    raise ValueError(f"Page {p} out of bounds (1..{max_pages})")
                if p not in seen:
                    seen.add(p)
                    pages.append(p)
        else:
            if not part.isdigit():
                raise ValueError(f"Invalid page number: '{part}'")
            p = int(part)
            if not (1 <= p <= max_pages):
                raise ValueError(f"Page {p} out of bounds (1..{max_pages})")
            if p not in seen:
                seen.add(p)
                pages.append(p)

    if not pages:
        raise ValueError("No valid pages specified.")
    return pages


def _collect_relative_assets(typ_file: Path, base_dir: Path, visited: set[Path]) -> list[Path]:
    """Recursively find referenced relative assets inside base_dir without copying unrelated files."""
    resolved = typ_file.resolve()
    if resolved in visited or not resolved.is_file():
        return []
    visited.add(resolved)

    text = resolved.read_text(encoding="utf-8", errors="replace")
    assets: list[Path] = []

    for pat in _ASSET_PATTERNS:
        for match in pat.finditer(text):
            raw_ref = match.group(1).strip()
            if not raw_ref or raw_ref.startswith("@"):
                continue
            if re.match(r"^[a-zA-Z]+://", raw_ref):
                continue
            if Path(raw_ref).name == "ee_homework_tpl.typ" and raw_ref in (
                "ee_homework_tpl.typ",
                "./ee_homework_tpl.typ",
            ):
                continue

            ref_path = Path(raw_ref)
            if ref_path.is_absolute():
                continue

            candidate = (typ_file.parent / ref_path).resolve()
            try:
                candidate.relative_to(base_dir.resolve())
            except ValueError:
                continue

            if candidate.is_file():
                assets.append(candidate)
                if candidate.suffix.lower() == ".typ":
                    assets.extend(_collect_relative_assets(candidate, base_dir, visited))

    unique: list[Path] = []
    seen: set[Path] = set()
    for p in assets:
        if p not in seen:
            seen.add(p)
            unique.append(p)
    return unique


def _stage_and_compile(input_typ: Path, output_pdf: Path, skill_dir: Path) -> None:
    """Copy .typ, template, and referenced assets into a temporary root and compile."""
    src_dir = input_typ.parent.resolve()
    local_tpl = src_dir / "ee_homework_tpl.typ"
    default_tpl = skill_dir / "resources" / "ee_homework_tpl.typ"
    tpl_path = local_tpl if local_tpl.is_file() else default_tpl
    if not tpl_path.is_file():
        raise FileNotFoundError(f"Template not found: {tpl_path}")

    with tempfile.TemporaryDirectory(prefix="ee_typst_") as tmp_root:
        stage_dir = Path(tmp_root)
        staged_typ = stage_dir / input_typ.name
        shutil.copy2(input_typ, staged_typ)
        shutil.copy2(tpl_path, stage_dir / "ee_homework_tpl.typ")

        assets = _collect_relative_assets(input_typ, src_dir, set())
        for asset in assets:
            rel = asset.resolve().relative_to(src_dir)
            dest = stage_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(asset, dest)

        output_pdf.parent.mkdir(parents=True, exist_ok=True)
        typst.compile(str(staged_typ), output=str(output_pdf), root=str(stage_dir))


def _load_label_font(size: int = 15):
    from PIL import ImageFont

    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _save_pixmap_page(pix: pymupdf.Pixmap, out_path: Path, fmt: str) -> None:
    if fmt == "jpg":
        pix.save(str(out_path), jpg_quality=82)
    else:
        pix.save(str(out_path))


def _build_contact_sheet(
    items: list[tuple[int, "Image.Image"]],
    out_path: Path,
    fmt: str,
) -> None:
    from PIL import Image, ImageDraw

    n = len(items)
    cols = 1 if n == 1 else 2
    rows = math.ceil(n / cols)

    gutter = 16
    header_h = 24
    tile_w = max(im.width for _, im in items)
    tile_h = max(im.height for _, im in items)

    canvas_w = gutter + cols * (tile_w + gutter)
    canvas_h = gutter + rows * (header_h + tile_h + gutter)

    canvas = Image.new("RGB", (canvas_w, canvas_h), "#E2E8F0")
    draw = ImageDraw.Draw(canvas)
    font = _load_label_font(15)

    for idx, (page_num, im) in enumerate(items):
        r, c = divmod(idx, cols)
        x0 = gutter + c * (tile_w + gutter)
        y0 = gutter + r * (header_h + tile_h + gutter)

        draw.text((x0 + 2, y0 + 4), f"Page {page_num}", fill="#1E3A5F", font=font)

        tile_y = y0 + header_h
        if im.mode != "RGB":
            im = im.convert("RGB")
        canvas.paste(im, (x0, tile_y))
        draw.rectangle(
            [x0, tile_y, x0 + im.width - 1, tile_y + im.height - 1],
            outline="#94A3B8",
            width=1,
        )

    if fmt == "jpg":
        canvas.save(str(out_path), format="JPEG", quality=82, optimize=True)
    else:
        canvas.save(str(out_path), format="PNG", optimize=True)


def _render_previews(
    doc: pymupdf.Document,
    preview_dir: Path,
    preview_mode: str,
    page_spec: str | None,
    fmt: str,
    dpi: int,
) -> tuple[list[Path], str | None]:
    preview_dir.mkdir(parents=True, exist_ok=True)
    selected = parse_page_spec(page_spec, len(doc)) if page_spec else list(range(1, len(doc) + 1))
    ext = "jpg" if fmt == "jpg" else "png"
    preview_paths: list[Path] = []
    note: str | None = None

    if preview_mode == "grid":
        try:
            from PIL import Image
        except ImportError:
            note = "Pillow not installed; falling back to individual page previews."
            preview_mode = "pages"

    if preview_mode == "pages":
        for p in selected:
            pix = doc[p - 1].get_pixmap(dpi=dpi, alpha=False)
            out_path = (preview_dir / f"page_{p:02d}.{ext}").resolve()
            _save_pixmap_page(pix, out_path, fmt)
            preview_paths.append(out_path)
        return preview_paths, note

    from PIL import Image

    batch_size = 4
    for sheet_idx, start in enumerate(range(0, len(selected), batch_size), start=1):
        chunk_pages = selected[start : start + batch_size]
        items: list[tuple[int, Image.Image]] = []
        for p in chunk_pages:
            pix = doc[p - 1].get_pixmap(dpi=dpi, alpha=False)
            im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            items.append((p, im))

        out_path = (preview_dir / f"sheet_{sheet_idx:02d}.{ext}").resolve()
        _build_contact_sheet(items, out_path, fmt)
        preview_paths.append(out_path)

    return preview_paths, note


def _run_qa(
    output_pdf: Path,
    preview_dir: Path | None,
    preview_mode: str,
    page_spec: str | None,
    fmt: str,
    dpi: int,
) -> tuple[int, float, list[str], list[Path], str | None]:
    """Inspect full compiled PDF for overflow, missing glyphs, sparse last page, and render previews."""
    warnings: list[str] = []
    preview_paths: list[Path] = []
    note: str | None = None
    margin_guard = 8.0  # pt

    doc = pymupdf.open(str(output_pdf))
    try:
        total_pages = len(doc)
        size_kb = output_pdf.stat().st_size / 1024.0

        for idx, page in enumerate(doc, start=1):
            rect = page.rect
            w, h = rect.width, rect.height

            for blk in page.get_text("blocks"):
                x0, y0, x1, y1, btext, _bno, btype = blk
                if btype == 0 and not btext.strip():
                    continue
                if x0 < margin_guard or x1 > w - margin_guard or y0 < margin_guard or y1 > h - margin_guard:
                    kind = "text" if btype == 0 else "block"
                    warnings.append(
                        f"OVERFLOW_WARNING: page {idx} {kind} bbox=({x0:.1f},{y0:.1f},{x1:.1f},{y1:.1f}) "
                        f"outside safe bounds ({margin_guard:.0f}..{w - margin_guard:.1f}, {margin_guard:.0f}..{h - margin_guard:.1f})"
                    )

            for img in page.get_image_info(xrefs=True):
                x0, y0, x1, y1 = img["bbox"]
                if x0 < margin_guard or x1 > w - margin_guard or y0 < margin_guard or y1 > h - margin_guard:
                    warnings.append(
                        f"OVERFLOW_WARNING: page {idx} image bbox=({x0:.1f},{y0:.1f},{x1:.1f},{y1:.1f}) "
                        f"outside safe bounds"
                    )

            full_text = page.get_text("text")
            if "\ufffd" in full_text:
                count = full_text.count("\ufffd")
                warnings.append(
                    f"MISSING_GLYPH_WARNING: page {idx} contains {count} replacement character(s) (\\ufffd)"
                )

            if idx == total_pages and total_pages > 1:
                body_clip = pymupdf.Rect(0, 0.08 * h, w, 0.90 * h)
                body_text = page.get_text("text", clip=body_clip)
                non_ws_len = len(re.sub(r"\s+", "", body_text))
                if non_ws_len < 60 and len(page.get_images()) == 0:
                    warnings.append(
                        f"SPARSE_LAST_PAGE_WARNING: page {idx} has only {non_ws_len} non-whitespace body chars and 0 images"
                    )

        if preview_dir is not None:
            preview_paths, note = _render_previews(doc, preview_dir, preview_mode, page_spec, fmt, dpi)
    finally:
        doc.close()

    return total_pages, size_kb, warnings, preview_paths, note


def main() -> int:
    parser = argparse.ArgumentParser(description="Compile Typst homework to PDF and run QA checks.")
    parser.add_argument("input_typ", type=Path, help="Input .typ file path")
    parser.add_argument("output_pdf", type=Path, nargs="?", help="Output .pdf path (defaults to input stem .pdf)")
    parser.add_argument("--preview-dir", type=Path, default=None, help="Directory to render visual QA previews")
    parser.add_argument(
        "--preview-mode",
        choices=("grid", "pages"),
        default="grid",
        help="Preview layout: 'grid' (2x2 contact sheets, default) or 'pages' (individual pages)",
    )
    parser.add_argument("--pages", type=str, default=None, help="1-based page spec for previews, e.g. '2' or '3-5,8'")
    parser.add_argument("--format", choices=("jpg", "png"), default="jpg", help="Preview image format (default: jpg)")
    parser.add_argument(
        "--dpi",
        type=int,
        default=None,
        help="Preview rendering DPI (default: 115 for grid mode, 140 for pages mode)",
    )
    args = parser.parse_args()

    input_typ = args.input_typ.resolve()
    if not input_typ.is_file():
        print(f"ERROR: Input file not found: {input_typ}", file=sys.stderr)
        return 1

    output_pdf = (args.output_pdf if args.output_pdf is not None else input_typ.with_suffix(".pdf")).resolve()
    skill_dir = Path(__file__).resolve().parent.parent
    dpi = args.dpi if args.dpi is not None else (115 if args.preview_mode == "grid" else 140)

    try:
        _stage_and_compile(input_typ, output_pdf, skill_dir)
    except Exception as exc:
        print(f"TYPST_COMPILE_ERROR:\n{exc}", file=sys.stderr)
        return 1

    try:
        total_pages, size_kb, warnings, preview_paths, note = _run_qa(
            output_pdf,
            args.preview_dir,
            args.preview_mode,
            args.pages,
            args.format,
            dpi,
        )
    except Exception as exc:
        print(f"QA_ERROR:\n{exc}", file=sys.stderr)
        return 1

    print(f"PDF: {output_pdf}")
    print(f"Pages: {total_pages} | Size: {size_kb:.1f} KB")
    if preview_paths:
        total_preview_kb = sum(p.stat().st_size for p in preview_paths) / 1024.0
        print(f"Previews ({len(preview_paths)} file(s), {total_preview_kb:.1f} KB total, mode={args.preview_mode}, dpi={dpi}):")
        for p in preview_paths:
            print(f"  {p}")
    if note:
        print(f"Note: {note}")

    if warnings:
        print("QA Status: WARNINGS")
        for w in warnings:
            print(f"  - {w}")
    else:
        print("QA Status: OK (0 warnings)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
