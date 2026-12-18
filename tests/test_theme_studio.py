#!/usr/bin/env python3
"""Theme Studio: drafts, uploads waiting for publish, publishing, and what phones read."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import test_app

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32


class ThemeStudioStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "data.json"
        self.store = app.Store(self.path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def theme(self, **changes) -> dict:
        theme = self.store.theme_studio()["live"]
        login = changes.pop("login", {})
        images = changes.pop("images", {})
        theme.update(changes)
        theme["login"] = {**theme["login"], **login}
        theme["images"] = {**theme["images"], **images}
        return theme

    def test_opens_with_the_live_theme_and_no_draft(self) -> None:
        view = self.store.theme_studio()
        self.assertIsNone(view["draft"])
        live = view["live"]
        self.assertEqual(live["club_name"], app.BRAND_DEFAULTS["club_name"])
        self.assertEqual(live["login"], app.LOGIN_DEFAULTS)
        self.assertEqual(set(live["images"]), set(app.BRAND_IMAGES))
        for key, value in app.MOBILE_DEFAULTS.items():
            self.assertEqual(live[key], value)
        self.assertEqual(view["start"]["club_name"], app.BRAND_DEFAULTS["club_name"])

    def test_draft_is_saved_without_changing_the_live_look(self) -> None:
        view = self.store.save_theme_draft(self.theme(club_name="Hawks", mode="auto", login={"layout": "centered", "light_bg": "#ffffff"}), by="Coach")
        self.assertEqual(view["draft"]["club_name"], "Hawks")
        self.assertEqual(view["draft"]["mode"], "auto")
        self.assertEqual(view["draft"]["login"]["layout"], "centered")
        self.assertEqual(view["draft_by"], "Coach")
        self.assertEqual(self.store.branding()["club_name"], app.BRAND_DEFAULTS["club_name"])
        self.assertEqual(app.Store(self.path).theme_studio()["draft"]["club_name"], "Hawks")
        view = self.store.discard_theme_draft()
        self.assertIsNone(view["draft"])

    def test_publish_makes_the_theme_live_and_clears_the_draft(self) -> None:
        self.store.save_theme_draft(self.theme(club_name="Hawks"))
        theme = self.theme(
            club_name="River Hawks",
            primary="#3b82f6",
            mode="light",
            short_name="Hawks",
            bar="custom",
            bar_color="#112233",
            login={"layout": "minimal", "link": "Ask the coach", "light_panel": "#f4f4f4", "title": "Go Hawks"},
        )
        self.store.publish_theme(theme, by="Coach")
        view = self.store.branding()
        self.assertEqual((view["club_name"], view["primary"], view["mode"]), ("River Hawks", "#3b82f6", "light"))
        self.assertEqual((view["short_name"], view["bar"], view["bar_color"]), ("Hawks", "custom", "#112233"))
        self.assertEqual((view["login"]["layout"], view["login"]["link"], view["login"]["light_panel"]), ("minimal", "Ask the coach", "#f4f4f4"))
        self.assertEqual(view["updated_by"], "Coach")
        self.assertIsNone(self.store.theme_studio()["draft"])

    def test_publishing_replaces_every_setting(self) -> None:
        self.store.update_branding({"accent": "#ff0000", "login": {"embers": "off"}})
        theme = self.store.theme_studio()["start"]
        theme["images"] = {}
        self.store.publish_theme(theme)
        view = self.store.branding()
        self.assertEqual(view["accent"], app.BRAND_DEFAULTS["accent"])
        self.assertEqual(view["login"]["embers"], app.LOGIN_DEFAULTS["embers"])
        self.assertFalse(view["custom"])

    def test_uploads_wait_for_publish_then_replace_the_old_picture(self) -> None:
        self.store.set_brand_image("logo", PNG)
        old_file, _t, old_version = self.store.brand_image("logo")
        upload = self.store.theme_upload("logo", JPEG, by="Coach")
        self.assertEqual(upload["kind"], "logo")
        path, image_type, _ref = self.store.theme_image(upload["ref"])
        self.assertEqual((path.read_bytes(), image_type), (JPEG, "image/jpeg"))
        self.assertEqual(self.store.brand_image("logo")[2], old_version)

        cover = self.store.theme_upload("cover", PNG)
        self.store.publish_theme(self.theme(images={"logo": upload["ref"], "cover": cover["ref"]}))
        new_file, image_type, version = self.store.brand_image("logo")
        self.assertEqual((new_file.read_bytes(), image_type, version), (JPEG, "image/jpeg", upload["ref"]))
        self.assertFalse(old_file.exists())
        self.assertTrue(self.store.branding()["cover_version"])
        self.assertEqual(self.store.theme_studio()["uploads"], {})

        self.store.publish_theme(self.theme(images={"logo": "", "cover": ""}))
        self.assertEqual(self.store.branding()["logo_version"], "")
        self.assertFalse(new_file.exists())

    def test_a_missing_or_mismatched_picture_is_refused(self) -> None:
        logo = self.store.theme_upload("logo", PNG)
        for images in ({"logo": "abcdefabcdef"}, {"icon": logo["ref"]}):
            with self.assertRaises(ValueError):
                self.store.save_theme_draft(self.theme(images=images))
            with self.assertRaises(ValueError):
                self.store.publish_theme(self.theme(images=images))

    def test_uploads_reject_bad_files(self) -> None:
        with self.assertRaises(ValueError):
            self.store.theme_upload("logo", b"")
        with self.assertRaises(ValueError):
            self.store.theme_upload("logo", b"<svg xmlns='http://www.w3.org/2000/svg'></svg>")
        with self.assertRaises(ValueError):
            self.store.theme_upload("logo", PNG + b"\x00" * app.MAX_BRAND_IMAGE_BYTES)
        self.assertEqual(self.store.theme_upload("cover", PNG + b"\x00" * app.MAX_BRAND_IMAGE_BYTES)["kind"], "cover")
        with self.assertRaises(KeyError):
            self.store.theme_upload("banner", PNG)

    def test_theme_values_are_checked(self) -> None:
        for bad in (
            {"mode": "neon"},
            {"short_name": "x" * (app.MAX_SHORT_NAME + 1)},
            {"bar": "rainbow"},
            {"bar_color": "red"},
            {"app_icon_bg": "#12"},
            {"login": {"layout": "diagonal"}},
            {"login": {"light_bg": "white"}},
            {"login": {"link": "x" * 31}},
            {"club_name": " "},
        ):
            with self.assertRaises(ValueError, msg=bad):
                self.store.publish_theme(self.theme(**bad))
        self.store.publish_theme(self.theme(login={"light_bg": ""}, short_name=""))
        self.assertEqual(self.store.branding()["login"]["light_bg"], "")

    def test_status_bar_color_and_manifest(self) -> None:
        manifest = self.store.web_manifest()
        self.assertEqual(manifest["display"], "browser")
        self.assertEqual(manifest["theme_color"], app.APP_SURFACES["dark"])
        self.assertEqual(manifest["icons"][0]["src"], "/static/logo.png")
        self.assertEqual(manifest["short_name"], app.BRAND_DEFAULTS["club_name"][: app.MAX_SHORT_NAME])

        home = self.store.theme_upload("home_icon", PNG)
        self.store.publish_theme(self.theme(club_name="Foothill Youth Baseball", short_name="Foothill", bar="primary", primary="#3b82f6", mode="light", images={"home_icon": home["ref"]}))
        manifest = self.store.web_manifest()
        self.assertEqual((manifest["name"], manifest["short_name"], manifest["theme_color"]), ("Foothill Youth Baseball", "Foothill", "#3b82f6"))
        self.assertEqual(manifest["icons"][0]["src"], f"/api/branding/home_icon?v={home['ref']}")
        self.assertEqual(self.store.home_icon_url(), manifest["icons"][0]["src"])
        self.assertEqual(app.status_bar_color({**self.store.branding(), "bar": "app"}), app.APP_SURFACES["light"])

    def test_old_unused_uploads_are_cleaned_up(self) -> None:
        upload = self.store.theme_upload("logo", PNG)
        path, _t, _r = self.store.theme_image(upload["ref"])
        self.store.data["branding_uploads"][upload["ref"]]["at"] = "2000-01-01T00:00:00Z"
        self.store.theme_upload("icon", PNG)
        self.assertNotIn(upload["ref"], self.store.theme_studio()["uploads"])
        self.assertFalse(path.exists())

    def test_a_draft_keeps_its_uploads(self) -> None:
        upload = self.store.theme_upload("logo", PNG)
        self.store.save_theme_draft(self.theme(images={"logo": upload["ref"]}))
        self.store.data["branding_uploads"][upload["ref"]]["at"] = "2000-01-01T00:00:00Z"
        self.store.theme_upload("icon", PNG)
        self.assertIn(upload["ref"], self.store.theme_studio()["uploads"])
        self.assertEqual(self.store.theme_studio()["draft"]["images"]["logo"], upload["ref"])


class ThemeStudioHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_staff = test_app.HttpTests.login_staff
    make_staff = test_app.HttpTests.make_staff
    sign_out = test_app.HttpTests.sign_out

    def get_raw(self, path: str) -> tuple[int, dict, bytes]:
        conn = HTTPConnection(self.host, self.port, timeout=5)
        conn.request("GET", path)
        response = conn.getresponse()
        body = response.read()
        headers = {k.lower(): v for k, v in response.getheaders()}
        conn.close()
        return response.status, headers, body

    def test_site_admin_drafts_uploads_and_publishes(self) -> None:
        status, view = self.call("GET", "/api/theme-studio")
        self.assertEqual(status, 200, view)
        theme = view["live"]
        status, upload = self.call("POST", "/api/theme-studio/images/logo", raw=PNG)
        self.assertEqual(status, 200, upload)
        status, headers, body = self.get_raw(f"/api/theme-studio/images/{upload['ref']}")
        self.assertEqual(status, 401)

        theme = dict(theme, club_name="Hawks", images=dict(theme["images"], logo=upload["ref"]))
        status, view = self.call("PUT", "/api/theme-studio/draft", theme)
        self.assertEqual((status, view["draft"]["club_name"]), (200, "Hawks"), view)
        _s, live = self.call("GET", "/api/branding")
        self.assertNotEqual(live["club_name"], "Hawks")

        status, view = self.call("POST", "/api/theme-studio/publish", theme)
        self.assertEqual(status, 200, view)
        self.assertIsNone(view["draft"])
        _s, live = self.call("GET", "/api/branding")
        self.assertEqual((live["club_name"], live["logo_version"]), ("Hawks", upload["ref"]))

        status, view = self.call("PUT", "/api/theme-studio/draft", dict(theme, images={"logo": "abcdefabcdef"}))
        self.assertEqual(status, 400)
        self.assertIn("no longer available", view["error"])
        status, view = self.call("DELETE", "/api/theme-studio/draft")
        self.assertEqual((status, view["draft"]), (200, None))
        self.assertEqual(app.support_action("POST", "/api/theme-studio/publish"), "Published a theme in Theme Studio")

    def test_only_site_admins_use_theme_studio(self) -> None:
        self.make_staff("Tom", "Full", "tom-pass-1")
        self.sign_out()
        status, session = self.login_staff("Tom", "tom-pass-1")
        self.assertEqual(status, 200, session)
        self.assertFalse(session["can"]["site_admin"])
        for method, path, body, raw in (
            ("GET", "/api/theme-studio", None, None),
            ("PUT", "/api/theme-studio/draft", {}, None),
            ("DELETE", "/api/theme-studio/draft", None, None),
            ("POST", "/api/theme-studio/publish", {}, None),
            ("POST", "/api/theme-studio/images/logo", None, PNG),
        ):
            status, _ = self.call(method, path, body, raw)
            self.assertEqual(status, 403, (method, path))
        self.sign_out()
        status, _ = self.call("GET", "/api/theme-studio")
        self.assertIn(status, (401, 403))

    def test_phones_read_the_manifest_and_home_icon(self) -> None:
        status, headers, body = self.get_raw("/manifest.webmanifest")
        self.assertEqual(status, 200)
        self.assertIn("manifest", headers["content-type"])
        self.assertEqual(json.loads(body)["display"], "browser")
        status, headers, _b = self.get_raw("/apple-touch-icon.png")
        self.assertEqual((status, headers["location"]), (302, "/static/logo.png"))

        _s, view = self.call("GET", "/api/theme-studio")
        _s, upload = self.call("POST", "/api/theme-studio/images/home_icon", raw=PNG)
        self.call("POST", "/api/theme-studio/publish", dict(view["live"], images={"home_icon": upload["ref"]}))
        self.sign_out()
        status, headers, _b = self.get_raw("/apple-touch-icon-precomposed.png")
        self.assertEqual((status, headers["location"]), (302, f"/api/branding/home_icon?v={upload['ref']}"))
        status, headers, body = self.get_raw(f"/api/branding/home_icon?v={upload['ref']}")
        self.assertEqual((status, body), (200, PNG))


if __name__ == "__main__":
    unittest.main()
