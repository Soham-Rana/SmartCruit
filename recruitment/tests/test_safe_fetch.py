
from unittest.mock import patch

from django.test import SimpleTestCase

from recruitment.services.safe_fetch import validate_public_url

from unittest.mock import Mock, patch
from recruitment.services.safe_fetch import fetch_public_url

class SafeFetchTests(SimpleTestCase):

    def test_blocks_localhost(self):
        with self.assertRaises(ValueError):
            validate_public_url("http://localhost/admin")

    def test_blocks_private_ip(self):
        with self.assertRaises(ValueError):
            validate_public_url("http://127.0.0.1/")

    def test_blocks_private_network(self):
        with self.assertRaises(ValueError):
            validate_public_url("http://192.168.1.1/")

    def test_blocks_unsupported_scheme(self):
        with self.assertRaises(ValueError):
            validate_public_url("file:///etc/passwd")

    def test_blocks_credentials(self):
        with self.assertRaises(ValueError):
            validate_public_url(
                "http://user:password@example.com/"
            )

    def test_blocks_nonstandard_port(self):
        with self.assertRaises(ValueError):
            validate_public_url("http://example.com:8080/")

    @patch("recruitment.services.safe_fetch.socket.getaddrinfo")
    def test_accepts_public_ip(self, mock_dns):

        mock_dns.return_value = [
            (
                2,
                1,
                6,
                "",
                ("93.184.216.34", 80),
            )
        ]

        result = validate_public_url("http://example.com")

        self.assertEqual(result, "http://example.com")

        @patch("recruitment.services.safe_fetch.requests.Session")
        @patch("recruitment.services.safe_fetch.validate_public_url")
        def test_blocks_redirect_to_private_ip(self, mock_validate, mock_session):

            def validate_side_effect(url):
                if "127.0.0.1" in url:
                    raise ValueError("URL must point to a public IP address.")
                return url

            mock_validate.side_effect = validate_side_effect

            response = Mock()
            response.status_code = 302
            response.headers = {
                "Location": "http://127.0.0.1/admin"
            }

            session = mock_session.return_value
            session.get.return_value = response

            with self.assertRaises(ValueError):
                fetch_public_url("https://example.com")

            mock_validate.assert_any_call("http://127.0.0.1/admin")

            @patch("recruitment.services.safe_fetch.requests.Session")
            @patch("recruitment.services.safe_fetch.validate_public_url")
            def test_blocks_oversized_response(self, mock_validate, mock_session):

                mock_validate.return_value = "https://example.com"

                response = Mock()
                response.status_code = 200
                response.headers = {
                    "Content-Length": "1024",
                    "Content-Type": "text/html"
                }

                session = mock_session.return_value
                session.get.return_value = response

                with self.assertRaises(ValueError):
                    fetch_public_url(
                        "https://example.com",
                        max_bytes=100
                    )
