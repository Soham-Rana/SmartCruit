import csv
import io
import re
from datetime import date, datetime, timedelta
import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader
from .safe_fetch import fetch_public_url    

def parse_deadline(raw_value):
    """Converts common date formats into YYYY-MM-DD, defaulting to +30 days."""
    if not raw_value:
        return (date.today() + timedelta(days=30)).isoformat()
    cleaned = str(raw_value).strip()
    for fmt in ('%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y', '%Y/%m/%d', '%d %b %Y', '%B %d, %Y'):
        try:
            return datetime.strptime(cleaned, fmt).date().isoformat()
        except ValueError:
            continue
    return (date.today() + timedelta(days=30)).isoformat()


def normalize_row(row):
    title = (row.get('job_title') or row.get('title') or '').strip()
    company = (row.get('company_name') or row.get('company') or 'Unknown Company').strip()
    category = (row.get('category') or row.get('job_category') or 'Software Engineering').strip()
    description = (row.get('description') or f'Open role for {title} at {company}.').strip()
    qualifications = (row.get('qualifications') or 'Relevant degree and core technical skills').strip()
    deadline = parse_deadline(row.get('application_deadline') or row.get('deadline'))
    if not title:
        return None
    return {
        'job_title': title[:150],
        'company_name': company[:150],
        'category': category[:100],
        'description': description,
        'qualifications': qualifications,
        'application_deadline': deadline,
    }


def extract_from_csv(uploaded_file):
    text = uploaded_file.read().decode('utf-8-sig', errors='ignore')
    reader = csv.DictReader(io.StringIO(text))
    rows = []
    for raw in reader:
        lowered = {k.strip().lower().replace(' ', '_'): (v or '').strip() for k, v in raw.items() if k}
        item = normalize_row(lowered)
        if item:
            rows.append(item)
    return rows


def extract_from_pdf(uploaded_file):
    reader = PdfReader(uploaded_file)
    full_text = "\n".join((page.extract_text() or '') for page in reader.pages)

    # Split into blocks using "---" or blank lines
    blocks = re.split(r'\n\s*---+\s*\n|\n\s*\n', full_text)
    rows = []

    for block in blocks:
        block = block.strip()
        if len(block) < 15:
            continue

        def grab(pattern):
            m = re.search(pattern, block, re.IGNORECASE)
            return m.group(1).strip() if m else ''

        title = grab(r'(?:job\s*title|position|role)\s*[:\-]\s*(.+)')
        company = grab(r'(?:company|organization|employer)\s*[:\-]\s*(.+)')
        category = grab(r'(?:category|department|domain)\s*[:\-]\s*(.+)')
        qualifications = grab(r'(?:qualifications?|skills?|requirements?)\s*[:\-]\s*(.+)')
        deadline = grab(r'(?:deadline|last\s*date|apply\s*by)\s*[:\-]\s*(.+)')
        description = grab(r'(?:description|summary|about)\s*[:\-]\s*(.+)')

        # Fallback if PDF lines don't use explicit labels
        if not title:
            lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
            if len(lines) >= 2:
                title = lines[0][:150]
                company = company or lines[1][:150]
                description = description or " ".join(lines[2:]) or block

        item = normalize_row({
            'job_title': title,
            'company_name': company,
            'category': category,
            'qualifications': qualifications,
            'deadline': deadline,
            'description': description,
        })
        if item:
            rows.append(item)

    return rows


def extract_from_url(url):
    content, content_type, final_url = fetch_public_url(url)

    if "html" not in content_type.lower():
        raise ValueError("URL must point to an HTML webpage.")

    soup = BeautifulSoup(content, 'html.parser')
    rows = []
    # Pattern 1: Our built-in Demo Job Board or standard .job-card elements
    cards = soup.select('.scrape-job-card')
    for card in cards:
        item = normalize_row({
            'job_title': card.select_one('.job-title').get_text(strip=True) if card.select_one('.job-title') else '',
            'company_name': card.select_one('.company-name').get_text(strip=True) if card.select_one('.company-name') else '',
            'category': card.select_one('.job-category').get_text(strip=True) if card.select_one('.job-category') else '',
            'qualifications': card.select_one('.job-qual').get_text(strip=True) if card.select_one('.job-qual') else '',
            'deadline': card.select_one('.job-deadline').get_text(strip=True) if card.select_one('.job-deadline') else '',
            'description': card.select_one('.job-desc').get_text(strip=True) if card.select_one('.job-desc') else '',
        })
        if item:
            rows.append(item)

    # Pattern 2: External practice site (e.g. https://realpython.github.io/fake-jobs/)
    if not rows:
        for card in soup.select('.card-content')[:20]:
            title_el = card.select_one('h2.title, h2, h3.title')
            comp_el = card.select_one('h3.subtitle, .company')
            time_el = card.select_one('time')
            if title_el:
                item = normalize_row({
                    'job_title': title_el.get_text(strip=True),
                    'company_name': comp_el.get_text(strip=True) if comp_el else 'External Employer',
                    'category': 'Software Engineering',
                    'deadline': time_el.get('datetime') if time_el and time_el.get('datetime') else '',
                })
                if item:
                    rows.append(item)

    # Pattern 3: Generic HTML table rows fallback
    if not rows:
        for tr in soup.select('table tr')[1:25]:
            cols = [td.get_text(strip=True) for td in tr.select('td')]
            if len(cols) >= 2:
                item = normalize_row({
                    'job_title': cols[0],
                    'company_name': cols[1],
                    'category': cols[2] if len(cols) > 2 else 'Software Engineering',
                    'deadline': cols[3] if len(cols) > 3 else '',
                })
                if item:
                    rows.append(item)

    return rows