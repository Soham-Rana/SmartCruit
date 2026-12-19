
import re
from pypdf import PdfReader


SECTION_ALIASES = {
    "education": [
        "education", "academic background", "educational background",
        "academic qualifications", "education details",
    ],
    "skills": [
        "skills", "technical skills", "key skills", "core skills",
        "technical expertise", "areas of expertise", "competencies",
    ],
    "experience": [
        "experience", "work experience", "professional experience",
        "employment history", "work history", "internships",
    ],
    "projects": [
        "projects", "academic projects", "personal projects",
        "key projects", "project experience",
    ],
    "certifications": [
        "certifications", "certificates",
        "licenses and certifications", "courses and certifications",
    ],
    "awards": [
        "awards", "achievements", "honors", "honours",
        "awards and achievements", "accomplishments",
    ],
}


def clean_text(value):
    if not value:
        return ""

    value = value.replace("\xa0", " ")
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)

    return value.strip()


def extract_document_text(uploaded_file):
    filename = uploaded_file.name.lower()
    uploaded_file.seek(0)

    if filename.endswith(".pdf"):
        reader = PdfReader(uploaded_file)

        if reader.is_encrypted:
            raise ValueError("This PDF is password-protected.")

        if len(reader.pages) > 10:
            raise ValueError("Resume contains too many pages.")

        text = "\n".join(
            page.extract_text() or "" for page in reader.pages
        )

    elif filename.endswith(".docx"):
        from docx import Document

        document = Document(uploaded_file)
        parts = []

        for paragraph in document.paragraphs:
            if paragraph.text.strip():
                parts.append(paragraph.text)

        for table in document.tables:
            for row in table.rows:
                cells = [
                    cell.text.strip()
                    for cell in row.cells
                    if cell.text.strip()
                ]

                if cells:
                    parts.append(" | ".join(cells))

        text = "\n".join(parts)

    else:
        raise ValueError("Only PDF and DOCX files are supported.")

    text = clean_text(text)

    if not text:
        raise ValueError(
            "No readable text found. Please upload a text-based PDF or DOCX."
        )

    return text


def extract_profile_links(resume_text):
    linkedin = ""
    github = ""

    linkedin_match = re.search(
        r'(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_%\-]+/?',
        resume_text,
        re.IGNORECASE
    )

    github_match = re.search(
        r'(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_-]+/?',
        resume_text,
        re.IGNORECASE
    )

    if linkedin_match:
        linkedin = linkedin_match.group(0)

        if not linkedin.startswith("http"):
            linkedin = "https://" + linkedin

    if github_match:
        github = github_match.group(0)

        if not github.startswith("http"):
            github = "https://" + github

    return linkedin, github


def normalize_heading(line):
    value = line.strip().lower()
    value = re.sub(r"^[\s•\-|]+", "", value)
    value = re.sub(r"[:\s]+$", "", value)
    value = re.sub(r"\s+", " ", value)

    return value


def identify_section_heading(line):
    normalized = normalize_heading(line)

    for section, aliases in SECTION_ALIASES.items():
        if normalized in aliases:
            return section

    return None


def extract_sections(text):
    sections = {
        "education": [],
        "skills": [],
        "experience": [],
        "projects": [],
        "certifications": [],
        "awards": [],
    }

    current_section = None

    for line in text.splitlines():
        line = line.strip()

        if not line:
            continue

        heading = identify_section_heading(line)

        if heading:
            current_section = heading
            continue

        if current_section:
            sections[current_section].append(line)

    return {
        key: "\n".join(value).strip()
        for key, value in sections.items()
    }


def extract_name(text, email, phone):
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    ignored_words = [
        "resume", "curriculum vitae", "career objective",
        "professional summary", "profile", "contact",
        "email", "phone", "mobile",
    ]

    for line in lines[:8]:
        candidate = line

        if email:
            candidate = candidate.replace(email, "")

        if phone:
            candidate = candidate.replace(phone, "")

        candidate = re.sub(r"https?://\S+", "", candidate)
        candidate = re.sub(r"\S+@\S+", "", candidate)
        candidate = re.sub(r"\+?[\d\s().-]{10,}", "", candidate)
        candidate = re.sub(r"[|•]", " ", candidate)
        candidate = clean_text(candidate)

        if not candidate:
            continue

        if any(word in candidate.lower() for word in ignored_words):
            continue

        if len(candidate.split()) > 5:
            continue

        if not re.search(r"[A-Za-z]", candidate):
            continue

        return candidate

    return ""


