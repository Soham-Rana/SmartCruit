
import io
from pathlib import Path

import pymupdf
from docx import Document

from recruitment.services.resume_parser import parse_resume_file


TEST_DIR = Path("resume_parser_tests")
TEST_DIR.mkdir(exist_ok=True)

SAMPLE_TEXT = """
Aarav Sharma
Email: aarav.sharma@example.com
Phone: +91 9876543210

EDUCATION
B.Tech Computer Science

SKILLS
Python, C++, Django, SQL, Linux, Git

PROJECTS
Developed a recruitment management system using Django.
"""


def create_normal_pdf():
    path = TEST_DIR / "normal_resume.pdf"

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(
        pymupdf.Rect(50, 50, 550, 750),
        SAMPLE_TEXT,
        fontsize=12
    )
    doc.save(path)
    doc.close()

    return path


def create_scanned_pdf():
    path = TEST_DIR / "scanned_resume.pdf"

    # Render the text into an image, then put the image in a PDF.
    # This simulates a scanned document with no selectable text.
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", (1200, 1600), "white")
    draw = ImageDraw.Draw(image)

    try:
        font = ImageFont.truetype("arial.ttf", 30)
    except OSError:
        font = ImageFont.load_default()

    y = 80
    for line in SAMPLE_TEXT.strip().splitlines():
        draw.text((70, y), line, fill="black", font=font)
        y += 55

    image_bytes = io.BytesIO()
    image.save(image_bytes, format="PNG")

    doc = pymupdf.open()
    page = doc.new_page(width=600, height=800)
    page.insert_image(
        page.rect,
        stream=image_bytes.getvalue()
    )
    doc.save(path)
    doc.close()

    return path


def create_docx():
    path = TEST_DIR / "sample_resume.docx"

    document = Document()
    document.add_heading("Aarav Sharma", level=1)
    document.add_paragraph(
        "Email: aarav.sharma@example.com"
    )
    document.add_paragraph(
        "Phone: +91 9876543210"
    )
    document.add_heading("Skills", level=2)

    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Programming"
    table.rows[0].cells[1].text = "Python, C++, Django, SQL"

    document.save(path)
    return path



class UploadedFileWrapper:
    """Simulates the uploaded file object Django provides."""

    def __init__(self, path):
        self.file = open(path, "rb")
        self.name = path.name

    def read(self, *args):
        return self.file.read(*args)

    def seek(self, *args):
        return self.file.seek(*args)

    def close(self):
        self.file.close()


def run_test(path, label):
    print(f"\n{'=' * 50}")
    print(f"TEST: {label}")
    print("=" * 50)

    uploaded_file = UploadedFileWrapper(path)

    try:
        result = parse_resume_file(uploaded_file)

        print("Status: SUCCESS")
        print("Name:", result["name"])
        print("Email:", result["email"])
        print("Phone:", result["phone"])
        print("Skills:", result["skills"])
        print("Extracted text preview:")
        print(result["text"][:350])

    except Exception as error:
        print("Status: FAILED")
        print("Error:", repr(error))

    finally:
        uploaded_file.close()


if __name__ == "__main__":
    normal_pdf = create_normal_pdf()
    scanned_pdf = create_scanned_pdf()
    docx_file = create_docx()

    run_test(normal_pdf, "Normal PDF")
    run_test(scanned_pdf, "Scanned PDF OCR")
    run_test(docx_file, "DOCX Resume")

    print("\nAll tests finished.")
    