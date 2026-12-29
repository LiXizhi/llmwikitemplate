"""
docs_to_md.py — Convert office documents to AI-searchable Markdown files.

Recursively scans folders for .docx, .pptx, .xlsx, .xls, .csv, .txt files,
extracts text content, and writes Markdown files to _docs/ with YAML front matter.
Uses file modification time to skip unchanged files.

Usage:
  python docs_to_md.py [options] <folder1> [folder2] ...

Options:
  --output DIR     Output directory (default: WPS_DRIVE/_docs)
  --force          Regenerate all files regardless of mtime
  --clean          Remove orphaned .md files whose source no longer exists
  --dry-run        Show what would be done without writing
  --max-rows N     Max spreadsheet rows to extract (default: 200)
"""

import sys
import os
import re
import csv
import json
import fnmatch
import argparse
from datetime import datetime, timezone
from pathlib import Path

# ── Configuration ─────────────────────────────────────────────────────────────

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WPS_DRIVE = os.environ.get(
    "WPS_DRIVE",
    os.path.abspath(os.path.join(_SCRIPT_DIR, "..", "..", "..")),
)
DEFAULT_OUTPUT = os.path.join(WPS_DRIVE, "_docs")

SUPPORTED_EXTENSIONS = {".docx", ".pptx", ".xlsx", ".xls", ".csv", ".txt"}

# Max rows to include from spreadsheets
MAX_ROWS = 200

# Filename patterns to skip (glob-style)
SKIP_PATTERNS = ["~$*", ".~*", "desktop.ini", "Thumbs.db", "*.wpsonline"]

# Folders to skip entirely
SKIP_FOLDERS = {"__pycache__", ".git", ".venv", "node_modules", "_docs", ".github"}


# ── File Extractors ──────────────────────────────────────────────────────────

def extract_docx(path: str) -> str:
    """Extract text from a .docx file."""
    from docx import Document
    doc = Document(path)
    lines = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            # Preserve heading structure
            if para.style and para.style.name.startswith("Heading"):
                level = 1
                try:
                    level = int(para.style.name.replace("Heading", "").strip())
                except ValueError:
                    level = 1
                lines.append(f"{'#' * (level + 1)} {text}")
            else:
                lines.append(text)
    # Extract tables
    for i, table in enumerate(doc.tables):
        lines.append("")
        lines.append(f"**Table {i + 1}:**")
        lines.append("")
        for row_idx, row in enumerate(table.rows):
            cells = [cell.text.replace("\n", " ").strip() for cell in row.cells]
            lines.append("| " + " | ".join(cells) + " |")
            if row_idx == 0:
                lines.append("| " + " | ".join(["---"] * len(cells)) + " |")
    return "\n".join(lines)


def extract_pptx(path: str) -> str:
    """Extract text from a .pptx file, slide by slide."""
    from pptx import Presentation
    prs = Presentation(path)
    lines = []
    for i, slide in enumerate(prs.slides, 1):
        lines.append(f"## Slide {i}")
        lines.append("")
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    text = para.text.strip()
                    if text:
                        lines.append(text)
            if shape.has_table:
                lines.append("")
                for row_idx, row in enumerate(shape.table.rows):
                    cells = [cell.text.replace("\n", " ").strip() for cell in row.cells]
                    lines.append("| " + " | ".join(cells) + " |")
                    if row_idx == 0:
                        lines.append("| " + " | ".join(["---"] * len(cells)) + " |")
                lines.append("")
        lines.append("")
    return "\n".join(lines)


def extract_xlsx(path: str, max_rows: int = MAX_ROWS) -> str:
    """Extract text from a .xlsx file."""
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    lines = []
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        lines.append(f"## Sheet: {sheet_name}")
        lines.append("")
        row_count = 0
        header_done = False
        for row in ws.iter_rows(values_only=True):
            cells = [str(v) if v is not None else "" for v in row]
            # Skip completely empty rows
            if not any(c.strip() for c in cells):
                continue
            lines.append("| " + " | ".join(cells) + " |")
            if not header_done:
                lines.append("| " + " | ".join(["---"] * len(cells)) + " |")
                header_done = True
            row_count += 1
            if row_count >= max_rows:
                lines.append(f"\n*... (truncated, showing first {max_rows} rows)*")
                break
        lines.append("")
    wb.close()
    return "\n".join(lines)


