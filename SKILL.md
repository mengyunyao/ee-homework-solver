---
name: ee-homework-solver
description: >-
  Solve university EE/STEM homework and engineering exercises (半导体物理学、电子电力技术、通信原理、微机原理、单片机、电子线路、信号与系统等) with grounded textbook extraction, mandatory Python/SymPy symbolic and numerical verification, Typst typesetting, and PyMuPDF visual QA. Use when the user submits homework photos, textbook problem lists, DOCX/PPT problem sets, or asks for step-by-step derivations and formatted PDF solutions.
---

# EE Homework Solver

End-to-end workflow for reading problem statements from photos or course files, verifying every derivation with Python/SymPy, and delivering clean, publication-grade Typst PDFs.

## Bundled Resources

- Build & QA script: [build_homework_pdf.py](./scripts/build_homework_pdf.py)
- Reference extractor: [extract_ref.py](./scripts/extract_ref.py)
- Typst template: [ee_homework_tpl.typ](./resources/ee_homework_tpl.typ)
- Typst math cheatsheet: [typst-math-cheatsheet.md](./references/typst-math-cheatsheet.md)
- Subject verification checklists: [subject-checklists.md](./references/subject-checklists.md)
- Working example: [sample_homework.typ](./examples/sample_homework.typ)

Run scripts with `python -B` (`python3 -B` on macOS/Linux) so Python avoids generating `__pycache__` inside `scripts/`.

## Context & Image Budget Guardrails

Accumulating dozens of full-page PNGs bloats API payloads and triggers upstream `EOF` disconnects on long sessions. Follow these limits strictly:
- **Prefer text before images**: always run `toc` / `search` / `pages` / `office` first (0 images).
- **Browse scanned books via contact sheets**: use `--grid 2x2` JPEGs when locating chapters/problems, and keep total textbook image reads under **8–10 images** per session.
- **Inspect PDFs via compact 2×2 JPEG sheets + incremental re-QA**: use `build_homework_pdf.py` default `grid` JPEG mode (`sheet_XX.jpg`), and after editing page `N`, re-verify **only** page `N`.
- **Large multi-chapter sets**: split into per-chapter `.typ`/`.pdf` files or recommend compacting context (`/compact`) before typesetting if context is already heavy.

## 5-Step Workflow

### Step 1: Read & Ground Inputs

1. **Problem photos / screenshots**: inspect directly with your image-reading tool. Check subscripts, exponents, units, circuit node labels, and boundary conditions carefully; if any digit or symbol is blurred, ask or state the assumption explicitly.
2. **Textbook PDFs & courseware**: use [extract_ref.py](./scripts/extract_ref.py) instead of dumping huge files into context:
   ```bash
   python -B "<skill>/scripts/extract_ref.py" toc "<book.pdf>"
   python -B "<skill>/scripts/extract_ref.py" search "<book.pdf>" "关键词"
   python -B "<skill>/scripts/extract_ref.py" pages "<book.pdf>" 107,112-114
   python -B "<skill>/scripts/extract_ref.py" office "<slides_or_problems.pptx|.ppt|.docx|.doc>"
   ```
   For scanned PDFs without a text layer:
   - First browse TOC/chapter ranges in 2×2 JPEG sheets (`--dpi 110`):
     ```bash
     python -B "<skill>/scripts/extract_ref.py" render "<book.pdf>" 3-10 --grid 2x2 --dpi 110 --out-dir "<scratch>/ref_grid"
     ```
   - Then render **only** the exact 1–3 target problem/table pages individually at `--dpi 140` (default JPEG) to read fine subscripts:
     ```bash
     python -B "<skill>/scripts/extract_ref.py" render "<book.pdf>" 107-108 --dpi 140 --out-dir "<scratch>/ref_pages"
     ```
3. **Edition & scope check**: confirm whether the course uses a specific edition or PPT scope (e.g., 刘恩科 第 8 版 vs 第 7 版 `n_i` values, or teacher-supplied PPT formulas).

