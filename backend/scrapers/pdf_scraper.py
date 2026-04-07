import os
import re
import fitz  # pymupdf
from datetime import datetime

# ── Configuration ─────────────────────────────────────────────────────

PDF_INPUT_PATH = os.path.join(
    os.path.dirname(__file__), "../../knowledge/pdfs"
)

PDF_OUTPUT_PATH = os.path.join(
    os.path.dirname(__file__), "../../knowledge/motorsport/f1"
)

# ── PDF Processing Functions ──────────────────────────────────────────

def extract_text_from_pdf(pdf_path: str) -> list:
    """
    Extract text from PDF page by page.
    Returns a list of dicts with page number and text.
    """
    pages = []
    try:
        doc = fitz.open(pdf_path)
        print(f"  Total pages: {len(doc)}")

        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text("text")
            if text.strip():
                pages.append({
                    "page": page_num + 1,
                    "text": text.strip()
                })

        doc.close()
        return pages

    except Exception as e:
        print(f"  Error reading PDF: {e}")
        return []


def clean_pdf_text(text: str) -> str:
    """
    Clean extracted PDF text.
    Removes headers, footers, page numbers, and formatting artifacts.
    """
    lines = text.split("\n")
    cleaned = []

    for line in lines:
        stripped = line.strip()

        # Skip page numbers (standalone numbers)
        if re.match(r'^\d+$', stripped):
            continue

        # Skip very short lines that are likely headers/footers
        if len(stripped) < 3:
            continue

        # Skip lines that are just dots or dashes (table of contents artifacts)
        if re.match(r'^[.\-_\s]+$', stripped):
            continue

        # Skip FIA confidentiality/document headers
        if any(skip in stripped.lower() for skip in [
            "confidential", "fia formula one", "issued on",
            "© fia", "all rights reserved"
        ]):
            continue

        cleaned.append(stripped)

    return "\n".join(cleaned)


def detect_article_boundaries(pages: list) -> list:
    """
    Detect where articles and chapters begin in the regulation text.
    FIA regulations follow a consistent numbering pattern:
    - Chapters: "CHAPTER ONE", "CHAPTER TWO" etc or numbered
    - Articles: "Article 1", "1.1", "1.1.1" etc
    """
    full_text = "\n".join([p["text"] for p in pages])
    lines = full_text.split("\n")

    sections = []
    current_section = {
        "title": "Introduction",
        "article": "0",
        "content": [],
        "page": 1
    }

    # Patterns that indicate a new article or chapter
    article_pattern = re.compile(
        r'^(Article\s+\d+[\.\d]*|ARTICLE\s+\d+[\.\d]*|\d+\.\s+[A-Z])',
        re.IGNORECASE
    )
    chapter_pattern = re.compile(
        r'^(CHAPTER\s+\w+|Chapter\s+\d+)',
        re.IGNORECASE
    )

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        is_article = article_pattern.match(stripped)
        is_chapter = chapter_pattern.match(stripped)

        if is_article or is_chapter:
            # Save current section if it has content
            if current_section["content"]:
                sections.append({
                    "title": current_section["title"],
                    "article": current_section["article"],
                    "content": "\n".join(current_section["content"]).strip()
                })

            # Start new section
            current_section = {
                "title": stripped,
                "article": stripped,
                "content": [stripped]
            }
        else:
            current_section["content"].append(stripped)

    # Add the last section
    if current_section["content"]:
        sections.append({
            "title": current_section["title"],
            "article": current_section["article"],
            "content": "\n".join(current_section["content"]).strip()
        })

    return sections


def format_regulation_document(
    section: dict,
    source_name: str,
    regulation_type: str,
    year: str
) -> str:
    """
    Format a regulation section as a structured knowledge document.
    """
    document = f"""TOPIC: F1 {regulation_type} Regulations {year} — {section['title']}
PHASE: 5 - Motorsport
SUBTOPIC: Formula 1 Regulations
SOURCE: FIA Official Regulations
YEAR: {year}
REGULATION_TYPE: {regulation_type}
ARTICLE: {section['article']}
SCRAPED: {datetime.now().isoformat()}

---

{section['content']}
"""
    return document


def save_regulation_documents(
    sections: list,
    output_path: str,
    source_name: str,
    regulation_type: str,
    year: str
) -> int:
    """
    Save each regulation section as a separate knowledge document.
    Returns number of documents saved.
    """
    os.makedirs(output_path, exist_ok=True)
    saved = 0

    # Create a subfolder for this specific regulation
    reg_folder = os.path.join(
        output_path,
        f"f1_{regulation_type.lower()}_{year}"
    )
    os.makedirs(reg_folder, exist_ok=True)

    for i, section in enumerate(sections):
        # Skip sections with very little content
        if len(section["content"]) < 100:
            continue

        # Create clean filename from article reference
        clean_title = re.sub(r'[^\w\s-]', '', section['title'].lower())
        clean_title = re.sub(r'\s+', '_', clean_title)[:60]
        filename = f"article_{i:03d}_{clean_title}.txt"

        document = format_regulation_document(
            section, source_name, regulation_type, year
        )

        filepath = os.path.join(reg_folder, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(document)

        saved += 1

    return saved


def process_regulation_pdf(
    pdf_filename: str,
    regulation_type: str,
    year: str
):
    """
    Full pipeline for a single regulation PDF.
    Extract → Clean → Detect articles → Save documents
    """
    pdf_path = os.path.join(PDF_INPUT_PATH, pdf_filename)

    if not os.path.exists(pdf_path):
        print(f"  ✗ PDF not found: {pdf_path}")
        return 0

    print(f"\nProcessing: {pdf_filename}")
    print(f"  Type: {regulation_type} Regulations {year}")

    # Step 1 — Extract text
    print(f"  Extracting text...")
    pages = extract_text_from_pdf(pdf_path)
    if not pages:
        print(f"  ✗ No text extracted")
        return 0
    print(f"  ✓ Extracted {len(pages)} pages")

    # Step 2 — Clean text
    print(f"  Cleaning text...")
    for page in pages:
        page["text"] = clean_pdf_text(page["text"])

    # Step 3 — Detect article boundaries
    print(f"  Detecting article boundaries...")
    sections = detect_article_boundaries(pages)
    print(f"  ✓ Found {len(sections)} sections/articles")

    # Step 4 — Save as knowledge documents
    print(f"  Saving regulation documents...")
    saved = save_regulation_documents(
        sections,
        PDF_OUTPUT_PATH,
        pdf_filename,
        regulation_type,
        year
    )
    print(f"  ✓ Saved {saved} regulation documents")

    return saved


def process_all_f1_regulations():
    """
    Process all F1 regulation PDFs in the pdfs folder.
    """
    print("=== MOTORHEAD PDF Regulation Parser ===")
    print("F1 2026 Regulations\n")

    pdfs = [
        {
            "filename": "f1_technical_regulations_2026.pdf",
            "type": "Technical",
            "year": "2026"
        },
        {
            "filename": "f1_sporting_regulations_2026.pdf",
            "type": "Sporting",
            "year": "2026"
        },
    ]

    total_saved = 0

    for pdf in pdfs:
        saved = process_regulation_pdf(
            pdf["filename"],
            pdf["type"],
            pdf["year"]
        )
        total_saved += saved

    print(f"\n=== PDF Processing Complete ===")
    print(f"Total regulation documents created: {total_saved}")
    print(f"Output: {PDF_OUTPUT_PATH}")
    print(f"\nNext step: run embedder.py to index the regulations")
    print(f"Command: cd backend && python3 embedder.py")


# ── Run ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    process_all_f1_regulations()