import unittest
from urllib.parse import parse_qs, urlparse

from identity.navigation import build_google_login_redirect_url, build_panel_return_to


class BuildPanelReturnToTests(unittest.TestCase):
    origin = "https://panel.example.com"

    def test_builds_origin_plus_safe_relative_path(self):
        self.assertEqual(
            build_panel_return_to("https://panel.example.com/", "/catalog?page=2"),
            "https://panel.example.com/catalog?page=2",
        )

    def test_missing_return_to_uses_public_origin(self):
        self.assertEqual(
            build_panel_return_to(self.origin, None),
            self.origin,
        )

    def test_empty_return_to_uses_public_origin(self):
        self.assertEqual(build_panel_return_to(self.origin, ""), self.origin)

    def test_absolute_and_unsafe_paths_use_public_origin(self):
        for unsafe in (
            "https://evil.example/catalog",
            "//evil.example/catalog",
            "catalog",
        ):
            with self.subTest(return_to=unsafe):
                self.assertEqual(
                    build_panel_return_to(self.origin, unsafe),
                    self.origin,
                )

    def test_non_textual_return_to_uses_public_origin(self):
        for non_textual in (123, True, ["/catalog"], {"path": "/catalog"}):
            with self.subTest(return_to=non_textual):
                self.assertEqual(
                    build_panel_return_to(self.origin, non_textual),
                    self.origin,
                )


class GoogleLoginRedirectRegressionTests(unittest.TestCase):
    def test_redirect_composes_safe_relative_path(self):
        url = build_google_login_redirect_url(
            "http://account-api.internal:8080/",
            "https://panel.example.com/",
            "/catalog?page=1",
        )
        parsed = urlparse(url)
        self.assertEqual(parsed.path, "/accounts/login/google")
        self.assertEqual(
            parse_qs(parsed.query)["return_to"],
            ["https://panel.example.com/catalog?page=1"],
        )

    def test_redirect_falls_back_to_origin_for_missing_or_unsafe_values(self):
        for unsafe in (None, "", "//evil.example", "https://evil.example/catalog", "catalog"):
            with self.subTest(return_to=unsafe):
                url = build_google_login_redirect_url(
                    "http://account-api.internal:8080",
                    "https://panel.example.com",
                    unsafe,
                )
                parsed = urlparse(url)
                self.assertEqual(
                    parse_qs(parsed.query)["return_to"],
                    ["https://panel.example.com"],
                )