### Step 2: Solve & Mandatory Python/SymPy Verification

Consult [subject-checklists.md](./references/subject-checklists.md) for the relevant subject before finalizing numbers.

1. Derive algebraic expressions symbolically first; keep intermediate steps transparent.
2. Run a Python verification script (`sympy`, `scipy.integrate`, `numpy`) checking:
   - Symbolic equivalence and boundary cases
   - Numerical substitution and significant figures
   - Dimensional/unit consistency (e.g., `cm^-3` vs `m^-3`, `dB` vs linear ratio, RMS vs average, CCM vs DCM)
3. When textbook editions or common approximations differ (e.g., `q = 1.602e-19 C` vs `1.6e-19 C`), compute and present both values in `#constants-box` and the solution.

### Step 3: Optional Engineering Figures

When waveforms, Bode plots, spectrum diagrams, or timing charts meaningfully clarify the solution:
- Generate clean vector SVG (preferred) or 300-DPI PNG via Matplotlib following the Chinese-safe font recipe in [subject-checklists.md](./references/subject-checklists.md) (`axes.unicode_minus = False`).
- Save figures in a local `figures/` subfolder next to the `.typ` file and embed with `#image("figures/...", width: 88%)`.

### Step 4: Typeset with Typst

Prefer Typst via [build_homework_pdf.py](./scripts/build_homework_pdf.py) (avoid invoking interactive TeX package installers).

1. Write `<homework_name>.typ` in the user's target course folder importing `#import "ee_homework_tpl.typ": *` (refer to [sample_homework.typ](./examples/sample_homework.typ) and [typst-math-cheatsheet.md](./references/typst-math-cheatsheet.md)).
2. Use template helpers consistently:
   - `#show: ee-doc.with(title: ..., subtitle: ..., course: ..., date: ...)`
   - `#constants-box[...]`, `#problem("第 1 题", title: ...)[...]`, `#solution()[...]`, `#answer-box[...]`, `#note-box[...]`, `#three-line-table(...)`, `#code-block(...)`
3. Use Typst upright strings for units (e.g., `Omega dot.c "cm"`, `"cm"^(-3)`) and `*bold*` for emphasis (already mapped to sans-serif bold CJK fonts in the template).

### Step 5: Compile & Lightweight Visual QA

Run [build_homework_pdf.py](./scripts/build_homework_pdf.py). It stages the `.typ` file, `ee_homework_tpl.typ`, and only referenced relative assets into an isolated temp directory (so cross-drive imports work without copying large textbook PDFs), compiles to PDF, runs full-PDF PyMuPDF checks (`OVERFLOW_WARNING`, `MISSING_GLYPH_WARNING`, `SPARSE_LAST_PAGE_WARNING`), and defaults to compact 2×2 JPEG contact sheets (`sheet_XX.jpg`):

```bash
python -B "<skill>/scripts/build_homework_pdf.py" "<dir>/homework.typ" "<dir>/homework.pdf" --preview-dir "<scratch>/homework_preview"
```

**Lightweight Visual QA & Incremental Re-QA:**
1. Confirm `build_homework_pdf.py` exits `0` with `QA Status: OK (0 warnings)`.
2. Inspect the generated `sheet_XX.jpg` contact sheets (4 pages per image; a 12-page PDF takes only 3 compact JPEGs) to verify bold Chinese headings, margins, page breaks, equations, and figures.
3. Only zoom into a specific page if a QA warning or contact sheet reveals an issue:
   ```bash
   python -B "<skill>/scripts/build_homework_pdf.py" "<dir>/homework.typ" "<dir>/homework.pdf" --preview-dir "<scratch>/homework_zoom" --preview-mode pages --pages 4
   ```
4. **Incremental re-QA rule**: after editing page `N`, re-compile with `--preview-mode pages --pages N` and **ONLY** inspect page `N`—**NEVER** re-read every page of the entire PDF again.
5. Keep preview images and scratch files in a temporary scratch directory—never leave temporary files in the user's homework folder or inside this skill directory.