def extract_education_details(education_text, full_text):
    source = education_text if education_text else full_text
    lines = [line.strip() for line in source.splitlines() if line.strip()]

    result = {
        "qualification": "",
        "college": "",
        "university": "",
        "course": "",
        "passing_year": "",
        "grade": "",
        "percentage": "",
    }

    degree_patterns = [
        r"\bB\.?\s?Tech(?:nology)?\b",
        r"\bM\.?\s?Tech(?:nology)?\b",
        r"\bB\.?\s?E\.?\b",
        r"\bM\.?\s?E\.?\b",
        r"\bB\.?\s?Sc\b",
        r"\bM\.?\s?Sc\b",
        r"\bB\.?\s?Com\b",
        r"\bM\.?\s?Com\b",
        r"\bB\.?\s?A\b",
        r"\bM\.?\s?A\b",
        r"\bMBA\b",
        r"\bMCA\b",
        r"\bBCA\b",
        r"\bPh\.?\s?D\b",
        r"\bDiploma\b",
        r"\bBachelor(?:'s)?\b",
        r"\bMaster(?:'s)?\b",
        r"\bHigher Secondary\b",
        r"\bIntermediate\b",
        r"\b12th\b",
        r"\b10th\b",
    ]

    for pattern in degree_patterns:
        match = re.search(pattern, source, re.IGNORECASE)

        if match:
            result["qualification"] = match.group(0)
            result["course"] = match.group(0)
            break

    for line in lines:
        lower = line.lower()

        if not result["college"] and any(
            word in lower
            for word in ["college", "institute", "institution"]
        ):
            result["college"] = line

        if not result["university"] and "university" in lower:
            result["university"] = line

    years = re.findall(r"\b(?:19|20)\d{2}\b", source)

    if years:
        result["passing_year"] = years[-1]

    grade_match = re.search(
        r"\b(?:CGPA|GPA)\s*[:\-]?\s*(\d+(?:\.\d+)?)"
        r"(?:\s*/\s*\d+(?:\.\d+)?)?",
        source,
        re.IGNORECASE,
    )

    if grade_match:
        result["grade"] = grade_match.group(0)

    percentage_match = re.search(
        r"\b(\d{1,3}(?:\.\d+)?)\s*%",
        source,
    )

    if percentage_match:
        result["percentage"] = percentage_match.group(0)

    if not result["course"]:
        for line in lines:
            if re.search(
                r"\b(degree|bachelor|master|diploma|engineering|"
                r"computer science|computer applications)\b",
                line,
                re.IGNORECASE,
            ):
                result["course"] = line
                break

    return result


def extract_resume_file(uploaded_file):
    text = extract_document_text(uploaded_file)

    email_match = re.search(
        r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
        text,
    )

    email = email_match.group(0) if email_match else ""

    phone_match = re.search(
        r"(?<!\d)(?:\+?\d{1,3}[-.\s]?)?"
        r"(?:\d[-.\s]?){9,11}\d(?!\d)",
        text,
    )

    phone = phone_match.group(0).strip() if phone_match else ""

    sections = extract_sections(text)

    education_details = extract_education_details(
        sections["education"],
        text,
    )

    name = extract_name(text, email, phone)

    # Extract profile links from the actual resume text.
    linkedin, github = extract_profile_links(text)

    return {
        "text": text,
        "name": name,
        "email": email,
        "phone": phone,

        "linkedin": linkedin,
        "github": github,

        "qualification": education_details["qualification"],
        "college": education_details["college"],
        "university": education_details["university"],
        "course": education_details["course"],
        "passing_year": education_details["passing_year"],
        "grade": education_details["grade"],
        "percentage": education_details["percentage"],

        "skills": sections["skills"],
        "education": sections["education"],
        "experience": sections["experience"],
        "certifications": sections["certifications"],
        "awards": sections["awards"],
        "projects": sections["projects"],
    }


def parse_resume_file(uploaded_file):
    return extract_resume_file(uploaded_file)
