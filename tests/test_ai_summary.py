#!/usr/bin/env python3
"""Tests for AI-written progress report summaries."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import test_app

NOW = datetime.now(timezone.utc)


class FakeWriter:
    def __init__(self, reply: str = "Ava is having a wonderful season.") -> None:
        self.reply = reply
        self.calls: list[tuple] = []

    def write(self, provider, settings, system, prompt):
        self.calls.append((provider, settings, system, prompt))
        if isinstance(self.reply, Exception):
            raise self.reply
        return app.clean_ai_text(self.reply)


class AiSummaryStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.ai_writer = FakeWriter()
        self.gold = self.store.list_teams()[0]["id"]
        self.blue = self.store.add_team({"name": "14U Blue", "sport": "Softball"})["id"]
        self.ava = self.store.add_player({"name": "Ava Martinez", "position": "Pitcher", "team_id": self.gold})["id"]
        self.store.add_skill("Hitting")
        skill = self.store.list_skills()[0]["id"]
        for days, score in ((40, 2), (2, 4)):
            self.store.data["ratings"].append(
                {"id": app.new_id("rating"), "player_id": self.ava, "skill_id": skill, "score": score,
                 "created_at": (NOW - timedelta(days=days)).isoformat()}
            )
        self.store.data["notes"].append(
            {"id": app.new_id("note"), "player_id": self.ava, "text": "Martinez worked hard on her swing today.",
             "created_at": (NOW - timedelta(days=3)).isoformat()}
        )
        self.store.update_stats(self.ava, {"pa": 10, "ab": 8, "h": 4, "bb": 2, "rbi": 3})

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_prompt_has_first_name_stats_and_notes_only(self) -> None:
        prompt = self.store.report_summary_prompt(self.ava, {"days": 30}, None)["prompt"]
        self.assertIn("Player: Ava (Pitcher, Softball)", prompt)
        self.assertNotIn("Martinez", prompt)
        self.assertIn("- worked hard on her swing today.", prompt)
        self.assertIn("Hitting: 4 (was 2, change +2)", prompt)
        self.assertIn("AVG .500", prompt)
        self.assertIn("positive, warm and encouraging", prompt)
        self.assertIn("developing player", prompt)
        with self.assertRaises(KeyError):
            self.store.report_summary_prompt(self.ava, {"days": 30}, {self.blue})

    def test_generate_needs_setup_then_saves_and_shows_on_report(self) -> None:
        with self.assertRaises(ValueError):
            self.store.generate_report_summary(self.ava, {"days": 30, "provider": "gemini"}, None)
        with self.assertRaises(ValueError):
            self.store.generate_report_summary(self.ava, {"days": 30, "provider": "chatgpt"}, None)
        self.store.update_ai_settings({"providers": {"gemini": {"key": "AIza-test", "model": "gemini-2.5-flash"}}})
        out = self.store.generate_report_summary(self.ava, {"days": 30, "provider": "gemini"}, None, "Coach")
        self.assertEqual(out["ai_summary"]["text"], "Ava is having a wonderful season.")
        self.assertEqual(out["ai_summary"]["provider_label"], "Google Gemini")
        provider, settings, system, facts = self.store.ai_writer.calls[0]
        self.assertEqual((provider, settings["key"]), ("gemini", "AIza-test"))
        self.assertNotIn("Martinez", facts)
        report = self.store.player_report(self.ava, 30)
        self.assertEqual(report["ai_summary"]["text"], "Ava is having a wonderful season.")
        self.assertNotIn("ai_summary", self.store.player_report(self.ava, 90))
        text = app.report_text(report, summary=True)
        self.assertIn("Ava is having a wonderful season.", text)

    def test_writer_errors_are_explained(self) -> None:
        self.store.update_ai_settings({"ollama_enabled": True})
        self.store.ai_writer = FakeWriter(ValueError("couldn't reach the AI service"))
        with self.assertRaisesRegex(ValueError, "Ollama on this computer couldn't write it: couldn't reach"):
            self.store.generate_report_summary(self.ava, {"days": 30, "provider": "ollama"}, None)

    def test_paste_edit_and_clear(self) -> None:
        out = self.store.save_report_summary(self.ava, {"days": 30, "text": ' "Ava shines." ', "provider": "chatgpt"}, None)
        self.assertEqual(out["ai_summary"], {**out["ai_summary"], "text": "Ava shines.", "provider": "chatgpt", "edited": False})
        out = self.store.save_report_summary(self.ava, {"days": 30, "text": "Ava really shines."}, None)
        self.assertTrue(out["ai_summary"]["edited"])
        self.assertEqual(out["ai_summary"]["provider"], "chatgpt")
        self.assertIsNone(self.store.save_report_summary(self.ava, {"days": 30, "text": ""}, None)["ai_summary"])
        self.assertNotIn("ai_summary", self.store.player_report(self.ava, 30))
        with self.assertRaises(ValueError):
            self.store.save_report_summary(self.ava, {"days": 30, "text": "x", "provider": "skynet"}, None)

    def test_settings_hide_keys_and_validate(self) -> None:
        settings = self.store.update_ai_settings(
            {"default": "groq", "providers": {"groq": {"key": "gsk_secret"}}, "ollama_url": "http://localhost:11434/"}
        )
        self.assertNotIn("gsk_secret", json.dumps(settings))
        groq = next(p for p in settings["providers"] if p["id"] == "groq")
        self.assertTrue(groq["has_key"] and groq["ready"])
        self.assertEqual((settings["default"], settings["ollama_url"]), ("groq", "http://localhost:11434"))
        chat = next(p for p in settings["providers"] if p["id"] == "chatgpt")
        self.assertTrue(chat["ready"])
        settings = self.store.update_ai_settings({"providers": {"groq": {"key": "", "clear_key": True}}})
        self.assertFalse(next(p for p in settings["providers"] if p["id"] == "groq")["has_key"])
        for bad in ({"default": "nope"}, {"providers": {"groq": {"key": "has space"}}}, {"providers": {"groq": {"model": "bad model!"}}},
                    {"ollama_url": "ftp://x"}, {"providers": {"chatgpt": {"key": "k"}}}):
            with self.assertRaises(ValueError):
                self.store.update_ai_settings(bad)


class AiWriterTests(unittest.TestCase):
    def test_request_shapes(self) -> None:
        writer = app.AiWriter()
        sent = []

        def fake_post(url, body, headers):
            sent.append((url, body, headers))
            if "googleapis" in url:
                return {"candidates": [{"content": {"parts": [{"text": "thinking", "thought": True}, {"text": "**Great** work."}]}}]}
            if "anthropic" in url:
                return {"content": [{"type": "text", "text": "Great work."}]}
            return {"choices": [{"message": {"content": "  Great work. "}}]}

        writer._post = fake_post
        self.assertEqual(writer.write("gemini", {"key": "k"}, "sys", "facts"), "Great work.")
        self.assertIn("models/gemini-2.5-flash:generateContent", sent[-1][0])
        self.assertEqual(sent[-1][2], {"x-goog-api-key": "k"})
        self.assertEqual(writer.write("anthropic", {"key": "k", "model": "claude-x"}, "sys", "facts"), "Great work.")
        self.assertEqual(sent[-1][1]["model"], "claude-x")
        self.assertEqual(writer.write("groq", {"key": "k"}, "sys", "facts"), "Great work.")
        self.assertEqual(sent[-1][0], "https://api.groq.com/openai/v1/chat/completions")
        self.assertEqual(writer.write("ollama", {"url": "http://127.0.0.1:11434"}, "sys", "facts"), "Great work.")
        self.assertEqual((sent[-1][0], sent[-1][2]), ("http://127.0.0.1:11434/v1/chat/completions", {}))
        for provider, url, model in (
            ("openai", "https://api.openai.com/v1/chat/completions", "gpt-4.1-mini"),
            ("xai", "https://api.x.ai/v1/chat/completions", "grok-3-mini"),
            ("mistral", "https://api.mistral.ai/v1/chat/completions", "mistral-small-latest"),
            ("deepseek", "https://api.deepseek.com/v1/chat/completions", "deepseek-chat"),
        ):
            self.assertEqual(writer.write(provider, {"key": "paid"}, "sys", "facts"), "Great work.")
            self.assertEqual((sent[-1][0], sent[-1][1]["model"], sent[-1][2]), (url, model, {"Authorization": "Bearer paid"}))
        with self.assertRaises(ValueError):
            writer.write("chatgpt", {}, "sys", "facts")

    def test_every_provider_has_a_group(self) -> None:
        self.assertEqual({m["group"] for m in app.AI_PROVIDERS.values()}, {"free", "paid"})
        paid = [k for k, m in app.AI_PROVIDERS.items() if m["group"] == "paid"]
        self.assertEqual(paid, ["openai", "anthropic", "xai", "mistral", "deepseek"])


class AiSummaryHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    sign_out = test_app.HttpTests.sign_out

    def test_routes_and_permissions(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        status, player = self.call("POST", "/api/players", {"name": "Ava Martinez", "position": "Pitcher", "team_id": teams["teams"][0]["id"]})
        pid = player["id"]
        status, settings = self.call("GET", "/api/ai")
        self.assertEqual(status, 200)
        self.assertIn("chatgpt", {p["id"] for p in settings["providers"]})
        status, out = self.call("POST", f"/api/players/{pid}/report-summary/prompt", {"days": 30})
        self.assertEqual(status, 200)
        self.assertIn("Player: Ava", out["prompt"])
        status, out = self.call("PUT", f"/api/players/{pid}/report-summary", {"days": 30, "text": "Ava is great.", "provider": "claude_web"})
        self.assertEqual((status, out["ai_summary"]["provider_label"]), (200, "Claude"))
        status, report = self.call("GET", f"/api/players/{pid}/report?days=30")
        self.assertEqual(report["ai_summary"]["text"], "Ava is great.")
        status, _ = self.call("PUT", "/api/ai", {"default": "claude_web"})
        self.assertEqual(status, 200)