def extract_xls(path: str, max_rows: int = MAX_ROWS) -> str:
    """Extract text from an .xls file using xlrd."""
    try:
        import xlrd
    except ImportError:
        return (
            "*Cannot read .xls file: `xlrd` is not installed.*\n\n"
            "Install with: `.venv/Scripts/python.exe -m pip install xlrd`"
        )
    wb = xlrd.open_workbook(path)
    lines = []
    for sheet_name in wb.sheet_names():
        ws = wb.sheet_by_name(sheet_name)
        lines.append(f"## Sheet: {sheet_name}")
        lines.append("")
        row_count = 0
        header_done = False
        for r in range(ws.nrows):
            cells = [str(ws.cell_value(r, c)) for c in range(ws.ncols)]
            if not any(v.strip() for v in cells):
                continue
            lines.append("| " + " | ".join(cells) + " |")
            if not header_done:
                lines.append("| " + " | ".join(["---"] * len(cells)) + " |")
                header_done = True
            row_count += 1
            if row_count >= max_rows:
                lines.append(f"\n*... (truncated, showing first {max_rows} rows)*")
                break
        lines.append("")
    return "\n".join(lines)


def extract_csv_file(path: str, max_rows: int = MAX_ROWS) -> str:
    """Extract text from a .csv file."""
    # Try different encodings
    for enc in ("utf-8", "utf-8-sig", "gbk", "gb2312", "latin-1"):
        try:
            with open(path, "r", encoding=enc, newline="") as f:
                reader = csv.reader(f)
                rows = []
                for i, row in enumerate(reader):
                    if i >= max_rows:
                        break
                    rows.append(row)
            break
        except (UnicodeDecodeError, UnicodeError):
            continue
    else:
        return "*Could not decode CSV file with any known encoding.*"

    if not rows:
        return "*Empty CSV file.*"

    lines = []
    for i, row in enumerate(rows):
        cells = [c.replace("|", "\\|").strip() for c in row]
        lines.append("| " + " | ".join(cells) + " |")
        if i == 0:
            lines.append("| " + " | ".join(["---"] * len(cells)) + " |")
    if len(rows) >= max_rows:
        lines.append(f"\n*... (truncated, showing first {max_rows} rows)*")
    return "\n".join(lines)


def extract_txt(path: str) -> str:
    """Extract text from a .txt file."""
    for enc in ("utf-8", "utf-8-sig", "gbk", "gb2312", "latin-1"):
        try:
            with open(path, "r", encoding=enc) as f:
                return f.read()
        except (UnicodeDecodeError, UnicodeError):
            continue
    return "*Could not decode text file with any known encoding.*"


EXTRACTORS = {
    ".docx": extract_docx,
    ".pptx": extract_pptx,
    ".xlsx": extract_xlsx,
    ".xls": extract_xls,
    ".csv": extract_csv_file,
    ".txt": extract_txt,
}


# ── Utilities ────────────────────────────────────────────────────────────────

def should_skip_file(filename: str) -> bool:
    """Check if a file should be skipped based on patterns."""
    for pattern in SKIP_PATTERNS:
        if fnmatch.fnmatch(filename, pattern):
            return True
    return False


def should_skip_folder(folder_name: str) -> bool:
    """Check if a folder should be skipped."""
    return folder_name in SKIP_FOLDERS


def format_size(size_bytes: int) -> str:
    """Human-readable file size."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    else:
        return f"{size_bytes / (1024 * 1024):.1f} MB"


def get_mtime_iso(path: str) -> str:
    """Get file modification time as ISO string."""
    mtime = os.path.getmtime(path)
    return datetime.fromtimestamp(mtime).strftime("%Y-%m-%dT%H:%M:%S")


def read_existing_mtime(md_path: str) -> str | None:
    """Read the 'modified' field from an existing markdown file's front matter."""
    if not os.path.exists(md_path):
        return None
    try:
        with open(md_path, "r", encoding="utf-8") as f:
            content = f.read(2000)  # Front matter is always near the top
        # Parse YAML front matter
        match = re.search(r'^---\s*\n(.*?)\n---', content, re.DOTALL)
        if match:
            fm = match.group(1)
            m = re.search(r'^modified:\s*["\']?(.+?)["\']?\s*$', fm, re.MULTILINE)
            if m:
                return m.group(1).strip()
    except Exception:
        pass
    return None


def compute_relative_path(source_abs: str, wps_drive: str) -> str:
    """Compute relative path from WPS drive root."""
    source_abs = os.path.normpath(source_abs)
    wps_root = os.path.normpath(wps_drive)
    try:
        return os.path.relpath(source_abs, wps_root).replace("\\", "/")
    except ValueError:
        # Different drives
        return os.path.basename(source_abs)


