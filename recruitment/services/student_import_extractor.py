import csv
import io
import ipaddress
import re
import socket
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from docx import Document
from pypdf import PdfReader


MAX_SOURCE_BYTES = 5 * 1024 * 1024
MAX_RECORDS = 500

HEADER_ALIASES = {
    "student_name": "name",
    "full_name": "name",
    "candidate_name": "name",
    "email_id": "email",
    "email_address": "email",
    "mobile": "phone",
    "mobile_no": "phone",
    "phone_number": "phone",
    "contact": "phone",
    "contact_number": "phone",
    "highest_qualification": "qualification",
    "education": "qualification",
    "course": "degree",
    "program": "degree",
    "programme": "degree",
    "roll_no": "student_id",
    "roll_number": "student_id",
    "registration_number": "student_id",
    "enrollment_no": "student_id",
    "enrolment_no": "student_id",
    "branch": "department",
    "stream": "department",
    "year_of_passing": "graduation_year",
    "passout_year": "graduation_year",
    "passing_year": "graduation_year",
    "grade": "cgpa",
    "gpa": "cgpa",
    "number_of_backlogs": "backlogs",
    "active_backlogs": "backlogs",
    "technical_skills": "skills",
}

EXPECTED_HEADERS = {
    "name", "email", "phone", "qualification",
    "degree", "student_id", "department",
    "graduation_year", "cgpa", "backlogs", "skills",
}


def _clean_header(value):
    text = re.sub(
        r"[^a-z0-9]+",
        "_",
        str(value or "").strip().lower()
    ).strip("_")

    return HEADER_ALIASES.get(text, text)


def _clean_value(value):
    if value is None:
        return ""

    return str(value).strip()


def _rows_from_matrix(matrix):
    matrix = [
        list(row)
        for row in matrix
        if any(_clean_value(v) for v in row)
    ]

    if not matrix:
        return []

    headers = [
        _clean_header(value)
        for value in matrix[0]
    ]

    if not any(h in EXPECTED_HEADERS for h in headers):
        raise ValueError(
            "Could not identify student columns. "
            "Include headers such as name, email, phone "
            "and qualification."
        )

    output = []

    for values in matrix[1:]:
        record = {}

        for index, header in enumerate(headers):
            if header and index < len(values):
                record[header] = _clean_value(values[index])

        if any(record.values()):
            output.append(record)

    return output


def extract_student_csv(file_obj):
    raw = file_obj.read(MAX_SOURCE_BYTES + 1)

    if len(raw) > MAX_SOURCE_BYTES:
        raise ValueError("Source file exceeds the 5 MB limit.")

    text = raw.decode("utf-8-sig")

    try:
        dialect = csv.Sniffer().sniff(
            text[:4096],
            delimiters=",;\t|"
        )
    except csv.Error:
        dialect = csv.excel

    return _rows_from_matrix(
        csv.reader(io.StringIO(text), dialect)
    )


def extract_student_xlsx(file_obj):
    from openpyxl import load_workbook

    workbook = load_workbook(
        file_obj,
        read_only=True,
        data_only=True
    )

    try:
        sheet = workbook.active

        return _rows_from_matrix(
            sheet.iter_rows(values_only=True)
        )
    finally:
        workbook.close()


def extract_student_docx(file_obj):
    document = Document(file_obj)

    for table in document.tables:
        try:
            rows = _rows_from_matrix([
                [cell.text for cell in row.cells]
                for row in table.rows
            ])

            if rows:
                return rows

        except ValueError:
            continue

    raise ValueError(
        "No student table was found in this DOCX. "
        "Put student records in a table with a header row."
    )


def extract_student_pdf(file_obj):
    reader = PdfReader(file_obj)

    text = "\n".join(
        page.extract_text() or ""
        for page in reader.pages
    ).strip()

    if not text:
        raise ValueError(
            "This PDF contains no selectable text. "
            "Scanned PDFs need OCR before import."
        )

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    matrix = []

    for line in lines:
        if "\t" in line:
            matrix.append(line.split("\t"))

        elif "|" in line:
            matrix.append(line.split("|"))

    if len(matrix) >= 2:
        try:
            rows = _rows_from_matrix(matrix)

            if rows:
                return rows

        except ValueError:
            pass

    raise ValueError(
        "Could not identify student records in this PDF."
    )


def _assert_public_http_url(url):
    parsed = urlparse(url)

    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only HTTP and HTTPS URLs are supported.")

    if not parsed.hostname:
        raise ValueError("Invalid webpage URL.")

    if parsed.username or parsed.password:
        raise ValueError("URLs containing credentials are not allowed.")

    try:
        addresses = socket.getaddrinfo(
            parsed.hostname,
            parsed.port or (
                443 if parsed.scheme == "https" else 80
            )
        )
    except socket.gaierror:
        raise ValueError("Could not resolve webpage hostname.")

    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])

        if not ip.is_global:
            raise ValueError(
                "Private or local network URLs are not allowed."
            )


def extract_student_url(url):
    _assert_public_http_url(url)

    response = requests.get(
        url,
        headers={
            "User-Agent": "SmartCruitStudentImporter/1.0"
        },
        timeout=(4, 10),
        allow_redirects=False,
        stream=True,
    )

    try:
        response.raise_for_status()

        content_type = response.headers.get(
            "Content-Type", ""
        ).lower()

        if "html" not in content_type and "text/" not in content_type:
            raise ValueError(
                "URL must point to a public HTML webpage."
            )

        chunks = []
        total = 0

        for chunk in response.iter_content(65536):
            total += len(chunk)

            if total > MAX_SOURCE_BYTES:
                raise ValueError("Webpage exceeds 5 MB.")

            chunks.append(chunk)

        soup = BeautifulSoup(
            b"".join(chunks),
            "html.parser"
        )

        for element in soup(["script", "style", "noscript"]):
            element.decompose()

        for table in soup.find_all("table"):
            matrix = [
                [
                    cell.get_text(" ", strip=True)
                    for cell in row.find_all(
                        ["th", "td"],
                        recursive=False
                    )
                ]
                for row in table.find_all("tr")
            ]

            try:
                records = _rows_from_matrix(matrix)

                if records:
                    return records

            except ValueError:
                continue

        raise ValueError(
            "No recognizable student table found on webpage."
        )

    finally:
        response.close()


def extract_student_records(
    source_type,
    file_obj=None,
    url=None
):
    extractors = {
        "CSV": lambda: extract_student_csv(file_obj),
        "EXCEL": lambda: extract_student_xlsx(file_obj),
        "PDF": lambda: extract_student_pdf(file_obj),
        "DOCX": lambda: extract_student_docx(file_obj),
        "URL": lambda: extract_student_url(url),
    }

    if source_type not in extractors:
        raise ValueError("Unsupported import source.")

    records = extractors[source_type]()

    if not records:
        raise ValueError("No student records were found.")

    if len(records) > MAX_RECORDS:
        raise ValueError(
            "Maximum 500 student records per import."
        )

    return records