
import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import requests


MAX_RESPONSE_BYTES = 5 * 1024 * 1024
MAX_REDIRECTS = 5

REDIRECT_CODES = {301, 302, 303, 307, 308}


def validate_public_url(url):
    """Reject URLs resolving to non-public IP addresses."""

    try:
        parsed = urlparse(url)

        if parsed.scheme not in {"http", "https"}:
            raise ValueError("Only HTTP and HTTPS URLs are allowed.")

        if not parsed.hostname:
            raise ValueError("Invalid URL hostname.")

        if parsed.username or parsed.password:
            raise ValueError("URL credentials are not allowed.")

        if "%" in parsed.hostname:
            raise ValueError("Invalid hostname.")

        port = parsed.port

        if port is not None and port not in {80, 443}:
            raise ValueError("Only ports 80 and 443 are allowed.")

        hostname = parsed.hostname.rstrip(".")

        # Reject localhost and local-only hostnames.
        if hostname.lower() == "localhost":
            raise ValueError("Localhost URLs are not allowed.")

        addresses = socket.getaddrinfo(
            hostname,
            port or (443 if parsed.scheme == "https" else 80),
            type=socket.SOCK_STREAM,
        )

        if not addresses:
            raise ValueError("Hostname did not resolve.")

        for address in addresses:
            ip = ipaddress.ip_address(address[4][0])

            if not ip.is_global:
                raise ValueError(
                    "Private or non-public network addresses are blocked."
                )

        return url

    except (ValueError, socket.gaierror, UnicodeError) as exc:
        raise ValueError(f"Unsafe or invalid URL: {exc}") from exc


def fetch_public_url(url, max_bytes=MAX_RESPONSE_BYTES):
    """
    Fetch public webpages with URL validation, redirect validation,
    response-size limits and bounded timeouts.
    """

    session = requests.Session()

    # Do not inherit proxy settings from environment variables.
    session.trust_env = False

    headers = {
        "User-Agent": "SmartCruitScraper/1.0"
    }

    try:
        current_url = url

        for redirect_count in range(MAX_REDIRECTS + 1):

            validate_public_url(current_url)

            response = session.get(
                current_url,
                headers=headers,
                timeout=(4, 10),
                allow_redirects=False,
                stream=True,
            )

            try:
                if response.status_code in REDIRECT_CODES:

                    location = response.headers.get("Location")

                    if not location:
                        raise ValueError("Invalid redirect response.")

                    if redirect_count >= MAX_REDIRECTS:
                        raise ValueError("Too many redirects.")

                    current_url = urljoin(current_url, location)
                    continue

                response.raise_for_status()

                content_length = response.headers.get("Content-Length")

                if content_length:
                    try:
                        if int(content_length) > max_bytes:
                            raise ValueError("Response exceeds size limit.")
                    except ValueError as exc:
                        if str(exc) == "Response exceeds size limit.":
                            raise
                        raise ValueError("Invalid Content-Length header.")

                chunks = []
                total = 0

                for chunk in response.iter_content(65536):
                    if not chunk:
                        continue

                    total += len(chunk)

                    if total > max_bytes:
                        raise ValueError("Response exceeds size limit.")

                    chunks.append(chunk)

                return (
                    b"".join(chunks),
                    response.headers.get("Content-Type", ""),
                    current_url,
                )

            finally:
                response.close()

        raise ValueError("Unable to fetch webpage.")

    finally:
        session.close()