def generate_markdown(source_abs: str, rel_path: str, max_rows: int = MAX_ROWS) -> str:
    """Generate the complete markdown content for a source file."""
    filename = os.path.basename(source_abs)
    ext = os.path.splitext(filename)[1].lower()
    size = os.path.getsize(source_abs)
    mtime = get_mtime_iso(source_abs)
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

    # Extract content
    extractor = EXTRACTORS.get(ext)
    if not extractor:
        content = f"*Unsupported file type: {ext}*"
    else:
        try:
            if ext in (".xlsx", ".xls", ".csv"):
                content = extractor(source_abs, max_rows)
            else:
                content = extractor(source_abs)
        except Exception as e:
            content = f"*Error extracting content: {type(e).__name__}: {e}*"

    # Build front matter
    front_matter = (
        f"---\n"
        f'source: "{rel_path}"\n'
        f'source_abs: "{source_abs.replace(chr(92), "/")}"\n'
        f"type: {ext.lstrip('.')}\n"
        f"size_bytes: {size}\n"
        f'modified: "{mtime}"\n'
        f'indexed: "{now}"\n'
        f"---\n"
    )

    # Build body
    body = (
        f"\n# {filename}\n\n"
        f"> Source: `{rel_path}` | Size: {format_size(size)} | Modified: {mtime[:10]}\n\n"
        f"{content}\n"
    )

    return front_matter + body


# ── Main Logic ───────────────────────────────────────────────────────────────

def scan_folder(folder: str, wps_drive: str, filter_pattern: str | None = None) -> list[dict]:
    """Recursively scan a folder for supported files, returning file info dicts."""
    files = []
    folder = os.path.normpath(folder)
    compiled_filter = re.compile(filter_pattern, re.IGNORECASE) if filter_pattern else None
    for root, dirs, filenames in os.walk(folder):
        # Filter out skip folders (modifying dirs in-place to prevent recursion)
        dirs[:] = [d for d in dirs if not should_skip_folder(d)]
        for fname in filenames:
            if should_skip_file(fname):
                continue
            ext = os.path.splitext(fname)[1].lower()
            if ext not in SUPPORTED_EXTENSIONS:
                continue
            if compiled_filter and not compiled_filter.search(fname):
                continue
            abs_path = os.path.join(root, fname)
            rel_path = compute_relative_path(abs_path, wps_drive)
            files.append({
                "abs_path": abs_path,
                "rel_path": rel_path,
                "filename": fname,
                "ext": ext,
            })
    return files


def process_files(
    folders: list[str],
    output_dir: str,
    wps_drive: str = WPS_DRIVE,
    force: bool = False,
    clean: bool = False,
    dry_run: bool = False,
    max_rows: int = MAX_ROWS,
    filter_pattern: str | None = None,
):
    """Main processing: scan folders, generate markdown, write to output."""
    # Collect all source files
    all_files = []
    for folder in folders:
        folder = os.path.normpath(folder)
        if not os.path.isdir(folder):
            print(f"WARNING: Folder not found, skipping: {folder}")
            continue
        found = scan_folder(folder, wps_drive, filter_pattern=filter_pattern)
        all_files.extend(found)
        print(f"Scanned {folder}: {len(found)} supported files found")

    print(f"\nTotal files to process: {len(all_files)}")

    stats = {"generated": 0, "skipped": 0, "errors": 0, "cleaned": 0}

    # Process each file
    for i, finfo in enumerate(all_files, 1):
        source_abs = finfo["abs_path"]
        rel_path = finfo["rel_path"]
        md_rel = rel_path + ".md"
        md_abs = os.path.join(output_dir, md_rel)

        # Check modification time
        if not force:
            try:
                source_mtime = get_mtime_iso(source_abs)
            except (FileNotFoundError, OSError):
                # File no longer accessible (e.g., WPS cloud-only, not downloaded)
                stats["skipped"] += 1
                continue
            existing_mtime = read_existing_mtime(md_abs)
            if existing_mtime and existing_mtime == source_mtime:
                stats["skipped"] += 1
                continue

        # Progress feedback for large batches
        if i % 50 == 0 or i == 1:
            print(f"  [{i}/{len(all_files)}] Processing: {rel_path}")

        if dry_run:
            print(f"  [DRY RUN] Would generate: {md_rel}")
            stats["generated"] += 1
            continue

        # Generate markdown
        try:
            md_content = generate_markdown(source_abs, rel_path, max_rows)
        except Exception as e:
            print(f"  ERROR processing {rel_path}: {e}")
            stats["errors"] += 1
            continue

        # Write output
        os.makedirs(os.path.dirname(md_abs), exist_ok=True)
        try:
            with open(md_abs, "w", encoding="utf-8") as f:
                f.write(md_content)
            stats["generated"] += 1
        except Exception as e:
            print(f"  ERROR writing {md_abs}: {e}")
            stats["errors"] += 1

    # Clean orphaned .md files
    if clean and not dry_run:
        source_set = {f["rel_path"] + ".md" for f in all_files}
        for root, dirs, filenames in os.walk(output_dir):
            # Skip the index file
            for fname in filenames:
                if fname == "_index.md":
                    continue
                if not fname.endswith(".md"):
                    continue
                md_abs_path = os.path.join(root, fname)
                md_rel_path = os.path.relpath(md_abs_path, output_dir).replace("\\", "/")
                if md_rel_path not in source_set:
                    print(f"  Cleaning orphan: {md_rel_path}")
                    os.remove(md_abs_path)
                    stats["cleaned"] += 1
        # Remove empty directories
        for root, dirs, filenames in os.walk(output_dir, topdown=False):
            if root == output_dir:
                continue
            if not os.listdir(root):
                os.rmdir(root)

    # Generate index
    if not dry_run and stats["generated"] > 0:
        generate_index(output_dir, wps_drive)

    # Print summary
    print(f"\n{'='*60}")
    print(f"  Generated: {stats['generated']}")
    print(f"  Skipped (unchanged): {stats['skipped']}")
    print(f"  Errors: {stats['errors']}")
    if clean:
        print(f"  Cleaned orphans: {stats['cleaned']}")
    print(f"{'='*60}")

    return stats


