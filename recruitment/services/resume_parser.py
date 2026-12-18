
import re
import io
from pathlib import Path

import pymupdf
import pytesseract
from PIL import Image
from docx import Document


# Uncomment and adjust this on Windows if Tesseract
# is not automatically detected.
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


SKILLS = [
    "Python", "Java", "C++", "C", "JavaScript", "Django",
    "Flask", "React", "HTML", "CSS", "SQL", "MySQL",
    "PostgreSQL", "MongoDB", "Git", "Linux", "Docker",
    "AWS", "Azure", "Machine Learning", "Deep Learning",
    "Data Analysis", "Pandas", "NumPy", "TensorFlow",
    "PyTorch", "Communication", "Leadership",
    "Problem Solving", "REST API", "OOP"
]


def extract_pdf_text(file_bytes):
    """Extract normal PDF text, then OCR pages with insufficient text."""
    extracted_pages = []

    with pymupdf.open(stream=file_bytes, filetype="pdf") as pdf:
        for page in pdf:
            text = page.get_text("text").strip()

            # Scanned page or almost no selectable text:
            if len(text) < 40:
                pix = page.get_pixmap(
                    matrix=pymupdf.Matrix(2, 2),
                    alpha=False
                )
                image = Image.open(
                    io.BytesIO(pix.tobytes("png"))
                )
                text = pytesseract.image_to_string(
                    image,
                    config="--psm 3"
                ).strip()

            extracted_pages.append(text)

    return "\n".join(extracted_pages)


def extract_docx_text(file_bytes):
    """Extract paragraphs and table contents from DOCX."""
    document = Document(io.BytesIO(file_bytes))

    parts = [p.text for p in document.paragraphs if p.text.strip()]

    for table in document.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))

    return "\n".join(parts)


def extract_resume_fields(text):
    """Extract commonly used candidate information."""
    email_match = re.search(
        r'[\w.+-]+@[\w-]+\.[\w.-]+',
        text,
        re.IGNORECASE
    )

    phone_match = re.search(
        r'(?<!\d)(?:\+?\d[\d\s().-]{8,16}\d)(?!\d)',
        text
    )

    found_skills = []

    for skill in SKILLS:
        pattern = r'(?<!\w)' + re.escape(skill) + r'(?!\w)'

        if re.search(pattern, text, re.IGNORECASE):
            found_skills.append(skill)

    lines = [line.strip() for line in text.splitlines() if line.strip()]

    # A simple name suggestion, not guaranteed to be correct.
    suggested_name = lines[0][:150] if lines else ""

    return {
        "name": suggested_name,
        "email": email_match.group(0) if email_match else "",
        "phone": phone_match.group(0).strip() if phone_match else "",
        "skills": found_skills,
    }


def parse_resume_file(uploaded_file):
    """Main resume parsing entry point."""
    uploaded_file.seek(0)
    file_bytes = uploaded_file.read()
    uploaded_file.seek(0)

    extension = Path(uploaded_file.name).suffix.lower()

    if extension == ".pdf":
        text = extract_pdf_text(file_bytes)

    elif extension == ".docx":
        text = extract_docx_text(file_bytes)

    else:
        raise ValueError("Unsupported resume format.")

    if not text.strip():
        raise ValueError(
            "No readable text found. Please upload a clearer resume."
        )

    return {
        "text": text,
        **extract_resume_fields(text)
    }
