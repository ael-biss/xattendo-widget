"""Unit tests for update service semver, redirect checks, SSE push, and simulations."""

import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import zipfile

from xattendo_widget.constants import GITHUB_REPO_URL
from xattendo_widget.core.calculator import build_simulated_local_and_linked
from xattendo_widget.services.update_service import (
    UpdateInfo,
    UpdateService,
    extract_github_repo_slug,
    is_newer_version,
    parse_github_release_tag_from_location,
    parse_semver,
    parse_update_manifest,
    should_trigger_update_from_sse,
)


class TestUpdateService(unittest.TestCase):
    def test_update_semver_and_simulations(self):
        self.assertEqual(parse_semver("v1.2.3"), (1, 2, 3))
        self.assertEqual(parse_semver("v1.4.1-dev.1"), (1, 4, 1))
        self.assertTrue(is_newer_version("v1.0.1", "1.0.0"))
        self.assertFalse(is_newer_version("v1.4.0", "1.4.1-dev.1"))
        self.assertTrue(is_newer_version("v1.4.1", "1.4.1-dev.1"))
        self.assertFalse(is_newer_version("v1.4.1-dev.1", "1.4.1"))
        self.assertTrue(is_newer_version("v1.4.1-dev.2", "1.4.1-dev.1"))

        gh_mand = parse_update_manifest(
            {
                "tag_name": "v2.0.0",
                "body": "Bug fixes and improvements",
                "assets": [
                    {
                        "name": "xattendo-widget.pyz",
                        "browser_download_url": "https://example.com/app.pyz",
                    }
                ],
            }
        )
        self.assertIsNotNone(gh_mand)
        self.assertTrue(gh_mand.mandatory)
        self.assertEqual(gh_mand.version, "v2.0.0")

        gh_opt = parse_update_manifest(
            {
                "tag_name": "v2.0.1",
                "body": "[optional] Minor polish",
                "assets": [
                    {
                        "name": "xattendo-widget.pyz",
                        "browser_download_url": "https://example.com/app.pyz",
                    }
                ],
            }
        )
        self.assertIsNotNone(gh_opt)
        self.assertFalse(gh_opt.mandatory)

        custom_opt = parse_update_manifest(
            {
                "version": "2.1.0",
                "download_url": "https://example.com/2.1.0.pyz",
                "mandatory": False,
            }
        )
        self.assertIsNotNone(custom_opt)
        self.assertFalse(custom_opt.mandatory)

        custom_mand = parse_update_manifest(
            {
                "version": "2.2.0",
                "download_url": "https://example.com/2.2.0.pyz",
            }
        )
        self.assertIsNotNone(custom_mand)
        self.assertTrue(custom_mand.mandatory)

        for mode in ("active", "locked", "done", "unlinked"):
            local, linked = build_simulated_local_and_linked(mode)
            self.assertIsNotNone(local.current_session)
            if mode == "locked":
                self.assertTrue(local.current_session.locked_now)
            if mode == "unlinked":
                self.assertFalse(linked.attendo_linked)
                self.assertFalse(linked.intra_linked)

    def test_update_redirect_and_sse_push_helpers(self):
        self.assertEqual(
            extract_github_repo_slug(
                "https://github.com/ael-biss/xattendo-widget/releases/latest"
            ),
            "ael-biss/xattendo-widget",
        )
        self.assertEqual(
            extract_github_repo_slug(
                "https://api.github.com/repos/ael-biss/xattendo-widget/releases/latest/"
            ),
            "ael-biss/xattendo-widget",
        )
        self.assertIsNone(extract_github_repo_slug("https://example.com/version.json"))

        self.assertEqual(
            parse_github_release_tag_from_location(
                "https://github.com/ael-biss/xattendo-widget/releases/tag/v1.3.0"
            ),
            "v1.3.0",
        )
        self.assertEqual(
            parse_github_release_tag_from_location(
                "/ael-biss/xattendo-widget/releases/tag/v1.2.1%2B1/"
            ),
            "v1.2.1+1",
        )
        self.assertIsNone(
            parse_github_release_tag_from_location(
                "https://github.com/ael-biss/xattendo-widget/releases"
            )
        )

        self.assertFalse(
            should_trigger_update_from_sse("open", '{"event":"open"}', "1.2.0")
        )
        self.assertFalse(
            should_trigger_update_from_sse(
                "keepalive", '{"event":"keepalive"}', "1.2.0"
            )
        )
        self.assertFalse(should_trigger_update_from_sse("message", "", "1.2.0"))
        self.assertFalse(
            should_trigger_update_from_sse(
                "message", '{"event":"message","message":"v1.2.0"}', "1.2.0"
            )
        )
        self.assertTrue(
            should_trigger_update_from_sse(
                "message", '{"event":"message","message":"v1.3.0"}', "1.2.0"
            )
        )
        self.assertTrue(
            should_trigger_update_from_sse("message", "New release published!", "1.2.0")
        )
        self.assertFalse(should_trigger_update_from_sse("message", "v1.1.0", "1.2.0"))
        self.assertTrue(should_trigger_update_from_sse("message", "v1.2.1", "1.2.0"))

    def test_update_redirect_fetch_and_sse_stream(self):
        svc = UpdateService(
            manifest_url="https://github.com/ael-biss/xattendo-widget/releases/latest",
            sse_url="https://ntfy.sh/test-topic/sse",
            sse_cooldown_seconds=60.0,
        )

        # 1. Same version returns UpdateInfo without touching api.github.com
        class _FakeOpenerSame:
            def open(self, _req, timeout=10):
                raise urllib.error.HTTPError(
                    "https://github.com/ael-biss/xattendo-widget/releases/latest",
                    302,
                    "Found",
                    {
                        "Location": "https://github.com/ael-biss/xattendo-widget/releases/tag/v1.2.0"
                    },
                    None,
                )

        with patch(
            "urllib.request.build_opener", return_value=_FakeOpenerSame()
        ), patch(
            "urllib.request.urlopen",
            side_effect=AssertionError("API should not be called"),
        ):
            info = svc._fetch_github_redirect_info(
                "ael-biss/xattendo-widget", local_version="1.2.0"
            )
        self.assertIsNotNone(info)
        self.assertEqual(info.version, "v1.2.0")

        # 2. Newer version with rate-limited API (403) falls back cleanly to deterministic .pyz URL
        class _FakeOpenerNew:
            def open(self, _req, timeout=10):
                raise urllib.error.HTTPError(
                    "https://github.com/ael-biss/xattendo-widget/releases/latest",
                    302,
                    "Found",
                    {
                        "Location": "https://github.com/ael-biss/xattendo-widget/releases/tag/v1.3.0"
                    },
                    None,
                )

        with patch("urllib.request.build_opener", return_value=_FakeOpenerNew()), patch(
            "urllib.request.urlopen",
            side_effect=urllib.error.HTTPError("url", 403, "Rate limit", {}, None),
        ):
            info = svc._fetch_github_redirect_info(
                "ael-biss/xattendo-widget", local_version="1.2.0"
            )
        self.assertIsNotNone(info)
        self.assertEqual(info.version, "v1.3.0")
        self.assertEqual(
            info.download_url,
            "https://github.com/ael-biss/xattendo-widget/releases/download/v1.3.0/xattendo-widget.pyz",
        )
        self.assertTrue(info.mandatory)

        # 3. Newer version with API enrichment parses [optional] and notes
        class _FakeApiResp:
            def __enter__(self):
                return self

            def __exit__(self, *_a):
                return False

            def read(self):
                return json.dumps(
                    {
                        "tag_name": "v1.3.1",
                        "body": "[optional] Faster SSE updates",
                        "assets": [
                            {
                                "name": "xattendo-widget.pyz",
                                "browser_download_url": "https://example.com/1.3.1.pyz",
                            }
                        ],
                    }
                ).encode("utf-8")

        with patch("urllib.request.build_opener", return_value=_FakeOpenerNew()), patch(
            "urllib.request.urlopen", return_value=_FakeApiResp()
        ):
            info = svc._fetch_github_redirect_info(
                "ael-biss/xattendo-widget", local_version="1.2.0"
            )
        self.assertIsNotNone(info)
        self.assertEqual(info.version, "v1.3.1")
        self.assertEqual(info.download_url, "https://example.com/1.3.1.pyz")
        self.assertFalse(info.mandatory)
        self.assertIn("Faster SSE updates", info.notes)

        # 4. SSE stream triggers check_async once for two rapid newer messages (cooldown blocks spam)
        stream = io.BytesIO(
            b"event: open\n"
            b'data: {"event":"open"}\n\n'
            b"event: keepalive\n"
            b'data: {"event":"keepalive"}\n\n'
            b"event: message\n"
            b'data: {"event":"message","message":"v1.3.0"}\n\n'
            b"event: message\n"
            b'data: {"event":"message","message":"v1.3.1"}\n\n'
        )
        calls = []
        with patch(
            "xattendo_widget.services.update_service.time.monotonic",
            side_effect=[10.0, 11.0],
        ), patch.object(svc, "check_async", side_effect=lambda cb: calls.append(cb)):
            saw_valid = svc._consume_sse_stream(
                stream, lambda *_a: None, current_version="1.2.0"
            )
        self.assertTrue(saw_valid)
        self.assertEqual(len(calls), 1)
