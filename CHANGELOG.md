# Changelog

## [1.1.0] - 2026-12-01

### Added / Changed
- **Lightweight 2×2 JPEG Contact-Sheet Previews (`scripts/build_homework_pdf.py`)**: Default `--preview-mode grid` (`--format jpg`, `--dpi 115`) stitches up to 4 PDF pages per labeled contact sheet (`sheet_01.jpg`, ...), reducing image count and payload size by ~80%+ while preserving full-PDF PyMuPDF checks (`OVERFLOW_WARNING`, `MISSING_GLYPH_WARNING`, `SPARSE_LAST_PAGE_WARNING`).
- **Incremental Single-Page Re-QA (`--pages`, `--preview-mode pages`)**: Allows zooming into or re-verifying only modified pages without re-reading the entire PDF.
- **Scanned-PDF Grid Browsing (`scripts/extract_ref.py`)**: `render` now defaults to `--format jpg --dpi 130` and supports `--grid WxH` (e.g. `2x2`) to browse scanned textbook chapters with minimal image overhead.
- **Context & Image Budget Guardrails (`SKILL.md`)**: Enforces text-first extraction, contact-sheet browsing, incremental re-QA, and chapter-splitting / context-compacting guidance to prevent large-context API `EOF` disconnects.

## [1.0.0] - 2026-11-23

### Added
- **5-Step EE/STEM Homework Workflow (`SKILL.md`)**: Grounded textbook/courseware extraction, mandatory Python/SymPy verification, optional Matplotlib figures, Typst 0.15 typesetting, and PyMuPDF visual QA.
- **Cross-Platform Typst 0.15 Template (`resources/ee_homework_tpl.typ`)**: Academic palette, CJK bold font fallback fix (`Microsoft YaHei` / `SimHei` / `PingFang SC` / `Noto Sans CJK SC`), `#ee-doc`, `#constants-box`, `#problem`, `#solution`, `#answer-box`, `#note-box`, `#code-block`, and `#three-line-table`.
- **Isolated Staging Compiler & PDF QA (`scripts/build_homework_pdf.py`)**: Cross-drive safe staging of `.typ` sources and referenced assets, plus automated checks for margin overflow, missing glyphs (`\ufffd`), sparse last pages, and PNG preview rendering.
- **Reference Extractor (`scripts/extract_ref.py`)**: PDF TOC (`toc`), keyword search (`search`), targeted page extraction (`pages`), high-DPI page rendering for scanned textbooks (`render`), and structured `.docx`/`.pptx`/`.doc`/`.ppt` extraction (`office`).
- **Progressive Reference Guides (`references/`) & Showcase Example (`examples/sample_homework.typ`)**: Typst vs LaTeX math cheatsheet and subject-specific verification checklists covering Semiconductor Physics, Power Electronics, Communication Principles, Microcomputers/MCU, and Analog/RF Circuits.