def generate_index(output_dir: str, wps_drive: str = WPS_DRIVE):
    """Generate a master _index.md listing all indexed files."""
    index_path = os.path.join(output_dir, "_index.md")
    entries = []

    for root, dirs, filenames in os.walk(output_dir):
        for fname in sorted(filenames):
            if fname == "_index.md" or not fname.endswith(".md"):
                continue
            md_path = os.path.join(root, fname)
            rel_md = os.path.relpath(md_path, output_dir).replace("\\", "/")

            # Read front matter for metadata
            source = rel_md[:-3]  # Remove .md suffix to get original rel path
            file_type = ""
            modified = ""
            size = ""
            try:
                with open(md_path, "r", encoding="utf-8") as f:
                    content = f.read(1500)
                match = re.search(r'^---\s*\n(.*?)\n---', content, re.DOTALL)
                if match:
                    fm = match.group(1)
                    m = re.search(r'^type:\s*(.+)$', fm, re.MULTILINE)
                    if m:
                        file_type = m.group(1).strip()
                    m = re.search(r'^modified:\s*["\']?(.+?)["\']?$', fm, re.MULTILINE)
                    if m:
                        modified = m.group(1).strip()[:10]
                    m = re.search(r'^size_bytes:\s*(\d+)', fm, re.MULTILINE)
                    if m:
                        size = format_size(int(m.group(1)))
            except Exception:
                pass

            entries.append({
                "source": source,
                "md_link": rel_md,
                "type": file_type,
                "modified": modified,
                "size": size,
            })

    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    lines = [
        "---",
        f'generated: "{now}"',
        f"total_files: {len(entries)}",
        "---",
        "",
        "# Document Index",
        "",
        f"> {len(entries)} documents indexed | Generated: {now[:10]}",
        "",
        "| Source File | Type | Size | Modified |",
        "| --- | --- | --- | --- |",
    ]

    for e in sorted(entries, key=lambda x: x["source"]):
        link = f"[{e['source']}]({e['md_link']})"
        lines.append(f"| {link} | {e['type']} | {e['size']} | {e['modified']} |")

    with open(index_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"Index generated: {index_path} ({len(entries)} entries)")


# ── CLI ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Convert office documents to AI-searchable Markdown files."
    )
    parser.add_argument(
        "folders",
        nargs="+",
        help="One or more source folders to scan",
    )
    parser.add_argument(
        "--output",
        default=DEFAULT_OUTPUT,
        help=f"Output directory (default: {DEFAULT_OUTPUT})",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Regenerate all files regardless of modification time",
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="Remove orphaned .md files whose source no longer exists",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without writing files",
    )
    parser.add_argument(
        "--max-rows",
        type=int,
        default=MAX_ROWS,
        help=f"Max spreadsheet rows to include (default: {MAX_ROWS})",
    )
    parser.add_argument(
        "--filter",
        dest="filter_pattern",
        default=None,
        help="Regex pattern to filter filenames (applied to basename only, case-insensitive)",
    )

    args = parser.parse_args()

    print(f"Docs-to-Markdown Indexer")
    print(f"Output: {args.output}")
    print(f"Force: {args.force}")
    print(f"Clean: {args.clean}")
    print(f"Dry run: {args.dry_run}")
    print(f"Max rows: {args.max_rows}")
    if args.filter_pattern:
        print(f"Filter: {args.filter_pattern}")
    print()

    process_files(
        folders=args.folders,
        output_dir=args.output,
        force=args.force,
        clean=args.clean,
        dry_run=args.dry_run,
        max_rows=args.max_rows,
        filter_pattern=args.filter_pattern,
    )


if __name__ == "__main__":
    main()
