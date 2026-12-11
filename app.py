#!/usr/bin/env python3
"""idev — a tiny local web app for softball player development.

No packages to install. From this folder run:

    python3 app.py

Then open http://127.0.0.1:8765 in your browser.
"""

from __future__ import annotations

import base64
import email.utils
import imaplib
import csv
import functools
import hashlib
import hmac
import html
import http.client
import io
import ipaddress
import json
import math
import os
import platform
import re
import secrets
import shutil
import smtplib
import socket
import ssl
import subprocess
import sys
import threading
import time
import traceback
import uuid
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlencode, urljoin, urlparse
import urllib.error
import urllib.request

import bounce_check
import drill_library
import email_check
import instance_config
import letter_import
import public_tunnel
import qr_code
import site_backup
from app_identity import APP_NAME
from drill_library import DRILL_CATEGORIES, DRILL_CATEGORY_LABELS
from email.message import EmailMessage

ROOT = Path(__file__).resolve().parent
STATIC_DIR = (ROOT / "static").resolve()
MAX_BODY_BYTES = 256 * 1024
MAX_NAME_LEN = 80
MAX_NOTE_LEN = 2000
# Coach notes are grouped by the dashboard card they belong to. Legacy notes
# without a category are treated as "focus" (where notes first lived).
NOTE_CATEGORIES = ("focus", "top", "profile")
DEFAULT_NOTE_CATEGORY = "focus"
MAX_ACTIVITY_LEN = 200
MAX_ACTIVITY = 50
# Coach-to-player alarms (reminders/alerts) and coach messages. Both are
# broadcast from a coach; recipients (players) track per-item read state.
MAX_ALARM_LEN = 500
# Reminder audiences without player recipients, and the scheduling choices.
ALARM_NON_PLAYER_TARGETS = ("staff", "staff_members", "contacts")
ALARM_REPEATS = ("day", "week")
ALARM_FOLLOW_UP_DAYS = (0, 1, 2, 3, 7)
ALARM_MAX_AHEAD_DAYS = 366
ALARM_MAX_PICKED = 200
# Fees and payments.
MAX_FEES = 500
MAX_FEE_TITLE_LEN = 120
MAX_FEE_INSTALLMENTS = 12
MAX_FEE_AMOUNT = 10_000_000  # cents
MAX_FEE_RECENT = 200
MAX_FEE_REPORTS = 5
FEE_APP_METHODS = ("venmo", "zelle", "paypal", "cashapp")
FEE_METHODS = ("cash", "check", *FEE_APP_METHODS, "card", "online", "other")
FEE_ACCESS_LEVELS = ("none", "view", "manage")
FEE_SIBLING_ORDERS = ("oldest", "youngest", "alpha")
MAX_FEE_LINKS = 6
# What view-only staff see: paid/due/overdue per player, every amount, or
# only the team totals.
FEE_STAFF_VIEWS = ("status", "amounts", "totals")
FEE_METHOD_NAMES = {"cash": "Cash", "check": "Check", "venmo": "Venmo", "zelle": "Zelle", "paypal": "PayPal", "cashapp": "Cash App", "card": "Card", "online": "Online", "other": "Other"}
FEE_STATUS_NAMES = {"paid": "Paid", "partial": "Part paid", "due": "Due", "overdue": "Overdue", "waived": "Waived"}
CARD_SESSION_SECONDS = 60 * 60  # Stripe allows 30 minutes to 24 hours
STRIPE_API = "https://api.stripe.com/v1"
GOAL_KINDS = ("metric", "skill", "free")
GOAL_STATUSES = ("active", "done", "dropped")
MAX_GOAL_STEPS = 12
MAX_GOALS_PER_PLAYER = 40
MAX_GOAL_SUGGESTIONS = 5
MAX_SELF_RATINGS = 200
MAX_SELF_RATING_VIEW = 30
MAX_CHECKIN_REQUESTS = 500
CHECKIN_OPEN_DAYS = 10
CHECKIN_EVERY = ("off", "week", "2weeks", "game")
CHECKIN_KINDS = ("skills", "checkin", "both")
CHECKIN_QUESTIONS = ("effort", "confidence", "practice")
MAX_TRYOUTS = 100
MAX_TRYOUT_ENTRIES = 400
MAX_TRYOUT_REACH = 4
MAX_RUBRIC_ITEMS = 20
TRYOUT_ITEM_KINDS = ("score", "number")
TRYOUT_OFFER_STATUSES = ("", "offered", "accepted", "declined", "not_selected")
TRYOUT_SEND_KINDS = ("offer", "cut", "message")
# Made-the-team and not-selected letters come from a head coach: the main
# coach login, or staff whose role is one of these on the tryout's team.
TRYOUT_LETTER_KINDS = ("offer", "cut")
HEAD_COACH_ROLES = ("head coach", "co-head coach")
TRYOUT_TEMPLATE_KINDS = ("offer", "cut", "general")
TEMPLATE_KIND_LABELS = {"offer": "Tryouts: made the team", "cut": "Tryouts: did not make the team", "general": "Other club email"}
DEFAULT_GREETING = "Dear {family},"
MAX_TRYOUT_TEMPLATES = 40
MAX_TRYOUT_TEMPLATE_LOG = 500
MAX_TRYOUT_HISTORY = 50
# Template fields: (key, label, max length, keeps line breaks).
# Images pasted into a template's letter sit in its text as [image:ID] and
# are mailed inline. WebP is left out because Outlook can't show it.
TEMPLATE_IMAGE_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif"}
MAX_TEMPLATE_IMAGE_BYTES = 3 * 1024 * 1024
TEMPLATE_IMAGE_RE = re.compile(r"\[image:(timg-[0-9a-f]{24})\]")
TEMPLATE_BODY_LIMIT = 5000
TRYOUT_TEMPLATE_FIELDS = (
    ("team_name", "Team name", 120, False),
    ("subject", "Subject", 150, False),
    ("greeting", "Greeting", 120, False),
    ("body", "Letter", TEMPLATE_BODY_LIMIT, True),
    ("text", "Text message", 280, True),
    ("closing", "Closing", 60, False),
    ("sign_name", "Signature name", 80, False),
    ("sign_title", "Signature title", 120, False),
    ("sign_phone", "Signature phone", 40, False),
    ("sign_email", "Signature email", 160, False),
    ("foot_address", "Footer address", 160, True),
    ("foot_phone", "Footer phone", 40, False),
    ("foot_email", "Footer email", 160, False),
    ("foot_website", "Footer website", 120, False),
)
TRYOUT_TEMPLATE_TOKENS = (
    ("{player}", "Player's first name"),
    ("{player_full}", "Player's full name"),
    ("{family}", "Parents' and player's first names, e.g. Alex, Sam and Jordan"),
    ("{team}", "Team name saved with the template (you can change it when sending)"),
    ("{tryout}", "Tryout name"),
    ("{tryout_date}", "Tryout date"),
    ("{club}", "Club name"),
    ("{coach}", "Whoever sends it"),
)
_TRYOUT_LETTER_SHARED = {
    "greeting": "Dear {family},",
    "closing": "Best regards,",
    "sign_name": "Tom Harrop",
    "sign_title": "Head Coach, Alpha 12U, 1st Year",
    "sign_phone": "916-871-9536",
    "sign_email": "tharrop@yahoo.com",
    "foot_address": "4819 Golden Foothills Pkwy\nEl Dorado Hills, CA 95762",
    "foot_phone": "916-999-5815",
    "foot_email": "AlphaAthleticsEDH@gmail.com",
    "foot_website": "www.AlphaAthleticsEDH.com",
}
DEFAULT_TRYOUT_TEMPLATES = (
    {
        "id": "tpl-made-the-team",
        "kind": "offer",
        "name": "Made the team",
        "subject": "Congratulations, {player}! Welcome to {team}",
        "body": (
            "Congratulations! We are excited to let you know that {player} has been selected for our {team} team!\n\n"
            "Thank you so much for taking the time to attend our {tryout} this week. We truly appreciated seeing {player} "
            "compete and showcase her skills. She demonstrated great effort and a positive attitude throughout the session.\n\n"
            "We look forward to working with her as we build this new team together.\n\n"
            "More details about our Fall Ball practice schedule, tournaments and what to expect will be sent out after you "
            "sign the Fall Ball Alpha Contract. In the meantime, if you have any questions, please don’t hesitate to reach "
            "out. The contract should be arriving via e-mail shortly.\n\n"
            "Again, congratulations — we’re thrilled to have {player} on the team!"
        ),
        "text": "Congratulations! {player} has been selected for {team}. Check your email for details.",
        **_TRYOUT_LETTER_SHARED,
    },
    {
        "id": "tpl-not-selected",
        "kind": "cut",
        "name": "Did not make the team",
        "subject": "{club} tryout results for {player}",
        "body": (
            "Thank you so much for taking the time to attend our {tryout} this week. We truly appreciated seeing {player} "
            "compete and showcase her skills.\nShe demonstrated great effort and a positive attitude throughout the session.\n\n"
            "After careful evaluation of all the athletes, we have made the difficult decision to move forward with a roster "
            "that best fits our team needs at this time.\n\n"
            "Unfortunately, {player} did not make the final roster for this season.\n\n"
            "That said, we believe {player} has a lot of potential and would love to see her continue developing.\n"
            "We invite her to train with us at our Alpha facility, where she can work on specific skills like catcher "
            "mechanics, fielding footwork, and arm strength.\n"
            "With our skilled coaches in a supportive environment many of our players have improved significantly through "
            "our training programs and earned spots on future teams.\n\n"
            "Please feel free to reach out if you would like any specific feedback on areas to focus on or more information "
            "about our training sessions and schedules.\n\n"
            "Thank you again for your interest in our program. We wish {player} all the best and hope to see her training with us soon!"
        ),
        "text": "Thank you for bringing {player} to tryouts. Unfortunately {player} did not make the final roster this season. Check your email for details.",
        **_TRYOUT_LETTER_SHARED,
    },
)
# Evaluators this far apart on a 1-5 item are flagged on the board.
TRYOUT_DISAGREE = 2
TRYOUT_SIGNUPS_PER_HOUR = 20
DEFAULT_TRYOUT_RUBRIC = (
    {"name": "Hitting", "kind": "score", "weight": 1},
    {"name": "Fielding", "kind": "score", "weight": 1},
    {"name": "Throwing", "kind": "score", "weight": 1},
    {"name": "Speed", "kind": "score", "weight": 1},
    {"name": "Coachability", "kind": "score", "weight": 1},
    {"name": "60 yard time", "kind": "number", "unit": "s", "higher_better": False},
)
MAX_MESSAGE_LEN = 2000
MAX_MESSAGE_FILE_BYTES = 10 * 1024 * 1024
# Mail servers cap a whole message (Yahoo and Gmail at 25 MB), and attachments grow by a third when encoded.
MAX_EMAIL_FILE_BYTES = 15 * 1024 * 1024
MAX_MESSAGE_RESOURCES = 5
MAX_FAMILY_STARTS_PER_DAY = 10
MESSAGE_FILE_TYPES = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".webp": "image/webp",
}
MESSAGE_UPLOAD_TOKEN_RE = re.compile(r"[0-9a-f]{32}\.(?:pdf|jpg|jpeg|png|gif|webp)")
MESSAGE_UPLOAD_KEEP_HOURS = 24
MAX_BROADCASTS = 500
# Team channel: one group chat per team (a team is one season). Posts past the
# cap drop off the oldest end, like broadcast messages.
MAX_CHANNEL_POSTS = 1000
MAX_CHANNEL_NOTES = 200
CHANNEL_RATE_POSTS = 20
CHANNEL_RATE_SECONDS = 600
# Someone who never opened a team's channel sees at most this much as unread.
CHANNEL_UNREAD_DAYS = 30
# Reports compare each player's ratings now with where they stood at the start
# of the chosen period. A player not rated for this long needs attention.
REPORT_PERIODS = (7, 30, 60, 90, 180, 365)
REPORT_STALE_DAYS = 21
MAX_REPORT_SENDS = 200
MAX_REPORT_NOTE_LEN = 600
REPORT_DESIGNS = ("classic", "team", "matchday", "scoreboard", "playercard", "diamond")
REPORT_COUNT_KEYS = ("gp", "pa", "ab", "h", "doubles", "triples", "hr", "r", "rbi", "bb", "so", "sb", "po", "a", "e")
REPORT_RATE_KEYS = ("avg", "obp", "slg", "ops", "fpct")


def report_stat_view(counts: dict) -> dict:
    computed = compute_game_stats(counts)
    return {**{k: counts.get(k, 0) for k in REPORT_COUNT_KEYS}, **{k: computed.get(k) for k in REPORT_RATE_KEYS}}


REPORT_IDS = (
    "overview", "attendance", "paperwork", "fundraising", "coverage", "skills", "improved", "attention", "stats",
    "measurables", "depth", "activity", "messages", "progress", "trends", "season",
)
MAX_SAVED_REPORTS = 100
MAX_SAVED_REPORT_NAME = 80
MAX_REPORT_SCHEDULES = 30
REPORT_SCHEDULE_FREQUENCIES = ("weekly", "monthly")
REPORT_SCHEDULER_SECONDS = 60
REPORT_SCHEDULE_RUNS = 10
# Trend chart points: (period in days, days per point).
REPORT_TREND_STEPS = {7: 1, 30: 7, 60: 7, 90: 7, 180: 30, 365: 30}
MESSAGE_AUDIENCES = ("team", "staff", "player", "players", "staff_member", "staff_members")
MAX_REPLY_LEN = 1000
MAX_REPLIES = 300
MAX_TEXT_LEN = 320
# Resources page: rule books, league documents, waivers, training videos and
# links. Uploaded files live beside the data file in resource_files/.
RESOURCE_CATEGORIES = ("rulebook", "league", "waiver", "equipment", "training", "link", "other")
RESOURCE_CATEGORY_LABELS = {
    "rulebook": "Rule book",
    "league": "League document",
    "waiver": "Waiver or form",
    "equipment": "Uniform or equipment item",
    "training": "Training video",
    "link": "Link",
    "other": "Other",
}
MAX_RESOURCES = 500
# Coaches can add their own categories to either library. Their ids start
# with "x-" so they can never collide with a built-in category.
MAX_CUSTOM_CATEGORIES = 30
MAX_CATEGORY_LABEL_LEN = 40
CATEGORY_ID_RE = r"x-[a-z0-9-]{1,40}"
# Drills & Plans keeps plans in these built-in categories; drills from a
# deleted category can't be moved into them.
PLAN_CATEGORIES = ("practice", "workout", "program")
# Drills & Plans reuses the resource machinery as a second library with its
# own categories, plus programs: ordered bundles of its files.
RESOURCE_LIBRARIES = {"resources": RESOURCE_CATEGORIES, "drills": DRILL_CATEGORIES}
RESOURCE_LIBRARY_PAGES = {"resources": "Resources", "drills": "Drills & Plans"}
MAX_PROGRAMS = 100
MAX_PROGRAM_ITEMS = 60
MAX_PROGRAM_DESC_LEN = 800
MAX_PROGRAM_LABEL_LEN = 120
MAX_PRACTICE_PLANS = 1000
MAX_PLAN_BLOCKS = 40
MAX_PLAN_STATIONS = 8
MAX_PLAN_GROUPS = 8
MAX_PLAN_TITLE_LEN = 120
MAX_PLAN_NOTE_LEN = 1000
# Premade practice templates coaches can start from; never stored.
STARTER_PLANS = {
    "starter-hitting": {
        "title": "Hitting day",
        "notes": "Three hitting stations; groups rotate every 12 minutes.",
        "blocks": [
            {"kind": "team", "minutes": 10, "title": "Dynamic warm-up and throwing", "skill": "Throwing"},
            {"kind": "stations", "minutes": 12, "title": "Hitting stations", "stations": [
                {"title": "Tee work", "skill": "Hitting", "notes": "High and low tee, 10 swings each"},
                {"title": "Soft toss", "skill": "Hitting", "notes": "Front toss, focus on staying through the ball"},
                {"title": "Live BP", "skill": "Hitting", "notes": "5 swings plus 2 bunts per round"},
            ]},
            {"kind": "team", "minutes": 10, "title": "Bunting and slap drills", "skill": "Bunting"},
            {"kind": "team", "minutes": 10, "title": "Base running: home to first", "skill": "Base running"},
            {"kind": "team", "minutes": 5, "title": "Team talk and stretch"},
        ],
    },
    "starter-defense": {
        "title": "Defense day",
        "notes": "Infield, outfield and catcher work in stations, then team defense.",
        "blocks": [
            {"kind": "team", "minutes": 10, "title": "Warm-up and partner throwing", "skill": "Throwing"},
            {"kind": "stations", "minutes": 12, "title": "Position stations", "stations": [
                {"title": "Infield ground balls", "skill": "Fielding"},
                {"title": "Outfield fly balls and crow hops", "skill": "Fielding"},
                {"title": "Pitchers and catchers", "skill": "Pitching"},
            ]},
            {"kind": "team", "minutes": 15, "title": "Team defense: bunt coverage and cutoffs", "skill": "Game IQ"},
            {"kind": "team", "minutes": 10, "title": "Situational scrimmage", "skill": "Game IQ"},
            {"kind": "team", "minutes": 5, "title": "Team talk and stretch"},
        ],
    },
    "starter-pregame": {
        "title": "Pre-game warm-up",
        "notes": "Starts about 60 minutes before first pitch.",
        "blocks": [
            {"kind": "team", "minutes": 10, "title": "Jog, dynamic stretch and band work"},
            {"kind": "team", "minutes": 10, "title": "Throwing progression", "skill": "Throwing"},
            {"kind": "stations", "minutes": 8, "title": "Warm-up stations", "stations": [
                {"title": "Tee and front toss", "skill": "Hitting"},
                {"title": "Infield and outfield reps", "skill": "Fielding"},
                {"title": "Pitcher and catcher warm-up", "skill": "Pitching"},
            ]},
            {"kind": "team", "minutes": 10, "title": "Infield/outfield on the field", "skill": "Fielding"},
            {"kind": "team", "minutes": 5, "title": "Lineup and game plan"},
        ],
    },
}
STORE_KINDS = ("item", "fundraiser")
STORE_CATEGORIES = ("uniforms", "equipment", "workout", "other")
STORE_CATEGORY_LABELS = {
    "uniforms": "Uniforms & spirit wear",
    "equipment": "Equipment",
    "workout": "Workout & training gear",
    "other": "Other",
}
MAX_STORE_ENTRIES = 300
MAX_STORE_PRICE_LEN = 40
MAX_STORE_MONEY = 10_000_000
# One photo per store item or fundraiser, kept beside the data file in
# store_files/. Raster formats only: SVG can carry script.
MAX_STORE_IMAGE_BYTES = 8 * 1024 * 1024
STORE_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}
STORE_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".gif")
# Player photos are kept at full quality for websites and social posts.
MAX_PLAYER_PHOTO_BYTES = 25 * 1024 * 1024
MAX_PLAYER_THUMB_BYTES = 1024 * 1024
CARD_TEMPLATES = ("lightning", "classic", "clean")
CARD_STAT_KEYS = ("avg", "obp", "slg", "ops", "gp", "ab", "h", "r", "rbi", "hr", "doubles", "triples", "bb", "so", "sb", "fpct")
CARD_DEFAULT_STATS = ("hr", "avg", "rbi", "sb")
# What a Canva template field can be filled with.
CARD_FIELD_SOURCES = (
    "name", "first_name", "last_name", "number", "position", "team", "sport", "season", "tagline", "grad_year", "photo",
) + CARD_STAT_KEYS
MAX_CARD_TEMPLATES = 12
MAX_SAVED_CARD_BYTES = 15 * 1024 * 1024
PLAYER_PHOTO_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
# Club branding: one set per install, editable in Admin. Logos are raster
# only (SVG can carry script) and are served to the login page, so keep
# them small.
BRAND_DEFAULTS = {
    "club_name": "Alpha",
    "primary": "#f7931e",
    "secondary": "#34d399",
    "accent": "#fdcb0e",
    "mode": "dark",
}
BRAND_COLORS = ("primary", "secondary", "accent")
BRAND_MODES = ("dark", "light")
BRAND_IMAGES = ("logo", "logo_light", "icon")
BRAND_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MAX_BRAND_IMAGE_BYTES = 2 * 1024 * 1024
MAX_CLUB_NAME = 60
SOCIAL_KINDS = ("post", "newsletter")
SOCIAL_CHANNELS = ("app", "facebook", "instagram", "tiktok", "x", "linkedin")
SOCIAL_TARGETS = ("everyone", "players", "staff", "public")
MAX_SOCIAL_POSTS = 300
MAX_SOCIAL_TITLE = 120
MAX_SOCIAL_BODY = 5000
MAX_SOCIAL_TAGS = 300
# Saved social accounts. Facebook Pages, X and LinkedIn let a self-hosted app
# post with keys the account owner creates; Instagram and TikTok don't, so
# those are always shared by hand.
SOCIAL_ACCOUNT_PLATFORMS = ("facebook", "instagram", "tiktok", "x", "linkedin")
SOCIAL_DIRECT_FIELDS = {
    "facebook": ("page_id", "token"),
    "x": ("api_key", "api_secret", "access_token", "access_secret"),
    "linkedin": ("author", "token"),
}
SOCIAL_PLATFORM_LABELS = {"facebook": "Facebook", "instagram": "Instagram", "tiktok": "TikTok", "x": "X", "linkedin": "LinkedIn"}
MAX_SOCIAL_ACCOUNTS = 40
MAX_SOCIAL_SECRET_LEN = 2000
SOCIAL_POST_TIMEOUT = 20
X_TEXT_LIMIT = 280
X_LINK_LEN = 23
FACEBOOK_GRAPH_VERSION = os.environ.get("IDEV_FACEBOOK_GRAPH_VERSION", "v23.0")
LINKEDIN_API_VERSION = os.environ.get("IDEV_LINKEDIN_VERSION", "202610")
# AI-written report summaries. "chat" providers are free websites: the app
# builds the prompt and the coach pastes the reply back. "api" providers are
# called by the server with a key saved in AI settings (Ollama needs no key).
AI_PROVIDERS = {
    "chatgpt": {"label": "ChatGPT (free website)", "kind": "chat", "group": "free", "url": "https://chatgpt.com/?q={q}"},
    "claude_web": {"label": "Claude (free website)", "kind": "chat", "group": "free", "url": "https://claude.ai/new?q={q}"},
    "gemini_web": {"label": "Gemini (free website)", "kind": "chat", "group": "free", "url": "https://gemini.google.com/app"},
    "copilot": {"label": "Microsoft Copilot (free website)", "kind": "chat", "group": "free", "url": "https://copilot.microsoft.com/?q={q}"},
    "gemini": {"label": "Google Gemini (free or paid API key)", "kind": "api", "group": "free", "model": "gemini-2.5-flash", "key": True},
    "groq": {"label": "Groq (free API key)", "kind": "api", "group": "free", "model": "llama-3.3-70b-versatile", "key": True},
    "ollama": {"label": "Ollama on this computer (free)", "kind": "api", "group": "free", "model": "llama3.2", "key": False},
    "openai": {"label": "OpenAI ChatGPT (paid API key)", "kind": "api", "group": "paid", "model": "gpt-4.1-mini", "key": True},
    "anthropic": {"label": "Anthropic Claude (paid API key)", "kind": "api", "group": "paid", "model": "claude-haiku-4-5", "key": True},
    "xai": {"label": "xAI Grok (paid API key)", "kind": "api", "group": "paid", "model": "grok-3-mini", "key": True},
    "mistral": {"label": "Mistral (paid API key)", "kind": "api", "group": "paid", "model": "mistral-small-latest", "key": True},
    "deepseek": {"label": "DeepSeek (paid API key)", "kind": "api", "group": "paid", "model": "deepseek-chat", "key": True},
}
AI_DEFAULT_PROVIDER = "chatgpt"
AI_OLLAMA_URL = "http://127.0.0.1:11434"
AI_TIMEOUT = 60
MAX_AI_KEY_LEN = 500
MAX_REPORT_SUMMARY_LEN = 1500
MAX_REPORT_SUMMARIES = 5000
AI_MODEL_RE = re.compile(r"[A-Za-z0-9._:/-]{1,100}")
MAX_STORE_REMINDERS = 10
STORE_SCHEDULER_SECONDS = 60
BOUNCE_SCHEDULER_SECONDS = 300
BOUNCE_CHECK_HOURS = 1
# Deleted resources sit in "Recently deleted" this long before they (and their
# files) are removed for good.
RESOURCE_RETENTION_DAYS = 30
# Added once to every install; each key is remembered in data["seeded"] so a
# coach who deletes one doesn't see it come back.
STARTER_RESOURCES = (
    {
        "seed": "usas-rulebook-2026",
        "title": "2026 USA Softball Official Rule Book",
        "category": "rulebook",
        "url": "https://www.usasoftball.com/wp-content/uploads/sites/120/2026/01/1-12-2026-Rule-Book.pdf",
        "notes": "The official playing rules (dated 1-12-2026), including the 2026 rule changes, field "
        "dimensions and the Rules Supplement. Older editions and rule-change notes are on "
        "usasoftball.com/official-rulebook.",
        "pinned": True,
    },
    {
        "seed": "ast-rules-2026",
        "title": "All Star Tournaments (AST) Fastpitch Rules 2026",
        "category": "rulebook",
        "url": "https://allstartournaments.com/fastpitch/wp-content/uploads/2026/04/Rules-Updated-2026.pdf",
        "notes": "AST house rules: 75-minute time limit, pool ties stand, bracket ties use the "
        "International Tiebreaker, run rules 12/3, 10/4, 8/5, mandatory courtesy runner for the "
        "catcher with two outs, and pool-play seeding tiebreakers.",
        "pinned": True,
    },
    {
        "seed": "usas-nfhs-ncaa-differences-2026",
        "title": "2026 Rule Differences: USA Softball vs NFHS vs NCAA",
        "category": "rulebook",
        "url": "https://www.usasoftball.com/wp-content/uploads/sites/120/2026/01/Copy-of-Copy-of-2026-USA-NFHS-and-NCAA-Rule-Changes-1-1-2026.pdf",
        "notes": "Side-by-side chart of where the three rule books differ. Handy because many travel "
        "tournaments play NFHS (high school) rules instead of USA Softball.",
        "pinned": False,
    },
    {
        "seed": "usas-certified-bats",
        "title": "USA Softball Certified Bats & Equipment",
        "category": "equipment",
        "url": "https://www.usasoftball.com/certified-equipment/",
        "notes": "Look up approved bats, balls and grips, and download the Non-Approved Bat List. "
        "Check new bats here before tournaments that use USA Softball equipment rules.",
        "pinned": False,
    },
    {
        "seed": "medical-release-form",
        "title": "Player Medical Release Form (template)",
        "category": "waiver",
        "url": "https://www.littleleague.org/downloads/medical-release-form/",
        "notes": "A standard parent/guardian medical release: emergency contacts, physician, insurance, "
        "allergies and medications. Collect one per player and keep copies in the team binder for "
        "every game and tournament. Use your own league's form if it has one.",
        "pinned": False,
    },
    {
        "seed": "cdc-heads-up-coaches",
        "title": "CDC HEADS UP: Concussion Training for Youth Coaches",
        "category": "other",
        "url": "https://www.cdc.gov/heads-up/training/youth-sports.html",
        "notes": "Free 30-minute online course (CDC TRAIN account required) on spotting a possible "
        "concussion, removing a player from play, and safe return to play. Many states and leagues "
        "require it for coaches.",
        "pinned": False,
    },
    {
        "seed": "coaching-youth-softball-drills",
        "title": "Coaching Youth Softball: Drill Videos & 12U Practice Plans",
        "category": "training",
        "url": "https://www.coachingyouthsoftball.com/",
        "notes": "Free drill videos for hitting, throwing, fielding and pitching, plus season-long "
        "practice plans by age group (including 12U).",
        "pinned": False,
    },
)
MAX_RESOURCE_TITLE_LEN = 120
MAX_RESOURCE_NOTES_LEN = 1000
MAX_RESOURCE_URL_LEN = 2000
MAX_FLAG_NOTE_LEN = 300
MAX_RESOURCE_BYTES = int(float(os.environ.get("IDEV_MAX_UPLOAD_MB", "100")) * 1024 * 1024)
# Only types a browser can't run as script in this site's origin; HTML and SVG
# are deliberately absent. The flag says whether to open in the browser.
RESOURCE_FILE_TYPES = {
    ".pdf": ("application/pdf", True),
    ".doc": ("application/msword", False),
    ".docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", False),
    ".xls": ("application/vnd.ms-excel", False),
    ".xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", False),
    ".ppt": ("application/vnd.ms-powerpoint", False),
    ".pptx": ("application/vnd.openxmlformats-officedocument.presentationml.presentation", False),
    ".odt": ("application/vnd.oasis.opendocument.text", False),
    ".rtf": ("application/rtf", False),
    ".txt": ("text/plain; charset=utf-8", True),
    ".csv": ("text/csv; charset=utf-8", False),
    ".jpg": ("image/jpeg", True),
    ".jpeg": ("image/jpeg", True),
    ".png": ("image/png", True),
    ".gif": ("image/gif", True),
    ".webp": ("image/webp", True),
    ".heic": ("image/heic", False),
    ".mp4": ("video/mp4", True),
    ".m4v": ("video/mp4", True),
    ".mov": ("video/quicktime", True),
    ".webm": ("video/webm", True),
    ".mp3": ("audio/mpeg", True),
    ".m4a": ("audio/mp4", True),
}
MAX_SKILL_LEN = 40
MAX_ROSTER_PLAYERS = 200
MAX_ROSTER_TEXT_BYTES = 200 * 1024
MAX_DRILLS = 10
MAX_DRILL_NAME_LEN = 80
MAX_DRILL_FREQ_LEN = 60
MAX_DRILL_LINK_LEN = 300
MAX_RECORDS = 50
SPORTS = ("Softball", "Baseball")
DEFAULT_SPORT = "Softball"
MAX_TEAMS = 50
# Schedule events always belong to one whole team; there is no per-player
# invite list.
EVENT_TYPES = ("practice", "game", "tournament", "training", "scrimmage")
EVENT_RSVP = ("yes", "no")
MAX_EVENTS = 5000
MAX_EVENT_DAYS = 14
MAX_EVENT_TITLE_LEN = 100
MAX_EVENT_LOCATION_LEN = 120
MAX_EVENT_NOTES_LEN = 1000
# GameChanger has no API, but every team schedule can be shared as a calendar
# subscription link (iCalendar). Games pulled from it are owned by GameChanger:
# read-only here, refreshed on sync, and marked cancelled when they disappear.
CALENDAR_SOURCE = "gamechanger"
MAX_CALENDAR_URL_LEN = 2000
MAX_CALENDAR_BYTES = 2 * 1024 * 1024
MAX_CALENDAR_EVENTS = 1000
CALENDAR_FETCH_TIMEOUT = 20
CALENDAR_SYNC_HOURS = float(os.environ.get("IDEV_CALENDAR_SYNC_HOURS", "3"))
CALENDAR_HOUR_CHOICES = (0, 1, 3, 6, 12, 24)
CALENDAR_SCHEDULER_SECONDS = 60
MAX_CALENDARS = 100
MAX_CALENDAR_NAME = 80
CALENDAR_ALLOW_PRIVATE = os.environ.get("IDEV_CALENDAR_ALLOW_PRIVATE") == "1"
# Fundraiser logos are looked up on the fundraiser's site in the background.
LOGO_FETCH_TIMEOUT = 5
LOGO_MAX_REDIRECTS = 3
MAX_LOGO_PAGE_BYTES = 1024 * 1024
MAX_LOGO_BYTES = 512 * 1024
LOGO_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif", "image/webp": ".webp",
              "image/x-icon": ".ico"}
# Test-only: lets the logo lookup reach loopback/private hosts so browser tests
# can serve a fixture site locally. Never set this on a real install.
LOGO_ALLOW_PRIVATE = os.environ.get("IDEV_ALLOW_PRIVATE_FETCH") == "1"
# Numeric performance metrics that track a personal record (PR). "higher_better"
# marks speed/velocity (a new max is a PR); time metrics improve as they drop.
PR_METRICS = {
    "exit_velo": {"label": "Exit Velo", "unit": "MPH", "higher_better": True},
    "pitch_velo": {"label": "Velocity", "unit": "MPH", "higher_better": True},
    "throw_speed": {"label": "IF Velo", "unit": "MPH", "higher_better": True},
    "distance": {"label": "Distance", "unit": "Feet", "higher_better": True},
    "base_time": {"label": "Home to first", "unit": "s", "higher_better": False},
}
# Dated history behind each measurement, for the trend charts.
MAX_METRIC_HISTORY = 600
MAX_CUSTOM_METRICS = 20
MAX_CUSTOM_METRIC_VALUE = 100000
MAX_TESTING_ROWS = 200
# Keep this many timestamped snapshots in data_backups/ so an accidental
# deletion or corruption of the data file never loses the roster.
MAX_BACKUPS = int(os.environ.get("IDEV_MAX_BACKUPS", "40"))
# Largest backup file Site Admin → Backups accepts for a restore upload.
MAX_RESTORE_BYTES = int(float(os.environ.get("IDEV_MAX_RESTORE_MB", "4096")) * 1024 * 1024)
BACKUP_SCHEDULER_SECONDS = 60
BACKUP_LOCATION_NAMES = {"local": "This computer", "onedrive": "OneDrive", "google": "Google Drive", "folder": "Another folder"}
MAX_BACKUP_LOCATIONS = 6
BACKUP_FREQUENCY_LABELS = {"daily": "Every day", "weekly": "Every week", "monthly": "Every month", "off": "Not scheduled"}
# A scheduled backup that fails (say OneDrive isn't running) tries again this soon.
BACKUP_RETRY = timedelta(hours=1)
BACKUP_HISTORY = 30
BEFORE_RESTORE_KEEP = 3
try:
    instance_config.apply(instance_config.load(ROOT))
except instance_config.InstanceError as exc:
    raise SystemExit(str(exc)) from exc
# Which organization this copy is for (from instance.json); "" for a single copy.
INSTANCE_NAME = os.environ.get("IDEV_INSTANCE", "").strip()
HOST = os.environ.get("IDEV_HOST", "0.0.0.0")
PORT = int(os.environ.get("IDEV_PORT", "8765"))
DATA_DIR_NAME = "idev data"
# The ready-made backup folders (this computer, OneDrive, Google Drive) are
# per organization too, so two copies never share one restore list.
BACKUP_FOLDER_NAME = (
    f"{site_backup.BACKUP_FOLDER_NAME} - {INSTANCE_NAME}" if INSTANCE_NAME else site_backup.BACKUP_FOLDER_NAME
)
# Where data lived before it moved out of the program folder; moved on first run.
LEGACY_DATA_PATH = ROOT / "data.json"


def default_data_path(home: Path | None = None, instance: str = "") -> Path:
    """The coach's data lives outside the program folder so updates or a fresh
    download never touch it. Windows often redirects Documents into OneDrive.
    Each organization's copy gets its own folder."""
    home = home or Path.home()
    folder = f"{DATA_DIR_NAME} - {instance}" if instance else DATA_DIR_NAME
    for documents in (home / "Documents", home / "OneDrive" / "Documents"):
        if documents.is_dir():
            return documents / folder / "data.json"
    return home / folder / "data.json"


def migrate_legacy_data(target: Path, legacy: Path = LEGACY_DATA_PATH) -> bool:
    """Copy data.json and data_backups/ from the program folder to `target`'s
    folder, the first time only. The old file is renamed, not deleted."""
    if target.exists() or not legacy.is_file():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(legacy, target)
    old_backups = legacy.parent / "data_backups"
    if old_backups.is_dir():
        shutil.copytree(old_backups, target.parent / "data_backups", dirs_exist_ok=True)
    legacy.rename(legacy.with_name("data.json.moved"))
    return True


DATA_FROM_ENV = bool(os.environ.get("IDEV_DATA"))
DATA_PATH = Path(os.environ["IDEV_DATA"]) if DATA_FROM_ENV else default_data_path(instance=INSTANCE_NAME)

# --- Authentication / session configuration --------------------------------
# The session cookie is not marked Secure by default because idev is served
# over plain HTTP on localhost, where browsers refuse Secure cookies and login
# would silently break. Set IDEV_HTTPS=1 when serving behind TLS to add Secure.
SESSION_COOKIE = "id"
SESSION_IDLE_SECONDS = 30 * 60
SESSION_ABSOLUTE_SECONDS = 8 * 60 * 60
COOKIE_SECURE = os.environ.get("IDEV_HTTPS", "").strip().lower() in {"1", "true", "yes", "on"}
# Human-chosen coach password: slow, salted KDF (PBKDF2-HMAC-SHA256, >=600k).
PBKDF2_ALGO = "pbkdf2_sha256"
PBKDF2_ITERATIONS = 600_000
GENERATED_ADMIN_BYTES = 12
# Coach password older copies of idev shipped with. Installs still on it must
# choose a new one at their next sign-in, and it can never be chosen again.
DEFAULT_ADMIN_PASSWORD = "123"
# A fresh install gets a random one-time coach password (printed at startup)
# that only opens the "choose your password" step.
ONE_TIME_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"
MIN_ADMIN_PASSWORD = 8
# Date of the Privacy Policy and Terms in static/privacy.html and terms.html.
# Families agree on first sign-in, and again whenever this changes.
TERMS_VERSION = "2026-12-09"
LOGIN_MAX_FAILURES = 10
LOGIN_WINDOW_SECONDS = 5 * 60
LOGIN_BLOCK_SECONDS = 5 * 60
# Forgot password: a six-digit code sent by email or text. Codes live only in
# memory, so restarting idev cancels any that are outstanding.
RESET_CODE_SECONDS = 15 * 60
RESET_MAX_ATTEMPTS = 5
RESET_RESEND_SECONDS = 60
RESET_MAX_PER_ACCOUNT = 5  # codes per account per hour
RESET_MAX_PER_CLIENT = 10  # requests per address per hour
ADMIN_PASSWORD_ENV = os.environ.get("IDEV_ADMIN_PASSWORD")
# A fixed public address (a named Cloudflare tunnel or other proxy) for links
# in emails and texts. Without it, a quick tunnel's address is used while one
# runs, and otherwise the address the coach opened idev at.
PUBLIC_URL_ENV = os.environ.get("IDEV_PUBLIC_URL", "").strip().rstrip("/")
# The coach signs in with this username plus the admin password.
ADMIN_USERNAME = os.environ.get("IDEV_ADMIN_USERNAME", "coach").strip() or "coach"

PERM_PUBLIC = "public"
PERM_COACH = "coach"
PERM_PLAYER_OWN = "player_own"
PERM_AUTHED = "authed"  # any signed-in user (coach, player, or staff)
# Capability tiers layered over the staff access levels.
#   site_admin : coach or "Full" staff with the Site admin role -> change Site Admin settings
#   admin      : coach or "Full" staff -> every site function (Site Admin read-only)
#   content    : admin or "Manager" staff -> ratings, notes, drills, alarms, messages
#   view       : coach or any staff -> browse all players and their information
PERM_SITE_ADMIN = "site_admin"
PERM_ADMIN = "admin"
PERM_CONTENT = "content"
PERM_VIEW = "view"
PERM_PLAYER_VIEW = "player_view"  # coach/staff (any) may view; player only own
PERM_FAMILY_VIEW = "family_view"  # coach and staff above Read-only

# Staff access levels grouped by capability.
STAFF_ADMIN_LEVELS = ("Full",)
STAFF_CONTENT_LEVELS = ("Full", "Manager")
STAFF_FAMILY_LEVELS = ("Full", "Manager", "Assistant")


def session_is_admin(session: dict | None) -> bool:
    if not session:
        return False
    if session.get("role") == "coach":
        return True
    return (
        session.get("role") == "staff"
        and session.get("access_level") in STAFF_ADMIN_LEVELS
    )


def session_is_site_admin(session: dict | None) -> bool:
    """The main coach login always is one, so the club can't lock itself out
    of Site Admin. Staff need Full access plus the Site admin role."""
    if not session:
        return False
    if session.get("role") == "coach":
        return True
    return session_is_admin(session) and session.get("site_admin") is True


def session_is_content(session: dict | None) -> bool:
    if session_is_admin(session):
        return True
    return bool(session) and (
        session.get("role") == "staff"
        and session.get("access_level") in STAFF_CONTENT_LEVELS
    )


def session_can_view_all(session: dict | None) -> bool:
    return bool(session) and session.get("role") in ("coach", "staff")


def session_can_view_family(session: dict | None) -> bool:
    """Family contact details are about minors' families, so Read-only staff
    don't see them."""
    if session_is_admin(session):
        return True
    return bool(session) and (
        session.get("role") == "staff"
        and session.get("access_level") in STAFF_FAMILY_LEVELS
    )


CONTACT_RELATIONSHIPS = (
    "Mom",
    "Dad",
    "Stepmom",
    "Stepdad",
    "Guardian",
    "Grandparent",
    "Aunt",
    "Uncle",
    "Sibling",
    "Other",
)
CONTACT_PREFERRED = ("", "call", "text", "email")
CONTACT_KINDS = ("family", "outside")
OUTSIDE_CATEGORIES = (
    "League official",
    "Umpire",
    "Field / venue",
    "Opposing coach",
    "Tournament director",
    "Trainer / medical",
    "Vendor / sponsor",
    "Other",
)
MAX_CONTACTS = 3000
MAX_CONTACTS_PER_PLAYER = 8
MAX_CONTACT_NOTES = 500
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DELIVERY_HOST_RE = re.compile(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+")
TWILIO_SID_RE = re.compile(r"AC[0-9a-fA-F]{32}")
TWILIO_SERVICE_RE = re.compile(r"MG[0-9a-fA-F]{32}")
PHONE_RE = re.compile(r"^[0-9+().\-\s]*(?:(?:ext\.?|x)\s*[0-9]+)?$", re.IGNORECASE)

POSITIONS = (
    "Pitcher",
    "Catcher",
    "First Base",
    "Second Base",
    "Third Base",
    "Shortstop",
    "Left Field",
    "Center Field",
    "Right Field",
    "Utility",
    "DP/Flex",
)

# Levels of admin access a staff member can be granted.
STAFF_ACCESS_LEVELS = (
    "Full",
    "Manager",
    "Assistant",
    "Read-only",
)

TEAM_SEASONS = (
    "Spring",
    "Summer",
    "Fall",
    "Winter",
)
TEAM_PLAY_YEARS = (
    "First year",
    "Second year",
)

# Girls' softball age brackets a team competes in.
TEAM_AGE_BRACKETS = (
    "10u",
    "12u",
    "14u",
    "16u",
    "18u",
)

# Age-group / squad the player is playing with.
TEAM_TYPES = (
    "10u-1",
    "10u-2",
    "12u-1y",
    "12u-2y",
    "14u-1y",
    "14u-2y",
)

DEFAULT_SKILLS = (
    "Hitting",
    "Power",
    "Bunting",
    "Throwing",
    "Fielding",
    "Footwork",
    "Base running",
    "Game IQ",
    "Pitching",
    "Catching",
)

SAFE_ID = re.compile(r"^[a-zA-Z0-9_-]{8,64}$")

# Standard GameChanger batting and fielding totals coaches copy from a season page.
OFFENSE_COUNT_FIELDS = (
    ("gp", "GP", "Games played"),
    ("pa", "PA", "Plate appearances"),
    ("ab", "AB", "At bats"),
    ("h", "H", "Hits"),
    ("doubles", "2B", "Doubles"),
    ("triples", "3B", "Triples"),
    ("hr", "HR", "Home runs"),
    ("r", "R", "Runs"),
    ("rbi", "RBI", "Runs batted in"),
    ("bb", "BB", "Walks"),
    ("so", "SO", "Strikeouts"),
    ("hbp", "HBP", "Hit by pitch"),
    ("sf", "SF", "Sacrifice flies"),
    ("sac", "SAC", "Sacrifice bunts"),
    ("sb", "SB", "Stolen bases"),
    ("cs", "CS", "Caught stealing"),
    ("pitches", "PIT", "Pitches seen"),
)

DEFENSE_COUNT_FIELDS = (
    ("inn", "INN", "Innings played"),
    ("po", "PO", "Putouts"),
    ("a", "A", "Assists"),
    ("e", "E", "Errors"),
    ("dp", "DP", "Double plays"),
)

OFFENSE_COMPUTED_FIELDS = (
    ("avg", "AVG", "Batting average"),
    ("obp", "OBP", "On-base percentage"),
    ("slg", "SLG", "Slugging percentage"),
    ("ops", "OPS", "On-base plus slugging"),
    ("tb", "TB", "Total bases"),
    ("xbh", "XBH", "Extra-base hits"),
    ("p_pa", "P/PA", "Pitches per plate appearance"),
)

DEFENSE_COMPUTED_FIELDS = (
    ("tc", "TC", "Total chances"),
    ("fpct", "FLD%", "Fielding percentage"),
)

COUNT_FIELDS = OFFENSE_COUNT_FIELDS + DEFENSE_COUNT_FIELDS
DEFENSE_KEYS = {key for key, _abbr, _label in DEFENSE_COUNT_FIELDS}
DECIMAL_COUNT_KEYS = {"inn"}
MAX_STAT = 9999
MAX_STATS_IMPORTS = 25
MAX_STATS_IMPORT_FILES = 10

POSITION_ALIASES = {
    "p": "Pitcher",
    "c": "Catcher",
    "1b": "First Base",
    "2b": "Second Base",
    "3b": "Third Base",
    "ss": "Shortstop",
    "lf": "Left Field",
    "cf": "Center Field",
    "rf": "Right Field",
    "of": "Utility",
    "util": "Utility",
    "utility": "Utility",
    "dp": "DP/Flex",
    "flex": "DP/Flex",
    "dp/flex": "DP/Flex",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


# Team channel times keep microseconds: posts a second apart must still sort
# and count as unread in order.
CHANNEL_STAMP_RE = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?\+00:00")


def channel_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def parse_utc(value: object) -> datetime | None:
    """A stored utc_now() timestamp back as an aware datetime, or None."""
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def sms_number(phone: object) -> str:
    """A phone number as E.164 for texting (US numbers without a country code
    get +1), or "" when it can't be one."""
    text = re.split(r"(?i)\s*(?:ext\.?|x)\s*", str(phone or ""))[0]
    digits = re.sub(r"\D", "", text)
    if text.strip().startswith("+") and 8 <= len(digits) <= 15:
        return "+" + digits
    if len(digits) == 10:
        return "+1" + digits
    if len(digits) == 11 and digits.startswith("1"):
        return "+" + digits
    return ""


def social_post_text(post: dict, platform: str, with_link: bool = False) -> str:
    """The text sent to a site: message and hashtags, plus the link when the
    site has no separate link field. X is cut to fit 280 characters."""
    text = "\n\n".join(part for part in (post.get("body", ""), post.get("hashtags", "")) if part)
    link = post.get("link", "") if with_link else ""
    if platform == "x":
        room = X_TEXT_LIMIT - (X_LINK_LEN + 2 if link else 0)
        if len(text) > room:
            text = text[: room - 1].rstrip() + "…"
    return f"{text}\n\n{link}" if link and text else link or text


def oauth1_header(method: str, url: str, creds: dict, extra: dict | None = None,
                  nonce: str | None = None, stamp: str | None = None) -> str:
    """OAuth 1.0a HMAC-SHA1 Authorization header (what X requires to post as a
    user). ``extra`` holds form or query parameters that are part of the
    signature; a JSON body is not."""
    def enc(value: object) -> str:
        return quote(str(value), safe="-._~")

    oauth = {
        "oauth_consumer_key": creds["api_key"],
        "oauth_nonce": nonce or secrets.token_hex(16),
        "oauth_signature_method": "HMAC-SHA1",
        "oauth_timestamp": stamp or str(int(time.time())),
        "oauth_token": creds["access_token"],
        "oauth_version": "1.0",
    }
    params = {**(extra or {}), **oauth}
    joined = "&".join(f"{k}={v}" for k, v in sorted((enc(k), enc(v)) for k, v in params.items()))
    base = "&".join((method.upper(), enc(url), enc(joined)))
    key = f"{enc(creds['api_secret'])}&{enc(creds['access_secret'])}"
    oauth["oauth_signature"] = base64.b64encode(hmac.new(key.encode(), base.encode(), hashlib.sha1).digest()).decode()
    return "OAuth " + ", ".join(f'{enc(k)}="{enc(v)}"' for k, v in sorted(oauth.items()))


def social_error_text(raw: bytes) -> str:
    try:
        data = json.loads(raw.decode("utf-8", "replace"))
    except ValueError:
        return raw.decode("utf-8", "replace").strip()[:200]
    if isinstance(data, dict):
        error = data.get("error")
        if isinstance(error, dict) and error.get("message"):
            return str(error["message"])[:200]
        for key in ("detail", "message", "title", "error_description", "error"):
            if isinstance(data.get(key), str) and data[key]:
                return data[key][:200]
        errors = data.get("errors")
        if isinstance(errors, list) and errors and isinstance(errors[0], dict):
            return str(errors[0].get("message") or errors[0].get("detail") or "")[:200]
    return ""


class SocialPublisher:
    """Posts to Facebook Pages, X and LinkedIn with an account's saved keys.
    Returns a link to the new post or raises ValueError with the site's reason."""

    def publish(self, platform: str, creds: dict, post: dict, image: tuple[bytes, str, str] | None) -> str:
        if platform == "facebook":
            return self._facebook(creds, post, image)
        if platform == "x":
            return self._x(creds, post)
        if platform == "linkedin":
            return self._linkedin(creds, post)
        raise ValueError("This site can't be posted to directly")

    def _send(self, req: urllib.request.Request) -> tuple[dict, dict]:
        try:
            with urllib.request.urlopen(req, timeout=SOCIAL_POST_TIMEOUT) as resp:
                raw = resp.read()
                headers = {k.casefold(): v for k, v in resp.headers.items()}
        except urllib.error.HTTPError as exc:
            reason = social_error_text(exc.read() or b"")
            raise ValueError(reason or f"the site answered {exc.code}") from exc
        except (urllib.error.URLError, OSError) as exc:
            raise ValueError("couldn't reach the site; check the internet connection") from exc
        try:
            data = json.loads(raw.decode("utf-8")) if raw else {}
        except ValueError:
            data = {}
        return (data if isinstance(data, dict) else {}), headers

    def _facebook(self, creds: dict, post: dict, image: tuple[bytes, str, str] | None) -> str:
        base = f"https://graph.facebook.com/{FACEBOOK_GRAPH_VERSION}/{quote(creds['page_id'], safe='')}"
        if image:
            data, name, ctype = image
            boundary = "idev" + secrets.token_hex(12)
            fields = {"caption": social_post_text(post, "facebook", with_link=True), "access_token": creds["token"]}
            parts = []
            for key, value in fields.items():
                parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode())
            safe_name = re.sub(r'[^A-Za-z0-9._-]', "_", name or "image")
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="source"; filename="{safe_name}"\r\nContent-Type: {ctype}\r\n\r\n'.encode() + data + b"\r\n")
            parts.append(f"--{boundary}--\r\n".encode())
            req = urllib.request.Request(
                base + "/photos", data=b"".join(parts), method="POST",
                headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            )
            out, _ = self._send(req)
            post_id = out.get("post_id") or out.get("id")
        else:
            fields = {"message": social_post_text(post, "facebook"), "access_token": creds["token"]}
            if post.get("link"):
                fields["link"] = post["link"]
            body = "&".join(f"{quote(k)}={quote(str(v), safe='')}" for k, v in fields.items()).encode()
            req = urllib.request.Request(
                base + "/feed", data=body, method="POST",
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            out, _ = self._send(req)
            post_id = out.get("id")
        if not post_id:
            raise ValueError("Facebook didn't return the new post")
        return f"https://www.facebook.com/{post_id}"

    def _x(self, creds: dict, post: dict) -> str:
        url = "https://api.twitter.com/2/tweets"
        body = json.dumps({"text": social_post_text(post, "x", with_link=True)}).encode()
        req = urllib.request.Request(
            url, data=body, method="POST",
            headers={"Content-Type": "application/json", "Authorization": oauth1_header("POST", url, creds)},
        )
        out, _ = self._send(req)
        tweet = (out.get("data") or {}).get("id") if isinstance(out.get("data"), dict) else None
        if not tweet:
            raise ValueError("X didn't return the new post")
        return f"https://x.com/i/status/{tweet}"

    def _linkedin(self, creds: dict, post: dict) -> str:
        body = {
            "author": creds["author"],
            "commentary": social_post_text(post, "linkedin"),
            "visibility": "PUBLIC",
            "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
            "lifecycleState": "PUBLISHED",
            "isReshareDisabledByAuthor": False,
        }
        if post.get("link"):
            body["content"] = {"article": {"source": post["link"], "title": post.get("title", "")[:200]}}
        req = urllib.request.Request(
            "https://api.linkedin.com/rest/posts", data=json.dumps(body).encode(), method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {creds['token']}",
                "LinkedIn-Version": LINKEDIN_API_VERSION,
                "X-Restli-Protocol-Version": "2.0.0",
            },
        )
        _out, headers = self._send(req)
        urn = headers.get("x-restli-id") or headers.get("x-linkedin-id")
        return f"https://www.linkedin.com/feed/update/{urn}" if urn else "https://www.linkedin.com/feed/"


def clean_ai_text(text: object) -> str:
    """Tidy a model's reply into one plain paragraph."""
    text = str(text or "").replace("**", "").replace("__", "")
    text = " ".join(text.split()).strip()
    if len(text) > 1 and text[0] in "\"'“" and text[-1] in "\"'”":
        text = text[1:-1].strip()
    return text[:MAX_REPORT_SUMMARY_LEN]


# Canva Connect API. Brand templates and autofill need a Canva Enterprise
# team; the hosts can be pointed at a fake server for tests.
CANVA_AUTH_URL = os.environ.get("IDEV_CANVA_AUTH_URL", "https://www.canva.com/api/oauth/authorize")
CANVA_API = os.environ.get("IDEV_CANVA_API", "https://api.canva.com/rest").rstrip("/")
CANVA_SCOPES = (
    "profile:read asset:read asset:write design:meta:read design:content:write "
    "brandtemplate:meta:read brandtemplate:content:read"
)


class CanvaClient:
    """Talks to Canva Connect. Raises ValueError with Canva's reason."""

    poll_seconds = 1.0
    poll_limit = 40

    def _call(self, method: str, path: str, token: str = "", body: object = None,
              raw: bytes | None = None, headers: dict | None = None, form: dict | None = None,
              basic: tuple[str, str] | None = None) -> dict:
        url = path if path.startswith("http") else f"{CANVA_API}{path}"
        send = dict(headers or {})
        data = None
        if form is not None:
            data = urlencode(form).encode()
            send["Content-Type"] = "application/x-www-form-urlencoded"
        elif raw is not None:
            data = raw
            send.setdefault("Content-Type", "application/octet-stream")
        elif body is not None:
            data = json.dumps(body).encode()
            send["Content-Type"] = "application/json"
        if basic:
            send["Authorization"] = "Basic " + base64.b64encode(f"{basic[0]}:{basic[1]}".encode()).decode()
        elif token:
            send["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(url, data=data, method=method, headers=send)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                text = resp.read()
        except urllib.error.HTTPError as exc:
            reason = social_error_text(exc.read() or b"")
            if exc.code == 401:
                raise CanvaAuthError(reason or "Canva needs you to connect again") from exc
            if exc.code == 403:
                raise ValueError(
                    reason or "Canva refused: brand templates and autofill need a Canva Enterprise team"
                ) from exc
            raise ValueError(f"Canva said: {reason}" if reason else f"Canva answered {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise ValueError("Couldn't reach Canva; check the internet connection") from exc
        try:
            return json.loads(text or b"{}")
        except ValueError as exc:
            raise ValueError(f"Canva sent an answer {APP_NAME} couldn't read") from exc

    def authorize_url(self, client_id: str, redirect_uri: str, state: str, challenge: str) -> str:
        return CANVA_AUTH_URL + "?" + urlencode({
            "code_challenge_method": "s256",
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": CANVA_SCOPES,
            "code_challenge": challenge,
            "state": state,
        })

    def exchange(self, client_id: str, secret: str, code: str, verifier: str, redirect_uri: str) -> dict:
        return self._call("POST", "/v1/oauth/token", basic=(client_id, secret), form={
            "grant_type": "authorization_code", "code": code, "code_verifier": verifier, "redirect_uri": redirect_uri,
        })

    def refresh(self, client_id: str, secret: str, refresh_token: str) -> dict:
        return self._call("POST", "/v1/oauth/token", basic=(client_id, secret), form={
            "grant_type": "refresh_token", "refresh_token": refresh_token,
        })

    def profile_name(self, token: str) -> str:
        try:
            out = self._call("GET", "/v1/users/me/profile", token)
        except ValueError:
            return ""
        return str((out.get("profile") or {}).get("display_name") or "")[:120]

    def brand_templates(self, token: str) -> list[dict]:
        items: list[dict] = []
        path = "/v1/brand-templates?dataset=non_empty"
        for _ in range(10):
            out = self._call("GET", path, token)
            for item in out.get("items") or []:
                if isinstance(item, dict) and item.get("id"):
                    items.append({
                        "id": str(item["id"]),
                        "title": str(item.get("title") or "Untitled template")[:200],
                        "thumbnail": str((item.get("thumbnail") or {}).get("url") or ""),
                        "view_url": str(item.get("view_url") or ""),
                    })
            cont = out.get("continuation")
            if not cont:
                break
            path = f"/v1/brand-templates?dataset=non_empty&continuation={quote(str(cont))}"
        return items

    def dataset(self, token: str, template_id: str) -> dict:
        out = self._call("GET", f"/v1/brand-templates/{quote(template_id)}/dataset", token)
        fields = {}
        for name, info in (out.get("dataset") or {}).items():
            kind = (info or {}).get("type")
            if kind in ("text", "image"):
                fields[str(name)] = kind
        return fields

    def _wait(self, token: str, path: str) -> dict:
        for _ in range(self.poll_limit):
            job = self._call("GET", path, token).get("job") or {}
            status = job.get("status")
            if status == "success":
                return job
            if status == "failed":
                err = job.get("error") or {}
                raise ValueError(f"Canva couldn't finish: {err.get('message') or err.get('code') or 'unknown error'}")
            time.sleep(self.poll_seconds)
        raise ValueError("Canva is taking too long; try again in a minute")

    def upload_asset(self, token: str, data: bytes, name: str) -> str:
        meta = json.dumps({"name_base64": base64.b64encode(name.encode()).decode()})
        job = self._call("POST", "/v1/asset-uploads", token, raw=data, headers={"Asset-Upload-Metadata": meta}).get("job") or {}
        if job.get("status") != "success":
            job = self._wait(token, f"/v1/asset-uploads/{quote(str(job.get('id', '')))}")
        asset = job.get("asset") or {}
        if not asset.get("id"):
            raise ValueError("Canva didn't return the uploaded photo")
        return str(asset["id"])

    def autofill(self, token: str, template_id: str, title: str, data: dict) -> dict:
        job = self._call("POST", "/v1/autofills", token, body={
            "brand_template_id": template_id, "title": title[:255], "data": data,
        }).get("job") or {}
        if job.get("status") != "success":
            job = self._wait(token, f"/v1/autofills/{quote(str(job.get('id', '')))}")
        design = (job.get("result") or {}).get("design") or {}
        urls = design.get("urls") or {}
        edit = urls.get("edit_url") or design.get("url") or ""
        if not edit:
            raise ValueError("Canva didn't return the new design")
        return {
            "edit_url": str(edit),
            "view_url": str(urls.get("view_url") or ""),
            "thumbnail": str((design.get("thumbnail") or {}).get("url") or ""),
            "title": str(design.get("title") or title),
        }


class CanvaAuthError(ValueError):
    pass


class AiWriter:
    """Sends a report prompt to the chosen AI service and returns its paragraph,
    or raises ValueError with the service's reason."""

    def write(self, provider: str, settings: dict, system: str, prompt: str) -> str:
        meta = AI_PROVIDERS.get(provider) or {}
        if meta.get("kind") != "api":
            raise ValueError("Pick an AI service the app can call directly")
        model = settings.get("model") or meta["model"]
        key = settings.get("key") or ""
        if provider == "gemini":
            text = self._gemini(model, key, system, prompt)
        elif provider == "anthropic":
            text = self._anthropic(model, key, system, prompt)
        else:
            base = {
                "openai": "https://api.openai.com/v1",
                "groq": "https://api.groq.com/openai/v1",
                "xai": "https://api.x.ai/v1",
                "mistral": "https://api.mistral.ai/v1",
                "deepseek": "https://api.deepseek.com/v1",
                "ollama": (settings.get("url") or AI_OLLAMA_URL).rstrip("/") + "/v1",
            }[provider]
            text = self._openai_style(base, model, key, system, prompt)
        text = clean_ai_text(text)
        if not text:
            raise ValueError("the AI sent back an empty reply; try again")
        return text

    def _post(self, url: str, body: dict, headers: dict) -> dict:
        req = urllib.request.Request(
            url, data=json.dumps(body).encode("utf-8"), method="POST",
            headers={"Content-Type": "application/json", **headers},
        )
        try:
            with urllib.request.urlopen(req, timeout=AI_TIMEOUT) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as exc:
            reason = social_error_text(exc.read() or b"")
            raise ValueError(reason or f"the AI service answered {exc.code}") from exc
        except (urllib.error.URLError, OSError) as exc:
            raise ValueError("couldn't reach the AI service; check the internet connection (or that Ollama is running)") from exc
        try:
            data = json.loads(raw.decode("utf-8"))
        except ValueError as exc:
            raise ValueError("the AI service sent back something unexpected") from exc
        return data if isinstance(data, dict) else {}

    def _openai_style(self, base: str, model: str, key: str, system: str, prompt: str) -> str:
        data = self._post(
            base + "/chat/completions",
            {"model": model, "temperature": 0.7, "max_tokens": 500,
             "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]},
            {"Authorization": f"Bearer {key}"} if key else {},
        )
        choices = data.get("choices") or [{}]
        return ((choices[0] or {}).get("message") or {}).get("content") or ""

    def _gemini(self, model: str, key: str, system: str, prompt: str) -> str:
        data = self._post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{quote(model, safe='')}:generateContent",
            {"system_instruction": {"parts": [{"text": system}]},
             "contents": [{"role": "user", "parts": [{"text": prompt}]}],
             "generationConfig": {"temperature": 0.7, "maxOutputTokens": 2048}},
            {"x-goog-api-key": key},
        )
        candidates = data.get("candidates") or [{}]
        parts = ((candidates[0] or {}).get("content") or {}).get("parts") or []
        return " ".join(p.get("text", "") for p in parts if isinstance(p, dict) and not p.get("thought"))

    def _anthropic(self, model: str, key: str, system: str, prompt: str) -> str:
        data = self._post(
            "https://api.anthropic.com/v1/messages",
            {"model": model, "max_tokens": 600, "system": system, "messages": [{"role": "user", "content": prompt}]},
            {"x-api-key": key, "anthropic-version": "2023-06-01"},
        )
        return " ".join(b.get("text", "") for b in data.get("content") or [] if isinstance(b, dict) and b.get("type") == "text")


class Notifier:
    """Sends email over SMTP and texts through Twilio. Settings come from
    environment variables, and anything saved in Site Admin → Email & texting
    takes their place. Either channel may be left unconfigured."""

    def __init__(self, env: dict | None = None):
        env = os.environ if env is None else env
        try:
            port = int(env.get("IDEV_SMTP_PORT", "587") or 587)
        except ValueError:
            port = 587
        self._env = {
            "smtp_host": env.get("IDEV_SMTP_HOST", "").strip(),
            "smtp_port": port,
            "smtp_user": env.get("IDEV_SMTP_USER", "").strip(),
            "smtp_password": env.get("IDEV_SMTP_PASSWORD", ""),
            "smtp_from": env.get("IDEV_SMTP_FROM", "").strip(),
            "twilio_sid": env.get("IDEV_TWILIO_SID", "").strip(),
            "twilio_token": env.get("IDEV_TWILIO_TOKEN", ""),
            "twilio_from": env.get("IDEV_TWILIO_FROM", "").strip(),
        }
        self.configure({})

    def configure(self, saved: dict) -> None:
        email = saved.get("email") if isinstance(saved.get("email"), dict) else {}
        text = saved.get("text") if isinstance(saved.get("text"), dict) else {}
        env = self._env
        if email.get("host"):
            self.smtp_host = email["host"]
            self.smtp_port = int(email.get("port") or 587)
            self.smtp_user = email.get("user", "")
            self.smtp_password = email.get("password", "")
            self.smtp_from = email.get("from", "") or self.smtp_user
        else:
            self.smtp_host, self.smtp_port = env["smtp_host"], env["smtp_port"]
            self.smtp_user, self.smtp_password = env["smtp_user"], env["smtp_password"]
            self.smtp_from = env["smtp_from"] or env["smtp_user"]
        self.email_source = "saved" if email.get("host") else ("env" if env["smtp_host"] else "")
        if text.get("sid"):
            self.twilio_sid, self.twilio_token, self.twilio_from = text["sid"], text.get("token", ""), text.get("from", "")
        else:
            self.twilio_sid, self.twilio_token, self.twilio_from = env["twilio_sid"], env["twilio_token"], env["twilio_from"]
        self.text_source = "saved" if text.get("sid") else ("env" if env["twilio_sid"] else "")

    @property
    def email_ready(self) -> bool:
        return bool(self.smtp_host and self.smtp_from)

    @property
    def text_ready(self) -> bool:
        return bool(self.twilio_sid and self.twilio_token and self.twilio_from)

    def send_email(
        self, to: str, subject: str, body: str, html_body: str = "", images: tuple = (),
        cc: tuple = (), bcc: tuple = (), message_id: str = "", reply_to: str = "", files: tuple = (),
    ) -> list[str]:
        """Send a plain-text email, with an HTML version when `html_body` is
        given. `images` are (data, subtype, content_id) shown inline and
        `files` are (data, file name, MIME type) attachments. `bcc`
        addresses get the message without appearing in its headers.
        `message_id` tags the email so a bounce can be matched to it, and
        `reply_to` sends the family's reply to the coach rather than to the
        sending mailbox. Returns
        the addresses the server refused while still accepting others (it
        raises when it refuses every one)."""
        msg = EmailMessage()
        msg["From"] = self.smtp_from
        msg["To"] = to
        if cc:
            msg["Cc"] = ", ".join(cc)
        if bcc:
            # smtplib sends to Bcc addresses and strips the header before sending.
            msg["Bcc"] = ", ".join(bcc)
        if reply_to:
            msg["Reply-To"] = reply_to
        msg["Subject"] = subject
        if message_id:
            msg["Message-ID"] = message_id
        msg.set_content(body)
        if html_body:
            msg.add_alternative(html_body, subtype="html")
            html_part = msg.get_payload()[1]
            for data, subtype, cid in images:
                html_part.add_related(data, maintype="image", subtype=subtype, cid=f"<{cid}>")
        for data, name, ctype in files:
            maintype, _, subtype = str(ctype).partition("/")
            msg.add_attachment(data, maintype=maintype or "application", subtype=subtype or "octet-stream", filename=name)
        context = ssl.create_default_context()
        if self.smtp_port == 465:
            with smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, timeout=20, context=context) as smtp:
                if self.smtp_user:
                    smtp.login(self.smtp_user, self.smtp_password)
                return list(smtp.send_message(msg) or {})
        with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=20) as smtp:
            smtp.starttls(context=context)
            if self.smtp_user:
                smtp.login(self.smtp_user, self.smtp_password)
            return list(smtp.send_message(msg) or {})

    def send_text(self, to: str, body: str) -> None:
        url = f"https://api.twilio.com/2010-04-01/Accounts/{quote(self.twilio_sid)}/Messages.json"
        sender = ("MessagingServiceSid", self.twilio_from) if self.twilio_from.startswith("MG") else ("From", self.twilio_from)
        data = "&".join(f"{k}={quote(v)}" for k, v in (("To", to), sender, ("Body", body))).encode()
        token = base64.b64encode(f"{self.twilio_sid}:{self.twilio_token}".encode()).decode()
        req = urllib.request.Request(url, data=data, headers={"Authorization": f"Basic {token}"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                if resp.status >= 300:
                    raise OSError(f"Twilio answered {resp.status}")
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 404):
                raise OSError("Twilio didn't accept the Account SID and Auth Token; copy both again from the Twilio console") from exc
            reason = social_error_text(exc.read() or b"")
            raise OSError(f"Twilio said: {reason}" if reason else f"Twilio answered {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise OSError("couldn't reach Twilio; check the internet connection") from exc


def brand_logo_path(brand: dict, background: str) -> str:
    """The URL of the club logo for a dark or light background. Each falls
    back to the other upload, then to the built-in logo."""
    order = ("logo_light", "logo") if background == "light" else ("logo", "logo_light")
    for kind in order:
        version = brand.get(f"{kind}_version")
        if version:
            return f"/api/branding/{kind}?v={version}"
    return "/static/logo.png"


def branded_email_html(brand: dict, body: str, logo_cid: str = "") -> str:
    """An email-safe HTML version of a plain-text message: the club's logo
    (or name), its accent color and a footer. Styles are inline because most
    mail apps drop style sheets."""
    club = html.escape(brand.get("club_name") or "Your club")
    accent = brand.get("accent") if re.fullmatch(r"#[0-9a-f]{6}", str(brand.get("accent") or "")) else BRAND_DEFAULTS["accent"]
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body.strip()) if p.strip()]
    text = "".join(
        f'<p style="margin:0 0 14px;line-height:1.5">{html.escape(p).replace(chr(10), "<br>")}</p>' for p in paragraphs
    )
    head = (
        f'<img src="cid:{logo_cid}" alt="{club}" height="44" style="display:block;height:44px;width:auto;border:0">'
        if logo_cid
        else f'<div style="font-size:20px;font-weight:800;letter-spacing:1px;color:#111827">{club}</div>'
    )
    return (
        '<!doctype html><html><body style="margin:0;padding:24px 12px;background:#f4f6f9;'
        'font-family:Segoe UI,Helvetica,Arial,sans-serif;color:#111827">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        'style="max-width:560px;background:#ffffff;border:1px solid #dde3ea;border-radius:10px">'
        f'<tr><td style="padding:16px 22px;border-top:5px solid {accent};border-bottom:1px solid #eef1f5;'
        f'border-radius:10px 10px 0 0">{head}</td></tr>'
        f'<tr><td style="padding:20px 22px 8px;font-size:15px">{text}</td></tr>'
        '<tr><td style="padding:12px 22px;background:#f8fafc;border-top:1px solid #eef1f5;'
        f'border-radius:0 0 10px 10px;font-size:12px;color:#6b7785">Sent by {club}</td></tr>'
        "</table></td></tr></table></body></html>"
    )


LETTER_WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
LETTER_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sept", "Oct", "Nov", "Dec")


def letter_date(day: datetime) -> tuple[str, str]:
    """'Thursday, Sept 10th, 2026' as text and as HTML with a raised suffix."""
    n = day.day
    suffix = "th" if 11 <= n % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    head = f"{LETTER_WEEKDAYS[day.weekday()]}, {LETTER_MONTHS[day.month - 1]} {n}"
    return f"{head}{suffix}, {day.year}", f"{head}<sup>{suffix}</sup>, {day.year}"


def family_greeting(parent_names: list[str], player_first: str) -> str:
    """'Will, Jillian and Mya' from parent names like 'Will and Jillian Saenz'."""
    firsts: list[str] = []
    for raw in parent_names:
        for part in re.split(r"\s*(?:,|&|/|\band\b)\s*", str(raw or ""), flags=re.I):
            word = part.strip().split(" ")[0] if part.strip() else ""
            if word and word.casefold() != player_first.casefold() and word.casefold() not in {f.casefold() for f in firsts}:
                firsts.append(word)
    names = firsts + ([player_first] if player_first else [])
    if not names:
        return "Family"
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def fill_tokens(text: str, values: dict) -> str:
    return re.sub(r"\{([a-z_]+)\}", lambda m: str(values[m.group(1)]) if m.group(1) in values else m.group(0), text or "")


# Sized for 11px bold text; together they fill the 680px letter less its padding.
FOOT_CELL_WIDTHS = {"address": 170, "phone": 125, "email": 185, "website": 180}


def letter_footer_html(foot: list[str]) -> str:
    """The dark footer of a letter: address, phone, email and website as
    blocks that sit four across on a computer and wrap to two or one across
    on a phone. Mail apps can't be relied on for media queries, so the blocks
    are inline-blocks with a max width; Outlook for Windows ignores that, so
    it gets a fixed table in conditional comments."""
    esc = html.escape
    link = 'style="color:#ffffff;text-decoration:none"'
    cells = []
    for kind, value in zip(("address", "phone", "email", "website"), foot):
        value = (value or "").strip()
        if not value:
            continue
        text = esc(value).replace(chr(10), "<br>")
        digits = re.sub(r"[^\d+]", "", value)
        if kind == "phone" and len(digits.lstrip("+")) >= 7:
            text = f'<a href="tel:{esc(digits)}" {link}>{text}</a>'
        elif kind == "email" and EMAIL_RE.match(value):
            text = f'<a href="mailto:{esc(value)}" {link}>{text}</a>'
        elif kind == "website" and re.fullmatch(r"(?:https?://)?[\w.-]+\.[a-z]{2,}(?:/\S*)?", value, re.I):
            url = value if re.match(r"https?://", value, re.I) else f"https://{value}"
            text = f'<a href="{esc(url)}" {link}>{text}</a>'
        cells.append(
            f'<!--[if mso]><td width="{FOOT_CELL_WIDTHS[kind]}" valign="top"><![endif]-->'
            f'<div style="display:inline-block;vertical-align:top;width:100%;max-width:{FOOT_CELL_WIDTHS[kind]}px">'
            '<div style="padding:12px 8px;color:#ffffff;font-size:11px;font-weight:700;line-height:1.45;'
            f'text-align:center;word-break:break-word;overflow-wrap:anywhere">{text}</div></div>'
            "<!--[if mso]></td><![endif]-->"
        )
    if not cells:
        return ""
    return (
        '<tr><td align="center" style="background:#262626;background-image:linear-gradient(90deg,#1c1c1c,#333333);'
        'padding:4px 10px;font-size:0;text-align:center">'
        '<!--[if mso]><table role="presentation" cellpadding="0" cellspacing="0" align="center"><tr><![endif]-->'
        + "".join(cells)
        + "<!--[if mso]></tr></table><![endif]--></td></tr>"
    )


def tryout_letter(brand: dict, template: dict, values: dict, logo_src: str = "", links: dict | None = None,
                  image_srcs: dict | None = None) -> dict:
    """Subject, plain text, HTML and text message for one family. `links`
    holds the accept/decline URLs for an offer, and `image_srcs` the address
    of each pasted image (missing ones are left out). Styles are inline
    because most mail apps drop style sheets."""
    esc = html.escape
    fill = lambda key: fill_tokens(template.get(key) or "", values)  # noqa: E731
    club = brand.get("club_name") or "Your club"
    primary = brand.get("primary") if re.fullmatch(r"#[0-9a-f]{6}", str(brand.get("primary") or "")) else BRAND_DEFAULTS["primary"]
    date_text, date_html = values.get("_date") or letter_date(datetime.now())
    body = fill("body").strip()
    greeting = fill_tokens(template["greeting"] if "greeting" in template else DEFAULT_GREETING, {**values, "family": values.get("family") or "Family"}).strip()
    sign = [fill(k) for k in ("sign_name", "sign_title", "sign_phone", "sign_email")]
    foot = [fill(k) for k in ("foot_address", "foot_phone", "foot_email", "foot_website")]
    closing = fill("closing")

    text_body = re.sub(r"\n{3,}", "\n\n", TEMPLATE_IMAGE_RE.sub("", body)).strip()
    text_parts = [date_text, greeting, text_body]
    if links:
        text_parts.append(f"Please let us know if {values.get('player') or 'your player'} will join the team:\nAccept: {links['accept']}\nDecline: {links['decline']}")
    text_parts.append("\n".join(p for p in [closing, *sign] if p))
    footer_line = " · ".join(p.replace("\n", ", ") for p in foot if p)
    if footer_line:
        text_parts.append(f"{club} · {footer_line}")
    plain = "\n\n".join(p for p in text_parts if p)

    sms = fill("text").strip()
    if links:
        sms = f"{sms} Accept or decline: {links['page']}"
    sms = f"{club}: {sms}"[:MAX_TEXT_LEN]

    srcs = image_srcs or {}

    def picture(match: re.Match) -> str:
        src = srcs.get(match.group(1))
        return f'<img src="{esc(src)}" alt="" style="display:block;max-width:100%;height:auto;margin:4px 0;border:0">' if src else ""

    def para(p: str) -> str:
        inner = TEMPLATE_IMAGE_RE.sub(picture, esc(p).replace(chr(10), "<br>"))
        inner = re.sub(r"^(?:<br>)+|(?:<br>)+$", "", inner)
        return f'<p style="margin:0 0 16px;line-height:1.45">{inner}</p>' if inner else ""

    letter = "".join(para(p.strip()) for p in re.split(r"\n\s*\n", body) if p.strip())
    buttons = ""
    if links:
        buttons = (
            f'<p style="margin:6px 0 10px;line-height:1.45">Please let us know if {esc(values.get("player") or "your player")} will join the team:</p>'
            '<table role="presentation" cellpadding="0" cellspacing="0" style="margin:0 0 22px"><tr>'
            f'<td style="background:{primary};border-radius:6px"><a href="{esc(links["accept"])}" '
            'style="display:inline-block;padding:11px 22px;color:#111111;font-weight:700;text-decoration:none">Accept the spot</a></td>'
            '<td style="width:10px"></td>'
            f'<td style="border:1px solid #9aa3ad;border-radius:6px"><a href="{esc(links["decline"])}" '
            'style="display:inline-block;padding:10px 20px;color:#333333;font-weight:600;text-decoration:none">Decline</a></td>'
            "</tr></table>"
        )
    sign_html = ""
    if closing or any(sign):
        sign_html = (
            (f'<p style="margin:26px 0 6px">{esc(closing)}</p>' if closing else "")
            + (
                f'<p style="margin:0 0 4px;font-family:\'Snell Roundhand\',\'Brush Script MT\',\'Segoe Script\',\'Apple Chancery\',\'Lucida Handwriting\',cursive;'
                f'font-size:28px;line-height:1.2;color:#111111">{esc(sign[0])}</p>'
                if sign[0]
                else ""
            )
            + f'<p style="margin:0;line-height:1.4">{"<br>".join(esc(s) for s in sign if s)}</p>'
        )
    head = (
        f'<img src="{esc(logo_src)}" alt="{esc(club)}" height="52" style="display:block;height:52px;width:auto;border:0">'
        if logo_src
        else f'<span style="font-size:28px;font-weight:800;letter-spacing:3px;color:{primary}">{esc(club.upper())}</span>'
    )
    footer = letter_footer_html(foot)
    page = (
        '<!doctype html><html><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1"></head>'
        '<body style="margin:0;padding:24px 12px;background:#f2f3f5;'
        'font-family:Helvetica,Arial,sans-serif;color:#111111">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:680px;background:#ffffff">'
        '<tr><td style="background:#262626;background-image:linear-gradient(90deg,#1c1c1c,#333333);'
        f'border-top:2px solid #1f6f78;border-bottom:2px solid #1f6f78;padding:14px 22px">{head}</td></tr>'
        f'<tr><td style="padding:34px 26px 30px;font-size:15px">'
        f'<p style="margin:0 0 34px">{date_html}</p>'
        + (f'<p style="margin:0 0 18px">{esc(greeting)}</p>' if greeting else "")
        + f"{letter}{buttons}{sign_html}</td></tr>"
        f"{footer}"
        "</table></td></tr></table></body></html>"
    )
    return {"subject": fill("subject").strip() or f"{club} tryout results", "text": plain, "html": page, "sms": sms}


MAX_EMAIL_CHECKS = 60
MAX_DELIVERY_PROBLEMS = 20
MAX_STORE_TEAMS = 60


def check_email_payload(payload: object) -> dict:
    """Which of the given addresses look like they won't get mail."""
    emails = payload.get("emails") if isinstance(payload, dict) else None
    if not isinstance(emails, list) or not all(isinstance(e, str) for e in emails):
        raise ValueError("Send a list of email addresses")
    if len(emails) > MAX_EMAIL_CHECKS:
        raise ValueError(f"Check at most {MAX_EMAIL_CHECKS} addresses at a time")
    return {"results": email_check.check_addresses([e[:254] for e in emails])}


REFUSED_TEXT = "the mail server refused that address"
# Every email sent is remembered (address, Message-ID, what it was) long enough
# for a bounce to come back and be matched to it.
SENT_MAIL_KEEP = 3000
SENT_MAIL_DAYS = 30
BOUNCE_GUESS_DAYS = 3
MAX_BOUNCES_SHOWN = 50


class BouncedAddressError(Exception):
    """An email wasn't sent because an earlier one to the address bounced."""


def refused_addresses(value: object) -> list[str]:
    """The addresses a send_email call reports as refused."""
    if isinstance(value, (list, tuple, set, dict)):
        return [r for r in value if isinstance(r, str)]
    return []


def delivery_error_text(exc: Exception) -> str:
    """A short, plain reason an email or text failed."""
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return "the mail server didn't accept the username or password (Gmail, Yahoo and iCloud need an app password)"
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return REFUSED_TEXT
    if isinstance(exc, smtplib.SMTPSenderRefused):
        return "the mail server won't send from that From address; use the address you sign in with"
    if isinstance(exc, smtplib.SMTPServerDisconnected):
        return "the mail server hung up; check the server name and port, and that this network allows outgoing mail"
    if isinstance(exc, (socket.gaierror, ConnectionRefusedError)):
        return "couldn't reach the mail server; check the server name and port"
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return "the server took too long to answer; check the server name and port"
    if isinstance(exc, ssl.SSLError):
        return "secure connection failed; try port 587, or 465 for servers that need SSL"
    text = str(exc).strip()
    return text[:200] or exc.__class__.__name__


def bounce_error_text(exc: Exception, host: str) -> str:
    """A short, plain reason the mailbox couldn't be read."""
    if isinstance(exc, imaplib.IMAP4.error):
        text = str(exc)
        if re.search(r"auth|login|credentials|password|invalid", text, re.I):
            return f"{host} didn't accept the username or app password"
        return f"{host} said: {text[:160]}"
    if isinstance(exc, (socket.gaierror, ConnectionRefusedError)):
        return f"couldn't reach {host}"
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return f"{host} took too long to answer"
    if isinstance(exc, ssl.SSLError):
        return f"secure connection to {host} failed"
    return (str(exc).strip() or exc.__class__.__name__)[:200]


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def clean_text(value: object, field: str, max_len: int) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field} is required")
    text = " ".join(value.split())
    if not text:
        raise ValueError(f"{field} is required")
    if len(text) > max_len:
        raise ValueError(f"{field} must be {max_len} characters or fewer")
    return text


def clean_optional_text(value: object, max_len: int) -> str:
    """Single-line text with spaces tidied, cut to max_len; blank when missing."""
    if value is None:
        return ""
    return " ".join(str(value).split())[:max_len]


def clean_text_block(value: object, field: str, max_len: int) -> str:
    """Like clean_text, but keeps line breaks (at most one blank line in a row)."""
    if not isinstance(value, str):
        raise ValueError(f"{field} is required")
    lines = [" ".join(line.split()) for line in value.replace("\r\n", "\n").split("\n")]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    if not text:
        raise ValueError(f"{field} is required")
    if len(text) > max_len:
        raise ValueError(f"{field} must be {max_len} characters or fewer")
    return text


def parse_number(value: object) -> int | None:
    if value is None or value == "":
        return None
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Jersey number must be a whole number from 0 to 99") from exc
    if number < 0 or number > 99:
        raise ValueError("Jersey number must be a whole number from 0 to 99")
    return number


def parse_score(value: object) -> float:
    try:
        score = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Rating must be from 1 to 5 in steps of 0.5") from exc
    halves = round(score * 2)
    if abs(score * 2 - halves) > 1e-9:
        raise ValueError("Rating must be from 1 to 5 in steps of 0.5")
    if halves < 2 or halves > 10:
        raise ValueError("Rating must be from 1 to 5 in steps of 0.5")
    score = halves / 2
    # Keep whole numbers as ints so stored scores and JSON stay clean.
    return int(score) if score.is_integer() else score


def parse_position(value: object) -> str:
    position = clean_text(value, "Position", 40)
    if position not in POSITIONS:
        raise ValueError("Choose a position from the list")
    return position


def parse_optional_position(value: object) -> str:
    """Secondary position is optional; blank means none."""
    if value is None:
        return ""
    if isinstance(value, str) and not value.strip():
        return ""
    return parse_position(value)


def parse_team_year(value: object) -> str:
    """Optional team/season year, e.g. "2025" or "2024-25"; blank means unset."""
    if value is None:
        return ""
    text = " ".join(str(value).split())
    if not text:
        return ""
    if len(text) > 20:
        raise ValueError("Team year must be 20 characters or fewer")
    return text


def parse_grad_year(value: object) -> str:
    """Optional graduation year, e.g. "2028"; blank means unset."""
    if value is None:
        return ""
    text = " ".join(str(value).split())
    if not text:
        return ""
    if len(text) > 9:
        raise ValueError("Graduation year must be 9 characters or fewer")
    return text


def parse_team_type(value: object) -> str:
    """Optional squad/age-group type; blank means unset, else from TEAM_TYPES."""
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        return ""
    if text not in TEAM_TYPES:
        raise ValueError("Choose a team type from the list")
    return text


def parse_exit_velo(value: object) -> object:
    """Optional exit velocity in MPH; blank means unset, otherwise 0-200."""
    if value is None:
        return ""
    if isinstance(value, str) and not value.strip():
        return ""
    try:
        mph = float(value)
    except (TypeError, ValueError):
        raise ValueError("Exit velo must be a number")
    if mph != mph or mph in (float("inf"), float("-inf")):
        raise ValueError("Exit velo must be a number")
    if mph < 0 or mph > 200:
        raise ValueError("Exit velo must be between 0 and 200 MPH")
    return round(mph, 2)


def parse_pitch_velo(value: object) -> object:
    """Optional pitching velocity in MPH; blank means unset, otherwise 0-200."""
    if value is None:
        return ""
    if isinstance(value, str) and not value.strip():
        return ""
    try:
        mph = float(value)
    except (TypeError, ValueError):
        raise ValueError("Velocity must be a number")
    if mph != mph or mph in (float("inf"), float("-inf")):
        raise ValueError("Velocity must be a number")
    if mph < 0 or mph > 200:
        raise ValueError("Velocity must be between 0 and 200 MPH")
    return round(mph, 2)


def parse_throw_speed(value: object) -> object:
    """Optional throwing speed in MPH; blank means unset, otherwise 0-200."""
    if value is None:
        return ""
    if isinstance(value, str) and not value.strip():
        return ""
    try:
        mph = float(value)
    except (TypeError, ValueError):
        raise ValueError("Throw speed must be a number")
    if mph != mph or mph in (float("inf"), float("-inf")):
        raise ValueError("Throw speed must be a number")
    if mph < 0 or mph > 200:
        raise ValueError("Throw speed must be between 0 and 200 MPH")
    return round(mph, 2)


def parse_base_time(value: object) -> object:
    """Optional base-running time in seconds; blank means unset, otherwise 0-60."""
    if value is None:
        return ""
    if isinstance(value, str) and not value.strip():
        return ""
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        raise ValueError("Time must be a number")
    if seconds != seconds or seconds in (float("inf"), float("-inf")):
        raise ValueError("Time must be a number")
    if seconds < 0 or seconds > 60:
        raise ValueError("Time must be between 0 and 60 seconds")
    return round(seconds, 2)


def parse_distance(value: object) -> object:
    """Optional hitting distance in feet; blank means unset, otherwise 0-1000."""
    if value is None:
        return ""
    if isinstance(value, str) and not value.strip():
        return ""
    try:
        feet = float(value)
    except (TypeError, ValueError):
        raise ValueError("Distance must be a number")
    if feet != feet or feet in (float("inf"), float("-inf")):
        raise ValueError("Distance must be a number")
    if feet < 0 or feet > 1000:
        raise ValueError("Distance must be between 0 and 1000 feet")
    return round(feet, 2)



def metric_parser(key: str):
    return {
        "exit_velo": parse_exit_velo,
        "pitch_velo": parse_pitch_velo,
        "throw_speed": parse_throw_speed,
        "distance": parse_distance,
        "base_time": parse_base_time,
    }[key]


def parse_custom_value(value: object, label: str) -> object:
    if value is None or (isinstance(value, str) and not value.strip()):
        return ""
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a number")
    try:
        number = float(str(value).strip())
    except ValueError:
        raise ValueError(f"{label} must be a number") from None
    if not math.isfinite(number) or number < 0 or number > MAX_CUSTOM_METRIC_VALUE:
        raise ValueError(f"{label} must be between 0 and {MAX_CUSTOM_METRIC_VALUE}")
    return round(number, 2)


def parse_measure_date(value: object, today: str | None = None) -> str:
    if value in (None, ""):
        return today or datetime.now().date().isoformat()
    day = parse_event_date(value, "Date")
    if day > (today or datetime.now().date().isoformat()):
        raise ValueError("Measurements can't be dated in the future")
    return day

def parse_optional_contact(value: object) -> str:
    """Contact info (email or phone) is optional; blank means none."""
    if value is None:
        return ""
    text = " ".join(str(value).split())
    if not text:
        return ""
    if len(text) > 120:
        raise ValueError("Contact must be 120 characters or fewer")
    return text


def parse_staff_email(value: object) -> str:
    email = str(value or "").strip()
    if len(email) > 254 or (email and not EMAIL_RE.match(email)):
        raise ValueError("Enter an email address like name@example.com")
    return email


def parse_staff_phone(value: object) -> str:
    phone = " ".join(str(value or "").split())
    if len(phone) > 40 or not PHONE_RE.match(phone) or (phone and len(re.sub(r"\D", "", phone)) < 7):
        raise ValueError("Enter a phone number with digits, like 555-123-4567")
    return phone


MAX_LETTER_COPIES = 20


def parse_copy_emails(value: object, label: str) -> tuple:
    """CC or BCC addresses for a letter: a list (or comma-separated text) of
    emails, de-duplicated."""
    if value in (None, "", []):
        return ()
    items = value if isinstance(value, list) else re.split(r"[,;\s]+", str(value))
    out: list[str] = []
    for item in items:
        email = str(item or "").strip()
        if not email:
            continue
        if len(email) > 254 or not EMAIL_RE.match(email):
            raise ValueError(f"{label}: {email[:60]} isn't an email address")
        if email.casefold() not in [e.casefold() for e in out]:
            out.append(email)
    return tuple(out)


def staff_reach(member: dict) -> tuple[str, str]:
    """A staff member's (email, phone). Older records keep both in one
    free-text "contact" field, so pull them apart from that."""
    if "email" in member or "phone" in member:
        return str(member.get("email") or ""), str(member.get("phone") or "")
    text = str(member.get("contact") or "").strip()
    found = re.search(r"[^\s@,;]+@[^\s@,;]+\.[^\s@,;]+", text)
    email = found.group(0) if found else ""
    rest = text.replace(email, "") if email else text
    phone = " ".join(rest.replace(",", " ").replace(";", " ").split()) if len(re.sub(r"\D", "", rest)) >= 7 else ""
    return email, phone


def staff_contact_fields(payload: dict) -> dict:
    """email/phone from the form, with the old combined "contact" kept in
    step for anything that still shows it."""
    if "email" in payload or "phone" in payload:
        email, phone = parse_staff_email(payload.get("email")), parse_staff_phone(payload.get("phone"))
    else:
        email, phone = staff_reach({"contact": parse_optional_contact(payload.get("contact"))})
    return {"email": email, "phone": phone, "contact": " · ".join(x for x in (email, phone) if x)}


def parse_staff(payload: object) -> dict:
    """Validate a staff member: name, role, contact, and admin access level."""
    if not isinstance(payload, dict):
        raise ValueError("Send staff details in the request body")
    name = clean_text(payload.get("name"), "Staff name", 80)
    role = clean_text(payload.get("role"), "Role", 60)
    access_level = clean_text(payload.get("access_level"), "Access level", 40)
    if access_level not in STAFF_ACCESS_LEVELS:
        raise ValueError("Choose an access level from the list")
    return {
        "name": name,
        "role": role,
        **staff_contact_fields(payload),
        "access_level": access_level,
    }


SITE_ADMIN_GRANT_ONLY = "Only a Site admin can give or remove the Site admin role"
SITE_ADMIN_NEEDS_FULL = "A Site admin needs Full access. Choose Full, or turn off Site admin."


def parse_site_admin_flag(payload: object) -> bool | None:
    """The Site admin role in a staff form: True, False, or None when absent."""
    if not isinstance(payload, dict) or "site_admin" not in payload:
        return None
    value = payload["site_admin"]
    if not isinstance(value, bool):
        raise ValueError("Site admin must be on or off")
    return value


def parse_staff_password(value: object) -> str:
    """Validate a staff member's access password."""
    if not isinstance(value, str) or not value:
        raise ValueError("Password is required")
    if len(value) < 4:
        raise ValueError("Password must be at least 4 characters")
    if len(value) > 128:
        raise ValueError("Password must be 128 characters or fewer")
    return value


def parse_optional_name(value: object, field: str, max_len: int) -> str:
    """A free-text field that may be left blank."""
    if value is None:
        return ""
    text = " ".join(str(value).split())
    if not text:
        return ""
    if len(text) > max_len:
        raise ValueError(f"{field} must be {max_len} characters or fewer")
    return text


def parse_optional_season(value: object) -> str:
    """Optional season, chosen from a fixed list; blank means unset."""
    if value is None:
        return ""
    text = " ".join(str(value).split())
    if not text:
        return ""
    if text not in TEAM_SEASONS:
        raise ValueError("Choose a season from the list")
    return text


def parse_optional_play_year(value: object) -> str:
    """Optional years-of-play designation (first or second year); blank means unset."""
    if value is None:
        return ""
    text = " ".join(str(value).split())
    if not text:
        return ""
    if text not in TEAM_PLAY_YEARS:
        raise ValueError("Choose first or second year of play")
    return text


def parse_optional_age_bracket(value: object) -> str:
    """Optional girls' softball age bracket (e.g. 12u); blank means unset."""
    if value is None:
        return ""
    text = " ".join(str(value).split())
    if not text:
        return ""
    if text not in TEAM_AGE_BRACKETS:
        raise ValueError("Choose an age bracket from the list")
    return text


def parse_team(payload: object) -> dict:
    """Validate team information: name, year, season, age bracket, and years of play."""
    if not isinstance(payload, dict):
        raise ValueError("Send team details in the request body")
    return {
        "name": parse_optional_name(payload.get("name"), "Team name", 80),
        "year": parse_team_year(payload.get("year")),
        "season": parse_optional_season(payload.get("season")),
        "age_bracket": parse_optional_age_bracket(payload.get("age_bracket")),
        "play_year": parse_optional_play_year(payload.get("play_year")),
        "sport": parse_sport(payload.get("sport")),
    }


def parse_sport(value: object) -> str:
    """Softball or Baseball; blank means the default (Softball)."""
    if value is None:
        return DEFAULT_SPORT
    text = " ".join(str(value).split())
    if not text:
        return DEFAULT_SPORT
    for sport in SPORTS:
        if text.casefold() == sport.casefold():
            return sport
    raise ValueError("Choose softball or baseball")


def parse_team_record(payload: object) -> dict:
    """A team in the multi-team list: like parse_team but the name is required."""
    fields = parse_team(payload)
    if not fields["name"]:
        raise ValueError("Team name is required")
    return fields


def parse_event_date(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} is required")
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date().isoformat()
    except ValueError:
        raise ValueError(f"{field} must be a date like 2026-11-21") from None


def parse_money(value: object, field: str) -> int:
    """Dollars like "125", "125.5" or "$1,250.00" (or a number) as whole cents."""
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{field} must be a dollar amount")
    text = str(value).strip().replace("$", "").replace(",", "")
    if not re.fullmatch(r"\d{1,7}(?:\.\d{0,2})?|\.\d{1,2}", text):
        raise ValueError(f"{field} must be a dollar amount like 125.00")
    cents = round(float(text) * 100)
    if cents > MAX_FEE_AMOUNT:
        raise ValueError(f"{field} is too large")
    return cents


def parse_sibling_discount(value: object, with_order: bool = False) -> dict:
    """{kind, value, value3?, order?}: the discount for the second child, and
    optionally a different one for the third and later."""
    if not isinstance(value, dict) or value.get("kind") not in ("percent", "amount"):
        raise ValueError("Choose a percent or dollar sibling discount")

    def amount(raw: object, label: str) -> int | float:
        if value["kind"] == "percent":
            if not isinstance(raw, (int, float)) or isinstance(raw, bool) or not 0 <= raw <= 100:
                raise ValueError(f"The {label} discount must be 0 to 100 percent")
            return round(float(raw), 2)
        return parse_money(raw, f"The {label} discount")

    out: dict = {"kind": value["kind"], "value": amount(value.get("value"), "sibling")}
    if value.get("value3") not in (None, ""):
        out["value3"] = amount(value.get("value3"), "third-child")
    if with_order:
        order = value.get("order", "oldest")
        if order not in FEE_SIBLING_ORDERS:
            raise ValueError("Choose who pays full price")
        out["order"] = order
    return out


def card_surcharge(amount: int, card_fee: dict) -> int:
    """What to add so the organization still nets ``amount`` after the
    processor's percent-plus-fixed fee."""
    if not card_fee or card_fee.get("mode") != "add":
        return 0
    rate = float(card_fee.get("percent") or 0) / 100
    fixed = int(card_fee.get("fixed") or 0)
    if rate >= 1:
        return 0
    return max(0, math.ceil((amount + fixed) / (1 - rate)) - amount)


def csv_cell(value: object) -> str:
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def money_text(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def parse_fee_provider(payload: dict, method: str) -> str:
    if method != "online":
        return ""
    return clean_text(payload.get("provider") or "Online", "Payment provider", 40)


def parse_fee_date(value: object) -> str:
    today = datetime.now().date().isoformat()
    if value in (None, ""):
        return today
    day = parse_event_date(value, "Date")
    if day > today:
        raise ValueError("Payments can't be dated in the future")
    return day


class StripeClient:
    """Stripe Checkout through its REST API: a hosted card page for one
    payment, then a status check when the family comes back."""

    def _call(self, key: str, method: str, path: str, form: dict | None = None) -> dict:
        body = urlencode(form or {}).encode("utf-8") if form is not None else None
        req = urllib.request.Request(f"{STRIPE_API}{path}", data=body, method=method, headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/x-www-form-urlencoded",
        })
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                message = json.loads(exc.read().decode("utf-8")).get("error", {}).get("message")
            except Exception:
                message = None
            raise ValueError(f"Stripe: {message or exc.reason}") from None
        except (urllib.error.URLError, OSError) as exc:
            raise ValueError(f"Couldn't reach Stripe: {exc}") from None

    def create_session(self, key: str, info: dict) -> dict:
        form = {
            "mode": "payment",
            "line_items[0][quantity]": "1",
            "line_items[0][price_data][currency]": "usd",
            "line_items[0][price_data][unit_amount]": str(info["amount"]),
            "line_items[0][price_data][product_data][name]": info["name"],
            "success_url": info["success_url"],
            "cancel_url": info["cancel_url"],
            "expires_at": str(int(time.time()) + CARD_SESSION_SECONDS),
        }
        if info.get("description"):
            form["line_items[0][price_data][product_data][description]"] = info["description"]
        if info.get("surcharge"):
            form.update({
                "line_items[1][quantity]": "1",
                "line_items[1][price_data][currency]": "usd",
                "line_items[1][price_data][unit_amount]": str(info["surcharge"]),
                "line_items[1][price_data][product_data][name]": "Card processing fee",
            })
        for k, v in (info.get("metadata") or {}).items():
            form[f"metadata[{k}]"] = v
        data = self._call(key, "POST", "/checkout/sessions", form)
        return {"id": data["id"], "url": data["url"]}

    def get_session(self, key: str, session_id: str) -> dict:
        if not re.fullmatch(r"cs_[A-Za-z0-9_]{8,200}", session_id or ""):
            raise KeyError("Payment not found")
        return self._call(key, "GET", f"/checkout/sessions/{session_id}")


def parse_event_time(value: object, field: str) -> str:
    """24-hour HH:MM, or blank."""
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        return ""
    try:
        return datetime.strptime(text, "%H:%M").strftime("%H:%M")
    except ValueError:
        raise ValueError(f"{field} must be a time like 18:30") from None


def parse_event(payload: object) -> dict:
    """Validate a schedule event (team checked by the store)."""
    if not isinstance(payload, dict):
        raise ValueError("Send event details in the request body")
    kind = str(payload.get("type") or "").strip().casefold()
    if kind not in EVENT_TYPES:
        raise ValueError("Choose practice, game, tournament, training, or scrimmage")
    title = clean_text(payload.get("title"), "Title", MAX_EVENT_TITLE_LEN)
    date = parse_event_date(payload.get("date"), "Date")
    end_raw = payload.get("end_date")
    end_date = parse_event_date(end_raw, "End date") if end_raw else date
    start_day = datetime.strptime(date, "%Y-%m-%d")
    end_day = datetime.strptime(end_date, "%Y-%m-%d")
    if end_day < start_day:
        raise ValueError("End date can't be before the start date")
    if (end_day - start_day).days >= MAX_EVENT_DAYS:
        raise ValueError(f"Events can span at most {MAX_EVENT_DAYS} days")
    all_day = payload.get("all_day", False)
    if not isinstance(all_day, bool):
        raise ValueError("All day must be true or false")
    start_time = "" if all_day else parse_event_time(payload.get("start_time"), "Start time")
    end_time = "" if all_day else parse_event_time(payload.get("end_time"), "End time")
    if not all_day and not start_time:
        raise ValueError("Start time is required unless the event is all day")
    if start_time and end_time and end_date == date and end_time < start_time:
        raise ValueError("End time can't be before the start time")
    return {
        "type": kind,
        "title": title,
        "date": date,
        "end_date": end_date,
        "all_day": all_day,
        "start_time": start_time,
        "end_time": end_time,
        "location": parse_optional_name(payload.get("location"), "Location", MAX_EVENT_LOCATION_LEN),
        "notes": parse_optional_notes(payload.get("notes")),
    }


def parse_calendar_url(value: object) -> str:
    """A calendar subscription link; webcal:// (what GameChanger hands out) is
    the same feed over https."""
    text = str(value or "").strip()
    if not text:
        return ""
    if len(text) > MAX_CALENDAR_URL_LEN:
        raise ValueError("That link is too long")
    if text.lower().startswith("webcal://"):
        text = "https://" + text[len("webcal://"):]
    parsed = urlparse(text)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise ValueError("Paste the calendar link from GameChanger (it starts with webcal:// or https://)")
    return text


def parse_optional_date(value: object, field: str) -> str:
    if value is None or (isinstance(value, str) and not value.strip()):
        return ""
    return parse_event_date(value, field)


def parse_optional_money(value: object, field: str) -> float | None:
    """Dollars like 1500, "1,500" or "$1,500.50"; blank means not set."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, bool):
        raise ValueError(f"{field} must be an amount in dollars")
    text = str(value).strip().replace("$", "").replace(",", "")
    try:
        amount = float(text)
    except ValueError:
        raise ValueError(f"{field} must be an amount in dollars") from None
    if not math.isfinite(amount) or amount < 0 or amount > MAX_STORE_MONEY:
        raise ValueError(f"{field} must be between $0 and ${MAX_STORE_MONEY:,}")
    return round(amount, 2)


def parse_future_time(value: object, field: str, now: datetime) -> str:
    """An ISO date-time from the browser, which must be in the coming year."""
    when = parse_utc(value) if isinstance(value, str) else None
    if not when:
        raise ValueError(f"{field} needs a date and time")
    if when < now - timedelta(minutes=1):
        raise ValueError(f"{field} must be in the future")
    if when > now + timedelta(days=366):
        raise ValueError(f"{field} must be within the next year")
    return when.astimezone(timezone.utc).replace(microsecond=0).isoformat()


def short_day(iso: str) -> str:
    try:
        day = datetime.strptime(iso, "%Y-%m-%d")
    except (TypeError, ValueError):
        return iso or ""
    return f"{day:%a %b} {day.day}"


def parse_library(value: object) -> str:
    library = str(value or "resources").strip().casefold()
    if library not in RESOURCE_LIBRARIES:
        raise ValueError("Choose Resources or Drills & Plans")
    return library


def resource_library(item: dict) -> str:
    return item.get("library") or "resources"


def resource_category_label(item: dict) -> str:
    labels = DRILL_CATEGORY_LABELS if resource_library(item) == "drills" else RESOURCE_CATEGORY_LABELS
    return labels.get(item.get("category"), "Resource")


def parse_resource_url(value: object) -> str:
    text = str(value or "").strip()
    if not text:
        raise ValueError("Paste the link's web address")
    if len(text) > MAX_RESOURCE_URL_LEN:
        raise ValueError("That link is too long")
    if "://" not in text and re.match(r"^[\w-]+(\.[\w-]+)+(/|$)", text):
        text = "https://" + text
    parsed = urlparse(text)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise ValueError("Links must be web addresses starting with http:// or https://")
    return text


def jpeg_size(data: bytes) -> tuple[int, int, int]:
    """Width, height and colour components of a baseline or progressive JPEG."""
    if data[:2] != b"\xff\xd8":
        raise ValueError("Send the card as a JPEG")
    i = 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7 or marker == 0xFF:
            i += 1 if marker == 0xFF else 2
            continue
        length = int.from_bytes(data[i + 2:i + 4], "big")
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            if i + 10 > len(data):
                break
            height = int.from_bytes(data[i + 5:i + 7], "big")
            width = int.from_bytes(data[i + 7:i + 9], "big")
            return width, height, data[i + 9]
        i += 2 + length
    raise ValueError("The card image couldn't be read")


def _pdf_text(value: str) -> bytes:
    raw = str(value).encode("latin-1", "replace")
    return b"(" + raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"


def player_card_pdf(title: str, front: bytes, back: bytes) -> bytes:
    """A letter page with the card front and back side by side at actual
    trading-card size (2.5 x 3.5 in), ready to view, save or print."""
    images = []
    for data in (front, back):
        width, height, components = jpeg_size(data)
        if components not in (1, 3) or not (0 < width <= 6000 and 0 < height <= 6000):
            raise ValueError("The card image must be an RGB JPEG")
        images.append((data, width, height, "/DeviceGray" if components == 1 else "/DeviceRGB"))
    card_w, card_h, gap = 180, 252, 36
    left = (612 - (2 * card_w + gap)) / 2
    bottom = 792 - 108 - card_h
    content = b"".join([
        b"BT /F2 18 Tf 72 720 Td " + _pdf_text(title) + b" Tj ET\n",
        b"BT /F1 10 Tf 72 702 Td " + _pdf_text("Player card - front and back") + b" Tj ET\n",
        f"q {card_w} 0 0 {card_h} {left:.2f} {bottom} cm /Im1 Do Q\n".encode(),
        f"q {card_w} 0 0 {card_h} {left + card_w + gap:.2f} {bottom} cm /Im2 Do Q\n".encode(),
        f"0.6 G 0.5 w {left:.2f} {bottom} {card_w} {card_h} re S {left + card_w + gap:.2f} {bottom} {card_w} {card_h} re S\n".encode(),
        f"BT /F1 9 Tf {left:.2f} {bottom - 16} Td ".encode() + _pdf_text("Front") + b" Tj ET\n",
        f"BT /F1 9 Tf {left + card_w + gap:.2f} {bottom - 16} Td ".encode() + _pdf_text("Back") + b" Tj ET\n",
        f"BT /F1 9 Tf 72 {bottom - 48} Td ".encode() + _pdf_text("To print a real-size card, print at 100% (Actual size) and cut along the gray lines.") + b" Tj ET\n",
    ])
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 8 0 R "
        b"/Resources << /Font << /F1 4 0 R /F2 5 0 R >> /XObject << /Im1 6 0 R /Im2 7 0 R >> >> >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
    ]
    for data, width, height, space in images:
        objects.append(
            f"<< /Type /XObject /Subtype /Image /Width {width} /Height {height} /ColorSpace {space} "
            f"/BitsPerComponent 8 /Filter /DCTDecode /Length {len(data)} >>\nstream\n".encode() + data + b"\nendstream"
        )
    objects.append(f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"endstream")
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def sniff_image_type(data: bytes) -> str | None:
    """The image type from the file's first bytes, for the formats we accept."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _ics_unescape(value: str) -> str:
    out = []
    i = 0
    while i < len(value):
        ch = value[i]
        if ch == "\\" and i + 1 < len(value):
            nxt = value[i + 1]
            out.append("\n" if nxt in "nN" else nxt)
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _ics_lines(text: str):
    """Yield (name, params, value) for each unfolded content line."""
    unfolded: list[str] = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if raw[:1] in (" ", "\t") and unfolded:
            unfolded[-1] += raw[1:]
        elif raw:
            unfolded.append(raw)
    for line in unfolded:
        in_quotes = False
        split_at = -1
        for index, ch in enumerate(line):
            if ch == '"':
                in_quotes = not in_quotes
            elif ch == ":" and not in_quotes:
                split_at = index
                break
        if split_at < 0:
            continue
        head, value = line[:split_at], line[split_at + 1:]
        parts = head.split(";")
        params = {}
        for part in parts[1:]:
            key, _, val = part.partition("=")
            params[key.strip().upper()] = val.strip().strip('"')
        yield parts[0].strip().upper(), params, value


def _local_zone(name: str | None):
    if name:
        try:
            from zoneinfo import ZoneInfo

            return ZoneInfo(name)
        except Exception:
            pass
    return datetime.now().astimezone().tzinfo


def _ics_datetime(value: str, params: dict, zone) -> tuple[str, str]:
    """Return (YYYY-MM-DD, HH:MM or "" for a date-only value). UTC times are
    shown in the calendar's own time zone; TZID times keep their wall clock."""
    value = value.strip()
    if params.get("VALUE", "").upper() == "DATE" or re.fullmatch(r"\d{8}", value):
        day = datetime.strptime(value[:8], "%Y%m%d")
        return day.strftime("%Y-%m-%d"), ""
    match = re.fullmatch(r"(\d{8})T(\d{4})(\d{2})?(Z?)", value)
    if not match:
        raise ValueError("bad date")
    moment = datetime.strptime(match.group(1) + match.group(2), "%Y%m%d%H%M")
    if match.group(4):
        moment = moment.replace(tzinfo=timezone.utc).astimezone(zone)
    return moment.strftime("%Y-%m-%d"), moment.strftime("%H:%M")


def guess_event_type(title: str) -> str:
    folded = title.casefold()
    for kind in ("practice", "tournament", "scrimmage", "training"):
        if kind in folded:
            return kind
    if "clinic" in folded or "lesson" in folded or "workout" in folded:
        return "training"
    return "game"


def parse_calendar(text: object) -> list[dict]:
    """Turn an iCalendar (.ics) feed into schedule-event fields keyed by UID.
    Recurring rules are not expanded; GameChanger lists each game on its own."""
    if not isinstance(text, str) or "BEGIN:VCALENDAR" not in text.upper():
        raise ValueError("That isn't a calendar file (.ics)")
    calendar_zone = None
    events: list[dict] = []
    current: dict | None = None
    depth = 0
    for name, params, value in _ics_lines(text):
        if name == "X-WR-TIMEZONE" and current is None:
            calendar_zone = value.strip()
        elif name == "BEGIN":
            if value.strip().upper() == "VEVENT" and current is None:
                current = {}
                depth = 0
            elif current is not None:
                depth += 1
        elif name == "END":
            if current is not None and depth:
                depth -= 1
            elif current is not None and value.strip().upper() == "VEVENT":
                events.append(current)
                current = None
                if len(events) > MAX_CALENDAR_EVENTS:
                    raise ValueError(f"That calendar has more than {MAX_CALENDAR_EVENTS} events")
        elif current is not None and not depth and name not in current:
            current[name] = (params, value)
    zone = _local_zone(calendar_zone)
    out = []
    for raw in events:
        if "DTSTART" not in raw:
            continue
        try:
            date, start_time = _ics_datetime(raw["DTSTART"][1], raw["DTSTART"][0], zone)
            end_date, end_time = date, ""
            if "DTEND" in raw:
                end_date, end_time = _ics_datetime(raw["DTEND"][1], raw["DTEND"][0], zone)
        except ValueError:
            continue
        all_day = not start_time
        if all_day and end_date > date:
            # An all-day DTEND is the day after the last day.
            end_date = (datetime.strptime(end_date, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        if end_date < date:
            end_date = date
        last_allowed = (datetime.strptime(date, "%Y-%m-%d") + timedelta(days=MAX_EVENT_DAYS - 1)).strftime("%Y-%m-%d")
        end_date = min(end_date, last_allowed)
        if not all_day and end_date == date and end_time and end_time < start_time:
            end_time = ""
        title = _ics_unescape(raw.get("SUMMARY", ({}, ""))[1]).strip() or "Game"
        uid = raw.get("UID", ({}, ""))[1].strip()
        if not uid:
            uid = hashlib.sha256(f"{title}|{date}|{start_time}".encode()).hexdigest()[:32]
        out.append(
            {
                "external_uid": uid[:200],
                "type": guess_event_type(title),
                "title": " ".join(title.split())[:MAX_EVENT_TITLE_LEN],
                "date": date,
                "end_date": end_date,
                "all_day": all_day,
                "start_time": start_time,
                "end_time": "" if all_day else end_time,
                "location": " ".join(_ics_unescape(raw.get("LOCATION", ({}, ""))[1]).split())[:MAX_EVENT_LOCATION_LEN],
                "notes": _ics_unescape(raw.get("DESCRIPTION", ({}, ""))[1]).strip()[:MAX_EVENT_NOTES_LEN],
                "cancelled": raw.get("STATUS", ({}, ""))[1].strip().upper() == "CANCELLED",
            }
        )
    return out


def _check_public_host(url: str) -> None:
    """Calendar links must point at the internet, not this computer or the home
    network (stops the sync from being used to probe local devices)."""
    if CALENDAR_ALLOW_PRIVATE:
        return
    host = urlparse(url).hostname or ""
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        raise ValueError("Couldn't reach that calendar link. Check the address and your internet connection.") from None
    for info in infos:
        address = ipaddress.ip_address(info[4][0].split("%")[0])
        if not address.is_global:
            raise ValueError("That calendar link points to a private network address")


class _CheckedRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlparse(newurl).scheme.lower() not in ("http", "https"):
            raise ValueError("That calendar link redirects somewhere unsupported")
        _check_public_host(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_calendar(url: str) -> str:
    _check_public_host(url)
    opener = urllib.request.build_opener(_CheckedRedirects)
    req = urllib.request.Request(url, headers={"User-Agent": "idev-schedule-sync/1.0", "Accept": "text/calendar, */*"})
    try:
        with opener.open(req, timeout=CALENDAR_FETCH_TIMEOUT) as response:
            body = response.read(MAX_CALENDAR_BYTES + 1)
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403, 404, 410):
            raise ValueError("GameChanger didn't accept that link. Copy a fresh calendar link from the team's schedule.") from None
        raise ValueError(f"GameChanger returned an error ({exc.code}). Try again later.") from None
    except (urllib.error.URLError, OSError):
        raise ValueError("Couldn't reach that calendar link. Check the address and your internet connection.") from None
    if len(body) > MAX_CALENDAR_BYTES:
        raise ValueError("That calendar is too large to import")
    return body.decode("utf-8", errors="replace")


def logo_ip_allowed(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if address.version == 6 and address.ipv4_mapped:
        address = address.ipv4_mapped
    return address.is_global and not (
        address.is_private or address.is_loopback or address.is_link_local or address.is_multicast
        or address.is_reserved or address.is_unspecified
    )


def _logo_socket(host: str, port: int, timeout: float) -> socket.socket:
    """Connect only to the addresses we checked, so a second DNS answer can't
    point the request at this computer or the home network."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        raise ValueError("Couldn't look up that site") from None
    for info in infos:
        if not LOGO_ALLOW_PRIVATE and not logo_ip_allowed(ipaddress.ip_address(info[4][0].split("%")[0])):
            raise ValueError("That site points to a private network address")
    last: OSError | None = None
    for family, kind, proto, _name, address in infos:
        sock = socket.socket(family, kind, proto)
        sock.settimeout(timeout)
        try:
            sock.connect(address)
            return sock
        except OSError as exc:
            sock.close()
            last = exc
    raise ValueError("Couldn't reach that site") from last


class _LogoHTTPConnection(http.client.HTTPConnection):
    def connect(self) -> None:
        self.sock = _logo_socket(self.host, self.port, self.timeout)


class _LogoHTTPSConnection(http.client.HTTPSConnection):
    def connect(self) -> None:
        sock = _logo_socket(self.host, self.port, self.timeout)
        self.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=self.host)


def logo_http_get(url: str, limit: int, deadline: float) -> tuple[str, str, bytes]:
    """GET a public http(s) URL, re-checking every redirect hop. Returns the
    final URL, its Content-Type and at most ``limit`` bytes of body."""
    for _hop in range(LOGO_MAX_REDIRECTS + 1):
        parsed = urlparse(url)
        scheme = parsed.scheme.lower()
        if scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("Only http and https links can be checked")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ValueError("The site took too long to answer")
        cls = _LogoHTTPSConnection if scheme == "https" else _LogoHTTPConnection
        conn = cls(parsed.hostname, parsed.port or (443 if scheme == "https" else 80), timeout=remaining)
        try:
            target = (parsed.path or "/") + (f"?{parsed.query}" if parsed.query else "")
            conn.request("GET", target, headers={
                "User-Agent": "Mozilla/5.0 (compatible; idev-team-tracker/1.0)",
                "Accept": "text/html,image/*;q=0.9,*/*;q=0.5",
            })
            response = conn.getresponse()
            location = response.getheader("Location")
            if response.status in (301, 302, 303, 307, 308) and location:
                url = urljoin(url, location.strip())
                continue
            if response.status != 200:
                raise ValueError(f"The site answered {response.status}")
            chunks, size = [], 0
            while size <= limit:
                if time.monotonic() > deadline:
                    raise ValueError("The site took too long to answer")
                chunk = response.read(min(65536, limit + 1 - size))
                if not chunk:
                    break
                chunks.append(chunk)
                size += len(chunk)
            if size > limit:
                raise ValueError("That file is too large")
            return url, response.getheader("Content-Type") or "", b"".join(chunks)
        except (OSError, http.client.HTTPException) as exc:
            raise ValueError("Couldn't reach that site") from exc
        finally:
            conn.close()
    raise ValueError("The site redirected too many times")


def logo_image_type(data: bytes) -> str:
    """The image type by its magic bytes; empty for anything else (SVG included)."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:4] == b"\x00\x00\x01\x00" and len(data) > 22:
        return "image/x-icon"
    return ""


class _IconParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.base = ""
        self.links: list[tuple[str, str, str, str]] = []
        self.meta: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list) -> None:
        values = {k.lower(): (v or "").strip() for k, v in attrs if k}
        if tag == "base" and values.get("href") and not self.base:
            self.base = values["href"]
        elif tag == "link" and values.get("href"):
            self.links.append((values.get("rel", "").lower(), values["href"], values.get("sizes", "").lower(),
                               values.get("type", "").lower()))
        elif tag == "meta":
            key = (values.get("property") or values.get("name") or "").lower()
            if key in ("og:image", "og:image:url", "og:image:secure_url", "og:site_name") and values.get("content"):
                self.meta.setdefault(key, values["content"])


def _icon_size(sizes: str) -> int:
    best = 0
    for token in sizes.split():
        match = re.fullmatch(r"(\d{1,4})x(\d{1,4})", token)
        if match:
            best = max(best, min(int(match.group(1)), int(match.group(2))))
    return best


def logo_candidates(html: str, page_url: str) -> tuple[list[str], str]:
    """Icon URLs to try, best first, plus the og:site_name (if any)."""
    parser = _IconParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        pass
    base = urljoin(page_url, parser.base) if parser.base else page_url
    touch, icons = [], []
    for rel, href, sizes, kind in parser.links:
        rels = set(rel.split())
        if kind == "image/svg+xml" or urlparse(href).path.lower().endswith(".svg") or href.lower().startswith("data:"):
            continue
        if rels & {"apple-touch-icon", "apple-touch-icon-precomposed"}:
            touch.append((_icon_size(sizes) or 180, href))
        elif "icon" in rels:
            icons.append((_icon_size(sizes), href))
    ordered = [h for _s, h in sorted(touch, key=lambda t: -t[0])] + [h for _s, h in sorted(icons, key=lambda t: -t[0])]
    ordered.append("/favicon.ico")
    og = parser.meta.get("og:image:secure_url") or parser.meta.get("og:image") or parser.meta.get("og:image:url")
    if og:
        ordered.append(og)
    urls = []
    for href in ordered:
        absolute = urljoin(base, href)
        if urlparse(absolute).scheme.lower() in ("http", "https") and absolute not in urls:
            urls.append(absolute)
    return urls, " ".join(parser.meta.get("og:site_name", "").split())[:80]


def fetch_site_logo(url: str, get=logo_http_get) -> dict | None:
    """Find the organization's logo for a fundraiser link. Returns the image
    bytes, its type, where it came from and a display name, or None."""
    deadline = time.monotonic() + LOGO_FETCH_TIMEOUT
    host = (urlparse(url).hostname or "").lower()
    site_name = host[4:] if host.startswith("www.") else host
    try:
        final_url, _type, body = get(url, MAX_LOGO_PAGE_BYTES, deadline)
        candidates, og_name = logo_candidates(body.decode("utf-8", errors="replace"), final_url)
        site_name = og_name or site_name
    except ValueError:
        candidates = [urljoin(url, "/favicon.ico")]
    for candidate in candidates[:6]:
        if time.monotonic() >= deadline:
            break
        try:
            _final, _type, data = get(candidate, MAX_LOGO_BYTES, deadline)
        except ValueError:
            continue
        kind = logo_image_type(data)
        if kind:
            return {"data": data, "type": kind, "source": candidate, "site_name": site_name}
    return None


def parse_optional_notes(value: object) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("Notes must be text")
    text = value.strip()
    if len(text) > MAX_EVENT_NOTES_LEN:
        raise ValueError(f"Notes must be {MAX_EVENT_NOTES_LEN} characters or fewer")
    return text


def parse_optional_link(value: object) -> str:
    """Optional drill link; only http(s) URLs are allowed (blocks javascript:/data:)."""
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        return ""
    if len(text) > MAX_DRILL_LINK_LEN:
        raise ValueError(f"Link must be {MAX_DRILL_LINK_LEN} characters or fewer")
    parsed = urlparse(text)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise ValueError("Link must be a http or https URL")
    return text


def parse_drill(payload: object) -> dict:
    """Validate a skill-development drill: name, practice frequency, and link."""
    if not isinstance(payload, dict):
        raise ValueError("Send drill details in the request body")
    return {
        "name": clean_text(payload.get("name"), "Drill name", MAX_DRILL_NAME_LEN),
        "frequency": parse_optional_name(
            payload.get("frequency"), "Frequency", MAX_DRILL_FREQ_LEN
        ),
        "link": parse_optional_link(payload.get("link")),
    }


def normalize_position(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        return "Utility"
    text = " ".join(value.split())
    for position in POSITIONS:
        if text.casefold() == position.casefold():
            return position
    return POSITION_ALIASES.get(text.casefold(), "Utility")


def normalize_header(value: str) -> str:
    text = value.lstrip("\ufeff").strip().casefold()
    if text == "#":
        return "number"
    return re.sub(r"[^a-z0-9]+", "", text)


def parse_roster_text(text: object) -> tuple[list[dict], list[dict]]:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Choose a CSV file or paste a roster")
    if len(text.encode("utf-8")) > MAX_ROSTER_TEXT_BYTES:
        raise ValueError("Roster file must be 200 KB or smaller")

    try:
        rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))
    except csv.Error as exc:
        raise ValueError("Roster is not valid CSV") from exc
    rows = [
        [cell.strip() for cell in row]
        for row in rows
        if any(cell.strip() for cell in row)
    ]
    if not rows:
        raise ValueError("No players found in this roster")

    name_aliases = {"roster", "player", "playername", "name"}
    number_aliases = {"number", "no", "num", "jersey", "jerseynumber"}
    position_aliases = {"position", "pos", "primaryposition"}
    header_index = None
    header = []
    # GameChanger exports split names into First and Last columns.
    identity_aliases = name_aliases | STAT_FIRST_ALIASES | STAT_LAST_ALIASES
    for index, row in enumerate(rows[:15]):
        normalized = [normalize_header(cell) for cell in row]
        if any(cell in identity_aliases for cell in normalized):
            header_index = index
            header = normalized
            break

    candidates = []
    skipped = []
    data_rows = rows[header_index + 1 :] if header_index is not None else rows

    def column(aliases: set[str]) -> int | None:
        for index, value in enumerate(header):
            if value in aliases:
                return index
        return None

    name_index = column(name_aliases)
    first_index = column(STAT_FIRST_ALIASES)
    last_index = column(STAT_LAST_ALIASES)
    number_index = column(number_aliases)
    position_index = column(position_aliases)

    def cell(row: list[str], index: int | None) -> str:
        return row[index] if index is not None and index < len(row) else ""

    first_line = header_index + 2 if header_index is not None else 1
    for offset, row in enumerate(data_rows, start=first_line):
        if len(candidates) >= MAX_ROSTER_PLAYERS:
            skipped.append({"line": offset, "reason": "200-player import limit reached"})
            continue
        if header_index is not None:
            raw_name = cell(row, name_index) or " ".join(
                part for part in (cell(row, first_index), cell(row, last_index)) if part
            )
            raw_number = cell(row, number_index)
            raw_position = cell(row, position_index)
            if row[0].casefold() == "glossary":
                break
            if raw_number.casefold() in STAT_TOTAL_ROWS:
                continue
        elif len(row) == 1:
            raw_name, raw_number, raw_position = row[0], "", ""
        elif row[0].lstrip("#").isdigit():
            raw_number = row[0].lstrip("#")
            raw_name = row[1] if len(row) > 1 else ""
            raw_position = row[2] if len(row) > 2 else ""
        else:
            raw_name = row[0]
            raw_number = row[1].lstrip("#") if len(row) > 1 else ""
            raw_position = row[2] if len(row) > 2 else ""

        if raw_name.casefold() in STAT_TOTAL_ROWS | {"roster"}:
            continue
        try:
            name = clean_text(raw_name, "Player name", MAX_NAME_LEN)
            number = parse_number(raw_number)
        except ValueError as exc:
            skipped.append({"line": offset, "reason": str(exc)})
            continue
        candidates.append(
            {
                "name": name,
                "number": number,
                "position": normalize_position(raw_position),
            }
        )

    if not candidates:
        raise ValueError("No valid players found. Include a Roster, Player, or Name column.")
    return candidates, skipped


# Header spellings GameChanger (and hand-made sheets) use for each stat we store.
STAT_IMPORT_ALIASES = {
    "gp": {"gp", "g", "games"},
    "pa": {"pa"},
    "ab": {"ab"},
    "h": {"h", "hits"},
    "doubles": {"2b", "doubles"},
    "triples": {"3b", "triples"},
    "hr": {"hr"},
    "r": {"r", "runs"},
    "rbi": {"rbi"},
    "bb": {"bb", "walks"},
    "so": {"so", "k"},
    "hbp": {"hbp"},
    "sf": {"sf"},
    "sac": {"sac", "sh"},
    "sb": {"sb"},
    "cs": {"cs"},
    "pitches": {"ps", "pit", "pitches", "pitchesseen"},
    "inn": {"inn", "innings", "inningsplayed", "ip"},
    "po": {"po"},
    "a": {"a"},
    "e": {"e"},
    "dp": {"dp"},
}
GC_INNINGS_ALIASES = {"total", "totalinnings", "inningsplayed"}
OFFENSE_SECTIONS = ("batting", "offense", "hitting")
DEFENSE_SECTIONS = ("fielding", "defense", "innings")
STAT_GROUP_NAMES = OFFENSE_SECTIONS + DEFENSE_SECTIONS + ("pitching", "catching")
STAT_NAME_ALIASES = {"roster", "player", "playername", "name"}
STAT_FIRST_ALIASES = {"first", "firstname"}
STAT_LAST_ALIASES = {"last", "lastname"}
STAT_NUMBER_ALIASES = {"number", "no", "num", "jersey", "jerseynumber"}
STAT_EMPTY_VALUES = {"", "-", "—", "n/a", "na"}
STAT_TOTAL_ROWS = {"team", "total", "totals", "glossary"}


def name_key(value: str) -> str:
    """Fold a player name so "Rivera, Alex" and "alex  rivera" compare equal."""
    text = " ".join(value.split())
    if text.count(",") == 1:
        last, first = (part.strip() for part in text.split(","))
        if last and first:
            text = f"{first} {last}"
    return text.casefold()


def parse_import_stat(value: str, abbr: str, decimal: bool) -> int | float:
    text = value.replace(",", "").strip()
    if text.casefold() in STAT_EMPTY_VALUES:
        return 0
    if not decimal:
        try:
            number = float(text)
        except ValueError as exc:
            raise ValueError(f"{abbr} must be a number from 0 to {MAX_STAT}") from exc
        if number != int(number):
            raise ValueError(f"{abbr} must be a whole number")
        text = str(int(number))
    return parse_stat_value(text, abbr, decimal=decimal)


def innings_to_outs(value: int | float) -> int:
    """Baseball innings notation: 16.2 is 16 innings and 2 outs."""
    whole = int(value)
    return whole * 3 + min(2, round((value - whole) * 10))


def combine_stat_rows(first: dict, second: dict) -> dict:
    combined = dict(first)
    for key, value in second.items():
        if key == "inn":
            outs = innings_to_outs(combined.get(key, 0)) + innings_to_outs(value)
            total = outs // 3 + (outs % 3) / 10
            combined[key] = int(total) if outs % 3 == 0 else total
        else:
            combined[key] = combined.get(key, 0) + value
    return combined


def parse_stats_text(text: object) -> tuple[list[dict], list[str], list[dict]]:
    """Read a GameChanger "Export Stats" CSV into per-player stat counts.

    GameChanger puts Batting, Pitching, and Fielding columns side by side and
    repeats headers such as GP, H, and SO in each group, with the group names
    in the row above the headers. Offense stats are only read from the batting
    group and fielding stats from the fielding group, so pitching totals never
    overwrite a player's hitting line.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Choose a CSV file or paste GameChanger stats")
    if len(text.encode("utf-8")) > MAX_ROSTER_TEXT_BYTES:
        raise ValueError("Stats file must be 200 KB or smaller")
    try:
        rows = [
            [cell.strip() for cell in row]
            for row in csv.reader(io.StringIO(text.lstrip("\ufeff")))
        ]
    except csv.Error as exc:
        raise ValueError("Stats file is not valid CSV") from exc

    identity_aliases = STAT_NAME_ALIASES | STAT_FIRST_ALIASES | STAT_LAST_ALIASES
    header_index = None
    for index, row in enumerate(rows[:15]):
        if any(normalize_header(cell) in identity_aliases for cell in row):
            header_index = index
            break
    if header_index is None:
        raise ValueError("No player column found. Include a Name, or First and Last, column.")
    header = [normalize_header(cell) for cell in rows[header_index]]

    sections = [""] * len(header)
    if header_index > 0:
        current = ""
        group_row = rows[header_index - 1]
        for index in range(len(header)):
            label = group_row[index] if index < len(group_row) else ""
            if label:
                current = label.casefold()
            sections[index] = current
        # A title line above the headers (e.g. "2025 Season") is not a group row.
        if not any(name in label for label in sections for name in STAT_GROUP_NAMES):
            sections = [""] * len(header)

    def column(aliases: set[str]) -> int | None:
        for index, value in enumerate(header):
            if value in aliases:
                return index
        return None

    def stat_column(key: str) -> int | None:
        wanted = DEFENSE_SECTIONS if key in DEFENSE_KEYS else OFFENSE_SECTIONS
        aliases = STAT_IMPORT_ALIASES[key]
        if key == "inn" and any(sections):
            # In GameChanger's Fielding group INN is innings caught; total
            # innings played is the "Total" column at the end of the group.
            aliases = GC_INNINGS_ALIASES
        matches = [i for i, value in enumerate(header) if value in aliases]
        if not any(sections):
            # Without group labels, "IP" is pitching innings, not innings played.
            if key == "inn":
                matches = [i for i in matches if header[i] != "ip"]
            return matches[0] if matches else None
        for index in matches:
            if any(name in sections[index] for name in wanted):
                return index
        return None

    stat_columns = {}
    for key, _abbr, _label in COUNT_FIELDS:
        index = stat_column(key)
        if index is not None:
            stat_columns[key] = index
    if not stat_columns:
        raise ValueError("No GameChanger stat columns found (for example GP, AB, H, PO).")

    name_index = column(STAT_NAME_ALIASES)
    first_index = column(STAT_FIRST_ALIASES)
    last_index = column(STAT_LAST_ALIASES)
    number_index = column(STAT_NUMBER_ALIASES)
    abbrs = {key: abbr for key, abbr, _label in COUNT_FIELDS}

    def cell(row: list[str], index: int | None) -> str:
        return row[index] if index is not None and index < len(row) else ""

    players = []
    skipped = []
    for line, row in enumerate(rows[header_index + 1 :], start=header_index + 2):
        if not any(row):
            continue
        if row[0].casefold() == "glossary":
            break
        if len(players) >= MAX_ROSTER_PLAYERS:
            skipped.append({"line": line, "reason": "200-player import limit reached"})
            continue
        raw_name = cell(row, name_index)
        if not raw_name:
            raw_name = " ".join(
                part for part in (cell(row, first_index), cell(row, last_index)) if part
            )
        raw_number = cell(row, number_index).lstrip("#")
        if not raw_name or raw_name.casefold() in STAT_TOTAL_ROWS:
            continue
        if cell(row, number_index).casefold() in STAT_TOTAL_ROWS:
            continue
        try:
            name = clean_text(raw_name, "Player name", MAX_NAME_LEN)
            number = parse_number(raw_number)
            stats = {
                key: parse_import_stat(
                    cell(row, index), abbrs[key], decimal=key in DECIMAL_COUNT_KEYS
                )
                for key, index in stat_columns.items()
            }
        except ValueError as exc:
            skipped.append({"line": line, "reason": f"{raw_name or 'Row'}: {exc}"})
            continue
        players.append({"line": line, "name": name, "number": number, "stats": stats})

    if not players and not skipped:
        raise ValueError("No player rows found in this stats file")
    columns = [abbrs[key] for key, _abbr, _label in COUNT_FIELDS if key in stat_columns]
    return players, columns, skipped


def empty_stat_counts() -> dict:
    return {key: 0 for key, _abbr, _label in COUNT_FIELDS}


def parse_stat_value(value: object, label: str, decimal: bool = False) -> int | float:
    if value is None or value == "":
        return 0
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a number from 0 to {MAX_STAT}")
    try:
        number = float(value) if decimal else int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be a number from 0 to {MAX_STAT}") from exc
    if number < 0 or number > MAX_STAT:
        raise ValueError(f"{label} must be a number from 0 to {MAX_STAT}")
    if not decimal:
        return int(number)
    rounded = round(number, 1)
    if rounded == int(rounded):
        return int(rounded)
    return rounded


def parse_stat_counts(payload: object) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Send a JSON object")
    counts = empty_stat_counts()
    for key, abbr, _label in COUNT_FIELDS:
        if key in payload:
            counts[key] = parse_stat_value(
                payload[key], abbr, decimal=key in DECIMAL_COUNT_KEYS
            )
    return counts


def normalize_stat_counts(raw: object) -> dict:
    counts = empty_stat_counts()
    if not isinstance(raw, dict):
        return counts
    for key, abbr, _label in COUNT_FIELDS:
        if key not in raw:
            continue
        try:
            counts[key] = parse_stat_value(
                raw[key], abbr, decimal=key in DECIMAL_COUNT_KEYS
            )
        except ValueError:
            counts[key] = 0
    return counts


def format_rate(value: float | None) -> str:
    if value is None:
        return "—"
    text = f"{value:.3f}"
    if text.startswith("0"):
        return text[1:]
    return text


def compute_game_stats(counts: dict) -> dict:
    at_bats = int(counts["ab"])
    hits = int(counts["h"])
    doubles = int(counts["doubles"])
    triples = int(counts["triples"])
    home_runs = int(counts["hr"])
    extra_base = doubles + triples + home_runs
    singles = max(hits - extra_base, 0)
    total_bases = singles + (2 * doubles) + (3 * triples) + (4 * home_runs)
    avg = (hits / at_bats) if at_bats else None
    on_base_chances = at_bats + int(counts["bb"]) + int(counts["hbp"]) + int(counts["sf"])
    on_base = hits + int(counts["bb"]) + int(counts["hbp"])
    obp = (on_base / on_base_chances) if on_base_chances else None
    slg = (total_bases / at_bats) if at_bats else None
    ops = (obp + slg) if obp is not None and slg is not None else None
    plate_appearances = int(counts["pa"])
    pitches_seen = int(counts["pitches"])
    p_pa = (pitches_seen / plate_appearances) if plate_appearances else None
    total_chances = int(counts["po"]) + int(counts["a"]) + int(counts["e"])
    fpct = ((int(counts["po"]) + int(counts["a"])) / total_chances) if total_chances else None
    return {
        "avg": None if avg is None else round(avg, 3),
        "obp": None if obp is None else round(obp, 3),
        "slg": None if slg is None else round(slg, 3),
        "ops": None if ops is None else round(ops, 3),
        "tb": total_bases,
        "xbh": extra_base,
        "p_pa": None if p_pa is None else round(p_pa, 2),
        "tc": total_chances,
        "fpct": None if fpct is None else round(fpct, 3),
    }


def build_stats_view(raw: object) -> dict:
    counts = normalize_stat_counts(raw)
    computed = compute_game_stats(counts)

    def count_items(fields: tuple) -> list[dict]:
        items = []
        for key, abbr, label in fields:
            items.append(
                {
                    "key": key,
                    "abbr": abbr,
                    "label": label,
                    "kind": "count",
                    "value": counts[key],
                    "display": str(counts[key]),
                }
            )
        return items

    def computed_items(fields: tuple) -> list[dict]:
        items = []
        for key, abbr, label in fields:
            value = computed[key]
            if key in {"tb", "xbh", "tc"}:
                display = str(value)
            elif key == "p_pa":
                # Pitches per PA is a plain average (e.g. 3.75), not a .xxx rate.
                display = "—" if value is None else f"{value:.2f}"
            else:
                display = format_rate(value)
            items.append(
                {
                    "key": key,
                    "abbr": abbr,
                    "label": label,
                    "kind": "computed",
                    "value": value,
                    "display": display,
                }
            )
        return items

    return {
        "counts": counts,
        "computed": computed,
        "offense": count_items(OFFENSE_COUNT_FIELDS) + computed_items(OFFENSE_COMPUTED_FIELDS),
        "defense": count_items(DEFENSE_COUNT_FIELDS) + computed_items(DEFENSE_COMPUTED_FIELDS),
    }


PUBLIC_PLAYER_FIELDS = (
    "id",
    "team_id",
    "name",
    "username",
    "position",
    "secondary_position",
    "team_year",
    "grad_year",
    "team_type",
    "number",
    "exit_velo",
    "base_time",
    "pitch_velo",
    "throw_speed",
    "distance",
    "created_at",
    "stats",
    "stats_history",
    "hidden_skill_ids",
)


def public_player(player: dict) -> dict:
    """Copy only non-sensitive player fields (never the password hash)."""
    view = {key: player.get(key) for key in PUBLIC_PLAYER_FIELDS if key in player}
    view["has_login"] = bool(player.get("password_hash"))
    view["terms_accepted_at"] = (player.get("terms_accepted") or {}).get("at", "")
    photo = player.get("photo") or {}
    view["photo_version"] = photo.get("version", "")
    if photo:
        view["photo"] = {
            "size": photo.get("size", 0),
            "type": photo.get("type", ""),
            "name": photo.get("name", ""),
            "width": photo.get("width", 0),
            "height": photo.get("height", 0),
            "by": photo.get("by", ""),
            "at": photo.get("at", ""),
        }
    return view


def viewer_key_of(session: dict | None) -> str:
    """Who is looking: "coach" for the main login, "staff:<id>" for staff."""
    if session and session.get("role") == "staff" and session.get("staff_id"):
        return f"staff:{session['staff_id']}"
    return "coach"


PUBLIC_STAFF_FIELDS = (
    "id",
    "team_ids",
    "name",
    "username",
    "role",
    "contact",
    "access_level",
    "family_contact",
    "created_at",
)


def staff_is_site_admin(member: dict | None) -> bool:
    """The role only counts alongside Full access."""
    return bool(member) and member.get("site_admin") is True and member.get("access_level") in STAFF_ADMIN_LEVELS


def public_staff(member: dict) -> dict:
    """Copy non-sensitive staff fields; never expose the password hash."""
    view = {key: member.get(key) for key in PUBLIC_STAFF_FIELDS if key in member}
    view["site_admin"] = staff_is_site_admin(member)
    view["has_password"] = bool(member.get("password_hash"))
    view["email"], view["phone"] = staff_reach(member)
    return view


def hash_password(password: str, *, iterations: int = PBKDF2_ITERATIONS, salt: bytes | None = None) -> dict:
    if not isinstance(password, str) or not password:
        raise ValueError("Password is required")
    if salt is None:
        salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return {
        "algo": PBKDF2_ALGO,
        "salt": salt.hex(),
        "hash": derived.hex(),
        "iterations": iterations,
    }


def verify_password(password: object, record: object) -> bool:
    if not isinstance(password, str) or not isinstance(record, dict):
        return False
    try:
        salt = bytes.fromhex(record["salt"])
        expected = bytes.fromhex(record["hash"])
        iterations = int(record["iterations"])
    except (KeyError, TypeError, ValueError):
        return False
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(derived, expected)


USERNAME_RE = re.compile(r"^[A-Za-z0-9._-]{3,32}$")


def parse_login_username(value: object) -> str:
    """A sign-in username: 3-32 chars of letters, digits, dot, dash, underscore."""
    if not isinstance(value, str):
        raise ValueError("Enter a username")
    username = value.strip()
    if not USERNAME_RE.fullmatch(username):
        raise ValueError(
            "Username must be 3-32 characters using letters, numbers, '.', '_', or '-'"
        )
    return username


def parse_parent_username(value: object) -> str:
    """A parent sign-in username: 3-254 characters with no spaces, so an email works."""
    if not isinstance(value, str):
        raise ValueError("Enter a username")
    username = value.strip()
    if not 3 <= len(username) <= 254 or any(ch.isspace() or not ch.isprintable() for ch in username):
        raise ValueError("Username must be 3-254 characters with no spaces (an email address works)")
    return username


def parse_login_password(value: object) -> str:
    """A sign-in password: 4-128 characters."""
    if not isinstance(value, str) or not value:
        raise ValueError("Password is required")
    if len(value) < 4:
        raise ValueError("Password must be at least 4 characters")
    if len(value) > 128:
        raise ValueError("Password must be 128 characters or fewer")
    return value


# ----- Support: version, errors and activity -----
SUPPORT_LOG_NAME = "support_log.json"
MAX_SUPPORT_ERRORS = 300
MAX_SUPPORT_ACTIVITY = 1500
SUPPORT_KEEP_DAYS = 90
SUPPORT_BUNDLE_DAYS = 30
SUPPORT_RECENT_ERRORS = 50
SUPPORT_RECENT_ACTIVITY = 200
APP_STARTED_AT = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
_VERSION_CACHE: dict | None = None


def app_version_info() -> dict:
    """Which release and build are running and when it was last updated. The
    release number comes from the VERSION file; the launcher (start.py)
    either pulls a Git checkout or records the downloaded commit in
    .idev_version."""
    global _VERSION_CACHE
    if _VERSION_CACHE is not None:
        return dict(_VERSION_CACHE)
    info = {"commit": "", "source": "unknown", "updated_at": ""}
    version_file = ROOT / ".idev_version"
    if (ROOT / ".git").exists() and shutil.which("git"):
        try:
            out = subprocess.run(
                ["git", "-C", str(ROOT), "log", "-1", "--format=%H %cI"],
                capture_output=True, text=True, timeout=5, check=True,
            ).stdout.split()
            if len(out) == 2:
                info = {"commit": out[0][:7], "source": "git", "updated_at": out[1]}
        except (OSError, subprocess.SubprocessError):
            pass
    elif version_file.is_file():
        try:
            sha = version_file.read_text(encoding="utf-8").strip()
            stamp = datetime.fromtimestamp(version_file.stat().st_mtime, timezone.utc).replace(microsecond=0)
            info = {"commit": sha[:7], "source": "launcher", "updated_at": stamp.isoformat()}
        except OSError:
            pass
    try:
        release = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        release = ""
    info = {"version": release if re.fullmatch(r"\d+(\.\d+){1,2}", release) else "", **info}
    _VERSION_CACHE = info
    return dict(info)


def human_size(size: float) -> str:
    for unit in ("bytes", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit in ("bytes", "KB") else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


_REDACT_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_REDACT_PHONE = re.compile(r"(?<![\w.])\+?\d[\d ().-]{7,}\d(?![\w.])")


def redact_contact_details(text: str) -> str:
    """Hide email addresses and phone numbers before a log leaves the club."""
    return _REDACT_PHONE.sub("[phone]", _REDACT_EMAIL.sub("[email]", str(text or "")))


class SupportLog:
    """Errors and staff activity, kept in their own small file next to
    data.json so routine sign-ins never rewrite the club's data or its
    backups. Best-effort: a log that can't be written never fails a request."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.lock = threading.Lock()
        self.data = self._load()

    def _load(self) -> dict:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = {}
        if not isinstance(raw, dict):
            raw = {}
        data = {"errors": [], "activity": [], "last": {}}
        for key in ("errors", "activity"):
            if isinstance(raw.get(key), list):
                data[key] = [e for e in raw[key] if isinstance(e, dict) and isinstance(e.get("at"), str)]
        if isinstance(raw.get("last"), dict):
            data["last"] = {k: v for k, v in raw["last"].items() if isinstance(v, str)}
        return data

    def _save_unlocked(self) -> None:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=SUPPORT_KEEP_DAYS)).isoformat()
        for key, cap in (("errors", MAX_SUPPORT_ERRORS), ("activity", MAX_SUPPORT_ACTIVITY)):
            self.data[key] = [e for e in self.data[key] if e["at"] >= cutoff][-cap:]
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps(self.data) + "\n", encoding="utf-8")
            tmp.replace(self.path)
        except OSError as exc:
            print(f"Could not write the support log: {exc}", flush=True)

    def error(self, area: str, message: str, detail: str = "") -> None:
        entry = {
            "at": utc_now(),
            "area": str(area)[:40],
            "message": str(message).replace("\r", " ").replace("\n", " ")[:400],
            "detail": str(detail)[:6000],
        }
        print(f"{entry['area']}: {entry['message']}", flush=True)
        with self.lock:
            self.data["errors"].append(entry)
            self._save_unlocked()

    def activity(self, who: str, role: str, action: str, subject: str = "") -> None:
        entry = {"at": utc_now(), "who": str(who)[:80], "role": str(role)[:20], "action": str(action)[:160]}
        if subject:
            entry["subject"] = str(subject)[:120]
        with self.lock:
            self.data["activity"].append(entry)
            self._save_unlocked()

    def mark(self, key: str) -> None:
        with self.lock:
            self.data["last"][key] = utc_now()
            self._save_unlocked()

    def last(self, key: str) -> str:
        with self.lock:
            return self.data["last"].get(key, "")

    def recent(self, kind: str, days: float | None = None, limit: int | None = None) -> list[dict]:
        with self.lock:
            items = [dict(e) for e in self.data[kind]]
        if days is not None:
            cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
            items = [e for e in items if e["at"] >= cutoff]
        items.reverse()
        return items[:limit] if limit else items


# Requests that only mark something read or seen, preview, or ask the AI
# for a draft; they aren't worth a line in the activity log.
SUPPORT_QUIET_PATHS = re.compile(
    r"/api/(?:ai|session/player|alarms/read|alarms/acks/seen|messages/read|channel/seen|channel/upload"
    r"|(?:alarms|messages)/[^/]+/read|(?:resources|store)/[^/]+/seen"
    r"|players/[^/]+/activity|players/[^/]+/report-summary/prompt|cards/canva/autofill)"
)

SUPPORT_ACTIONS = (
    ("PUT", r"/api/branding", "Changed branding"),
    ("DELETE", r"/api/branding", "Reset branding to the default"),
    ("POST", r"/api/branding/(logo|icon)", "Uploaded the club {0}"),
    ("DELETE", r"/api/branding/(logo|icon)", "Removed the club {0}"),
    ("POST", r"/api/branding/logo_light", "Uploaded the club logo for light backgrounds"),
    ("DELETE", r"/api/branding/logo_light", "Removed the club logo for light backgrounds"),
    ("POST", r"/api/reports/send", "Sent progress reports"),
    ("POST", r"/api/reports/saved", "Saved a report"),
    ("PUT", r"/api/reports/saved/[^/]+", "Changed a saved report"),
    ("DELETE", r"/api/reports/saved/[^/]+", "Deleted a saved report"),
    ("POST", r"/api/reports/schedules/[^/]+/run", "Sent scheduled progress reports now"),
    ("POST", r"/api/reports/schedules", "Scheduled progress reports"),
    ("PUT", r"/api/reports/schedules/[^/]+", "Changed a progress report schedule"),
    ("DELETE", r"/api/reports/schedules/[^/]+", "Deleted a progress report schedule"),
    ("POST", r"/api/stats/import", "Imported GameChanger stats"),
    ("POST", r"/api/stats/imports/[^/]+/undo", "Undid a GameChanger stats import"),
    ("POST", r"/api/stats/imports/[^/]+/restore", "Restored an earlier GameChanger stats import"),
    ("POST", r"/api/players/import", "Imported players"),
    ("POST", r"/api/messages", "Sent a message"),
    ("POST", r"/api/messages/[^/]+/replies", "Replied to a message"),
    ("PUT", r"/api/messages/[^/]+", "Edited a message"),
    ("POST", r"/api/messages/family", "Started a message to a coach"),
    ("POST", r"/api/messages/delete", "Deleted messages"),
    ("POST", r"/api/channel/posts", "Posted in the team channel"),
    ("PUT", r"/api/channel/posts/[^/]+", "Edited a team channel post"),
    ("DELETE", r"/api/channel/posts/[^/]+", "Deleted a team channel post"),
    ("POST", r"/api/channel/mute", "Turned off team channel posting for a family"),
    ("POST", r"/api/channel/unmute", "Turned team channel posting back on for a family"),
    ("POST", r"/api/channel/pin", "Pinned a team channel post"),
    ("POST", r"/api/channel/unpin", "Unpinned the team channel post"),
    ("PUT", r"/api/delivery", "Changed email and text settings"),
    ("POST", r"/api/delivery/test", "Sent a test email or text"),
    ("POST", r"/api/delivery/bounces/check", "Checked for bounced email"),
    ("POST", r"/api/delivery/bounces/allow", "Allowed a bounced email address again"),
    ("PUT", r"/api/backups", "Changed backup settings"),
    ("POST", r"/api/backups/locations", "Added a backup location"),
    ("DELETE", r"/api/backups/locations/[^/]+", "Removed a backup location"),
    ("POST", r"/api/backups/run", "Made a backup"),
    ("POST", r"/api/backups/restore(?:-upload)?", "Restored a backup"),
    ("POST", r"/api/cards/send/[^/]+", "Sent a player card"),
    ("POST", r"/api/social/[^/]+/(?:send|publish)", "Published a social post"),
    ("POST", r"/api/teams/[^/]+/calendar/(?:sync|import)", "Updated a team schedule from GameChanger"),
    ("POST", r"/api/calendars/(?:[^/]+/)?sync", "Synced GameChanger calendars"),
    ("POST", r"/api/calendars", "Added a GameChanger calendar"),
    ("PUT", r"/api/calendars/[^/]+", "Changed a GameChanger calendar"),
    ("DELETE", r"/api/calendars/[^/]+", "Removed a GameChanger calendar"),
    ("PUT", r"/api/calendar-sync", "Changed how often calendars sync"),
    ("POST", r"/api/teams/[^/]+/promote", "Moved a team to a new season"),
    ("POST", r"/api/teams/[^/]+/undo-promote", "Undid a team's move to a new season"),
    ("POST", r"/api/teams/[^/]+/testing-day", "Recorded a testing day"),
    ("POST", r"/api/measurement-types", "Added a custom measurement"),
    ("DELETE", r"/api/measurement-types/[^/]+", "Removed a custom measurement"),
    ("POST", r"/api/players/[^/]+/measurements", "Added measurements"),
    ("DELETE", r"/api/players/[^/]+/measurements/[^/]+", "Deleted a measurement"),
    ("POST", r"/api/fees", "Added a fee"),
    ("POST", r"/api/fees/payments", "Recorded a payment"),
    ("DELETE", r"/api/fees/[^/]+", "Deleted a fee"),
    (None, r"/api/players/[^/]+/login", "Changed a player login"),
    (None, r"/api/contacts/[^/]+/login", "Changed a parent login"),
    (None, r"/api/staff/[^/]+/password", "Changed a staff password"),
    (None, r"/api/events/[^/]+/rsvp", "Answered an event RSVP"),
    ("POST", r"/api/resources/categories", "Added a resource category"),
    ("PUT", r"/api/resources/categories/[^/]+", "Renamed a resource category"),
    ("POST", r"/api/resources/categories/[^/]+/delete", "Deleted a resource category"),
    ("POST", r"/api/resources/[^/]+/restore", "Restored a resource"),
    ("DELETE", r"/api/resources/[^/]+/permanent", "Deleted a resource for good"),
    ("POST", r"/api/players/[^/]+/report-summary/generate", "Wrote a report summary with AI"),
    ("POST", r"/api/store/[^/]+/notify", "Sent a team store notice"),
    ("POST", r"/api/store/[^/]+/duplicate", "Duplicated a team store entry"),
    ("POST", r"/api/alarms", "Sent or scheduled a reminder"),
    ("POST", r"/api/practice-plans", "Made a practice plan"),
    ("PUT", r"/api/practice-plans/[^/]+", "Changed a practice plan"),
    ("PUT", r"/api/practice-plans/[^/]+/review", "Reviewed a practice"),
    ("POST", r"/api/practice-plans/[^/]+/player-notes", "Added a practice note for a player"),
    ("POST", r"/api/practice-plans/[^/]+/template", "Saved a practice plan as a template"),
    ("DELETE", r"/api/practice-plans/[^/]+", "Deleted a practice plan"),
    ("POST", r"/api/alarms/[^/]+/nudge", "Followed up on a reminder"),
    ("POST", r"/api/alarms/[^/]+/send", "Sent a scheduled reminder now"),
    ("POST", r"/api/alarms/[^/]+/ack", "Acknowledged a reminder"),
    ("DELETE", r"/api/alarms/[^/]+", "Deleted a reminder"),
)

SUPPORT_AREAS = {
    "alarms": "alarm", "cards": "player cards", "contacts": "contact", "delivery": "delivery settings",
    "events": "event", "family": "family contact", "messages": "message", "notes": "note",
    "players": "player", "programs": "drill plan", "resources": "resource", "skills": "skills",
    "social": "social post", "staff": "staff member", "store": "store item", "team": "team info",
    "teams": "team",
}
SUPPORT_VERBS = {"POST": "Added", "PUT": "Changed", "PATCH": "Changed", "DELETE": "Deleted"}


def support_action(method: str, path: str) -> str:
    """A short description of a change request for the activity log, or ""
    for requests that aren't worth logging."""
    if SUPPORT_QUIET_PATHS.fullmatch(path):
        return ""
    for verb, pattern, label in SUPPORT_ACTIONS:
        match = re.fullmatch(pattern, path)
        if match and verb in (None, method):
            return label.format(*match.groups())
    parts = [p for p in path.split("/")[2:] if p]
    if not parts:
        return ""
    words = [SUPPORT_AREAS.get(parts[0], parts[0].replace("-", " "))]
    words += [p.replace("-", " ") for p in parts[1:] if not re.fullmatch(ID_RE, p)]
    return f"{SUPPORT_VERBS.get(method, 'Changed')} {' '.join(words)}"


class SessionManager:
    """In-memory server-side session store with idle/absolute expiry."""

    def __init__(self, idle: int = SESSION_IDLE_SECONDS, absolute: int = SESSION_ABSOLUTE_SECONDS):
        self.idle = idle
        self.absolute = absolute
        self.lock = threading.Lock()
        self.sessions: dict[str, dict] = {}

    @staticmethod
    def _fingerprint(user_agent: str) -> str:
        return hashlib.sha256((user_agent or "").encode("utf-8")).hexdigest()

    def create(
        self,
        role: str,
        player_id: str | None,
        user_agent: str,
        *,
        staff_id: str = "",
        access_level: str = "",
        staff_name: str = "",
        parent_contact_id: str = "",
        parent_name: str = "",
        site_admin: bool = False,
    ) -> tuple[str, dict]:
        sid = secrets.token_urlsafe(32)
        now = time.time()
        session = {
            "role": role,
            "player_id": player_id or "",
            "staff_id": staff_id,
            "access_level": access_level,
            "site_admin": site_admin is True,
            "staff_name": staff_name,
            "parent_contact_id": parent_contact_id,
            "parent_name": parent_name,
            "created_at": now,
            "last_seen": now,
            "csrf": secrets.token_urlsafe(32),
            "fingerprint": self._fingerprint(user_agent),
        }
        with self.lock:
            self.sessions[sid] = session
        return sid, dict(session)

    def get(self, sid: str | None, user_agent: str) -> dict | None:
        if not sid:
            return None
        now = time.time()
        with self.lock:
            session = self.sessions.get(sid)
            if not session:
                return None
            if (now - session["created_at"] > self.absolute) or (now - session["last_seen"] > self.idle):
                self.sessions.pop(sid, None)
                return None
            if not hmac.compare_digest(session["fingerprint"], self._fingerprint(user_agent)):
                # Session context changed (possible theft); force re-auth.
                self.sessions.pop(sid, None)
                return None
            session["last_seen"] = now
            return dict(session)

    def set_player(self, sid: str | None, player_id: str) -> dict | None:
        with self.lock:
            session = self.sessions.get(sid or "")
            if not session:
                return None
            session["player_id"] = player_id
            return dict(session)

    def destroy(self, sid: str | None) -> None:
        if not sid:
            return
        with self.lock:
            self.sessions.pop(sid, None)

    def set_staff_access(self, staff_id: str, access_level: str, site_admin: bool = False) -> None:
        """Apply a new access level and Site admin role to a staff member's open sessions."""
        with self.lock:
            for session in self.sessions.values():
                if session.get("role") == "staff" and session.get("staff_id") == staff_id:
                    session["access_level"] = access_level
                    session["site_admin"] = site_admin is True

    def destroy_account(self, kind: str, account_id: str) -> None:
        """Sign one staff member, player or parent out everywhere."""

        def owned(session: dict) -> bool:
            if kind == "staff":
                return session.get("role") == "staff" and session.get("staff_id") == account_id
            if kind == "parent":
                return session.get("parent_contact_id") == account_id
            return session.get("role") == "player" and not session.get("parent_contact_id") and session.get("player_id") == account_id

        with self.lock:
            for sid in [sid for sid, session in self.sessions.items() if owned(session)]:
                self.sessions.pop(sid, None)


class ResetCodeError(ValueError):
    """A password reset code that is wrong, used up or expired."""


class PasswordResets:
    """One-time codes for resetting a forgotten password. Only a keyed hash of
    each code is kept, a code works once, and it is dropped after too many
    wrong tries."""

    def __init__(
        self,
        ttl: int = RESET_CODE_SECONDS,
        attempts: int = RESET_MAX_ATTEMPTS,
        resend: int = RESET_RESEND_SECONDS,
        per_account: int = RESET_MAX_PER_ACCOUNT,
        per_client: int = RESET_MAX_PER_CLIENT,
    ):
        self.ttl, self.attempts, self.resend = ttl, attempts, resend
        self.per_account, self.per_client = per_account, per_client
        self.key = secrets.token_bytes(32)
        self.lock = threading.Lock()
        self.codes: dict[str, dict] = {}
        self.sent: dict[str, list[float]] = {}
        self.clients: dict[str, list[float]] = {}

    def _digest(self, account: str, code: str) -> str:
        return hmac.new(self.key, f"{account}:{code}".encode("utf-8"), hashlib.sha256).hexdigest()

    def client_allowed(self, client: str) -> bool:
        now = time.time()
        with self.lock:
            hits = [t for t in self.clients.get(client, []) if now - t < 3600]
            if len(hits) >= self.per_client:
                self.clients[client] = hits
                return False
            self.clients[client] = [*hits, now]
            return True

    def issue(self, account: str) -> str | None:
        """A new code for the account, or None when one was sent too recently."""
        now = time.time()
        with self.lock:
            sent = [t for t in self.sent.get(account, []) if now - t < 3600]
            if sent and (now - sent[-1] < self.resend or len(sent) >= self.per_account):
                self.sent[account] = sent
                return None
            code = f"{secrets.randbelow(10 ** 6):06d}"
            self.codes[account] = {"digest": self._digest(account, code), "expires": now + self.ttl, "tries": 0}
            self.sent[account] = [*sent, now]
            return code

    def check(self, account: str, code: object) -> bool:
        """True (and the code is used up) when `code` is the account's live code."""
        clean = re.sub(r"\s", "", code) if isinstance(code, str) else ""
        with self.lock:
            entry = self.codes.get(account)
            if not entry or entry["expires"] < time.time():
                self.codes.pop(account, None)
                return False
            entry["tries"] += 1
            ok = bool(clean) and hmac.compare_digest(entry["digest"], self._digest(account, clean))
            if ok or entry["tries"] >= self.attempts:
                self.codes.pop(account, None)
            return ok


class LoginRateLimiter:
    """Per-client throttling to slow credential brute-forcing."""

    def __init__(
        self,
        max_failures: int = LOGIN_MAX_FAILURES,
        window: int = LOGIN_WINDOW_SECONDS,
        block: int = LOGIN_BLOCK_SECONDS,
    ):
        self.max_failures = max_failures
        self.window = window
        self.block = block
        self.lock = threading.Lock()
        self.failures: dict[str, list[float]] = {}
        self.blocked_until: dict[str, float] = {}

    def is_blocked(self, key: str) -> bool:
        now = time.time()
        with self.lock:
            until = self.blocked_until.get(key, 0.0)
            if until > now:
                return True
            if until:
                self.blocked_until.pop(key, None)
            return False

    def record_failure(self, key: str) -> None:
        now = time.time()
        with self.lock:
            hits = [stamp for stamp in self.failures.get(key, []) if now - stamp < self.window]
            hits.append(now)
            self.failures[key] = hits
            if len(hits) >= self.max_failures:
                self.blocked_until[key] = now + self.block
                self.failures[key] = []

    def clear(self, key: str) -> None:
        with self.lock:
            self.failures.pop(key, None)
            self.blocked_until.pop(key, None)


ID_RE = r"[a-zA-Z0-9_-]{8,64}"


SITE_ADMIN_WRITE_RE = re.compile(
    r"/api/(?:branding(?:/(?:logo|logo_light|icon))?"
    r"|backups(?:/.*)?"
    r"|calendars(?:/.*)?|calendar-sync"
    r"|delivery(?:/.*)?"
    r"|phone/tunnel)"
)


SITE_ADMIN_ONLY = "Only a Site admin can change these settings"


def mask_secret(value: str) -> str:
    """Last four characters only, for people who may look but not change."""
    value = str(value or "")
    return f"…{value[-4:]}" if len(value) > 4 else ("…" if value else "")


def mask_secret_url(url: str) -> str:
    parsed = urlparse(str(url or ""))
    if not parsed.scheme or not parsed.netloc:
        return mask_secret(url)
    return f"{parsed.scheme}://{parsed.netloc}/{mask_secret(parsed.path + ('?' + parsed.query if parsed.query else ''))}"


def site_admin_write(path: str) -> bool:
    """Changes behind Site Admin's tabs. Payment settings are checked in the
    fees handler, because the rest of /api/fees follows fee access."""
    return bool(SITE_ADMIN_WRITE_RE.fullmatch(path))


def required_permission(method: str, path: str):
    """Map an HTTP method + path to the access level required to reach it."""
    if method in ("GET", "HEAD"):
        if not path.startswith("/api/"):
            return PERM_PUBLIC  # login page and static assets
        if path in ("/api/health", "/api/session", "/api/public/tryout", "/api/public/offer"):
            return PERM_PUBLIC
        if path == "/api/tryout-templates" or path.startswith("/api/tryout-templates/preview/"):
            return PERM_CONTENT
        if path == "/api/branding" or re.fullmatch(r"/api/branding/(?:logo|logo_light|icon)", path):
            return PERM_PUBLIC  # the login page shows the club's name, colors and logo
        if path == "/api/cards/canva/callback":
            # Canva sends the browser back here without the SameSite=Strict
            # session cookie; the one-time state value proves who started it.
            return PERM_PUBLIC
        if path == "/api/cards" or path.startswith("/api/cards/"):
            return PERM_CONTENT
        if path in ("/api/team", "/api/teams", "/api/events"):
            # Team name/season is shown in the header for any signed-in user;
            # team and event lists are narrowed to the viewer's teams in do_GET.
            return PERM_AUTHED
        if path == "/api/channel" or re.fullmatch(rf"/api/channel/posts/{ID_RE}/attachment", path):
            return PERM_AUTHED  # membership of the team is checked in the store
        if path in ("/api/alarms", "/api/messages") or re.fullmatch(rf"/api/messages/{ID_RE}/attachment", path):
            # Players see their own inbox; coach/staff see all (handled in do_GET).
            return PERM_AUTHED
        if path == "/api/contacts":
            return PERM_VIEW  # family entries only for family viewers (do_GET)
        if path == "/api/family":
            return PERM_AUTHED  # the signed-in player's own family (do_GET)
        if path == "/api/store" or re.fullmatch(rf"/api/store/{ID_RE}/(?:logo|image)", path):
            return PERM_AUTHED
        if path == "/api/resources/deleted":
            return PERM_CONTENT
        if path in ("/api/resources", "/api/programs") or re.fullmatch(rf"/api/resources/{ID_RE}/file", path):
            # Players get only what was shared with them (checked in the store).
            return PERM_AUTHED
        if path == "/api/practice-plans" or re.fullmatch(rf"/api/practice-plans/{ID_RE}", path):
            return PERM_AUTHED  # players and parents see only shared plans (do_GET)
        if path == "/api/ai":
            return PERM_CONTENT
        if path in ("/api/fees", "/api/fees/export"):
            return PERM_AUTHED  # fee_access() decides what each login sees (do_GET)
        if path == "/api/reports/schedules":
            return PERM_CONTENT
        if path == "/api/backups/download" or path.startswith("/api/backups/files/"):
            return PERM_SITE_ADMIN  # a backup holds every password hash and key
        if path in ("/api/delivery", "/api/support", "/api/support/bundle", "/api/calendars", "/api/phone", "/api/phone/tunnel") or path == "/api/backups" or path.startswith("/api/backups/"):
            return PERM_ADMIN  # Full staff look; secrets are masked unless site admin (do_GET)
        match = re.fullmatch(rf"/api/players/({ID_RE})(?:/report|/photo|/measurements|/goals)?", path)
        if match:
            return (PERM_PLAYER_VIEW, match.group(1))
        # Roster/staff/skills listings: any coach or staff member may browse.
        return PERM_VIEW
    if method == "POST" and path in ("/api/login", "/api/logout", "/api/password/forgot", "/api/password/reset", "/api/public/tryout", "/api/public/offer"):
        return PERM_PUBLIC
    if method in ("POST", "PUT", "DELETE") and site_admin_write(path):
        return PERM_SITE_ADMIN
    if method in ("POST", "PUT", "DELETE") and path.startswith("/api/channel/"):
        # Families, players and staff all post; the store checks the team,
        # read-only staff, muted families and who may moderate.
        return PERM_AUTHED
    if method in ("POST", "PUT", "DELETE") and (path == "/api/tryouts" or path.startswith("/api/tryouts/")):
        return PERM_CONTENT
    if method in ("POST", "PUT", "DELETE") and (path == "/api/tryout-templates" or path.startswith("/api/tryout-templates/")):
        return PERM_CONTENT
    if method in ("POST", "PUT", "DELETE") and (path == "/api/fees" or path.startswith("/api/fees/")):
        # The organization account manages fees and families pay their own;
        # each handler checks which (staff are refused either way).
        return PERM_AUTHED
    if method == "POST" and path == "/api/reports/send":
        return PERM_CONTENT
    if method == "POST" and path in ("/api/reports/saved", "/api/reports/schedules"):
        return PERM_CONTENT
    if method in ("PUT", "DELETE") and re.fullmatch(rf"/api/reports/(?:saved|schedules)/{ID_RE}", path):
        return PERM_CONTENT
    if method == "POST" and re.fullmatch(rf"/api/reports/schedules/{ID_RE}/run", path):
        return PERM_CONTENT
    if method == "POST" and re.fullmatch(rf"/api/cards/send/{ID_RE}", path):
        return PERM_CONTENT
    if method == "POST" and path in ("/api/cards/templates", "/api/cards/canva/autofill"):
        return PERM_CONTENT
    if method == "PUT" and path == "/api/cards":
        return PERM_CONTENT
    if method in ("POST", "DELETE") and re.fullmatch(rf"/api/cards/saved/{ID_RE}", path):
        return PERM_CONTENT
    if method == "DELETE" and re.fullmatch(rf"/api/cards/templates/{ID_RE}", path):
        return PERM_CONTENT
    if method == "POST" and re.fullmatch(rf"/api/players/{ID_RE}/report-summary/(?:prompt|generate)", path):
        return PERM_CONTENT
    if method == "PUT" and re.fullmatch(rf"/api/players/{ID_RE}/report-summary", path):
        return PERM_CONTENT
    if method == "POST" and path == "/api/session/player":
        return PERM_AUTHED  # a parent switching between their own players
    if method == "POST" and path == "/api/email/check":
        return PERM_AUTHED  # families check their own address in My family
    if method == "POST" and path == "/api/password/setup":
        return PERM_AUTHED  # only the coach, while a one-time password is in use (handler)
    if method == "POST" and path == "/api/terms/accept":
        return PERM_AUTHED  # family logins only (handler)
    if method in ("POST", "PUT", "DELETE") and (
        path == "/api/family" or re.fullmatch(rf"/api/family/{ID_RE}", path)
    ):
        return PERM_AUTHED  # players edit their own family (checked in the handler)
    if method in ("POST", "PUT", "DELETE") and (
        path == "/api/contacts" or re.fullmatch(rf"/api/contacts/{ID_RE}", path)
    ):
        return PERM_CONTENT  # family entries also need admin (checked in the store)
    if method in ("POST", "PUT", "DELETE"):
        goal_match = re.fullmatch(rf"/api/players/({ID_RE})/(?:goals|self-ratings)(?:/{ID_RE})?", path)
        if goal_match:
            # Coaches manage goals; the player suggests goals and rates
            # themself. Parents only look (checked in the store).
            return (PERM_PLAYER_OWN, goal_match.group(1))
        if path in ("/api/goals/checkins", "/api/goals/team") or re.fullmatch(rf"/api/teams/{ID_RE}/checkins", path):
            return PERM_CONTENT
        if path == "/api/goals/seen":
            return PERM_VIEW
    if method == "POST":
        act_match = re.fullmatch(rf"/api/players/({ID_RE})/activity", path)
        if act_match:
            # A player may log activity (e.g. opening a drill link) on their own
            # profile; a coach or content staff may log it for anyone.
            return (PERM_PLAYER_OWN, act_match.group(1))
        photo_match = re.fullmatch(rf"/api/players/({ID_RE})/photo", path)
        if photo_match:
            # A player (or parent) may set her own photo; content staff anyone's.
            return (PERM_PLAYER_OWN, photo_match.group(1))
        if re.fullmatch(rf"/api/messages/{ID_RE}/replies", path):
            return PERM_AUTHED  # families reply to their own messages; staff need content (handler)
        # Any signed-in player may mark their own alarms/messages read.
        if path in ("/api/alarms/read", "/api/messages/read"):
            return PERM_AUTHED
        if re.fullmatch(rf"/api/(?:alarms|messages)/({ID_RE})/read", path):
            return PERM_AUTHED
        # Families acknowledge reminders; coaches and staff clear the new-acknowledgement badge.
        if path == "/api/alarms/acks/seen" or re.fullmatch(rf"/api/alarms/{ID_RE}/ack", path):
            return PERM_AUTHED
        if re.fullmatch(rf"/api/messages/{ID_RE}/family", path):
            return PERM_AUTHED  # a family archives or deletes its own copy (checked in the handler)
        if path == "/api/messages/family":
            return PERM_AUTHED  # a family starts a conversation (checked in the store)
        if path == "/api/messages/seen":
            return PERM_AUTHED  # staff clear their own new-reply badges (families are refused in the handler)
        # Players answer "I'll be there / can't make it" for their own team.
        if re.fullmatch(rf"/api/events/{ID_RE}/rsvp", path):
            return PERM_AUTHED
        if path == "/api/events":
            return PERM_CONTENT
        if re.fullmatch(rf"/api/(?:resources|store)/{ID_RE}/seen", path):
            return PERM_AUTHED
        if path == "/api/store" or re.fullmatch(rf"/api/store/{ID_RE}/(?:notify|publish|logo|image|duplicate)", path):
            return PERM_CONTENT
        if path == "/api/social" or re.fullmatch(rf"/api/social/{ID_RE}/(?:send|shared|image|publish)", path):
            return PERM_CONTENT
        if path in ("/api/resources", "/api/resources/upload", "/api/resources/categories") or re.fullmatch(
            rf"/api/resources/{ID_RE}/(?:share|flag|pin|restore)", path
        ):
            return PERM_CONTENT
        if re.fullmatch(rf"/api/resources/categories/{CATEGORY_ID_RE}(?:/delete)?", path):
            return PERM_CONTENT
        if path == "/api/programs" or re.fullmatch(rf"/api/programs/{ID_RE}/(?:share|duplicate)", path):
            return PERM_CONTENT
        if path == "/api/practice-plans" or re.fullmatch(rf"/api/practice-plans/{ID_RE}/(?:player-notes|template)", path):
            return PERM_CONTENT
        # Content actions: ratings, notes, drills, skills, alarms, messages.
        if path in ("/api/skills", "/api/alarms", "/api/messages", "/api/messages/upload", "/api/messages/delete"):
            return PERM_CONTENT
        if re.fullmatch(rf"/api/alarms/{ID_RE}/(?:nudge|send)", path):
            return PERM_CONTENT
        if re.fullmatch(rf"/api/players/({ID_RE})/(?:ratings|notes|drills)", path):
            return PERM_CONTENT
        # Everything else (add/import players, staff, access codes) is admin.
        return PERM_ADMIN
    if method == "DELETE":
        photo_match = re.fullmatch(rf"/api/players/({ID_RE})/photo", path)
        if photo_match:
            return (PERM_PLAYER_OWN, photo_match.group(1))
        # Removing notes, drills, alarms, and messages is a content action.
        if re.fullmatch(r"/api/notes/" + ID_RE, path):
            return PERM_CONTENT
        if re.fullmatch(rf"/api/players/{ID_RE}/drills/{ID_RE}", path):
            return PERM_CONTENT
        if re.fullmatch(rf"/api/(?:alarms|messages|events|resources|store|programs|practice-plans)/{ID_RE}", path):
            return PERM_CONTENT
        if path == "/api/resources/deleted" or re.fullmatch(rf"/api/resources/{ID_RE}/permanent", path):
            return PERM_CONTENT
        if re.fullmatch(rf"/api/store/{ID_RE}/(?:notify|image)", path):
            return PERM_CONTENT
        if re.fullmatch(rf"/api/social/{ID_RE}(?:/image)?", path):
            return PERM_CONTENT
        return PERM_ADMIN
    if method == "PUT" and re.fullmatch(rf"/api/(?:events|resources|store|social|programs|practice-plans|messages)/{ID_RE}", path):
        return PERM_CONTENT
    if method == "PUT" and re.fullmatch(rf"/api/practice-plans/{ID_RE}/review", path):
        return PERM_CONTENT
    if method == "PUT" and re.fullmatch(rf"/api/(?:notes/{ID_RE}|players/{ID_RE}/drills/{ID_RE})", path):
        return PERM_CONTENT
    if method == "PUT" and re.fullmatch(rf"/api/messages/{ID_RE}/(?:pin|archive)", path):
        return PERM_CONTENT
    # PUT (player profile/stats, staff passwords, team) and any other method.
    return PERM_ADMIN


class Store:
    """JSON file store for players, skills, ratings, and notes."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.backup_dir = self.path.parent / "data_backups"
        self.lock = threading.Lock()
        # Only one full backup or restore at a time; never held with self.lock waiting.
        self.backup_lock = threading.Lock()
        self.calendar_lock = threading.Lock()
        self.report_lock = threading.Lock()
        self.bounce_lock = threading.Lock()
        self.imap_connect = None
        self.cloud_finder = site_backup.cloud_folders
        for leftover in self.path.parent.glob(".*-*.tmp") if self.path.parent.is_dir() else []:
            if re.fullmatch(r"\.(?:backup|download|restore|upload)-[0-9a-f]+(?:\.zip)?\.tmp", leftover.name):
                shutil.rmtree(leftover, ignore_errors=True) if leftover.is_dir() else leftover.unlink(missing_ok=True)
        self.support = SupportLog(self.path.parent / SUPPORT_LOG_NAME)
        self.logo_fetcher = fetch_site_logo
        self.logo_async = True
        self.notifier = Notifier()
        self.social_publisher = SocialPublisher()
        self.ai_writer = AiWriter()
        self.canva = CanvaClient()
        self.stripe = StripeClient()
        self._canva_pending: dict | None = None
        self.notify_async = True
        # The public address for links in emails; the server swaps in one that
        # also knows about a running tunnel.
        self.link_origin = lambda: PUBLIC_URL_ENV
        self.resets = PasswordResets()
        self._logo_pending: dict[str, str] = {}
        self.data = self._load()
        self.notifier.configure(self.data["delivery"])
        had_file = self.path.exists()
        with self.lock:
            changed = self._ensure_teams_unlocked()
            if changed and had_file:
                self._save()

    def _empty(self) -> dict:
        return {
            "skills": [],
            "players": [],
            "ratings": [],
            "notes": [],
            "activity": [],
            "staff": [],
            "alarms": [],
            "goals": [],
            "self_ratings": [],
            "checkin_requests": [],
            "tryouts": [],
            "tryout_entries": [],
            "tryout_scores": [],
            "messages": [],
            "teams": [],
            "events": [],
            "resources": [],
            "resource_categories": {},
            "programs": [],
            "practice_plans": [],
            "store": [],
            "social": [],
            "social_accounts": [],
            "contacts": [],
            "report_summaries": [],
            "ai": {},
            "delivery": {},
            "cards": {},
            "seeded": [],
            "reply_badges_since": "",
            "team_channel": {"posts": [], "mutes": [], "pins": {}, "seen": {}, "notes": []},
            "team": {},
            "branding": {},
            "backup": {},
            "calendars": [],
            "calendar_sync": {},
            "saved_reports": [],
            "report_schedules": [],
            "custom_metrics": [],
            "fees": [],
            "payments": [],
            "fee_settings": {},
            "auth": {},
        }

    def _normalize(self, raw: object) -> dict | None:
        """Coerce a parsed JSON document into the store's data shape, or None."""
        if not isinstance(raw, dict):
            return None
        data = self._empty()
        for key in (
            "skills",
            "players",
            "ratings",
            "notes",
            "activity",
            "staff",
            "alarms",
            "messages",
            "teams",
            "events",
            "resources",
            "programs",
            "practice_plans",
            "store",
            "social",
            "social_accounts",
            "contacts",
            "report_summaries",
            "calendars",
            "saved_reports",
            "report_schedules",
            "custom_metrics",
            "fees",
            "payments",
            "goals",
            "self_ratings",
            "checkin_requests",
            "tryouts",
            "tryout_entries",
            "tryout_scores",
            "tryout_template_log",
        ):
            items = raw.get(key, [])
            if isinstance(items, list):
                data[key] = [item for item in items if isinstance(item, dict)]
        if isinstance(raw.get("tryout_templates"), list):
            data["tryout_templates"] = [t for t in raw["tryout_templates"] if isinstance(t, dict)]
        seeded = raw.get("seeded")
        if isinstance(seeded, list):
            data["seeded"] = [s for s in seeded if isinstance(s, str)]
        since = raw.get("reply_badges_since")
        data["reply_badges_since"] = since if isinstance(since, str) and since else utc_now()
        channel = raw.get("team_channel")
        if isinstance(channel, dict):
            for key in ("posts", "mutes", "notes"):
                if isinstance(channel.get(key), list):
                    data["team_channel"][key] = [item for item in channel[key] if isinstance(item, dict)]
            if isinstance(channel.get("pins"), dict):
                data["team_channel"]["pins"] = {k: v for k, v in channel["pins"].items() if isinstance(v, str)}
            if isinstance(channel.get("seen"), dict):
                data["team_channel"]["seen"] = {k: v for k, v in channel["seen"].items() if isinstance(v, dict)}
        auth = raw.get("auth")
        if isinstance(auth, dict):
            data["auth"] = auth
        team = raw.get("team")
        if isinstance(team, dict):
            data["team"] = team
        cats = raw.get("resource_categories")
        if isinstance(cats, dict):
            data["resource_categories"] = {
                lib: [c for c in found if isinstance(c, dict)]
                for lib, found in cats.items()
                if lib in RESOURCE_LIBRARIES and isinstance(found, list)
            }
        ai = raw.get("ai")
        if isinstance(ai, dict):
            data["ai"] = ai
        delivery = raw.get("delivery")
        if isinstance(delivery, dict):
            data["delivery"] = delivery
        cards = raw.get("cards")
        if isinstance(cards, dict):
            data["cards"] = cards
        branding = raw.get("branding")
        if isinstance(branding, dict):
            data["branding"] = branding
        fee_settings = raw.get("fee_settings")
        if isinstance(fee_settings, dict):
            data["fee_settings"] = fee_settings
        backup = raw.get("backup")
        if isinstance(backup, dict):
            data["backup"] = backup
        calendar_sync = raw.get("calendar_sync")
        if isinstance(calendar_sync, dict):
            data["calendar_sync"] = calendar_sync
        return data

    def _read_file(self, path: Path) -> dict | None:
        """Parse a data file into normalized data, or None if unreadable."""
        try:
            raw = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        return self._normalize(raw)

    def _backup_files(self) -> list[Path]:
        """Existing snapshots, newest first (timestamped names sort chronologically)."""
        if not self.backup_dir.exists():
            return []
        files = [p for p in self.backup_dir.glob("data-*.json") if p.is_file()]
        files.sort(key=lambda p: p.name, reverse=True)
        return files

    def _load(self) -> dict:
        data = self._read_file(self.path) if self.path.exists() else None
        if data is not None:
            return data
        # The main file is missing or corrupt. Recover from the newest good
        # backup so a deleted or truncated data file never wipes the roster.
        for backup in self._backup_files():
            recovered = self._read_file(backup)
            if recovered is not None:
                self.data = recovered
                try:
                    self._write_main()
                except OSError:
                    pass
                return recovered
        return self._empty()

    def _write_main(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(self.data, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.path)

    def _write_backup(self) -> None:
        """Write a timestamped snapshot and prune old ones. Best-effort."""
        try:
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%f")
            dest = self.backup_dir / f"data-{stamp}.json"
            tmp = self.backup_dir / f"data-{stamp}.json.tmp"
            tmp.write_text(json.dumps(self.data, indent=2) + "\n", encoding="utf-8")
            tmp.replace(dest)
            for old in self._backup_files()[MAX_BACKUPS:]:
                try:
                    old.unlink()
                except OSError:
                    pass
        except OSError as exc:
            # Never fail a save just because a backup could not be written.
            self.support.error("Backups", f"Couldn't write a backup: {exc}")

    def _save(self) -> None:
        self._write_main()
        self._write_backup()

    def seed_demo_if_empty(self) -> None:
        with self.lock:
            if self.data["players"] or self.data["skills"]:
                return
            skills = [
                {"id": new_id("skill"), "name": name} for name in DEFAULT_SKILLS
            ]
            by_name = {skill["name"]: skill["id"] for skill in skills}
            now = utc_now()
            earlier = (
                datetime.now(timezone.utc) - timedelta(days=14)
            ).replace(microsecond=0).isoformat()
            alex = {
                "id": new_id("player"),
                "name": "Alex Rivera",
                "position": "Shortstop",
                "secondary_position": "Second Base",
                "team_year": "2025",
                "number": 7,
                "created_at": earlier,
                "stats": {
                    "gp": 10,
                    "pa": 36,
                    "ab": 32,
                    "h": 12,
                    "doubles": 3,
                    "triples": 1,
                    "hr": 1,
                    "r": 9,
                    "rbi": 8,
                    "bb": 3,
                    "so": 5,
                    "hbp": 1,
                    "sf": 0,
                    "sac": 0,
                    "sb": 4,
                    "cs": 1,
                    "inn": 48,
                    "po": 18,
                    "a": 22,
                    "e": 2,
                    "dp": 3,
                },
            }
            jordan = {
                "id": new_id("player"),
                "name": "Jordan Blake",
                "position": "Pitcher",
                "secondary_position": "First Base",
                "team_year": "2025",
                "number": 21,
                "created_at": earlier,
                "stats": {
                    "gp": 10,
                    "pa": 28,
                    "ab": 24,
                    "h": 6,
                    "doubles": 1,
                    "triples": 0,
                    "hr": 0,
                    "r": 3,
                    "rbi": 2,
                    "bb": 3,
                    "so": 7,
                    "hbp": 0,
                    "sf": 1,
                    "sac": 0,
                    "sb": 0,
                    "cs": 0,
                    "inn": 42,
                    "po": 3,
                    "a": 8,
                    "e": 1,
                    "dp": 0,
                },
            }
            self.data["skills"] = skills
            self.data["players"] = [alex, jordan]
            self.data["ratings"] = [
                {
                    "id": new_id("rating"),
                    "player_id": alex["id"],
                    "skill_id": by_name["Fielding"],
                    "score": 3,
                    "created_at": earlier,
                },
                {
                    "id": new_id("rating"),
                    "player_id": alex["id"],
                    "skill_id": by_name["Fielding"],
                    "score": 4,
                    "created_at": now,
                },
                {
                    "id": new_id("rating"),
                    "player_id": alex["id"],
                    "skill_id": by_name["Hitting"],
                    "score": 4,
                    "created_at": now,
                },
                {
                    "id": new_id("rating"),
                    "player_id": jordan["id"],
                    "skill_id": by_name["Pitching"],
                    "score": 4,
                    "created_at": now,
                },
            ]
            self.data["notes"] = [
                {
                    "id": new_id("note"),
                    "player_id": alex["id"],
                    "text": "Quiet feet on the backhand. Keep working the glove-side hop.",
                    "created_at": now,
                },
                {
                    "id": new_id("note"),
                    "player_id": jordan["id"],
                    "text": "Changeup is landing. Next: hold the same arm speed.",
                    "created_at": now,
                },
            ]
            self.data["staff"] = [
                {
                    "id": new_id("staff"),
                    "name": "Casey Morgan",
                    "role": "Head Coach",
                    "contact": "casey.morgan@example.com",
                    "access_level": "Full",
                    "created_at": now,
                },
            ]
            self._ensure_teams_unlocked()
            self._save()

    # -- teams ---------------------------------------------------------------
    def _ensure_teams_unlocked(self) -> bool:
        """Make sure at least one team exists and every player and staff member
        belongs to one. Data from before multi-team support becomes the first
        team (from the old single "team" record). Returns True if it changed."""
        changed = False
        teams = self.data.setdefault("teams", [])
        if not teams:
            legacy = self.data.get("team") if isinstance(self.data.get("team"), dict) else {}
            try:
                fields = parse_team(legacy)
            except ValueError:
                fields = parse_team({})
            if not fields["name"]:
                fields["name"] = "My team"
            teams.append({"id": new_id("team"), **fields, "created_at": utc_now()})
            changed = True
        valid = {team.get("id") for team in teams}
        first = teams[0]["id"]
        for player in self.data["players"]:
            if player.get("team_id") not in valid:
                player["team_id"] = first
                changed = True
        for member in self.data["staff"]:
            ids = member.get("team_ids")
            if not isinstance(ids, list):
                member["team_ids"] = [first]
                changed = True
            elif any(team_id not in valid for team_id in ids):
                member["team_ids"] = [team_id for team_id in ids if team_id in valid]
                changed = True
        if self._migrate_calendars_unlocked():
            changed = True
        return changed

    def _team_unlocked(self, team_id: str) -> dict:
        for team in self.data["teams"]:
            if team.get("id") == team_id:
                return team
        raise KeyError("Team not found")

    def _team_or_none_unlocked(self, team_id: str) -> dict | None:
        return next((t for t in self.data["teams"] if t.get("id") == team_id), None)

    def _team_id_for_unlocked(self, value: object) -> str:
        """Resolve a requested team id; blank means the first team."""
        self._ensure_teams_unlocked()
        if value is None or (isinstance(value, str) and not value.strip()):
            return self.data["teams"][0]["id"]
        if not isinstance(value, str):
            raise ValueError("Choose a team from the list")
        try:
            return self._team_unlocked(value.strip())["id"]
        except KeyError:
            raise ValueError("Choose a team from the list") from None

    def _team_ids_for_unlocked(self, value: object) -> list[str]:
        """Staff team list. An empty list means every team."""
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("Teams must be a list")
        valid = {team.get("id") for team in self.data["teams"]}
        out: list[str] = []
        for team_id in value:
            if not isinstance(team_id, str) or team_id not in valid:
                raise ValueError("Choose teams from the list")
            if team_id not in out:
                out.append(team_id)
        return out

    def list_teams(self, scope: set | None = None) -> list[dict]:
        with self.lock:
            self._ensure_teams_unlocked()
            counts: dict[str, int] = {}
            for player in self.data["players"]:
                counts[player.get("team_id")] = counts.get(player.get("team_id"), 0) + 1
            return [
                self._team_public_unlocked(team, counts.get(team.get("id"), 0))
                for team in self.data["teams"]
                if scope is None or team.get("id") in scope
            ]

    def add_team(self, payload: object) -> dict:
        fields = parse_team_record(payload)
        with self.lock:
            self._ensure_teams_unlocked()
            if len(self.data["teams"]) >= MAX_TEAMS:
                raise ValueError(f"You can have at most {MAX_TEAMS} teams")
            folded = fields["name"].casefold()
            if any(str(t.get("name", "")).casefold() == folded for t in self.data["teams"]):
                raise ValueError("A team with that name already exists")
            team = {"id": new_id("team"), **fields, "created_at": utc_now()}
            self.data["teams"].append(team)
            self._save()
            return self._team_public_unlocked(team, 0)

    def update_team(self, team_id: str, payload: object) -> dict:
        fields = parse_team_record(payload)
        with self.lock:
            team = self._team_unlocked(team_id)
            folded = fields["name"].casefold()
            if any(
                t.get("id") != team_id and str(t.get("name", "")).casefold() == folded
                for t in self.data["teams"]
            ):
                raise ValueError("A team with that name already exists")
            team.update(fields)
            self._save()
            count = sum(1 for p in self.data["players"] if p.get("team_id") == team_id)
            return self._team_public_unlocked(team, count)

    def promote_team(self, team_id: str, payload: object) -> dict:
        """Start a new season: create a new team from `payload` and move the
        chosen players onto it. Players keep their history, notes and logins;
        the old team stays as a past season with a snapshot of its roster."""
        if not isinstance(payload, dict):
            raise ValueError("Send the new season's details in the request body")
        fields = parse_team_record(payload)
        player_ids = payload.get("player_ids")
        if player_ids is not None and (
            not isinstance(player_ids, list) or not all(isinstance(pid, str) for pid in player_ids)
        ):
            raise ValueError("Players must be a list")
        reset_stats = payload.get("reset_stats", True) is not False
        copy_staff = payload.get("copy_staff", True) is not False
        with self.lock:
            self._ensure_teams_unlocked()
            source = self._team_unlocked(team_id)
            if source.get("archived"):
                raise ValueError("This team has already moved to a new season")
            if len(self.data["teams"]) >= MAX_TEAMS:
                raise ValueError(f"You can have at most {MAX_TEAMS} teams")
            folded = fields["name"].casefold()
            if any(str(t.get("name", "")).casefold() == folded for t in self.data["teams"]):
                raise ValueError("A team with that name already exists")
            roster = [p for p in self.data["players"] if p.get("team_id") == team_id]
            on_roster = {p.get("id") for p in roster}
            chosen = on_roster if player_ids is None else set(player_ids)
            if not chosen <= on_roster:
                raise ValueError("Choose players from this team's roster")
            now = utc_now()
            team = {"id": new_id("team"), **fields, "created_at": now, "promoted_from": team_id}
            self.data["teams"].append(team)
            source["roster_snapshot"] = [
                {
                    "player_id": p.get("id"),
                    "name": p.get("name", ""),
                    "number": p.get("number"),
                    "position": p.get("position", ""),
                }
                for p in roster
            ]
            source["archived"] = True
            source["promoted_to"] = team["id"]
            source["promoted_at"] = now
            moved = 0
            for player in roster:
                if player.get("id") not in chosen:
                    continue
                if reset_stats:
                    counts = normalize_stat_counts(player.get("stats"))
                    if any(counts.values()):
                        player.setdefault("stats_history", []).append(
                            {
                                "team_id": team_id,
                                "team_name": source.get("name", ""),
                                "season": source.get("season", ""),
                                "year": source.get("year", ""),
                                "stats": counts,
                                "archived_at": now,
                            }
                        )
                    player["stats"] = empty_stat_counts()
                player["team_id"] = team["id"]
                moved += 1
            if copy_staff:
                for member in self.data["staff"]:
                    ids = member.get("team_ids")
                    if isinstance(ids, list) and team_id in ids and team["id"] not in ids:
                        ids.append(team["id"])
            self._save()
            return self._team_public_unlocked(team, moved)

    def undo_promote_team(self, team_id: str) -> dict:
        """Put a past season back: its players, their saved stats, staff access,
        schedule and calendars return from the team it moved up to, and that
        team is removed."""
        with self.lock:
            self._ensure_teams_unlocked()
            source = self._team_unlocked(team_id)
            new_id_ = source.get("promoted_to")
            if not source.get("archived") or not new_id_:
                raise ValueError("This team hasn't moved to a new season")
            target = next((t for t in self.data["teams"] if t.get("id") == new_id_), None)
            if target is None:
                raise ValueError("The new season's team was deleted, so this can't be undone")
            if target.get("promoted_to"):
                raise ValueError(f"Undo {target.get('name', 'the newer season')} first")
            moved_at = source.get("promoted_at")
            moved = 0
            for player in self.data["players"]:
                if player.get("team_id") != new_id_:
                    continue
                history = player.get("stats_history")
                if isinstance(history, list):
                    saved = next(
                        (h for h in reversed(history) if isinstance(h, dict) and h.get("team_id") == team_id and h.get("archived_at") == moved_at),
                        None,
                    )
                    if saved is not None:
                        current = normalize_stat_counts(player.get("stats"))
                        old = normalize_stat_counts(saved.get("stats"))
                        player["stats"] = {key: old[key] + current.get(key, 0) for key in old}
                        history.remove(saved)
                        if not history:
                            player.pop("stats_history", None)
                player["team_id"] = team_id
                moved += 1
            for event in self.data["events"]:
                if event.get("team_id") == new_id_:
                    event["team_id"] = team_id
            for feed in self._calendars_unlocked():
                if feed.get("team_id") == new_id_:
                    feed["team_id"] = team_id
            channel = self.data["team_channel"]
            for item in channel["posts"] + channel["mutes"] + channel["notes"]:
                if item.get("team_id") == new_id_:
                    item["team_id"] = team_id
            channel["pins"].pop(new_id_, None)
            for member in self.data["staff"]:
                ids = member.get("team_ids")
                if isinstance(ids, list) and new_id_ in ids:
                    member["team_ids"] = [t for t in ids if t != new_id_]
                    if team_id not in member["team_ids"]:
                        member["team_ids"].append(team_id)
            self.data["teams"] = [t for t in self.data["teams"] if t.get("id") != new_id_]
            for key in ("archived", "promoted_to", "promoted_at", "roster_snapshot"):
                source.pop(key, None)
            self._save()
            return self._team_public_unlocked(source, moved)

    def delete_team(self, team_id: str) -> None:
        with self.lock:
            self._team_unlocked(team_id)
            if len(self.data["teams"]) <= 1:
                raise ValueError("Keep at least one team")
            if any(p.get("team_id") == team_id for p in self.data["players"]):
                raise ValueError("Move or delete this team's players first")
            self.data["teams"] = [t for t in self.data["teams"] if t.get("id") != team_id]
            self.data["events"] = [e for e in self.data["events"] if e.get("team_id") != team_id]
            self.data["calendars"] = [f for f in self._calendars_unlocked() if f.get("team_id") != team_id]
            channel = self.data["team_channel"]
            gone_posts = [p for p in channel["posts"] if p.get("team_id") == team_id]
            for key in ("posts", "mutes", "notes"):
                channel[key] = [item for item in channel[key] if item.get("team_id") != team_id]
            channel["pins"].pop(team_id, None)
            for member in self.data["staff"]:
                if isinstance(member.get("team_ids"), list):
                    member["team_ids"] = [t for t in member["team_ids"] if t != team_id]
            self._save()
        self._remove_message_files(gone_posts)

    def team_scope(self, session: dict | None) -> set | None:
        """Teams a session may see: None means every team (the coach and
        Full-access staff); players see only their own team."""
        if not session:
            return set()
        role = session.get("role")
        if role == "coach" or session_is_admin(session):
            return None
        with self.lock:
            if role == "staff":
                for member in self.data["staff"]:
                    if member.get("id") == session.get("staff_id"):
                        ids = member.get("team_ids")
                        if not isinstance(ids, list) or not ids:
                            return None
                        return set(ids)
                return set()
            if role == "player":
                for player in self.data["players"]:
                    if player.get("id") == session.get("player_id"):
                        return {player.get("team_id")}
        return set()

    # -- family contacts -----------------------------------------------------
    def _contact_fields_unlocked(self, payload: dict) -> dict:
        name = clean_text(payload.get("name"), "Name", 80)
        relationship = " ".join(str(payload.get("relationship") or "").split())
        if len(relationship) > 40:
            raise ValueError("Relationship must be 40 characters or fewer")
        phone = " ".join(str(payload.get("phone") or "").split())
        if len(phone) > 40 or not PHONE_RE.match(phone) or (phone and len(re.sub(r"\D", "", phone)) < 7):
            raise ValueError("Enter a phone number with digits, like 555-123-4567")
        email = str(payload.get("email") or "").strip()
        if len(email) > 254 or (email and not EMAIL_RE.match(email)):
            raise ValueError("Enter an email address like name@example.com")
        preferred = str(payload.get("preferred") or "")
        if preferred not in CONTACT_PREFERRED:
            raise ValueError("Choose call, text or email")
        notes = str(payload.get("notes") or "").strip()
        if len(notes) > MAX_CONTACT_NOTES:
            raise ValueError(f"Notes must be {MAX_CONTACT_NOTES} characters or fewer")
        return {
            "name": name,
            "relationship": relationship,
            "phone": phone,
            "email": email,
            "preferred": preferred,
            "primary": bool(payload.get("primary")),
            "emergency": bool(payload.get("emergency")),
            "pickup": bool(payload.get("pickup")),
            "notify_email": bool(payload.get("notify_email")) and bool(email),
            "notify_text": bool(payload.get("notify_text")) and bool(sms_number(phone)),
            "notes": notes,
        }

    def _contact_player_ids_unlocked(self, value: object, current: list | None = None) -> list[str]:
        if not isinstance(value, list):
            raise ValueError("Pick at least one player")
        known = {p.get("id") for p in self.data["players"]}
        ids: list[str] = []
        for pid in value:
            if not isinstance(pid, str) or pid not in known:
                raise ValueError("Player not found")
            if pid not in ids:
                ids.append(pid)
        if not ids:
            raise ValueError("Pick at least one player")
        for pid in ids:
            if current and pid in current:
                continue
            count = sum(1 for c in self.data["contacts"] if pid in (c.get("player_ids") or []))
            if count >= MAX_CONTACTS_PER_PLAYER:
                raise ValueError(f"A player can have at most {MAX_CONTACTS_PER_PLAYER} contacts")
        return ids

    def _contact_unlocked(self, contact_id: str) -> dict:
        for contact in self.data["contacts"]:
            if contact.get("id") == contact_id:
                return contact
        raise KeyError("Contact not found")

    def _unlink_contacts_unlocked(self, player_id: str) -> None:
        kept = []
        for contact in self.data["contacts"]:
            if self._contact_kind(contact) == "outside":
                kept.append(contact)
                continue
            ids = [p for p in contact.get("player_ids") or [] if p != player_id]
            contact["player_ids"] = ids
            if ids:
                kept.append(contact)
        self.data["contacts"] = kept

    def _outside_fields_unlocked(self, payload: dict) -> dict:
        fields = self._contact_fields_unlocked(payload)
        for key in ("relationship", "primary", "emergency", "pickup", "notify_email", "notify_text"):
            fields.pop(key)
        organization = " ".join(str(payload.get("organization") or "").split())
        if len(organization) > 80:
            raise ValueError("Organization must be 80 characters or fewer")
        category = str(payload.get("category") or "Other")
        if category not in OUTSIDE_CATEGORIES:
            raise ValueError("Choose a category from the list")
        team_ids = payload.get("team_ids") or []
        if not isinstance(team_ids, list):
            raise ValueError("Teams must be a list")
        known = {t.get("id") for t in self.data["teams"]}
        clean_ids: list[str] = []
        for tid in team_ids:
            if tid not in known:
                raise ValueError("Team not found")
            if tid not in clean_ids:
                clean_ids.append(tid)
        return {**fields, "organization": organization, "category": category, "team_ids": clean_ids}

    @staticmethod
    def _contact_kind(contact: dict) -> str:
        return contact.get("kind") or "family"

    def _contact_public(self, contact: dict) -> dict:
        view = {k: v for k, v in contact.items() if k != "password_hash"}
        hit = self._bounced_unlocked(contact.get("email", "")) if contact.get("email") else None
        if hit:
            view["email_bounced"] = {"at": hit.get("at", ""), "reason": hit.get("reason", "")}
        if (contact.get("kind") or "family") == "family":
            view["has_login"] = bool(contact.get("password_hash"))
        return view

    def list_contacts(self, scope: set | None, include_family: bool = True) -> list[dict]:
        """Family contacts (links narrowed to the players a viewer may see) and
        outside contacts for the viewer's teams."""
        with self.lock:
            team_of = {p.get("id"): p.get("team_id") for p in self.data["players"]}
            out = []
            for contact in self.data["contacts"]:
                if self._contact_kind(contact) == "outside":
                    tids = contact.get("team_ids") or []
                    if scope is None or not tids or any(t in scope for t in tids):
                        view = self._contact_public(contact)
                        view["kind"] = "outside"
                        out.append(view)
                    continue
                if not include_family:
                    continue
                ids = [
                    pid
                    for pid in contact.get("player_ids") or []
                    if pid in team_of and (scope is None or team_of[pid] in scope)
                ]
                if ids:
                    view = self._contact_public(contact)
                    view["kind"] = "family"
                    view["player_ids"] = ids
                    out.append(view)
        out.sort(key=lambda c: c.get("name", "").casefold())
        return out

    def _check_contact_edit(self, kind: str, can_family: bool, scope: set | None, team_ids: list | None = None) -> None:
        if kind == "family" and not can_family:
            raise PermissionError("Only the coach and Full staff can change family contacts")
        if kind == "outside" and scope is not None and team_ids is not None:
            if not team_ids or any(t not in scope for t in team_ids):
                raise PermissionError("Pick only your own teams")

    def add_contact(self, payload: dict, by: str = "", can_family: bool = True, scope: set | None = None) -> dict:
        with self.lock:
            if len(self.data["contacts"]) >= MAX_CONTACTS:
                raise ValueError("The contact list is full")
            kind = payload.get("kind") or "family"
            if kind not in CONTACT_KINDS:
                raise ValueError("Unknown contact type")
            if kind == "outside":
                fields = self._outside_fields_unlocked(payload)
                self._check_contact_edit(kind, can_family, scope, fields["team_ids"])
                links = {}
            else:
                self._check_contact_edit(kind, can_family, scope)
                fields = self._contact_fields_unlocked(payload)
                links = {"player_ids": self._contact_player_ids_unlocked(payload.get("player_ids")), "family_updated_at": ""}
            now = utc_now()
            contact = {
                "id": new_id("contact"),
                "kind": kind,
                **fields,
                **links,
                "created_at": now,
                "updated_at": now,
                "updated_by": by,
            }
            self.data["contacts"].append(contact)
            self._save()
            return self._contact_public(contact)

    def update_contact(self, contact_id: str, payload: dict, by: str = "", can_family: bool = True, scope: set | None = None) -> dict:
        with self.lock:
            contact = self._contact_unlocked(contact_id)
            kind = self._contact_kind(contact)
            if kind == "outside":
                self._check_contact_edit(kind, can_family, scope, contact.get("team_ids") or [])
                fields = self._outside_fields_unlocked(payload)
                self._check_contact_edit(kind, can_family, scope, fields["team_ids"])
            else:
                self._check_contact_edit(kind, can_family, scope)
                fields = self._contact_fields_unlocked(payload)
                if "player_ids" in payload:
                    contact["player_ids"] = self._contact_player_ids_unlocked(
                        payload.get("player_ids"), contact.get("player_ids") or []
                    )
            contact.update(fields)
            contact["kind"] = kind
            contact["updated_at"] = utc_now()
            contact["updated_by"] = by
            self._save()
            return self._contact_public(contact)

    def delete_contact(self, contact_id: str, can_family: bool = True, scope: set | None = None) -> None:
        with self.lock:
            contact = self._contact_unlocked(contact_id)
            kind = self._contact_kind(contact)
            self._check_contact_edit(kind, can_family, scope, (contact.get("team_ids") or []) if kind == "outside" else None)
            self.data["contacts"] = [c for c in self.data["contacts"] if c.get("id") != contact_id]
            self._save()

    @staticmethod
    def _family_view(contact: dict, player_id: str) -> dict:
        view = {k: v for k, v in contact.items() if k not in ("player_ids", "updated_by", "kind", "password_hash", "username")}
        view["has_login"] = bool(contact.get("password_hash"))
        view["shared"] = len(contact.get("player_ids") or []) > 1
        return view

    def family_for_player(self, player_id: str) -> list[dict]:
        with self.lock:
            out = [
                self._family_view(c, player_id)
                for c in self.data["contacts"]
                if player_id in (c.get("player_ids") or [])
            ]
        out.sort(key=lambda c: (not c.get("primary"), c.get("name", "").casefold()))
        return out

    def _family_contact_unlocked(self, player_id: str, contact_id: str) -> dict:
        contact = self._contact_unlocked(contact_id)
        if player_id not in (contact.get("player_ids") or []):
            raise KeyError("Contact not found")
        return contact

    def add_family_contact(self, player_id: str, payload: dict) -> dict:
        with self.lock:
            self._player_unlocked(player_id)
            if len(self.data["contacts"]) >= MAX_CONTACTS:
                raise ValueError("The contact list is full")
            fields = self._contact_fields_unlocked(payload)
            ids = self._contact_player_ids_unlocked([player_id])
            now = utc_now()
            contact = {
                "id": new_id("contact"),
                "kind": "family",
                **fields,
                "player_ids": ids,
                "created_at": now,
                "updated_at": now,
                "updated_by": "Family",
                "family_updated_at": now,
            }
            self.data["contacts"].append(contact)
            self._save()
            return self._family_view(contact, player_id)

    def update_family_contact(self, player_id: str, contact_id: str, payload: dict) -> dict:
        with self.lock:
            contact = self._family_contact_unlocked(player_id, contact_id)
            contact.update(self._contact_fields_unlocked(payload))
            now = utc_now()
            contact["updated_at"] = now
            contact["updated_by"] = "Family"
            contact["family_updated_at"] = now
            self._save()
            return self._family_view(contact, player_id)

    def remove_family_contact(self, player_id: str, contact_id: str) -> None:
        """Unlink a contact from this player; it's deleted once no player uses it."""
        with self.lock:
            contact = self._family_contact_unlocked(player_id, contact_id)
            contact["player_ids"] = [p for p in contact.get("player_ids") or [] if p != player_id]
            if not contact["player_ids"]:
                self.data["contacts"] = [c for c in self.data["contacts"] if c.get("id") != contact_id]
            self._save()

    def player_team_id(self, player_id: str) -> str | None:
        with self.lock:
            for player in self.data["players"]:
                if player.get("id") == player_id:
                    return player.get("team_id")
        return None

    # -- reports -------------------------------------------------------------
    def _visible_ratings_unlocked(self, player: dict, ratings: list[dict]) -> list[dict]:
        hidden = set(player.get("hidden_skill_ids") or [])
        known = {skill.get("id") for skill in self.data["skills"]}
        return [r for r in ratings if r.get("skill_id") in known and r.get("skill_id") not in hidden]

    def _player_attendance_unlocked(self, player: dict, start: str, today: str) -> dict:
        yes = no = events = 0
        for event in self.data["events"]:
            if event.get("team_id") != player.get("team_id") or event.get("cancelled"):
                continue
            if not (start <= str(event.get("date") or "") <= today):
                continue
            events += 1
            answer = (event.get("rsvps") or {}).get(player.get("id"))
            yes += answer == "yes"
            no += answer == "no"
        return {"events": events, "yes": yes, "no": no, "none": events - yes - no}

    def _player_login_kind_unlocked(self, player: dict) -> str:
        if player.get("password_hash"):
            return "player"
        for contact in self.data["contacts"]:
            if contact.get("password_hash") and player.get("id") in (contact.get("player_ids") or []):
                return "parent"
        return ""

    def reports(self, scope: set | None, days: int, family_view: bool = False, now: datetime | None = None) -> dict:
        """Everything the Reports page needs for the viewer's teams."""
        now = now or datetime.now(timezone.utc)
        cutoff = now - timedelta(days=days)
        today = now.date().isoformat()
        start = cutoff.date().isoformat()
        soon = (now.date() + timedelta(days=14)).isoformat()
        with self.lock:
            teams = [t for t in self.data["teams"] if scope is None or t.get("id") in scope]
            team_ids = {t.get("id") for t in teams}
            ratings_by: dict[str, list[dict]] = {}
            for rating in self.data["ratings"]:
                ratings_by.setdefault(rating.get("player_id"), []).append(rating)
            notes_by: dict[str, int] = {}
            for note in self.data["notes"]:
                stamp = _parse_timestamp(note.get("created_at"))
                if stamp and stamp > cutoff:
                    notes_by[note.get("player_id")] = notes_by.get(note.get("player_id"), 0) + 1
            players = []
            for record in self.data["players"]:
                if record.get("team_id") not in team_ids:
                    continue
                snap = rating_snapshot(self._visible_ratings_unlocked(record, ratings_by.get(record.get("id"), [])), cutoff)
                counts = normalize_stat_counts(record.get("stats"))
                prs = []
                for item in record.get("records") or []:
                    stamp = _parse_timestamp(item.get("created_at")) if isinstance(item, dict) else None
                    if stamp and stamp > cutoff and item.get("delta") is not None:
                        prs.append({k: item.get(k) for k in ("metric", "label", "unit", "value", "delta", "created_at")})
                entry = {
                    "id": record.get("id"),
                    "name": record.get("name", ""),
                    "number": record.get("number"),
                    "position": record.get("position", ""),
                    "secondary_position": record.get("secondary_position", ""),
                    "team_id": record.get("team_id"),
                    "grad_year": record.get("grad_year", ""),
                    "photo_version": (record.get("photo") or {}).get("version", ""),
                    "login": self._player_login_kind_unlocked(record),
                    "avg": snap["avg"],
                    "avg_then": snap["avg_then"],
                    "change": snap["change"],
                    "rated_in_period": snap["recent"],
                    "last_rated": snap["last_rated"],
                    "skills": {k: [v, snap["then"].get(k)] for k, v in snap["now"].items()},
                    "notes_in_period": notes_by.get(record.get("id"), 0),
                    "stats": report_stat_view(counts),
                    "season_stats": {
                        h["team_id"]: report_stat_view(normalize_stat_counts(h.get("stats")))
                        for h in record.get("stats_history") or []
                        if isinstance(h, dict) and h.get("team_id")
                    },
                    "metrics": {k: record.get(k) for k in PR_METRICS},
                    "prs": prs,
                    "attendance": self._player_attendance_unlocked(record, start, today),
                }
                if family_view:
                    linked = [
                        c for c in self.data["contacts"]
                        if self._contact_kind(c) == "family" and record.get("id") in (c.get("player_ids") or [])
                    ]
                    entry["contacts"] = {
                        "count": len(linked),
                        "emergency": sum(1 for c in linked if c.get("emergency")),
                        "phone": sum(1 for c in linked if c.get("phone")),
                        "notify": sum(1 for c in linked if c.get("notify_email") or c.get("notify_text")),
                    }
                players.append(entry)
            players.sort(key=lambda p: p["name"].casefold())
            team_views = []
            for team in teams:
                events = [
                    e for e in self.data["events"]
                    if e.get("team_id") == team.get("id") and not e.get("cancelled")
                ]
                past = [e for e in events if start <= str(e.get("date") or "") <= today]
                by_type: dict[str, int] = {}
                for e in past:
                    by_type[e.get("type", "")] = by_type.get(e.get("type", ""), 0) + 1
                team_views.append({
                    "id": team.get("id"),
                    "name": team.get("name", ""),
                    "sport": team.get("sport", DEFAULT_SPORT),
                    "events_past": len(past),
                    "events_by_type": by_type,
                    "events_upcoming": sum(1 for e in events if today < str(e.get("date") or "") <= soon),
                })
            fundraisers = []
            for entry in self.data["store"]:
                if entry.get("kind") != "fundraiser" or not self._store_visible_to_staff(entry, scope):
                    continue
                fundraisers.append({
                    **{k: entry.get(k) for k in ("id", "title", "team_id", "sport", "goal", "raised", "starts", "ends", "status")},
                    "team_ids": self._store_team_ids(entry),
                })
            paperwork = []
            for item in self.data["resources"]:
                if item.get("deleted_at") or item.get("category") not in ("waiver", "league") or item.get("shared") in (None, "", "none"):
                    continue
                if scope is not None and item.get("team_id") and item.get("team_id") not in scope:
                    continue
                reached = [
                    p.get("id") for p in self._resource_players_unlocked(item, scope)
                    if self._resource_reaches_player(item, p)
                ]
                seen = set(item.get("seen_by") or [])
                paperwork.append({
                    "id": item.get("id"),
                    "title": item.get("title", ""),
                    "category": item.get("category"),
                    "team_id": item.get("team_id") or "",
                    "shared_at": item.get("shared_at", ""),
                    "reached": reached,
                    "seen": [pid for pid in reached if pid in seen],
                })
            in_scope = {p["id"] for p in players}
            sent = recipients_total = reads_total = 0
            waiting = []
            for message in self.data["messages"]:
                if message.get("audience") not in ("team", "player", "players"):
                    continue
                recipients = [r for r in self._message_recipients_unlocked(message) if r in in_scope]
                if not recipients:
                    continue
                stamp = _parse_timestamp(message.get("created_at"))
                if stamp and stamp > cutoff:
                    sent += 1
                    recipients_total += len(recipients)
                    reads_total += sum(1 for r in recipients if r in (message.get("reads") or []))
                last_by_player: dict[str, dict] = {}
                for reply in message.get("replies") or []:
                    if reply.get("player_id") in in_scope:
                        last_by_player[reply.get("player_id")] = reply
                for pid, reply in last_by_player.items():
                    if reply.get("by_role") in ("parent", "player"):
                        waiting.append({
                            "message_id": message.get("id"),
                            "player_id": pid,
                            "by_name": reply.get("by_name", ""),
                            "body": str(reply.get("body") or "")[:160],
                            "created_at": reply.get("created_at", ""),
                        })
            waiting.sort(key=lambda w: w["created_at"])
            skills = [{"id": s.get("id"), "name": s.get("name", "")} for s in self.data["skills"]]
            trends = self._report_trends_unlocked(teams, ratings_by, days, now)
            seasons = self._report_seasons_unlocked(teams, ratings_by, now)
        tryouts = self._tryout_analysis(scope)
        return {
            "generated_at": now.isoformat(),
            "trends": trends,
            "seasons": seasons,
            "days": days,
            "start": start,
            "stale_days": REPORT_STALE_DAYS,
            "skills": skills,
            "teams": team_views,
            "players": players,
            "fundraisers": fundraisers,
            "paperwork": paperwork,
            "messages": {"sent": sent, "recipients": recipients_total, "reads": reads_total, "waiting": waiting},
            "tryouts": tryouts,
            "family_view": family_view,
        }

    def player_report(self, player_id: str, days: int, now: datetime | None = None) -> dict:
        """One player's progress report, written for their family."""
        now = now or datetime.now(timezone.utc)
        cutoff = now - timedelta(days=days)
        today = now.date().isoformat()
        with self.lock:
            record = self._player_unlocked(player_id)
            team = next((t for t in self.data["teams"] if t.get("id") == record.get("team_id")), {})
            ratings = self._visible_ratings_unlocked(
                record, [r for r in self.data["ratings"] if r.get("player_id") == player_id]
            )
            snap = rating_snapshot(ratings, cutoff)
            hidden = set(record.get("hidden_skill_ids") or [])
            skills = []
            for skill in self.data["skills"]:
                sid = skill.get("id")
                if sid in hidden:
                    continue
                current = snap["now"].get(sid)
                before = snap["then"].get(sid)
                change = None if current is None or before is None else _round_score(current - before)
                skills.append({"id": sid, "name": skill.get("name", ""), "now": current, "then": before, "change": change})
            rated = [s for s in skills if s["now"] is not None]
            by_score = sorted(rated, key=lambda s: (-s["now"], s["name"]))
            strengths = [s["name"] for s in by_score[:3] if s["now"] >= 3]
            focus = [s["name"] for s in sorted(rated, key=lambda s: (s["now"], s["name"]))[:3] if s["name"] not in strengths]
            counts = normalize_stat_counts(record.get("stats"))
            computed = compute_game_stats(counts)
            records = {}
            for item in record.get("records") or []:
                stamp = _parse_timestamp(item.get("created_at")) if isinstance(item, dict) else None
                if stamp and stamp > cutoff and item.get("delta") is not None and item.get("metric") not in records:
                    records[item.get("metric")] = item.get("delta")
            metrics = []
            custom_values = record.get("custom_values") or {}
            for key in self._metric_keys_unlocked():
                meta = self._metric_meta_unlocked(key)
                value = record.get(key) if key in PR_METRICS else custom_values.get(key)
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    entries = sorted((h for h in self._metric_history_unlocked(record) if h.get("metric") == key), key=self._measure_sort)
                    start_day = cutoff.date().isoformat()
                    inside = [e for e in entries if e["date"] >= start_day]
                    before = [e for e in entries if e["date"] < start_day]
                    trend = ([before[-1]] if before else []) + inside
                    first = trend[0]["value"] if len(trend) > 1 else None
                    metrics.append({
                        "key": key, "label": meta["label"], "unit": meta["unit"], "value": value, "pr_delta": records.get(key),
                        "higher_better": meta["higher_better"],
                        "trend": [[e["date"], e["value"]] for e in trend],
                        "change": None if first is None else round(value - first, 2),
                    })
            upcoming = sorted(
                (
                    e for e in self.data["events"]
                    if e.get("team_id") == record.get("team_id") and not e.get("cancelled") and str(e.get("date") or "") >= today
                ),
                key=lambda e: (e.get("date", ""), e.get("start_time", "")),
            )[:3]
            notes = []
            for note in sorted(
                (n for n in self.data["notes"] if n.get("player_id") == player_id),
                key=lambda n: n.get("created_at", ""), reverse=True,
            ):
                stamp = _parse_timestamp(note.get("created_at"))
                if stamp and stamp > cutoff:
                    notes.append({"text": note.get("text", ""), "created_at": note.get("created_at", "")})
                if len(notes) >= 3:
                    break
            drills = [
                {"name": d.get("name", ""), "frequency": d.get("frequency", ""), "link": d.get("link", "")}
                for d in record.get("drills") or [] if isinstance(d, dict)
            ]
            attendance = self._player_attendance_unlocked(record, cutoff.date().isoformat(), today)
            saved = self._report_summary_unlocked(player_id, days)
            coaches = sorted(
                (
                    str(m.get("name") or "").strip() for m in self.data.get("staff") or []
                    if str(m.get("role") or "").strip().lower() in ("head coach", "co-head coach") and str(m.get("name") or "").strip()
                    and (not m.get("team_ids") or record.get("team_id") in m.get("team_ids"))
                ),
                key=lambda name: (name.split()[-1].casefold(), name.casefold()),
            )
        report = {
            "generated_at": now.isoformat(),
            "days": days,
            "period_label": "this year" if days == 365 else f"last {days} days",
            "player": {
                "id": record.get("id"),
                "name": record.get("name", ""),
                "number": record.get("number"),
                "photo_version": (record.get("photo") or {}).get("version", ""),
                "position": record.get("position", ""),
                "secondary_position": record.get("secondary_position", ""),
                "team_name": team.get("name", ""),
                "sport": team.get("sport", DEFAULT_SPORT),
            },
            "coach": ", ".join(coaches),
            "season": " ".join(str(team.get(k) or "").strip() for k in ("season", "year") if str(team.get(k) or "").strip()),
            "overall": {"now": snap["avg"], "then": snap["avg_then"], "change": snap["change"], "last_rated": snap["last_rated"]},
            "skills": skills,
            "strengths": strengths,
            "focus": focus,
            "stats": {
                "counts": {k: counts.get(k, 0) for k in REPORT_COUNT_KEYS},
                "rates": {k: computed.get(k) for k in REPORT_RATE_KEYS},
            },
            "metrics": metrics,
            "attendance": attendance,
            "upcoming": [
                {k: e.get(k) for k in ("title", "type", "date", "start_time", "all_day", "location")} for e in upcoming
            ],
            "drills": drills,
            "notes": notes,
            "goals": self._report_goals_unlocked(record),
        }
        report["summary"] = report_summary(report)
        if saved and saved.get("text"):
            report["ai_summary"] = self._report_summary_view(saved)
        return report

    # -- AI report summaries ---------------------------------------------------
    def _report_summary_unlocked(self, player_id: str, days: int) -> dict | None:
        return next(
            (s for s in self.data["report_summaries"] if s.get("player_id") == player_id and s.get("days") == days),
            None,
        )

    def _report_summary_view(self, saved: dict) -> dict:
        provider = saved.get("provider") or ""
        return {
            "text": saved.get("text", ""),
            "provider": provider,
            "provider_label": (AI_PROVIDERS.get(provider) or {}).get("label", "").split(" (")[0],
            "edited": bool(saved.get("edited")),
            "updated_at": saved.get("updated_at", ""),
        }

    def _report_player_check(self, player_id: str, scope: set | None) -> None:
        with self.lock:
            record = self._player_unlocked(player_id)
            if scope is not None and record.get("team_id") not in scope:
                raise KeyError("Player not found")

    def _ai_provider_settings_unlocked(self, provider: str) -> dict:
        ai = self.data["ai"]
        keys = ai.get("keys") if isinstance(ai.get("keys"), dict) else {}
        models = ai.get("models") if isinstance(ai.get("models"), dict) else {}
        return {"key": keys.get(provider, ""), "model": models.get(provider, ""), "url": ai.get("ollama_url") or AI_OLLAMA_URL}

    def _ai_ready_unlocked(self, provider: str) -> bool:
        meta = AI_PROVIDERS[provider]
        if meta["kind"] == "chat":
            return True
        if provider == "ollama":
            return bool(self.data["ai"].get("ollama_enabled"))
        return bool(self._ai_provider_settings_unlocked(provider)["key"])

    def ai_settings(self) -> dict:
        with self.lock:
            ai = self.data["ai"]
            providers = []
            for pid, meta in AI_PROVIDERS.items():
                settings = self._ai_provider_settings_unlocked(pid)
                providers.append({
                    "id": pid,
                    "label": meta["label"],
                    "kind": meta["kind"],
                    "group": meta["group"],
                    "url": meta.get("url", ""),
                    "needs_key": bool(meta.get("key")),
                    "has_key": bool(settings["key"]),
                    "model": settings["model"],
                    "default_model": meta.get("model", ""),
                    "ready": self._ai_ready_unlocked(pid),
                })
            default = ai.get("default") if ai.get("default") in AI_PROVIDERS else AI_DEFAULT_PROVIDER
            return {
                "providers": providers,
                "default": default,
                "ollama_url": ai.get("ollama_url") or "",
                "ollama_enabled": bool(ai.get("ollama_enabled")),
            }

    def update_ai_settings(self, payload: object) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the AI settings in the request body")
        with self.lock:
            ai = dict(self.data["ai"])
            keys = dict(ai.get("keys") or {})
            models = dict(ai.get("models") or {})
            if "default" in payload:
                if payload["default"] not in AI_PROVIDERS:
                    raise ValueError("Pick an AI service")
                ai["default"] = payload["default"]
            for pid, item in (payload.get("providers") or {}).items():
                if pid not in AI_PROVIDERS or AI_PROVIDERS[pid]["kind"] != "api" or not isinstance(item, dict):
                    raise ValueError("Pick an AI service")
                if item.get("clear_key"):
                    keys.pop(pid, None)
                key = str(item.get("key") or "").strip()
                if key:
                    if len(key) > MAX_AI_KEY_LEN or any(ch.isspace() for ch in key):
                        raise ValueError(f"That {AI_PROVIDERS[pid]['label'].split(' (')[0]} key doesn't look right")
                    keys[pid] = key
                if "model" in item:
                    model = str(item.get("model") or "").strip()
                    if model and not AI_MODEL_RE.fullmatch(model):
                        raise ValueError("Model names use letters, numbers, dots, dashes and colons")
                    if model:
                        models[pid] = model
                    else:
                        models.pop(pid, None)
            if "ollama_url" in payload:
                url = str(payload.get("ollama_url") or "").strip().rstrip("/")
                if url and not re.fullmatch(r"https?://[A-Za-z0-9.\-\[\]:]+(?:/[\w./-]*)?", url):
                    raise ValueError("The Ollama address should look like http://127.0.0.1:11434")
                ai["ollama_url"] = url
            if "ollama_enabled" in payload:
                ai["ollama_enabled"] = bool(payload.get("ollama_enabled"))
            ai["keys"], ai["models"] = keys, models
            self.data["ai"] = ai
            self._save()
        return self.ai_settings()

    def report_summary_prompt(self, player_id: str, payload: object, scope: set | None) -> dict:
        days = parse_report_days((payload or {}).get("days") if isinstance(payload, dict) else None)
        self._report_player_check(player_id, scope)
        report = self.player_report(player_id, days)
        return {"prompt": ai_chat_prompt(report)}

    def save_report_summary(self, player_id: str, payload: object, scope: set | None, by: str = "",
                            provider: str = "", generated: bool = False) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the summary in the request body")
        days = parse_report_days(payload.get("days"))
        provider = provider or str(payload.get("provider") or "")
        if provider and provider not in AI_PROVIDERS:
            raise ValueError("Pick an AI service")
        text = clean_ai_text(payload.get("text"))
        self._report_player_check(player_id, scope)
        with self.lock:
            saved = self._report_summary_unlocked(player_id, days)
            if not text:
                if saved:
                    self.data["report_summaries"].remove(saved)
                    self._save()
                return {"ai_summary": None}
            if not saved:
                if len(self.data["report_summaries"]) >= MAX_REPORT_SUMMARIES:
                    self.data["report_summaries"].sort(key=lambda s: s.get("updated_at", ""))
                    self.data["report_summaries"].pop(0)
                saved = {"player_id": player_id, "days": days}
                self.data["report_summaries"].append(saved)
            fresh = generated or bool(provider)
            if not fresh and saved.get("text") == text:
                return {"ai_summary": self._report_summary_view(saved)}
            saved.update({
                "text": text,
                "provider": provider or saved.get("provider", ""),
                "edited": not fresh,
                "updated_at": utc_now(),
                "updated_by": by,
            })
            self._save()
            return {"ai_summary": self._report_summary_view(saved)}

    def generate_report_summary(self, player_id: str, payload: object, scope: set | None, by: str = "") -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the report period in the request body")
        days = parse_report_days(payload.get("days"))
        provider = payload.get("provider")
        if provider not in AI_PROVIDERS or AI_PROVIDERS[provider]["kind"] != "api":
            raise ValueError("Pick an AI service the app can call directly")
        self._report_player_check(player_id, scope)
        with self.lock:
            if not self._ai_ready_unlocked(provider):
                raise ValueError(f"Set up {AI_PROVIDERS[provider]['label'].split(' (')[0]} in AI settings first")
            settings = self._ai_provider_settings_unlocked(provider)
        report = self.player_report(player_id, days)
        try:
            text = self.ai_writer.write(provider, settings, ai_report_system(report), ai_report_facts(report))
        except ValueError as exc:
            raise ValueError(f"{AI_PROVIDERS[provider]['label'].split(' (')[0]} couldn't write it: {exc}") from exc
        return self.save_report_summary(player_id, {"days": days, "text": text}, scope, by, provider, generated=True)

    def send_progress_reports(self, payload: dict, scope: set | None, by: str) -> dict:
        """Send each chosen player's family their progress report as a message."""
        days = parse_report_days(payload.get("days"))
        ids = payload.get("player_ids")
        if not isinstance(ids, list) or not ids:
            raise ValueError("Choose at least one player")
        if len(ids) > MAX_REPORT_SENDS:
            raise ValueError(f"Send at most {MAX_REPORT_SENDS} reports at a time")
        note = " ".join(str(payload.get("note") or "").split())[:MAX_REPORT_NOTE_LEN]
        notify = bool(payload.get("notify_family"))
        summary = payload.get("summary") is True
        design = payload.get("design") if payload.get("design") in REPORT_DESIGNS else ""
        with self.lock:
            by_id = {p.get("id"): p for p in self.data["players"]}
            for pid in ids:
                player = by_id.get(pid) if isinstance(pid, str) else None
                if not player:
                    raise ValueError("Choose a valid player")
                if scope is not None and player.get("team_id") not in scope:
                    raise PermissionError("Pick players on your own teams")
        sent = []
        emails = texts = 0
        for pid in dict.fromkeys(ids):
            report = self.player_report(pid, days)
            message = self.add_message(
                {"audience": "player", "recipient_id": pid, "body": report_text(report, note, summary),
                 "notify_family": notify, "kind": "report", "report_days": days, "report_summary": summary,
                 "report_design": design},
                scope, by,
            )
            delivery = message.get("delivery") or {}
            emails += delivery.get("email", 0)
            texts += delivery.get("text", 0)
            sent.append(message["id"])
        return {"sent": len(sent), "email": emails, "text": texts}

    # -- saved reports -------------------------------------------------------
    def _team_ids_in_scope_unlocked(self, value: object, scope: set | None) -> list[str]:
        if value in (None, ""):
            return []
        if not isinstance(value, list) or not all(isinstance(t, str) for t in value):
            raise ValueError("Teams must be a list")
        known = {t.get("id") for t in self.data["teams"]}
        ids = list(dict.fromkeys(value))
        if any(t not in known for t in ids):
            raise ValueError("Choose teams from the list")
        if scope is not None and any(t not in scope for t in ids):
            raise PermissionError("Pick your own teams")
        return ids

    @staticmethod
    def _parse_report_sort(value: object) -> dict:
        if value in (None, ""):
            return {}
        if not isinstance(value, dict) or len(value) > 20:
            raise ValueError("Send the sort order as section → column")
        out = {}
        for section, choice in value.items():
            if not isinstance(section, str) or not isinstance(choice, dict):
                raise ValueError("Send the sort order as section → column")
            key, direction = choice.get("key"), choice.get("dir")
            if not isinstance(key, str) or not re.fullmatch(r"[a-z0-9_]{1,40}", key) or direction not in (1, -1):
                raise ValueError("Send the sort order as section → column")
            out[section[:40]] = {"key": key, "dir": direction}
        return out

    def _saved_report_view_unlocked(self, saved: dict, scope: set | None) -> dict:
        known = {t.get("id") for t in self.data["teams"]}
        teams = [t for t in saved.get("team_ids") or [] if t in known and (scope is None or t in scope)]
        return {k: saved.get(k) for k in ("id", "name", "report", "days", "sort", "created_by", "created_at", "updated_at")} | {"team_ids": teams}

    def saved_reports(self, scope: set | None) -> list[dict]:
        with self.lock:
            items = [r for r in self.data["saved_reports"] if isinstance(r, dict)]
            if scope is not None:
                items = [r for r in items if not r.get("team_ids") or any(t in scope for t in r["team_ids"])]
            views = [self._saved_report_view_unlocked(r, scope) for r in items]
        return sorted(views, key=lambda r: str(r.get("name") or "").casefold())

    def _parse_saved_report_unlocked(self, payload: object, scope: set | None) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the report details in the request body")
        name = " ".join(str(payload.get("name") or "").split())[:MAX_SAVED_REPORT_NAME]
        if not name:
            raise ValueError("Give the saved report a name")
        report = payload.get("report")
        if report not in REPORT_IDS:
            raise ValueError("Choose a report")
        return {
            "name": name,
            "report": report,
            "days": parse_report_days(payload.get("days")),
            "team_ids": self._team_ids_in_scope_unlocked(payload.get("team_ids"), scope),
            "sort": self._parse_report_sort(payload.get("sort")),
        }

    def add_saved_report(self, payload: object, scope: set | None, by: str) -> dict:
        with self.lock:
            fields = self._parse_saved_report_unlocked(payload, scope)
            if len(self.data["saved_reports"]) >= MAX_SAVED_REPORTS:
                raise ValueError(f"You can save at most {MAX_SAVED_REPORTS} reports; delete some first")
            folded = fields["name"].casefold()
            if any(str(r.get("name") or "").casefold() == folded for r in self.data["saved_reports"]):
                raise ValueError("A saved report already has that name")
            saved = {"id": new_id("srep"), **fields, "created_by": by, "created_at": utc_now(), "updated_at": utc_now()}
            self.data["saved_reports"].append(saved)
            self._save()
            return self._saved_report_view_unlocked(saved, scope)

    def _saved_report_unlocked(self, saved_id: str, scope: set | None) -> dict:
        for saved in self.data["saved_reports"]:
            if saved.get("id") == saved_id:
                if scope is not None and saved.get("team_ids") and not any(t in scope for t in saved["team_ids"]):
                    break
                return saved
        raise KeyError("Saved report not found")

    def update_saved_report(self, saved_id: str, payload: object, scope: set | None) -> dict:
        with self.lock:
            saved = self._saved_report_unlocked(saved_id, scope)
            fields = self._parse_saved_report_unlocked({**saved, **(payload if isinstance(payload, dict) else {})}, scope)
            folded = fields["name"].casefold()
            if any(r is not saved and str(r.get("name") or "").casefold() == folded for r in self.data["saved_reports"]):
                raise ValueError("A saved report already has that name")
            saved.update(fields, updated_at=utc_now())
            self._save()
            return self._saved_report_view_unlocked(saved, scope)

    def delete_saved_report(self, saved_id: str, scope: set | None) -> None:
        with self.lock:
            saved = self._saved_report_unlocked(saved_id, scope)
            self.data["saved_reports"] = [r for r in self.data["saved_reports"] if r is not saved]
            self._save()

    # -- scheduled progress reports ------------------------------------------
    def _schedule_view_unlocked(self, item: dict) -> dict:
        names = {t.get("id"): t.get("name", "") for t in self.data["teams"]}
        view = {k: item.get(k) for k in (
            "id", "name", "team_ids", "days", "frequency", "weekday", "day", "time", "note", "summary", "design",
            "notify_family", "enabled", "created_by", "created_at", "next_run", "last_run",
        )}
        view["team_ids"] = [t for t in item.get("team_ids") or [] if t in names]
        view["team_names"] = [names[t] for t in view["team_ids"]]
        view["players"] = len(self._schedule_players_unlocked(item))
        view["runs"] = list(item.get("runs") or [])[:REPORT_SCHEDULE_RUNS]
        return view

    def _schedule_players_unlocked(self, item: dict) -> list[str]:
        active = {t.get("id") for t in self.data["teams"] if not t.get("archived")}
        chosen = set(item.get("team_ids") or []) & active if item.get("team_ids") else active
        return [p.get("id") for p in self.data["players"] if p.get("team_id") in chosen]

    def _schedule_visible(self, item: dict, scope: set | None) -> bool:
        return scope is None or bool(item.get("team_ids")) and all(t in scope for t in item["team_ids"])

    def report_schedules(self, scope: set | None) -> list[dict]:
        with self.lock:
            return [self._schedule_view_unlocked(i) for i in self.data["report_schedules"] if isinstance(i, dict) and self._schedule_visible(i, scope)]

    def _parse_schedule_unlocked(self, payload: object, scope: set | None) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the schedule in the request body")
        name = " ".join(str(payload.get("name") or "").split())[:MAX_SAVED_REPORT_NAME] or "Progress reports"
        teams = self._team_ids_in_scope_unlocked(payload.get("team_ids"), scope)
        if scope is not None and not teams:
            raise ValueError("Pick at least one team")
        frequency = payload.get("frequency")
        if frequency not in REPORT_SCHEDULE_FREQUENCIES:
            raise ValueError("Choose weekly or monthly")
        at = str(payload.get("time") or "17:00")
        if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", at):
            raise ValueError("Enter the time as hours and minutes, e.g. 17:00")
        try:
            weekday = int(payload.get("weekday", 6))
            day = int(payload.get("day", 1))
        except (TypeError, ValueError) as exc:
            raise ValueError("Choose a day of the week, or a day of the month from 1 to 28") from exc
        if not 0 <= weekday <= 6 or not 1 <= day <= 28:
            raise ValueError("Choose a day of the week, or a day of the month from 1 to 28")
        note = " ".join(str(payload.get("note") or "").split())[:MAX_REPORT_NOTE_LEN]
        design = payload.get("design") if payload.get("design") in REPORT_DESIGNS else "classic"
        return {
            "name": name, "team_ids": teams, "days": parse_report_days(payload.get("days")), "frequency": frequency,
            "weekday": weekday, "day": day, "time": at, "note": note, "summary": payload.get("summary") is True,
            "design": design, "notify_family": payload.get("notify_family") is True,
            "enabled": payload.get("enabled", True) is not False,
        }

    @staticmethod
    def _schedule_next_run(item: dict) -> str:
        if not item.get("enabled", True):
            return ""
        upcoming = site_backup.next_run(item, datetime.now())
        return upcoming.astimezone().isoformat() if upcoming else ""

    def add_report_schedule(self, payload: object, scope: set | None, by: str) -> dict:
        with self.lock:
            fields = self._parse_schedule_unlocked(payload, scope)
            if len(self.data["report_schedules"]) >= MAX_REPORT_SCHEDULES:
                raise ValueError(f"You can have at most {MAX_REPORT_SCHEDULES} schedules")
            item = {"id": new_id("rsch"), **fields, "created_by": by, "created_at": utc_now(), "runs": []}
            item["next_run"] = self._schedule_next_run(item)
            self.data["report_schedules"].append(item)
            self._save()
            return self._schedule_view_unlocked(item)

    def _report_schedule_unlocked(self, schedule_id: str, scope: set | None) -> dict:
        for item in self.data["report_schedules"]:
            if item.get("id") == schedule_id and self._schedule_visible(item, scope):
                return item
        raise KeyError("Schedule not found")

    def update_report_schedule(self, schedule_id: str, payload: object, scope: set | None) -> dict:
        with self.lock:
            item = self._report_schedule_unlocked(schedule_id, scope)
            merged = {**item, **(payload if isinstance(payload, dict) else {})}
            item.update(self._parse_schedule_unlocked(merged, scope))
            item["next_run"] = self._schedule_next_run(item)
            self._save()
            return self._schedule_view_unlocked(item)

    def delete_report_schedule(self, schedule_id: str, scope: set | None) -> None:
        with self.lock:
            item = self._report_schedule_unlocked(schedule_id, scope)
            self.data["report_schedules"] = [i for i in self.data["report_schedules"] if i is not item]
            self._save()

    def run_report_schedule(self, schedule_id: str, scope: set | None = None, kind: str = "manual") -> dict:
        """Send the schedule's progress reports now, to every player on its teams."""
        with self.lock:
            item = self._report_schedule_unlocked(schedule_id, scope)
            ids = self._schedule_players_unlocked(item)
            settings = dict(item)
        entry = {"at": utc_now(), "kind": kind, "players": len(ids)}
        try:
            if not ids:
                raise ValueError("There are no players on this schedule's teams")
            totals = {"sent": 0, "email": 0, "text": 0}
            for start in range(0, len(ids), MAX_REPORT_SENDS):
                result = self.send_progress_reports(
                    {"player_ids": ids[start:start + MAX_REPORT_SENDS], "days": settings["days"], "note": settings.get("note", ""),
                     "notify_family": settings.get("notify_family"), "summary": settings.get("summary"), "design": settings.get("design")},
                    None, settings.get("created_by") or "Coach",
                )
                for key in totals:
                    totals[key] += result.get(key, 0)
            entry.update(ok=True, **totals)
        except (ValueError, KeyError, OSError) as exc:
            entry.update(ok=False, error=str(exc)[:300])
            self.support.error("Reports", f"Scheduled progress reports \u201c{settings.get('name')}\u201d didn't send: {exc}")
        with self.lock:
            for live in self.data["report_schedules"]:
                if live.get("id") == schedule_id:
                    live["last_run"] = entry["at"]
                    live["runs"] = [entry, *list(live.get("runs") or [])][:REPORT_SCHEDULE_RUNS]
                    if kind == "scheduled":
                        live["next_run"] = self._schedule_next_run(live)
                    self._save()
                    return {**entry, "schedule": self._schedule_view_unlocked(live)}
        return entry

    def run_due_report_schedules(self, now: datetime | None = None) -> list[dict]:
        now = now or datetime.now(timezone.utc)
        if not self.report_lock.acquire(blocking=False):
            return []
        try:
            with self.lock:
                due = []
                for item in self.data["report_schedules"]:
                    stamp = _parse_timestamp(item.get("next_run")) if item.get("enabled", True) else None
                    if stamp and stamp <= now:
                        due.append(item.get("id"))
            return [self.run_report_schedule(i, None, "scheduled") for i in due]
        finally:
            self.report_lock.release()

    # -- trends and seasons --------------------------------------------------
    def _report_trends_unlocked(self, teams: list[dict], ratings_by: dict, days: int, now: datetime) -> dict:
        step = REPORT_TREND_STEPS.get(days, 7)
        count = max(1, -(-days // step))
        ends = [now - timedelta(days=step * i) for i in range(count - 1, -1, -1)]
        notes = [(n.get("player_id"), _parse_timestamp(n.get("created_at"))) for n in self.data["notes"]]
        out = []
        for team in teams:
            roster = [p for p in self.data["players"] if p.get("team_id") == team.get("id")]
            ids = {p.get("id") for p in roster}
            visible = {p.get("id"): self._visible_ratings_unlocked(p, ratings_by.get(p.get("id"), [])) for p in roster}
            events = [e for e in self.data["events"] if e.get("team_id") == team.get("id") and not e.get("cancelled")]
            points = []
            for end in ends:
                start = end - timedelta(days=step)
                avgs, rated, logged = [], 0, 0
                for pid, ratings in visible.items():
                    snap = rating_snapshot([r for r in ratings if (_parse_timestamp(r.get("created_at")) or end) <= end], end)
                    if snap["avg"] is not None:
                        avgs.append(snap["avg"])
                    inside = sum(1 for r in ratings if start < (_parse_timestamp(r.get("created_at")) or start) <= end)
                    logged += inside
                    rated += inside > 0
                yes = slots = 0
                first, last = start.date().isoformat(), end.date().isoformat()
                played = [e for e in events if first < str(e.get("date") or "") <= last]
                for e in played:
                    rsvps = e.get("rsvps") or {}
                    slots += len(ids)
                    yes += sum(1 for pid in ids if rsvps.get(pid) == "yes")
                points.append({
                    "end": end.date().isoformat(),
                    "avg": _round_score(sum(avgs) / len(avgs)) if avgs else None,
                    "attendance": round(yes / slots, 3) if slots else None,
                    "events": len(played),
                    "ratings": logged,
                    "rated": rated,
                    "notes": sum(1 for pid, stamp in notes if pid in ids and stamp and start < stamp <= end),
                })
            out.append({"team_id": team.get("id"), "points": points})
        return {"step": step, "teams": out}

    def _season_metrics_unlocked(self, team: dict, player_ids: list[str], ratings_by: dict, start: datetime | None,
                                 end: datetime, stats: dict) -> dict:
        players = [p for p in self.data["players"] if p.get("id") in set(player_ids)]
        avgs, logged = [], 0
        for p in players:
            ratings = self._visible_ratings_unlocked(p, ratings_by.get(p.get("id"), []))
            upto = [r for r in ratings if (_parse_timestamp(r.get("created_at")) or end) <= end]
            snap = rating_snapshot(upto, end)
            if snap["avg"] is not None:
                avgs.append(snap["avg"])
            logged += sum(1 for r in upto if start is None or (_parse_timestamp(r.get("created_at")) or end) > start)
        notes = sum(
            1 for n in self.data["notes"]
            if n.get("player_id") in set(player_ids)
            and (stamp := _parse_timestamp(n.get("created_at"))) and stamp <= end and (start is None or stamp > start)
        )
        last = end.date().isoformat()
        events = [e for e in self.data["events"] if e.get("team_id") == team.get("id") and not e.get("cancelled") and str(e.get("date") or "") <= last]
        by_type: dict[str, int] = {}
        yes = slots = 0
        for e in events:
            by_type[e.get("type", "")] = by_type.get(e.get("type", ""), 0) + 1
            rsvps = e.get("rsvps") or {}
            slots += len(player_ids)
            yes += sum(1 for pid in player_ids if rsvps.get(pid) == "yes")
        raised = sum(
            float(f.get("raised") or 0) for f in self.data["store"]
            if f.get("kind") == "fundraiser" and team.get("id") in self._store_team_ids(f)
        )
        computed = compute_game_stats(stats)
        return {
            "players": len(player_ids),
            "avg": _round_score(sum(avgs) / len(avgs)) if avgs else None,
            "ratings": logged,
            "notes": notes,
            "events": len(events),
            "events_by_type": by_type,
            "attendance": round(yes / slots, 3) if slots else None,
            "raised": raised,
            "stats": {**{k: stats.get(k, 0) for k in REPORT_COUNT_KEYS}, **{k: computed.get(k) for k in REPORT_RATE_KEYS}},
        }

    def _report_seasons_unlocked(self, teams: list[dict], ratings_by: dict, now: datetime) -> list[dict]:
        by_id = {t.get("id"): t for t in self.data["teams"]}
        out = []
        for team in teams:
            if team.get("archived"):
                continue
            prev = by_id.get(team.get("promoted_from"))
            if not prev:
                continue
            switched = _parse_timestamp(prev.get("promoted_at")) or _parse_timestamp(team.get("created_at")) or now
            prev_start = _parse_timestamp(prev.get("created_at"))
            prev_ids = [r.get("player_id") for r in prev.get("roster_snapshot") or [] if r.get("player_id")]
            cur_ids = [p.get("id") for p in self.data["players"] if p.get("team_id") == team.get("id")]
            prev_stats = empty_stat_counts()
            for p in self.data["players"]:
                for h in p.get("stats_history") or []:
                    if h.get("team_id") == prev.get("id"):
                        for k, v in normalize_stat_counts(h.get("stats")).items():
                            prev_stats[k] = prev_stats.get(k, 0) + v
            cur_stats = empty_stat_counts()
            for p in self.data["players"]:
                if p.get("team_id") == team.get("id"):
                    for k, v in normalize_stat_counts(p.get("stats")).items():
                        cur_stats[k] = cur_stats.get(k, 0) + v
            returning = []
            snapshot_names = {r.get("player_id"): r.get("name", "") for r in prev.get("roster_snapshot") or []}
            for pid in cur_ids:
                if pid not in snapshot_names:
                    continue
                player = next((p for p in self.data["players"] if p.get("id") == pid), {})
                ratings = self._visible_ratings_unlocked(player, ratings_by.get(pid, []))
                then = rating_snapshot([r for r in ratings if (_parse_timestamp(r.get("created_at")) or now) <= switched], switched)["avg"]
                current = rating_snapshot(ratings, now)["avg"]
                returning.append({
                    "id": pid, "name": player.get("name") or snapshot_names[pid], "number": player.get("number"),
                    "then": then, "now": current,
                    "change": _round_score(current - then) if current is not None and then is not None else None,
                })
            returning.sort(key=lambda r: str(r["name"]).casefold())
            out.append({
                "team_id": team.get("id"),
                "team_label": self._team_label_unlocked(team),
                "prev_team_id": prev.get("id"),
                "prev_label": self._team_label_unlocked(prev),
                "switched_at": switched.isoformat(),
                "current": self._season_metrics_unlocked(team, cur_ids, ratings_by, switched, now, cur_stats),
                "previous": self._season_metrics_unlocked(prev, prev_ids, ratings_by, prev_start, switched, prev_stats),
                "returning": returning,
                "new": sum(1 for pid in cur_ids if pid not in snapshot_names),
                "departed": [snapshot_names[pid] for pid in prev_ids if pid not in set(cur_ids)],
            })
        return out

    # -- schedule ------------------------------------------------------------
    def _event_view(self, event: dict, viewer_player_id: str | None) -> dict:
        view = {key: value for key, value in event.items() if key != "rsvps"}
        plan = next((p for p in self._plans_unlocked() if p.get("event_id") == event.get("id")), None)
        if plan and (viewer_player_id is None or plan.get("shared")):
            view["plan_id"] = plan["id"]
        rsvps = event.get("rsvps") if isinstance(event.get("rsvps"), dict) else {}
        if viewer_player_id is not None:
            view["my_rsvp"] = rsvps.get(viewer_player_id, "")
        else:
            roster = [
                p.get("id") for p in self.data["players"] if p.get("team_id") == event.get("team_id")
            ]
            view["rsvp"] = {
                "yes": sum(1 for pid in roster if rsvps.get(pid) == "yes"),
                "no": sum(1 for pid in roster if rsvps.get(pid) == "no"),
                "roster": len(roster),
            }
        return view

    def list_events(
        self,
        scope: set | None,
        start: str | None = None,
        end: str | None = None,
        viewer_player_id: str | None = None,
    ) -> list[dict]:
        if start:
            start = parse_event_date(start, "From")
        if end:
            end = parse_event_date(end, "To")
        with self.lock:
            events = [
                self._event_view(event, viewer_player_id)
                for event in self.data["events"]
                if (scope is None or event.get("team_id") in scope)
                and (not end or event.get("date", "") <= end)
                and (not start or event.get("end_date", event.get("date", "")) >= start)
            ]
        events.sort(key=lambda e: (e.get("date", ""), e.get("all_day") is False, e.get("start_time", "")))
        return events

    def add_event(self, payload: object, scope: set | None) -> dict:
        fields = parse_event(payload)
        with self.lock:
            team_id = self._team_id_for_unlocked(payload.get("team_id"))
            if scope is not None and team_id not in scope:
                raise PermissionError("You can only schedule events for your teams")
            if len(self.data["events"]) >= MAX_EVENTS:
                raise ValueError("The schedule is full; delete old events first")
            event = {"id": new_id("event"), "team_id": team_id, **fields, "rsvps": {}, "created_at": utc_now()}
            self.data["events"].append(event)
            self._save()
            return self._event_view(event, None)

    def _event_unlocked(self, event_id: str) -> dict:
        for event in self.data["events"]:
            if event.get("id") == event_id:
                return event
        raise KeyError("Event not found")

    def update_event(self, event_id: str, payload: object, scope: set | None) -> dict:
        fields = parse_event(payload)
        with self.lock:
            event = self._event_unlocked(event_id)
            if scope is not None and event.get("team_id") not in scope:
                raise KeyError("Event not found")
            if event.get("source") == CALENDAR_SOURCE:
                raise ValueError("This game comes from GameChanger. Change it in GameChanger and it will update here.")
            if "team_id" in payload:
                team_id = self._team_id_for_unlocked(payload.get("team_id"))
                if scope is not None and team_id not in scope:
                    raise PermissionError("You can only schedule events for your teams")
                if team_id != event.get("team_id"):
                    event["rsvps"] = {}
                event["team_id"] = team_id
            event.update(fields)
            self._save()
            return self._event_view(event, None)

    def delete_event(self, event_id: str, scope: set | None) -> None:
        with self.lock:
            event = self._event_unlocked(event_id)
            if scope is not None and event.get("team_id") not in scope:
                raise KeyError("Event not found")
            self.data["events"] = [e for e in self.data["events"] if e.get("id") != event_id]
            self.data["practice_plans"] = [p for p in self._plans_unlocked() if p.get("event_id") != event_id]
            self._save()

    # -- GameChanger schedule sync ------------------------------------------
    # Each GameChanger calendar link is its own entry assigned to a team (or
    # age group), so an organization can sync many, and a team can have more
    # than one (say its league games and a tournament calendar).
    def _calendars_unlocked(self) -> list[dict]:
        feeds = self.data.get("calendars")
        if not isinstance(feeds, list):
            feeds = self.data["calendars"] = []
        return feeds

    def _calendar_unlocked(self, calendar_id: str) -> dict:
        for feed in self._calendars_unlocked():
            if feed.get("id") == calendar_id:
                return feed
        raise KeyError("Calendar not found")

    def _migrate_calendars_unlocked(self) -> bool:
        """Teams used to hold one link each (gc_calendar_url); move it into
        the calendar list, keeping the games already synced attached."""
        changed = False
        feeds = self._calendars_unlocked()
        for team in self.data.get("teams") or []:
            if not any(key in team for key in ("gc_calendar_url", "gc_synced_at", "gc_sync_error")):
                continue
            changed = True
            url = team.pop("gc_calendar_url", "")
            synced = team.pop("gc_synced_at", "")
            error = team.pop("gc_sync_error", "")
            if not url:
                continue
            feed = {
                "id": new_id("cal"), "name": f"{team.get('name') or 'Team'} schedule", "url": url,
                "team_id": team.get("id"), "enabled": True, "created_at": utc_now(),
                "synced_at": synced or "", "sync_error": error or "",
            }
            feeds.append(feed)
            for event in self.data["events"]:
                if event.get("team_id") == team.get("id") and event.get("source") == CALENDAR_SOURCE and not event.get("calendar_id"):
                    event["calendar_id"] = feed["id"]
        return changed

    def _team_label_unlocked(self, team: dict | None) -> str:
        if not team:
            return "Unknown team"
        extra = [str(team.get("age_bracket") or "").strip().upper()] + [str(team.get(k) or "").strip() for k in ("season", "year")]
        extra = [x for x in extra if x]
        return f"{team.get('name') or 'Team'}" + (f" ({' · '.join(extra)})" if extra else "")

    def _team_public_unlocked(self, team: dict, player_count: int | None = None) -> dict:
        """A team as the API returns it, with a summary of its GameChanger
        calendars in the fields the Teams page and Schedule use."""
        feeds = [f for f in self._calendars_unlocked() if f.get("team_id") == team.get("id") and f.get("enabled", True)]
        view = {
            **dict(team),
            "gc_calendar_url": feeds[0].get("url", "") if feeds else "",
            "gc_synced_at": max((f.get("synced_at") or "" for f in feeds), default=""),
            "gc_sync_error": next((f["sync_error"] for f in feeds if f.get("sync_error")), ""),
            "gc_calendar_count": len(feeds),
        }
        if player_count is not None:
            view["player_count"] = player_count
        return view

    def _calendar_view_unlocked(self, feed: dict) -> dict:
        team = next((t for t in self.data["teams"] if t.get("id") == feed.get("team_id")), None)
        today = datetime.now().strftime("%Y-%m-%d")
        games = [e for e in self.data["events"] if e.get("calendar_id") == feed.get("id") and e.get("source") == CALENDAR_SOURCE]
        return {
            "id": feed.get("id"),
            "name": feed.get("name") or "",
            "url": feed.get("url") or "",
            "team_id": feed.get("team_id"),
            "team_name": (team or {}).get("name", ""),
            "team_label": self._team_label_unlocked(team),
            "team_archived": bool((team or {}).get("archived")),
            "enabled": feed.get("enabled", True) is not False,
            "created_at": feed.get("created_at", ""),
            "synced_at": feed.get("synced_at") or "",
            "sync_error": feed.get("sync_error") or "",
            "failed_at": feed.get("failed_at") or "",
            "last_result": feed.get("last_result") or None,
            "events": len(games),
            "upcoming": sum(1 for e in games if not e.get("cancelled") and (e.get("end_date") or e.get("date", "")) >= today),
        }

    def _calendar_settings_unlocked(self) -> dict:
        settings = self.data.get("calendar_sync")
        if not isinstance(settings, dict):
            settings = self.data["calendar_sync"] = {}
        return settings

    def _calendar_hours_unlocked(self) -> float:
        hours = self._calendar_settings_unlocked().get("hours")
        return float(hours) if isinstance(hours, (int, float)) else CALENDAR_SYNC_HOURS

    def calendars_view(self) -> dict:
        with self.lock:
            self._ensure_teams_unlocked()
            hours = self._calendar_hours_unlocked()
            last_run = self._calendar_settings_unlocked().get("last_run") or ""
            feeds = [self._calendar_view_unlocked(f) for f in self._calendars_unlocked()]
            teams = [
                {"id": t.get("id"), "name": t.get("name", ""), "label": self._team_label_unlocked(t), "archived": bool(t.get("archived"))}
                for t in self.data["teams"]
            ]
        next_run = ""
        if hours > 0 and any(f["enabled"] and not f["team_archived"] for f in feeds):
            try:
                base = datetime.fromisoformat(last_run) if last_run else datetime.now(timezone.utc)
                next_run = max(base + timedelta(hours=hours), datetime.now(timezone.utc)).replace(microsecond=0).isoformat()
            except ValueError:
                next_run = ""
        feeds.sort(key=lambda f: (f["team_archived"], f["team_label"].casefold(), f["name"].casefold()))
        return {
            "calendars": feeds,
            "teams": teams,
            "hours": hours,
            "hour_choices": list(CALENDAR_HOUR_CHOICES),
            "last_run": last_run,
            "next_run": next_run,
            "running": self.calendar_lock.locked(),
        }

    def _parse_calendar_feed_unlocked(self, payload: object, current: dict | None = None) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the calendar details in the request body")
        current = current or {}
        url = parse_calendar_url(payload.get("url", current.get("url")))
        if not url:
            raise ValueError("Paste the calendar link from GameChanger")
        team_id = payload.get("team_id", current.get("team_id"))
        try:
            team = self._team_unlocked(str(team_id or ""))
        except KeyError:
            raise ValueError("Choose the team or age group these games belong to") from None
        name = str(payload.get("name", current.get("name")) or "").strip()[:MAX_CALENDAR_NAME] or f"{team.get('name') or 'Team'} schedule"
        enabled = payload.get("enabled", current.get("enabled", True))
        if not isinstance(enabled, bool):
            raise ValueError("Enabled must be true or false")
        for feed in self._calendars_unlocked():
            if feed.get("id") != current.get("id") and feed.get("url") == url:
                other = next((t for t in self.data["teams"] if t.get("id") == feed.get("team_id")), None)
                raise ValueError(f"That calendar is already linked for {self._team_label_unlocked(other)}")
        return {"name": name, "url": url, "team_id": team["id"], "enabled": enabled}

    def add_calendar(self, payload: object) -> dict:
        with self.lock:
            if len(self._calendars_unlocked()) >= MAX_CALENDARS:
                raise ValueError(f"You can link at most {MAX_CALENDARS} calendars")
            fields = self._parse_calendar_feed_unlocked(payload)
            feed = {"id": new_id("cal"), **fields, "created_at": utc_now(), "synced_at": "", "sync_error": ""}
            self._calendars_unlocked().append(feed)
            self._save()
            return self._calendar_view_unlocked(feed)

    def update_calendar(self, calendar_id: str, payload: object) -> dict:
        with self.lock:
            feed = self._calendar_unlocked(calendar_id)
            fields = self._parse_calendar_feed_unlocked(payload, feed)
            if fields["url"] != feed.get("url"):
                feed.update({"synced_at": "", "sync_error": "", "failed_at": "", "last_result": None})
            if fields["team_id"] != feed.get("team_id"):
                # Its games move with it; RSVPs were for the old team's players.
                for event in self.data["events"]:
                    if event.get("calendar_id") == calendar_id:
                        event["team_id"] = fields["team_id"]
                        event["rsvps"] = {}
            feed.update(fields)
            self._save()
            return self._calendar_view_unlocked(feed)

    def _unlink_calendar_unlocked(self, feed: dict, delete_games: bool) -> int:
        """Remove a calendar. Its games are deleted, or kept as ordinary
        events that can be edited here."""
        affected = 0
        kept = []
        for event in self.data["events"]:
            if event.get("calendar_id") == feed.get("id"):
                affected += 1
                if delete_games:
                    continue
                event.pop("source", None)
                event.pop("external_uid", None)
                event.pop("calendar_id", None)
            kept.append(event)
        self.data["events"] = kept
        self.data["calendars"] = [f for f in self._calendars_unlocked() if f.get("id") != feed.get("id")]
        return affected

    def delete_calendar(self, calendar_id: str, delete_games: bool = False) -> dict:
        with self.lock:
            feed = self._calendar_unlocked(calendar_id)
            affected = self._unlink_calendar_unlocked(feed, delete_games)
            self._save()
            return {"ok": True, "games": affected, "deleted_games": bool(delete_games)}

    def update_calendar_settings(self, payload: object) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the sync settings in the request body")
        try:
            hours = float(payload.get("hours"))
        except (TypeError, ValueError):
            raise ValueError("Choose how often to check GameChanger") from None
        if hours not in CALENDAR_HOUR_CHOICES:
            raise ValueError("Choose how often to check GameChanger")
        with self.lock:
            self._calendar_settings_unlocked()["hours"] = int(hours)
            self._save()
        return self.calendars_view()

    def set_team_calendar(self, team_id: str, payload: object) -> dict:
        """The Teams page's single link: set the team's first calendar, or
        clear all of the team's calendars (keeping their games as ordinary,
        editable events)."""
        if not isinstance(payload, dict):
            raise ValueError("Send the calendar link in the request body")
        url = parse_calendar_url(payload.get("url"))
        with self.lock:
            team = self._team_unlocked(team_id)
            feeds = [f for f in self._calendars_unlocked() if f.get("team_id") == team_id]
            if url:
                if feeds:
                    feed = feeds[0]
                    fields = self._parse_calendar_feed_unlocked({"url": url, "enabled": True}, feed)
                    if fields["url"] != feed.get("url"):
                        feed.update({"synced_at": "", "sync_error": "", "failed_at": "", "last_result": None})
                    feed.update(fields)
                else:
                    fields = self._parse_calendar_feed_unlocked({"url": url, "team_id": team_id})
                    self._calendars_unlocked().append({"id": new_id("cal"), **fields, "created_at": utc_now(), "synced_at": "", "sync_error": ""})
            else:
                for feed in feeds:
                    self._unlink_calendar_unlocked(feed, delete_games=False)
            self._save()
            return self._team_public_unlocked(team)

    def sync_calendar(self, calendar_id: str, fetcher=None) -> dict:
        with self.lock:
            feed = self._calendar_unlocked(calendar_id)
            url, team_id = feed.get("url") or "", feed.get("team_id")
            self._team_unlocked(team_id)
        try:
            items = parse_calendar((fetcher or fetch_calendar)(url))
        except ValueError as exc:
            with self.lock:
                feed = self._calendar_unlocked(calendar_id)
                feed["sync_error"] = str(exc)
                feed["failed_at"] = utc_now()
                self._save()
            raise
        with self.lock:
            feed = self._calendar_unlocked(calendar_id)
            if feed.get("url") != url or feed.get("team_id") != team_id:
                raise ValueError("The calendar changed during the sync; try again")
            result = self._apply_calendar_unlocked(team_id, items, mark_missing=True, calendar_id=calendar_id)
            feed["synced_at"] = utc_now()
            feed["sync_error"] = ""
            feed["failed_at"] = ""
            feed["last_result"] = {k: result[k] for k in ("added", "updated", "cancelled", "unchanged", "shared", "total")}
            self._save()
            return {**result, "calendar": self._calendar_view_unlocked(feed)}

    def sync_team_calendar(self, team_id: str, fetcher=None) -> dict:
        """Sync every calendar linked to one team."""
        with self.lock:
            self._team_unlocked(team_id)
            ids = [f["id"] for f in self._calendars_unlocked() if f.get("team_id") == team_id and f.get("enabled", True)]
        if not ids:
            raise ValueError("Add this team's GameChanger calendar link first")
        totals = {"added": 0, "updated": 0, "cancelled": 0, "unchanged": 0, "shared": 0, "total": 0}
        errors = []
        for calendar_id in ids:
            try:
                result = self.sync_calendar(calendar_id, fetcher)
            except (ValueError, KeyError) as exc:
                errors.append(str(exc))
                continue
            for key in totals:
                totals[key] += result.get(key, 0)
        if len(errors) == len(ids):
            raise ValueError(errors[0])
        with self.lock:
            team = self._team_public_unlocked(self._team_unlocked(team_id))
        return {**totals, "errors": errors, "team": team}

    def sync_all_calendars(self, fetcher=None) -> dict:
        """Sync every switched-on calendar of a current team. Failures are
        recorded on the calendar and in Site Admin → Support."""
        if not self.calendar_lock.acquire(blocking=False):
            raise ValueError("A sync is already running. Try again in a minute.")
        try:
            with self.lock:
                active = {t.get("id") for t in self.data["teams"] if not t.get("archived")}
                ids = [f["id"] for f in self._calendars_unlocked() if f.get("enabled", True) and f.get("team_id") in active]
            synced, failed = 0, []
            totals = {"added": 0, "updated": 0, "cancelled": 0, "unchanged": 0, "shared": 0, "total": 0}
            for calendar_id in ids:
                try:
                    result = self.sync_calendar(calendar_id, fetcher)
                except (ValueError, KeyError) as exc:
                    with self.lock:
                        name = next((f.get("name", "") for f in self._calendars_unlocked() if f.get("id") == calendar_id), "a calendar")
                    failed.append({"id": calendar_id, "name": name, "error": str(exc)})
                    self.support.error("GameChanger", f"Schedule sync failed for {name}: {exc}")
                    continue
                synced += 1
                for key in totals:
                    totals[key] += result.get(key, 0)
            with self.lock:
                self._calendar_settings_unlocked()["last_run"] = utc_now()
                if ids:
                    self._save()
            return {**totals, "synced": synced, "failed": failed, "calendars": len(ids)}
        finally:
            self.calendar_lock.release()

    def run_due_calendar_sync(self) -> dict | None:
        with self.lock:
            hours = self._calendar_hours_unlocked()
            last_run = self._calendar_settings_unlocked().get("last_run") or ""
            linked = any(f.get("enabled", True) for f in self._calendars_unlocked())
        if hours <= 0 or not linked or self.calendar_lock.locked():
            return None
        if last_run:
            try:
                if datetime.now(timezone.utc) - datetime.fromisoformat(last_run) < timedelta(hours=hours):
                    return None
            except ValueError:
                pass
        return self.sync_all_calendars()

    def import_team_calendar(self, team_id: str, payload: object) -> dict:
        """One-time import of a downloaded .ics file. Unlike the link sync it
        can't tell a deleted game from one left out of the file, so it never
        marks missing games cancelled."""
        if not isinstance(payload, dict):
            raise ValueError("Send the calendar file in the request body")
        items = parse_calendar(payload.get("ics"))
        with self.lock:
            team = self._team_unlocked(team_id)
            result = self._apply_calendar_unlocked(team_id, items, mark_missing=False)
            self._save()
            return {**result, "team": self._team_public_unlocked(team)}

    def _apply_calendar_unlocked(self, team_id: str, items: list[dict], mark_missing: bool, calendar_id: str = "") -> dict:
        team_games = [e for e in self.data["events"] if e.get("team_id") == team_id and e.get("source") == CALENDAR_SOURCE]
        if calendar_id:
            # Games from a file import (no calendar) are claimed by the first
            # calendar that lists them; ones another calendar of this team
            # already brought in are left to it, so overlaps don't duplicate.
            existing = {e.get("external_uid"): e for e in team_games if not e.get("calendar_id")}
            existing.update({e.get("external_uid"): e for e in team_games if e.get("calendar_id") == calendar_id})
            elsewhere = {e.get("external_uid") for e in team_games if e.get("calendar_id") not in (None, "", calendar_id)}
        else:
            existing = {e.get("external_uid"): e for e in team_games}
            elsewhere = set()
        counts = {"added": 0, "updated": 0, "cancelled": 0, "unchanged": 0, "shared": 0}
        seen = set()
        now = utc_now()
        for item in items:
            uid = item["external_uid"]
            if uid in seen:
                continue
            seen.add(uid)
            event = existing.get(uid)
            if event is None and uid in elsewhere:
                counts["shared"] += 1
                continue
            if event is None:
                if len(self.data["events"]) >= MAX_EVENTS:
                    raise ValueError("The schedule is full; delete old events first")
                event = {
                    "id": new_id("event"),
                    "team_id": team_id,
                    "source": CALENDAR_SOURCE,
                    **item,
                    "rsvps": {},
                    "created_at": now,
                }
                if calendar_id:
                    event["calendar_id"] = calendar_id
                self.data["events"].append(event)
                counts["cancelled" if item["cancelled"] else "added"] += 1
                continue
            if calendar_id:
                event["calendar_id"] = calendar_id
            changed = any(event.get(key) != value for key, value in item.items())
            if changed:
                if item["cancelled"] and not event.get("cancelled"):
                    counts["cancelled"] += 1
                else:
                    counts["updated"] += 1
                event.update(item)
                event["synced_at"] = now
            else:
                counts["unchanged"] += 1
        if mark_missing:
            # Past games often drop off a feed; only future ones count as cancelled.
            today = datetime.now().strftime("%Y-%m-%d")
            for uid, event in existing.items():
                if uid in seen or event.get("cancelled") or event.get("calendar_id") != calendar_id:
                    continue
                if event.get("end_date", event.get("date", "")) >= today:
                    event["cancelled"] = True
                    event["synced_at"] = now
                    counts["cancelled"] += 1
        counts["total"] = len(seen)
        return counts

    def set_rsvp(self, event_id: str, player_id: str, status: object) -> dict:
        choice = str(status or "").strip().casefold()
        if choice not in EVENT_RSVP and choice != "":
            raise ValueError("Answer yes or no")
        with self.lock:
            event = self._event_unlocked(event_id)
            player = self._player_unlocked(player_id)
            if player.get("team_id") != event.get("team_id"):
                raise KeyError("Event not found")
            rsvps = event.setdefault("rsvps", {})
            if choice:
                rsvps[player_id] = choice
            else:
                rsvps.pop(player_id, None)
            self._save()
            return self._event_view(event, player_id)

    def list_skills(self) -> list[dict]:
        with self.lock:
            return list(self.data["skills"])

    def add_skill(self, name: object) -> dict:
        skill_name = clean_text(name, "Skill name", MAX_SKILL_LEN)
        with self.lock:
            existing = {
                skill["name"].casefold()
                for skill in self.data["skills"]
                if isinstance(skill.get("name"), str)
            }
            if skill_name.casefold() in existing:
                raise ValueError("That skill already exists")
            skill = {"id": new_id("skill"), "name": skill_name}
            self.data["skills"].append(skill)
            self._save()
            return dict(skill)

    def set_player_skills(self, player_id: str, payload: object) -> dict:
        """Choose which skills appear for one player. `skill_ids` lists the
        skills to show; a `new_skill` name is created and shown for this
        player, and for everyone else only when `new_skill_for_all` is true.
        Ratings for hidden skills are kept, so showing a skill again brings
        its history back."""
        if not isinstance(payload, dict):
            raise ValueError("Send the player's skills in the request body")
        shown = payload.get("skill_ids")
        if not isinstance(shown, list) or not all(isinstance(sid, str) for sid in shown):
            raise ValueError("Skills must be a list")
        raw_new = payload.get("new_skill")
        new_name = (
            clean_text(raw_new, "Skill name", MAX_SKILL_LEN)
            if isinstance(raw_new, str) and raw_new.strip()
            else ""
        )
        for_all = payload.get("new_skill_for_all") is True
        with self.lock:
            player = self._player_unlocked(player_id)
            valid = {skill.get("id") for skill in self.data["skills"]}
            shown_set = set(shown)
            if not shown_set <= valid:
                raise ValueError("Choose skills from the list")
            created = None
            if new_name:
                if any(
                    str(skill.get("name", "")).casefold() == new_name.casefold()
                    for skill in self.data["skills"]
                ):
                    raise ValueError("That skill already exists")
                created = {"id": new_id("skill"), "name": new_name}
                self.data["skills"].append(created)
                shown_set.add(created["id"])
                if not for_all:
                    for other in self.data["players"]:
                        if other.get("id") != player_id:
                            other.setdefault("hidden_skill_ids", []).append(created["id"])
            if not shown_set:
                raise ValueError("Keep at least one skill")
            player["hidden_skill_ids"] = [
                skill["id"] for skill in self.data["skills"] if skill.get("id") not in shown_set
            ]
            self._save()
            return {
                "hidden_skill_ids": list(player["hidden_skill_ids"]),
                "skills": [dict(skill) for skill in self.data["skills"]],
                "created": dict(created) if created else None,
            }

    def list_players(self) -> list[dict]:
        with self.lock:
            ratings_by_player: dict[str, list[dict]] = {}
            for rating in self.data["ratings"]:
                ratings_by_player.setdefault(rating.get("player_id"), []).append(rating)
            players = []
            for record in self.data["players"]:
                player = public_player(record)
                player["week_change"], _ = week_rating_change(
                    ratings_by_player.get(record.get("id"), [])
                )
                players.append(player)
        players.sort(key=lambda player: player.get("name", "").casefold())
        return players

    def _player_unlocked(self, player_id: str) -> dict:
        for player in self.data["players"]:
            if player.get("id") == player_id:
                return player
        raise KeyError("Player not found")

    def get_player(self, player_id: str, season: str = "") -> dict:
        """One player's profile. With `season` (a past-season team id) it is
        a read-only snapshot as of the day that team moved up: only ratings,
        notes and records from before then, that season's saved stats, and
        the measurements as they stood."""
        with self.lock:
            record = self._player_unlocked(player_id)
            raw_stats = record.get("stats")
            player = public_player(record)
            snapshot = None
            if season:
                team = self._team_unlocked(season)
                entry = next(
                    (r for r in team.get("roster_snapshot") or [] if r.get("player_id") == player_id),
                    None,
                )
                if not team.get("archived") or not team.get("promoted_at") or entry is None:
                    raise ValueError("This player wasn't on that past season's roster")
                cutoff = str(team["promoted_at"])
                saved = next(
                    (h for h in reversed(record.get("stats_history") or []) if isinstance(h, dict) and h.get("team_id") == season),
                    None,
                )
                if saved is not None:
                    raw_stats = saved.get("stats")
                elif record.get("team_id") != season:
                    raw_stats = empty_stat_counts()
                day = cutoff[:10]
                for key in PR_METRICS:
                    past = [
                        h for h in self._metric_history_unlocked(record)
                        if h.get("metric") == key and str(h.get("date") or "") <= day
                    ]
                    player[key] = max(past, key=self._measure_sort)["value"] if past else ""
                for key in ("number", "position"):
                    if entry.get(key) not in (None, ""):
                        player[key] = entry[key]
                now_team = next((t for t in self.data["teams"] if t.get("id") == record.get("team_id")), {})
                snapshot = {
                    "team_id": season,
                    "team_name": team.get("name", ""),
                    "as_of": cutoff,
                    "now_team_name": now_team.get("name", "") if now_team.get("id") != season else "",
                }
            ratings = [
                dict(item)
                for item in self.data["ratings"]
                if item.get("player_id") == player_id
            ]
            notes = [
                dict(item)
                for item in self.data["notes"]
                if item.get("player_id") == player_id
            ]
            activity = [
                dict(item)
                for item in self.data["activity"]
                if item.get("player_id") == player_id
            ]
            drills = [
                dict(item)
                for item in record.get("drills", [])
                if isinstance(item, dict)
            ]
            # Only surface genuine PRs. A record without a delta is a legacy
            # first-entry baseline (there was nothing to beat), not a real PR.
            records = [
                dict(item)
                for item in record.get("records", [])
                if isinstance(item, dict) and item.get("delta") is not None
            ]
            hidden = set(record.get("hidden_skill_ids") or [])
            skills = [skill for skill in self.data["skills"] if skill.get("id") not in hidden]
        if snapshot is not None:
            before = lambda item: str(item.get("created_at") or "") <= snapshot["as_of"]
            ratings = [item for item in ratings if before(item)]
            notes = [item for item in notes if before(item)]
            activity = [item for item in activity if before(item)]
            drills = [item for item in drills if before(item)]
            records = [item for item in records if before(item)]
        ratings.sort(key=lambda item: item.get("created_at", ""))
        notes.sort(key=lambda item: item.get("created_at", ""), reverse=True)
        activity.sort(key=lambda item: item.get("created_at", ""), reverse=True)
        player["ratings"] = ratings
        player["notes"] = notes
        player["activity"] = activity[:MAX_ACTIVITY]
        player["drills"] = drills
        player["records"] = records[:MAX_RECORDS]
        player["progress"] = build_progress(skills, ratings)
        player["stats"] = build_stats_view(raw_stats)
        if snapshot is not None:
            player["week_change"], player["week_prior_avg"] = week_rating_change(ratings, _parse_timestamp(snapshot["as_of"]))
            player["snapshot"] = snapshot
        else:
            player["week_change"], player["week_prior_avg"] = week_rating_change(ratings)
        return player

    def add_player(self, payload: dict) -> dict:
        player = {
            "id": new_id("player"),
            "name": clean_text(payload.get("name"), "Player name", MAX_NAME_LEN),
            "position": parse_position(payload.get("position")),
            "secondary_position": parse_optional_position(payload.get("secondary_position")),
            "team_year": parse_team_year(payload.get("team_year")),
            "grad_year": parse_grad_year(payload.get("grad_year")),
            "team_type": parse_team_type(payload.get("team_type")),
            "number": parse_number(payload.get("number")),
            "exit_velo": parse_exit_velo(payload.get("exit_velo")),
            "base_time": parse_base_time(payload.get("base_time")),
            "pitch_velo": parse_pitch_velo(payload.get("pitch_velo")),
            "throw_speed": parse_throw_speed(payload.get("throw_speed")),
            "distance": parse_distance(payload.get("distance")),
            "created_at": utc_now(),
            "stats": empty_stat_counts(),
            "drills": [],
        }
        # Optionally set a sign-in username + password at creation time.
        raw_username = payload.get("username") if isinstance(payload, dict) else None
        raw_password = payload.get("password") if isinstance(payload, dict) else None
        want_login = bool(
            (isinstance(raw_username, str) and raw_username.strip())
            or (isinstance(raw_password, str) and raw_password)
        )
        clean_username = ""
        if want_login:
            clean_username = parse_login_username(raw_username)
            secret = parse_login_password(raw_password)
            if clean_username.casefold() == ADMIN_USERNAME.casefold():
                raise ValueError("That username is reserved")
        with self.lock:
            player["team_id"] = self._team_id_for_unlocked(payload.get("team_id"))
            if want_login:
                if self._login_username_taken(clean_username.casefold()):
                    raise ValueError("That username is already taken")
                player["username"] = clean_username
                player["password_hash"] = hash_password(secret)
            self.data["players"].append(player)
            self._save()
            return public_player(player)

    def import_roster(self, payload: dict) -> dict:
        candidates, skipped = parse_roster_text(payload.get("text"))
        preview = payload.get("preview", True)
        if not isinstance(preview, bool):
            raise ValueError("Preview must be true or false")

        with self.lock:
            existing_names = {
                player.get("name", "").casefold()
                for player in self.data["players"]
                if isinstance(player.get("name"), str)
            }
            unique = []
            seen = set(existing_names)
            for player in candidates:
                folded = player["name"].casefold()
                if folded in seen:
                    where = "on the roster" if folded in existing_names else "listed more than once"
                    skipped.append(
                        {"line": None, "reason": f"{player['name']} is already {where}"}
                    )
                    continue
                seen.add(folded)
                unique.append(player)

            imported = []
            if not preview:
                now = utc_now()
                team_id = self._team_id_for_unlocked(payload.get("team_id"))
                for candidate in unique:
                    player = {
                        "id": new_id("player"),
                        "team_id": team_id,
                        "name": candidate["name"],
                        "position": candidate["position"],
                        "secondary_position": candidate.get("secondary_position", ""),
                        "team_year": candidate.get("team_year", ""),
                        "number": candidate["number"],
                        "created_at": now,
                        "stats": empty_stat_counts(),
                    }
                    self.data["players"].append(player)
                    imported.append(public_player(player))
                if imported:
                    self._save()

        return {
            "preview": preview,
            "players": unique,
            "imported": imported,
            "skipped": skipped,
        }

    def import_stats(self, payload: dict, by: str = "Coach") -> dict:
        rows, columns, skipped = parse_stats_text(payload.get("text"))
        preview = payload.get("preview", True)
        if not isinstance(preview, bool):
            raise ValueError("Preview must be true or false")
        add_lines = payload.get("add", [])
        if not isinstance(add_lines, list) or len(add_lines) > MAX_ROSTER_PLAYERS or not all(
            isinstance(line, int) and not isinstance(line, bool) for line in add_lines
        ):
            raise ValueError("Choose players to add from the preview")
        file_name = payload.get("file_name") or ""
        file_name = clean_text(file_name, "File name", 120) if file_name else ""
        raw_team = payload.get("team_id")
        scoped = isinstance(raw_team, str) and bool(raw_team.strip())

        with self.lock:
            team = self._team_unlocked(self._team_id_for_unlocked(raw_team)) if scoped or add_lines else None
            # A past season's players have moved on, so match its saved roster
            # and write that season's saved stats instead of the current ones.
            past = team if team and team.get("archived") else None
            if past:
                records = {p.get("id"): p for p in self.data["players"]}
                roster = []
                for entry in past.get("roster_snapshot") or []:
                    record = records.get(entry.get("player_id"))
                    if record is None:
                        continue
                    roster.append({**record, "name": entry.get("name") or record.get("name", ""), "number": entry.get("number"), "_record": record})
            else:
                roster = [
                    p
                    for p in self.data["players"]
                    if isinstance(p.get("name"), str) and (not scoped or p.get("team_id") == team["id"])
                ]
            by_name: dict[str, list[dict]] = {}
            for player in roster:
                by_name.setdefault(name_key(player["name"]), []).append(player)

            matches = []
            unmatched = []
            claimed: dict[str, dict] = {}
            for row in rows:
                # Teammates can share a jersey number, so a row must match on
                # name, and on number too whenever both sides have one.
                named = by_name.get(name_key(row["name"]), [])
                candidates = [
                    p
                    for p in named
                    if row["number"] is None
                    or not isinstance(p.get("number"), int)
                    or p["number"] == row["number"]
                ]
                if len(candidates) > 1:
                    exact = [p for p in candidates if p.get("number") == row["number"]]
                    candidates = exact if len(exact) == 1 else candidates
                if len(candidates) != 1:
                    if not named:
                        reason = "Not on the roster"
                    elif not candidates:
                        roster_numbers = ", ".join(f"#{p['number']}" for p in named)
                        reason = f"Jersey #{row['number']} in the file, {roster_numbers} on the roster"
                    else:
                        reason = "More than one roster player has this name; give them jersey numbers"
                    if all(
                        (name_key(u["name"]), u["number"]) != (name_key(row["name"]), row["number"])
                        for u in unmatched
                    ):
                        unmatched.append(
                            {
                                "line": row["line"],
                                "name": row["name"],
                                "number": row["number"],
                                "reason": "Not on this past season's roster" if past and not named else reason,
                                "can_add": not named and not past,
                                "stats": row["stats"],
                            }
                        )
                    continue
                player = candidates[0]
                earlier = claimed.get(player["id"])
                if earlier is not None:
                    # GameChanger lists a player twice when they have two team
                    # profiles; its Totals row counts both, so add them up.
                    if earlier["csv_number"] == row["number"]:
                        earlier["stats"] = combine_stat_rows(earlier["stats"], row["stats"])
                        earlier["rows"] += 1
                    else:
                        skipped.append(
                            {
                                "line": row["line"],
                                "reason": f"{row['name']} appears with two jersey numbers; give "
                                "the roster player a number to pick one",
                            }
                        )
                    continue
                match = {
                    "line": row["line"],
                    "player_id": player["id"],
                    "player_name": player["name"],
                    "number": player.get("number"),
                    "team_id": player.get("team_id", ""),
                    "csv_name": row["name"],
                    "csv_number": row["number"],
                    "rows": 1,
                    "stats": row["stats"],
                    "before": self._season_stats_unlocked(player.get("_record", player), past),
                    "_player": player.get("_record", player),
                }
                claimed[player["id"]] = match
                matches.append(match)

            suggested = None
            if scoped and unmatched:
                # The usual reason nothing matches is the wrong team in the
                # picker, so point at the team those players are actually on.
                elsewhere: dict[str, list[dict]] = {}
                for p in self.data["players"]:
                    if isinstance(p.get("name"), str) and p.get("team_id") != team["id"]:
                        elsewhere.setdefault(name_key(p["name"]), []).append(p)
                tally: dict[str, int] = {}
                for row in unmatched:
                    if not row["can_add"]:
                        continue
                    others = elsewhere.get(name_key(row["name"]), [])
                    if others:
                        other_team = self._team_or_none_unlocked(others[0].get("team_id", ""))
                        row["elsewhere"] = other_team.get("name", "") if other_team else "another team"
                        for tid in {o.get("team_id", "") for o in others}:
                            tally[tid] = tally.get(tid, 0) + 1
                best = max(tally.items(), key=lambda kv: kv[1], default=None)
                best_team = self._team_or_none_unlocked(best[0]) if best else None
                if best_team and best[1] > len(matches):
                    suggested = {"id": best_team["id"], "name": best_team.get("name", ""), "players": best[1]}

            addable = {u["line"]: u for u in unmatched if u["can_add"]}
            if any(line not in addable for line in add_lines):
                raise ValueError("Only players who aren't on the roster can be added")
            added = []
            entry = None
            if not preview and (matches or add_lines):
                now = utc_now()
                changes = []
                for match in matches:
                    player = match["_player"]
                    counts = dict(match["before"])
                    counts.update(match["stats"])
                    self._set_season_stats_unlocked(player, past, counts)
                    change = {"player_id": player["id"], "before": match["before"], "after": dict(counts)}
                    if past:
                        change["season"] = past["id"]
                    changes.append(change)
                for line in dict.fromkeys(add_lines):
                    row = addable[line]
                    counts = empty_stat_counts()
                    counts.update(row["stats"])
                    player = {
                        "id": new_id("player"),
                        "team_id": team["id"],
                        "name": row["name"],
                        "position": "Utility",
                        "secondary_position": "",
                        "team_year": "",
                        "number": row["number"],
                        "created_at": now,
                        "stats": counts,
                        "drills": [],
                    }
                    self.data["players"].append(player)
                    added.append(player["id"])
                log = self.data.setdefault("stats_imports", [])
                entry = {
                    "id": new_id("statsimport"),
                    "at": now,
                    "by": by,
                    "team_id": team["id"] if team else "",
                    "team_name": team.get("name", "") if team else "",
                    "file_name": file_name,
                    "kind": "import",
                    "text": payload.get("text"),
                    "changes": changes,
                    "added": added,
                    "undone_at": "",
                }
                log.append(entry)
                del log[:-MAX_STATS_IMPORTS]
                for old in log[:-MAX_STATS_IMPORT_FILES]:
                    old.pop("text", None)
                self._save()
            summary = self._stats_import_summary(entry, True) if entry else None

        for match in matches:
            del match["_player"]
        for row in unmatched:
            del row["stats"]
        return {
            "preview": preview,
            "columns": columns,
            "matches": matches,
            "updated": [] if preview else [m["player_id"] for m in matches],
            "added": added,
            "unmatched": unmatched,
            "skipped": skipped,
            "suggested_team": suggested,
            "past_season": bool(past),
            "import": summary,
        }

    def _season_stats_unlocked(self, player: dict, past: dict | None) -> dict:
        """A player's stats for a past season (as saved when the team moved
        up), or their current stats when `past` is None."""
        if past is None:
            return normalize_stat_counts(player.get("stats"))
        saved = next(
            (h for h in reversed(player.get("stats_history") or []) if isinstance(h, dict) and h.get("team_id") == past.get("id")),
            None,
        )
        return normalize_stat_counts(saved.get("stats")) if saved else empty_stat_counts()

    def _set_season_stats_unlocked(self, player: dict, past: dict | None, counts: dict) -> None:
        if past is None:
            player["stats"] = dict(counts)
            return
        history = player.setdefault("stats_history", [])
        saved = next((h for h in reversed(history) if isinstance(h, dict) and h.get("team_id") == past.get("id")), None)
        if saved is None:
            # archived_at matches promoted_at so undoing the season move
            # brings these stats back with the player.
            saved = {
                "team_id": past.get("id"),
                "team_name": past.get("name", ""),
                "season": past.get("season", ""),
                "year": past.get("year", ""),
                "archived_at": past.get("promoted_at", ""),
            }
            history.append(saved)
        saved["stats"] = dict(counts)

    def _change_season_unlocked(self, change: dict) -> dict | None:
        season = change.get("season")
        if not season:
            return None
        return next((t for t in self.data["teams"] if t.get("id") == season), None) or {"id": season}

    def _stats_import_summary(self, entry: dict, latest: bool) -> dict:
        return {
            "id": entry.get("id", ""),
            "at": entry.get("at", ""),
            "by": entry.get("by", ""),
            "team_id": entry.get("team_id", ""),
            "team_name": entry.get("team_name", ""),
            "file_name": entry.get("file_name", ""),
            "updated": len(entry.get("changes") or []),
            "added": len(entry.get("added") or []),
            "undone_at": entry.get("undone_at", ""),
            "kind": entry.get("kind", "import"),
            "restored_from_at": entry.get("restored_from_at", ""),
            "has_file": bool(entry.get("text")),
            "can_undo": latest and not entry.get("undone_at"),
            "can_restore": bool(entry.get("changes")) and not (latest and not entry.get("undone_at")),
        }

    def stats_imports(self) -> list[dict]:
        with self.lock:
            log = self.data.get("stats_imports") or []
            live = [e for e in log if not e.get("undone_at")]
            latest = live[-1]["id"] if live else None
            return [self._stats_import_summary(e, e.get("id") == latest) for e in reversed(log)]

    def stats_import_file(self, import_id: str) -> tuple[str, str]:
        with self.lock:
            entry = next((e for e in self.data.get("stats_imports") or [] if e.get("id") == import_id), None)
            if entry is None or not entry.get("text"):
                raise KeyError("That file is no longer kept")
            name = entry.get("file_name") or f"gamechanger-stats-{str(entry.get('at', ''))[:10]}.csv"
            return name, entry["text"]

    def restore_stats_import(self, import_id: str, by: str = "Coach") -> dict:
        """Put every player in an earlier import back to the stats that import
        gave them. The restore is logged like an import, so it can be undone."""
        with self.lock:
            log = self.data.setdefault("stats_imports", [])
            source = next((e for e in log if e.get("id") == import_id), None)
            if source is None:
                raise KeyError("Import not found")
            players = {p.get("id"): p for p in self.data["players"]}
            changes = []
            missing = 0
            for change in source.get("changes") or []:
                player = players.get(change.get("player_id"))
                if player is None:
                    missing += 1
                    continue
                season = self._change_season_unlocked(change)
                before = self._season_stats_unlocked(player, season)
                after = normalize_stat_counts(change.get("after"))
                self._set_season_stats_unlocked(player, season, after)
                record = {"player_id": player["id"], "before": before, "after": after}
                if season:
                    record["season"] = season["id"]
                changes.append(record)
            if not changes:
                raise ValueError("None of the players in that import are on the roster any more")
            entry = {
                "id": new_id("statsimport"),
                "at": utc_now(),
                "by": by,
                "team_id": source.get("team_id", ""),
                "team_name": source.get("team_name", ""),
                "file_name": source.get("file_name", ""),
                "kind": "restore",
                "restored_from": source.get("id"),
                "restored_from_at": source.get("at", ""),
                "changes": changes,
                "added": [],
                "undone_at": "",
            }
            log.append(entry)
            del log[:-MAX_STATS_IMPORTS]
            self._save()
            return {"restored": len(changes), "missing": missing, "import": self._stats_import_summary(entry, True)}

    def undo_stats_import(self, import_id: str) -> dict:
        removable = []
        kept = []
        with self.lock:
            log = self.data.get("stats_imports") or []
            entry = next((e for e in log if e.get("id") == import_id), None)
            if entry is None:
                raise KeyError("Import not found")
            if entry.get("undone_at"):
                raise ValueError("This import was already undone")
            live = [e for e in log if not e.get("undone_at")]
            if live[-1] is not entry:
                raise ValueError("Undo the newer import first")
            players = {p.get("id"): p for p in self.data["players"]}
            changed = [
                players[c["player_id"]].get("name", "A player")
                for c in entry.get("changes") or []
                if c.get("player_id") in players
                and self._season_stats_unlocked(players[c["player_id"]], self._change_season_unlocked(c)) != normalize_stat_counts(c.get("after"))
            ]
            if changed:
                names = ", ".join(changed[:3]) + ("…" if len(changed) > 3 else "")
                raise ValueError(
                    f"Stats changed after this import for {names} (edited by hand or a new season started), so it can't be undone"
                )
            restored = 0
            for change in entry.get("changes") or []:
                player = players.get(change.get("player_id"))
                if player is not None:
                    self._set_season_stats_unlocked(player, self._change_season_unlocked(change), normalize_stat_counts(change.get("before")))
                    restored += 1
            rated = {r.get("player_id") for r in self.data["ratings"]} | {n.get("player_id") for n in self.data["notes"]}
            for player_id in entry.get("added") or []:
                player = players.get(player_id)
                if player is None:
                    continue
                if player_id in rated or player.get("username") or player.get("photo"):
                    kept.append(player.get("name", ""))
                else:
                    removable.append(player_id)
            entry["undone_at"] = utc_now()
            self._save()
        for player_id in removable:
            try:
                self.delete_player(player_id)
            except KeyError:
                pass
        return {"restored": restored, "removed": len(removable), "kept": kept}

    def update_player(self, player_id: str, payload: dict, by: str = "Coach") -> dict:
        with self.lock:
            player = self._player_unlocked(player_id)
            if "team_id" in payload:
                player["team_id"] = self._team_id_for_unlocked(payload.get("team_id"))
            if "name" in payload:
                player["name"] = clean_text(payload.get("name"), "Player name", MAX_NAME_LEN)
            if "position" in payload:
                player["position"] = parse_position(payload.get("position"))
            if "secondary_position" in payload:
                player["secondary_position"] = parse_optional_position(
                    payload.get("secondary_position")
                )
            if "team_year" in payload:
                player["team_year"] = parse_team_year(payload.get("team_year"))
            if "grad_year" in payload:
                player["grad_year"] = parse_grad_year(payload.get("grad_year"))
            if "team_type" in payload:
                player["team_type"] = parse_team_type(payload.get("team_type"))
            if "number" in payload:
                player["number"] = parse_number(payload.get("number"))
            measured = [k for k in PR_METRICS if k in payload]
            if measured:
                day = parse_measure_date(payload.get("measured_on"))
                values = {k: metric_parser(k)(payload.get(k)) for k in measured}
                self._metric_history_unlocked(player)
                for key, value in values.items():
                    if value in ("", None):
                        player[key] = value
                    elif value != player.get(key) or "measured_on" in payload:
                        self._add_measurement_unlocked(player, key, value, day, by)
            self._save()
            return public_player(player)

    # -- measurement history --------------------------------------------------
    # player["metric_history"] holds dated entries; the player's current value
    # for a metric is always its latest-dated entry. Values entered before the
    # history existed become one "baseline" entry dated when the player was added.
    def _metric_history_unlocked(self, player: dict) -> list[dict]:
        history = player.get("metric_history")
        if not isinstance(history, list):
            history = player["metric_history"] = []
        have = {h.get("metric") for h in history}
        for key in PR_METRICS:
            value = player.get(key)
            if key not in have and isinstance(value, (int, float)) and not isinstance(value, bool):
                day = str(player.get("created_at") or "")[:10] or datetime.now().date().isoformat()
                history.append({"id": new_id("meas"), "metric": key, "value": value, "date": day, "by": "", "at": utc_now(), "baseline": True})
        return history

    @staticmethod
    def _measure_sort(entry: dict) -> tuple:
        return (str(entry.get("date") or ""), str(entry.get("at") or ""))

    # -- measurement types: the built-in five plus coach-defined ones --------
    def _custom_metrics_unlocked(self) -> list[dict]:
        items = self.data.get("custom_metrics")
        if not isinstance(items, list):
            items = self.data["custom_metrics"] = []
        return items

    def _metric_meta_unlocked(self, key: str) -> dict | None:
        if key in PR_METRICS:
            return PR_METRICS[key]
        return next((m for m in self._custom_metrics_unlocked() if m.get("id") == key), None)

    def _metric_keys_unlocked(self) -> list[str]:
        return [*PR_METRICS, *(m["id"] for m in self._custom_metrics_unlocked())]

    def _parse_metric_value_unlocked(self, key: str, raw: object) -> object:
        if key in PR_METRICS:
            return metric_parser(key)(raw)
        meta = self._metric_meta_unlocked(key)
        if meta is None:
            raise ValueError("That measurement was removed; refresh and try again")
        return parse_custom_value(raw, meta["label"])

    def _metric_types_unlocked(self) -> list[dict]:
        builtin = [{"key": k, "label": m["label"], "unit": m["unit"], "higher_better": m["higher_better"], "custom": False} for k, m in PR_METRICS.items()]
        custom = [{"key": m["id"], "label": m["label"], "unit": m["unit"], "higher_better": m["higher_better"], "custom": True} for m in self._custom_metrics_unlocked()]
        return builtin + custom

    def _custom_metric_fields(self, payload: object, current: dict | None = None) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the measurement in the request body")
        label = clean_text(payload.get("label", (current or {}).get("label")), "Name", 40)
        unit = str(payload.get("unit", (current or {}).get("unit", "")) or "").strip()
        if len(unit) > 12:
            raise ValueError("Unit must be 12 characters or fewer")
        higher = payload.get("higher_better", (current or {}).get("higher_better", True))
        if not isinstance(higher, bool):
            raise ValueError("Choose whether higher or lower is better")
        taken = {m["label"].casefold() for m in PR_METRICS.values()} | {
            m["label"].casefold() for m in self._custom_metrics_unlocked() if not current or m.get("id") != current.get("id")
        }
        if label.casefold() in taken:
            raise ValueError("There's already a measurement with that name")
        return {"label": label, "unit": unit, "higher_better": higher}

    def metric_types(self) -> list[dict]:
        with self.lock:
            return self._metric_types_unlocked()

    def add_metric_type(self, payload: object, by: str) -> dict:
        with self.lock:
            if len(self._custom_metrics_unlocked()) >= MAX_CUSTOM_METRICS:
                raise ValueError(f"You can have up to {MAX_CUSTOM_METRICS} custom measurements")
            item = {"id": new_id("cm"), **self._custom_metric_fields(payload), "by": by, "created_at": utc_now()}
            self._custom_metrics_unlocked().append(item)
            self._save()
            return {"types": self._metric_types_unlocked(), "key": item["id"]}

    def update_metric_type(self, key: str, payload: object) -> dict:
        with self.lock:
            item = next((m for m in self._custom_metrics_unlocked() if m.get("id") == key), None)
            if item is None:
                raise KeyError("Measurement not found")
            item.update(self._custom_metric_fields(payload, item))
            for player in self.data["players"]:
                if any(h.get("metric") == key for h in player.get("metric_history") or []):
                    self._sync_metric_unlocked(player, key)
            self._save()
            return {"types": self._metric_types_unlocked()}

    def delete_metric_type(self, key: str) -> dict:
        with self.lock:
            items = self._custom_metrics_unlocked()
            item = next((m for m in items if m.get("id") == key), None)
            if item is None:
                raise KeyError("Measurement not found")
            items.remove(item)
            for player in self.data["players"]:
                if isinstance(player.get("metric_history"), list):
                    player["metric_history"] = [h for h in player["metric_history"] if h.get("metric") != key]
                (player.get("custom_values") or {}).pop(key, None)
                (player.get("metric_best") or {}).pop(key, None)
            self._save()
            return {"types": self._metric_types_unlocked()}

    def _season_start_unlocked(self, team: dict) -> str:
        return str(team.get("created_at") or "")[:10]

    def _sync_metric_unlocked(self, player: dict, key: str) -> None:
        meta = self._metric_meta_unlocked(key)
        if meta is None:
            return
        entries = sorted((h for h in player.get("metric_history") or [] if h.get("metric") == key), key=self._measure_sort)
        latest = entries[-1]["value"] if entries else ""
        if key in PR_METRICS:
            player[key] = latest
        else:
            values = player.setdefault("custom_values", {})
            if entries:
                values[key] = latest
            else:
                values.pop(key, None)
        best_map = player.setdefault("metric_best", {})
        if entries:
            pick = max if meta["higher_better"] else min
            best_map[key] = pick(e["value"] for e in entries)
        else:
            best_map.pop(key, None)

    def _add_measurement_unlocked(self, player: dict, key: str, value: float, day: str, by: str) -> dict:
        history = self._metric_history_unlocked(player)
        if len(history) >= MAX_METRIC_HISTORY:
            history.sort(key=self._measure_sort)
            del history[0]
        latest = max((str(h.get("date") or "") for h in history if h.get("metric") == key), default="")
        entry = {"id": new_id("meas"), "metric": key, "value": value, "date": day, "by": by, "at": utc_now()}
        history.append(entry)
        if day >= latest:
            self._record_pr(player, key, value)
        self._sync_metric_unlocked(player, key)
        return entry

    def _measurement_views(self, player: dict) -> list[dict]:
        return [
            {k: h.get(k) for k in ("id", "metric", "value", "date", "by", "baseline") if h.get(k) not in (None, "")}
            for h in sorted(self._metric_history_unlocked(player), key=self._measure_sort)
        ]

    def _team_metric_avg_unlocked(self, team_id: str) -> dict:
        """For each metric, the team average on each measured date: the mean of
        every player's latest value as of that date."""
        players = [p for p in self.data["players"] if p.get("team_id") == team_id]
        result = {}
        for key in self._metric_keys_unlocked():
            series = {}
            for p in players:
                entries = sorted((h for h in self._metric_history_unlocked(p) if h.get("metric") == key), key=self._measure_sort)
                if entries:
                    series[p.get("id")] = entries
            dates = sorted({e["date"] for entries in series.values() for e in entries})
            points = []
            for day in dates:
                latest = [next((e["value"] for e in reversed(entries) if e["date"] <= day), None) for entries in series.values()]
                latest = [v for v in latest if v is not None]
                if latest:
                    points.append([day, round(sum(latest) / len(latest), 2), len(latest)])
            result[key] = points
        return result

    def _player_scoped_unlocked(self, player_id: str, scope: set | None) -> dict:
        player = self._player_unlocked(player_id)
        if scope is not None and player.get("team_id") not in scope:
            raise KeyError("Player not found")
        return player

    def player_measurements(self, player_id: str, scope: set | None, staff: bool) -> dict:
        with self.lock:
            player = self._player_scoped_unlocked(player_id, scope)
            had = len(player.get("metric_history") or [])
            history = self._measurement_views(player)
            if len(history) != had:
                self._save()
            team = next((t for t in self.data["teams"] if t.get("id") == player.get("team_id")), {})
            show_avg = staff or bool(team.get("show_metric_avg"))
            return {
                "types": self._metric_types_unlocked(),
                "season_start": self._season_start_unlocked(team) if team else "",
                "history": history,
                "team_avg": self._team_metric_avg_unlocked(player.get("team_id")) if show_avg and team else None,
                "team_name": team.get("name", ""),
            }

    def add_measurements(self, player_id: str, payload: object, scope: set | None, by: str) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the measurements in the request body")
        day = parse_measure_date(payload.get("date"))
        values = payload.get("values")
        if not isinstance(values, dict):
            raise ValueError("Send values as {metric: number}")
        with self.lock:
            clean = {}
            for key, raw in values.items():
                if self._metric_meta_unlocked(key) is None:
                    raise ValueError("Unknown measurement")
                value = self._parse_metric_value_unlocked(key, raw)
                if value not in ("", None):
                    clean[key] = value
            if not clean:
                raise ValueError("Enter at least one measurement")
            player = self._player_scoped_unlocked(player_id, scope)
            for key, value in clean.items():
                self._add_measurement_unlocked(player, key, value, day, by)
            self._save()
            return {"player": public_player(player), "history": self._measurement_views(player)}

    def update_measurement(self, player_id: str, entry_id: str, payload: object, scope: set | None) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the measurement in the request body")
        with self.lock:
            player = self._player_scoped_unlocked(player_id, scope)
            entry = next((h for h in self._metric_history_unlocked(player) if h.get("id") == entry_id), None)
            if entry is None:
                raise KeyError("Measurement not found")
            if "value" in payload:
                value = self._parse_metric_value_unlocked(entry["metric"], payload.get("value"))
                if value in ("", None):
                    raise ValueError("Enter a value, or delete the measurement")
                entry["value"] = value
            if "date" in payload:
                entry["date"] = parse_measure_date(payload.get("date"))
            entry.pop("baseline", None)
            self._sync_metric_unlocked(player, entry["metric"])
            self._save()
            return {"player": public_player(player), "history": self._measurement_views(player)}

    def delete_measurement(self, player_id: str, entry_id: str, scope: set | None) -> dict:
        with self.lock:
            player = self._player_scoped_unlocked(player_id, scope)
            history = self._metric_history_unlocked(player)
            entry = next((h for h in history if h.get("id") == entry_id), None)
            if entry is None:
                raise KeyError("Measurement not found")
            history.remove(entry)
            self._sync_metric_unlocked(player, entry["metric"])
            self._save()
            return {"player": public_player(player), "history": self._measurement_views(player)}

    def team_measurements(self, team_id: str, scope: set | None) -> dict:
        with self.lock:
            team = self._team_unlocked(team_id)
            if scope is not None and team_id not in scope:
                raise KeyError("Team not found")
            players = sorted(
                (p for p in self.data["players"] if p.get("team_id") == team_id),
                key=lambda p: str(p.get("name") or "").casefold(),
            )
            had = sum(len(p.get("metric_history") or []) for p in players)
            rows = [
                {"id": p.get("id"), "name": p.get("name", ""), "number": p.get("number"), "position": p.get("position", ""),
                 "history": self._measurement_views(p)}
                for p in players
            ]
            if sum(len(p.get("metric_history") or []) for p in players) != had:
                self._save()
            return {
                "team_id": team_id,
                "team_name": team.get("name", ""),
                "show_metric_avg": bool(team.get("show_metric_avg")),
                "season_start": self._season_start_unlocked(team),
                "types": self._metric_types_unlocked(),
                "players": rows,
                "team_avg": self._team_metric_avg_unlocked(team_id),
            }

    def record_testing_day(self, team_id: str, payload: object, scope: set | None, by: str) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the testing day in the request body")
        day = parse_measure_date(payload.get("date"))
        rows = payload.get("rows")
        if not isinstance(rows, list) or len(rows) > MAX_TESTING_ROWS:
            raise ValueError("Send rows as a list of players and values")
        with self.lock:
            parsed = []
            for row in rows:
                if not isinstance(row, dict) or not isinstance(row.get("values"), dict):
                    raise ValueError("Each row needs a player and values")
                values = {}
                for key, raw in row["values"].items():
                    if self._metric_meta_unlocked(key) is None:
                        raise ValueError("Unknown measurement")
                    value = self._parse_metric_value_unlocked(key, raw)
                    if value not in ("", None):
                        values[key] = value
                if values:
                    parsed.append((str(row.get("player_id") or ""), values))
            if not parsed:
                raise ValueError("Enter at least one measurement")
            self._team_unlocked(team_id)
            if scope is not None and team_id not in scope:
                raise KeyError("Team not found")
            players = {p.get("id"): p for p in self.data["players"] if p.get("team_id") == team_id}
            if any(pid not in players for pid, _v in parsed):
                raise ValueError("One of the players isn't on this team; refresh and try again")
            count = 0
            for pid, values in parsed:
                for key, value in values.items():
                    self._add_measurement_unlocked(players[pid], key, value, day, by)
                    count += 1
            self._save()
        return {"saved": count, "players": len(parsed), "date": day}

    def set_metric_avg_visibility(self, team_id: str, payload: object, scope: set | None) -> dict:
        if not isinstance(payload, dict) or not isinstance(payload.get("show_metric_avg"), bool):
            raise ValueError("Send show_metric_avg as true or false")
        with self.lock:
            team = self._team_unlocked(team_id)
            if scope is not None and team_id not in scope:
                raise KeyError("Team not found")
            team["show_metric_avg"] = payload["show_metric_avg"]
            self._save()
            return {"team_id": team_id, "show_metric_avg": team["show_metric_avg"]}

    def _record_pr(self, player: dict, key: str, value: object) -> None:
        """Log a personal-record note when a metric beats its previous best."""
        meta = self._metric_meta_unlocked(key)
        if meta is None or not isinstance(value, (int, float)):
            return
        best_map = player.setdefault("metric_best", {})
        previous = best_map.get(key)
        higher = meta["higher_better"]
        # The first value entered is only a baseline, not a personal record —
        # there's nothing to beat yet, so record it silently.
        if not isinstance(previous, (int, float)):
            best_map[key] = value
            return
        is_pr = False
        delta = None
        if higher and value > previous:
            is_pr = True
            # Higher-is-better: positive gain (e.g. +2 MPH).
            delta = round(value - previous, 2)
        elif not higher and value < previous:
            is_pr = True
            # Lower-is-better (time): negative change showing the drop (e.g. -0.20 s).
            delta = round(value - previous, 2)
        if not is_pr:
            return
        best_map[key] = value
        note = {
            "id": new_id("pr"),
            "metric": key,
            "label": meta["label"],
            "unit": meta["unit"],
            "higher_better": higher,
            "value": value,
            "previous": previous if isinstance(previous, (int, float)) else None,
            "delta": delta,
            "created_at": utc_now(),
        }
        records = player.setdefault("records", [])
        records.insert(0, note)
        del records[MAX_RECORDS:]

    @property
    def player_photo_dir(self) -> Path:
        return self.path.parent / "player_photos"

    def _remove_player_photo(self, photo: dict | None) -> None:
        for key in ("stored", "thumb_stored"):
            stored = (photo or {}).get(key)
            if stored:
                (self.player_photo_dir / Path(stored).name).unlink(missing_ok=True)

    def _write_player_photo_file(self, data: bytes, kind: str) -> str:
        stored = f"{uuid.uuid4().hex}{PLAYER_PHOTO_TYPES[kind]}"
        tmp = self.player_photo_dir / f"{stored}.part"
        try:
            tmp.write_bytes(data)
            os.replace(tmp, self.player_photo_dir / stored)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        return stored

    def set_player_photo(
        self, player_id: str, data: bytes, by: str = "", thumb: bytes = b"", file_name: object = "",
        width: object = 0, height: object = 0,
    ) -> dict:
        """Attach (or replace) a player's photo. The original is kept untouched
        for websites and social posts; `thumb` is a small copy for the app."""
        if not data:
            raise ValueError("The file is empty")
        if len(data) > MAX_PLAYER_PHOTO_BYTES:
            raise ValueError(f"Photos can be at most {MAX_PLAYER_PHOTO_BYTES // (1024 * 1024)} MB")
        kind = sniff_image_type(data[:16])
        if kind not in PLAYER_PHOTO_TYPES:
            raise ValueError("Use a JPEG, PNG or WebP photo")
        thumb_kind = sniff_image_type(thumb[:16]) if thumb else None
        if thumb and (thumb_kind not in PLAYER_PHOTO_TYPES or len(thumb) > MAX_PLAYER_THUMB_BYTES):
            raise ValueError("The photo preview couldn't be made; try again")
        name = Path(str(file_name or "")).name.strip()[:200]
        dims = []
        for value in (width, height):
            try:
                number = int(value)
            except (TypeError, ValueError):
                number = 0
            dims.append(number if 0 < number <= 100_000 else 0)
        with self.lock:
            player = self._player_unlocked(player_id)
            self.player_photo_dir.mkdir(parents=True, exist_ok=True)
            stored = self._write_player_photo_file(data, kind)
            thumb_stored = self._write_player_photo_file(thumb, thumb_kind) if thumb else ""
            old = player.get("photo")
            player["photo"] = {
                "stored": stored,
                "type": kind,
                "size": len(data),
                "name": name,
                "width": dims[0],
                "height": dims[1],
                "thumb_stored": thumb_stored,
                "thumb_type": thumb_kind or "",
                "version": uuid.uuid4().hex[:12],
                "by": str(by)[:80],
                "at": utc_now(),
            }
            self._save()
            view = public_player(player)
        self._remove_player_photo(old)
        return view

    def remove_player_photo(self, player_id: str) -> dict:
        with self.lock:
            player = self._player_unlocked(player_id)
            old = player.pop("photo", None)
            if old:
                self._save()
            view = public_player(player)
        self._remove_player_photo(old)
        return view

    def player_photo(self, player_id: str, full: bool = False) -> tuple[Path, str, dict]:
        """The photo file, its content type and the photo record. Without
        `full`, the small copy is used when there is one."""
        with self.lock:
            player = self._player_unlocked(player_id)
            photo = dict(player.get("photo") or {})
            photo["player_name"] = player.get("name", "")
        if not photo.get("stored"):
            raise KeyError("No photo yet")
        use_thumb = not full and photo.get("thumb_stored")
        stored = photo["thumb_stored"] if use_thumb else photo["stored"]
        kind = photo.get("thumb_type") if use_thumb else photo.get("type")
        path = self.player_photo_dir / Path(stored).name
        if not path.is_file():
            raise KeyError("The photo is missing from the player_photos folder")
        return path, kind or "", photo

    def delete_player(self, player_id: str) -> None:
        with self.lock:
            self._remove_player_photo(self._player_unlocked(player_id).get("photo"))
            self._remove_saved_card_files(self._cards_unlocked()["saved"].pop(player_id, None))
            self.data["players"] = [
                player for player in self.data["players"] if player.get("id") != player_id
            ]
            self.data["ratings"] = [
                item for item in self.data["ratings"] if item.get("player_id") != player_id
            ]
            self.data["notes"] = [
                item for item in self.data["notes"] if item.get("player_id") != player_id
            ]
            self.data["activity"] = [
                item for item in self.data["activity"] if item.get("player_id") != player_id
            ]
            self._unlink_contacts_unlocked(player_id)
            # Drop alarms/messages aimed only at this player and prune read marks.
            self.data["alarms"] = [
                a for a in self.data["alarms"] if a.get("target") != player_id
            ]
            for alarm in self.data["alarms"]:
                if isinstance(alarm.get("reads"), list):
                    alarm["reads"] = [r for r in alarm["reads"] if r != player_id]
                if isinstance(alarm.get("acks"), list):
                    alarm["acks"] = [a for a in alarm["acks"] if a.get("player_id") != player_id]
                if alarm.get("target") == "players" and isinstance(alarm.get("target_ids"), list):
                    alarm["target_ids"] = [t for t in alarm["target_ids"] if t != player_id]
            gone_messages = [
                m for m in self.data["messages"]
                if m.get("audience") == "player" and m.get("recipient_id") == player_id
            ]
            self.data["messages"] = [
                m
                for m in self.data["messages"]
                if not (m.get("audience") == "player" and m.get("recipient_id") == player_id)
            ]
            for message in self.data["messages"]:
                if isinstance(message.get("reads"), list):
                    message["reads"] = [r for r in message["reads"] if r != player_id]
                for key in ("archived_by", "deleted_by"):
                    if isinstance(message.get(key), list):
                        message[key] = [r for r in message[key] if r != player_id]
                if isinstance(message.get("recipient_ids"), list):
                    message["recipient_ids"] = [r for r in message["recipient_ids"] if r != player_id]
                if isinstance(message.get("replies"), list):
                    message["replies"] = [r for r in message["replies"] if r.get("player_id") != player_id]
            self._save()
        self._remove_message_files(gone_messages)

    def add_rating(self, player_id: str, payload: dict) -> dict:
        score = parse_score(payload.get("score"))
        skill_id = payload.get("skill_id")
        if not isinstance(skill_id, str) or not SAFE_ID.match(skill_id):
            raise ValueError("Choose a skill")
        with self.lock:
            self._player_unlocked(player_id)
            if not any(skill.get("id") == skill_id for skill in self.data["skills"]):
                raise ValueError("Choose a skill")
            rating = {
                "id": new_id("rating"),
                "player_id": player_id,
                "skill_id": skill_id,
                "score": score,
                "created_at": utc_now(),
            }
            self.data["ratings"].append(rating)
            self._save()
            return dict(rating)

    def add_note(self, player_id: str, payload: dict) -> dict:
        text = clean_text(payload.get("text"), "Note", MAX_NOTE_LEN)
        category = payload.get("category")
        if category is None or (isinstance(category, str) and not category.strip()):
            category = DEFAULT_NOTE_CATEGORY
        elif category not in NOTE_CATEGORIES:
            raise ValueError("Unknown note category")
        with self.lock:
            self._player_unlocked(player_id)
            note = {
                "id": new_id("note"),
                "player_id": player_id,
                "text": text,
                "category": category,
                "created_at": utc_now(),
            }
            self.data["notes"].append(note)
            self._save()
            return dict(note)

    def add_activity(self, player_id: str, payload: dict) -> dict:
        text = clean_text(payload.get("text"), "Activity", MAX_ACTIVITY_LEN)
        with self.lock:
            self._player_unlocked(player_id)
            entry = {
                "id": new_id("act"),
                "player_id": player_id,
                "text": text,
                "created_at": utc_now(),
            }
            self.data["activity"].append(entry)
            # Keep only the most recent entries per player so the log stays bounded.
            own = [a for a in self.data["activity"] if a.get("player_id") == player_id]
            if len(own) > MAX_ACTIVITY:
                stale = {
                    id(a)
                    for a in sorted(own, key=lambda a: a.get("created_at", ""))[
                        : len(own) - MAX_ACTIVITY
                    ]
                }
                self.data["activity"] = [
                    a for a in self.data["activity"] if id(a) not in stale
                ]
            self._save()
            return dict(entry)

    def update_stats(self, player_id: str, payload: dict) -> dict:
        counts = parse_stat_counts(payload)
        with self.lock:
            player = self._player_unlocked(player_id)
            player["stats"] = counts
            self._save()
        return build_stats_view(counts)

    def update_note(self, note_id: str, payload: dict) -> dict:
        text = clean_text(payload.get("text") if isinstance(payload, dict) else None, "Note", MAX_NOTE_LEN)
        with self.lock:
            note = next((n for n in self.data["notes"] if n.get("id") == note_id), None)
            if note is None:
                raise KeyError("Note not found")
            note["text"] = text
            note["updated_at"] = utc_now()
            self._save()
            return dict(note)

    def delete_note(self, note_id: str) -> None:
        with self.lock:
            before = len(self.data["notes"])
            self.data["notes"] = [
                note for note in self.data["notes"] if note.get("id") != note_id
            ]
            if len(self.data["notes"]) == before:
                raise KeyError("Note not found")
            self._save()

    def add_drill(self, player_id: str, payload: dict) -> dict:
        fields = parse_drill(payload)
        with self.lock:
            player = self._player_unlocked(player_id)
            drills = player.setdefault("drills", [])
            if len(drills) >= MAX_DRILLS:
                raise ValueError(f"A player can have at most {MAX_DRILLS} drills")
            drill = {"id": new_id("drill"), **fields, "created_at": utc_now()}
            drills.append(drill)
            self._save()
            return dict(drill)

    def update_drill(self, player_id: str, drill_id: str, payload: dict) -> dict:
        fields = parse_drill(payload)
        with self.lock:
            player = self._player_unlocked(player_id)
            drill = next((d for d in player.get("drills", []) if d.get("id") == drill_id), None)
            if drill is None:
                raise KeyError("Drill not found")
            drill.update(fields)
            drill["updated_at"] = utc_now()
            self._save()
            return dict(drill)

    def delete_drill(self, player_id: str, drill_id: str) -> None:
        with self.lock:
            player = self._player_unlocked(player_id)
            drills = player.get("drills", [])
            remaining = [d for d in drills if d.get("id") != drill_id]
            if len(remaining) == len(drills):
                raise KeyError("Drill not found")
            player["drills"] = remaining
            self._save()

    # -- staff -------------------------------------------------------------
    # -- team information --------------------------------------------------
    # The single-team endpoints read and edit the first team, which is what the
    # header shows when there is only one.
    def get_team(self) -> dict:
        with self.lock:
            self._ensure_teams_unlocked()
            team = self.data["teams"][0]
            return {key: team.get(key, "") for key in ("name", "year", "season", "age_bracket", "play_year", "sport")}

    def set_team(self, payload: dict) -> dict:
        fields = parse_team(payload)
        with self.lock:
            self._ensure_teams_unlocked()
            if not fields["name"]:
                fields["name"] = self.data["teams"][0].get("name") or "My team"
            self.data["teams"][0].update(fields)
            self.data["team"] = dict(fields)
            self._save()
            return dict(fields)

    def _staff_unlocked(self, staff_id: str) -> dict:
        for member in self.data["staff"]:
            if member.get("id") == staff_id:
                return member
        raise KeyError("Staff member not found")

    def list_staff(self) -> list[dict]:
        with self.lock:
            return [public_staff(member) for member in self.data["staff"]]

    def add_staff(self, payload: dict, by_site_admin: bool = False) -> dict:
        fields = parse_staff(payload)
        member = {"id": new_id("staff"), **fields, "created_at": utc_now()}
        if isinstance(payload, dict) and payload.get("family_contact") is True:
            member["family_contact"] = True
        if parse_site_admin_flag(payload) is True:
            if not by_site_admin:
                raise PermissionError(SITE_ADMIN_GRANT_ONLY)
            if member["access_level"] not in STAFF_ADMIN_LEVELS:
                raise ValueError(SITE_ADMIN_NEEDS_FULL)
            member["site_admin"] = True
        # Optionally set a sign-in login at creation time. Staff sign in with
        # this username (grouped with the password in the form). A password with
        # no username keeps the legacy name-based login working.
        raw_username = payload.get("username") if isinstance(payload, dict) else None
        raw_password = payload.get("password") if isinstance(payload, dict) else None
        has_username = isinstance(raw_username, str) and bool(raw_username.strip())
        has_password = isinstance(raw_password, str) and bool(raw_password)
        clean_username = ""
        if has_username or has_password:
            secret = parse_login_password(raw_password)
            if has_username:
                clean_username = parse_login_username(raw_username)
                if clean_username.casefold() == ADMIN_USERNAME.casefold():
                    raise ValueError("That username is reserved")
        with self.lock:
            member["team_ids"] = self._team_ids_for_unlocked(
                payload.get("team_ids") if isinstance(payload, dict) else None
            )
            if has_username:
                if self._login_username_taken(clean_username.casefold()):
                    raise ValueError("That username is already taken")
                member["username"] = clean_username
            if has_username or has_password:
                member["password_hash"] = hash_password(secret)
            self.data["staff"].append(member)
            self._save()
            return public_staff(member)

    def update_staff_access(self, staff_id: str, access_level: object) -> dict:
        """Change a staff member's admin access level (Full-access action)."""
        level = clean_text(access_level, "Access level", 40)
        if level not in STAFF_ACCESS_LEVELS:
            raise ValueError("Choose an access level from the list")
        with self.lock:
            member = self._staff_unlocked(staff_id)
            member["access_level"] = level
            if level not in STAFF_ADMIN_LEVELS:
                member.pop("site_admin", None)
            self._save()
            return public_staff(member)

    def staff_site_admin(self, staff_id: str) -> bool:
        with self.lock:
            return staff_is_site_admin(next((m for m in self.data["staff"] if m.get("id") == staff_id), None))

    def site_admin_names(self) -> list[str]:
        """Who can change Site Admin settings, for the read-only banner."""
        with self.lock:
            return ["the main coach login"] + [m.get("name", "") for m in self.data["staff"] if staff_is_site_admin(m)]

    def update_staff(self, staff_id: str, payload: object, by_site_admin: bool = False) -> dict:
        """Update a staff member's name, role, access level, contact, teams and/or username.

        Only keys present in the payload are changed (a Full-access action from
        the Manage staff modal). Setting ``username`` to an empty string clears
        it, so the member falls back to name-based login. A non-empty username is
        validated for format, reserved names, and uniqueness across the shared
        login namespace (excluding this same member).
        """
        if not isinstance(payload, dict):
            raise ValueError("Send staff details in the request body")
        updates: dict = {}
        if "name" in payload:
            updates["name"] = clean_text(payload.get("name"), "Staff name", 80)
        if "role" in payload:
            updates["role"] = clean_text(payload.get("role"), "Role", 60)
        if "access_level" in payload:
            level = clean_text(payload.get("access_level"), "Access level", 40)
            if level not in STAFF_ACCESS_LEVELS:
                raise ValueError("Choose an access level from the list")
            updates["access_level"] = level
        if any(k in payload for k in ("contact", "email", "phone")):
            updates.update(staff_contact_fields(payload))
        if "family_contact" in payload:
            updates["family_contact"] = payload.get("family_contact") is True
        change_username = "username" in payload
        new_username = ""
        if change_username:
            raw = payload.get("username")
            text = raw.strip() if isinstance(raw, str) else ""
            if text:
                new_username = parse_login_username(text)
                if new_username.casefold() == ADMIN_USERNAME.casefold():
                    raise ValueError("That username is reserved")
        grant = parse_site_admin_flag(payload)
        with self.lock:
            member = self._staff_unlocked(staff_id)
            was_site_admin = staff_is_site_admin(member)
            if was_site_admin and not by_site_admin:
                raise PermissionError("Only a Site admin can change a Site admin's details")
            if grant is not None and grant != was_site_admin and not by_site_admin:
                raise PermissionError(SITE_ADMIN_GRANT_ONLY)
            level = updates.get("access_level", member.get("access_level"))
            if grant is True and level not in STAFF_ADMIN_LEVELS:
                raise ValueError(SITE_ADMIN_NEEDS_FULL)
            if "team_ids" in payload:
                updates["team_ids"] = self._team_ids_for_unlocked(payload.get("team_ids"))
            if change_username and new_username:
                if self._login_username_taken(
                    new_username.casefold(), exclude_staff=staff_id
                ):
                    raise ValueError("That username is already taken")
            for key, value in updates.items():
                member[key] = value
            # Dropping below Full access ends the role, so it never lingers
            # unseen and comes back if the level is raised again.
            if grant is True:
                member["site_admin"] = True
            elif grant is False or level not in STAFF_ADMIN_LEVELS:
                member.pop("site_admin", None)
            if change_username:
                if new_username:
                    member["username"] = new_username
                else:
                    member.pop("username", None)
            self._save()
            return public_staff(member)

    def set_staff_password(self, staff_id: str, password: object) -> dict:
        """Store only a salted hash of the staff member's access password."""
        secret = parse_staff_password(password)
        record = hash_password(secret)
        with self.lock:
            member = self._staff_unlocked(staff_id)
            member["password_hash"] = record
            self._save()
            return public_staff(member)

    def clear_staff_password(self, staff_id: str) -> dict:
        with self.lock:
            member = self._staff_unlocked(staff_id)
            member.pop("password_hash", None)
            self._save()
            return public_staff(member)

    def delete_staff(self, staff_id: str) -> None:
        with self.lock:
            before = len(self.data["staff"])
            self.data["staff"] = [
                member for member in self.data["staff"] if member.get("id") != staff_id
            ]
            if len(self.data["staff"]) == before:
                raise KeyError("Staff member not found")
            # Drop direct messages to this staff member, and take them off
            # messages sent to several staff.
            kept = []
            for m in self.data["messages"]:
                if m.get("audience") == "staff_member" and m.get("recipient_id") == staff_id:
                    continue
                if m.get("audience") == "staff_members" and staff_id in (m.get("recipient_ids") or []):
                    m["recipient_ids"] = [r for r in m["recipient_ids"] if r != staff_id]
                    if not m["recipient_ids"]:
                        continue
                kept.append(m)
            self.data["messages"] = kept
            self._save()

    # -- alarms (reminders to players, families, staff and contacts) --------
    @staticmethod
    def _alarm_sent(alarm: dict) -> bool:
        return alarm.get("status", "sent") == "sent"

    def _alarm_player_recipients_unlocked(self, alarm: dict) -> list[str]:
        target = alarm.get("target")
        players = self.data["players"]
        if target == "all":
            return [p.get("id") for p in players]
        if target == "team":
            return [p.get("id") for p in players if p.get("team_id") == alarm.get("team_id")]
        if target == "players":
            wanted = set(alarm.get("target_ids") or [])
            return [p.get("id") for p in players if p.get("id") in wanted]
        if target in ALARM_NON_PLAYER_TARGETS:
            return []
        return [p.get("id") for p in players if p.get("id") == target]

    def _alarm_staff_recipients_unlocked(self, alarm: dict) -> list[str]:
        if alarm.get("target") == "staff":
            return [s.get("id") for s in self.data["staff"]]
        if alarm.get("target") == "staff_members":
            wanted = set(alarm.get("target_ids") or [])
            return [s.get("id") for s in self.data["staff"] if s.get("id") in wanted]
        return []

    def _alarm_targets_player(self, alarm: dict, player_id: str) -> bool:
        if not self._alarm_sent(alarm):
            return False
        target = alarm.get("target")
        if target == "all":
            return True
        if target == "team":
            return bool(alarm.get("team_id")) and self._player_team_unlocked(player_id) == alarm.get("team_id")
        if target == "players":
            return player_id in (alarm.get("target_ids") or [])
        if target in ALARM_NON_PLAYER_TARGETS:
            return False
        return target == player_id

    def _alarm_targets_staff(self, alarm: dict, staff_id: str) -> bool:
        return self._alarm_sent(alarm) and staff_id in self._alarm_staff_recipients_unlocked(alarm)

    def _alarm_in_scope_unlocked(self, alarm: dict, scope: set | None) -> bool:
        """Team-limited staff see reminders for their teams, to staff, and to contacts."""
        if scope is None or alarm.get("target") in ALARM_NON_PLAYER_TARGETS:
            return True
        if alarm.get("target") == "team":
            return alarm.get("team_id") in scope
        team_of = {p.get("id"): p.get("team_id") for p in self.data["players"]}
        return any(team_of.get(pid) in scope for pid in self._alarm_player_recipients_unlocked(alarm))

    def _alarm_progress_unlocked(self, alarm: dict) -> dict:
        """Who it reached, who read or acknowledged it, and who is still waiting."""
        reads = set(alarm.get("reads") or [])
        acked_players = {a.get("player_id") for a in alarm.get("acks") or [] if a.get("player_id")}
        acked_staff = {a.get("staff_id") for a in alarm.get("acks") or [] if a.get("staff_id")}
        players = self._alarm_player_recipients_unlocked(alarm)
        staff = self._alarm_staff_recipients_unlocked(alarm)
        need_ack = bool(alarm.get("require_ack"))
        names = {p.get("id"): p.get("name", "") for p in self.data["players"]}
        staff_names = {s.get("id"): s.get("name", "") for s in self.data["staff"]}
        pending = []
        for pid in players:
            done = pid in acked_players if need_ack else (pid in reads or pid in acked_players)
            if not done:
                pending.append({"kind": "player", "id": pid, "name": names.get(pid, "")})
        for sid in staff:
            done = sid in acked_staff if need_ack else (f"staff:{sid}" in reads or sid in acked_staff)
            if not done:
                pending.append({"kind": "staff", "id": sid, "name": staff_names.get(sid, "")})
        total = len(players) + len(staff)
        return {
            "recipient_count": total,
            "read_count": len([p for p in players if p in reads or p in acked_players])
            + len([s for s in staff if f"staff:{s}" in reads or s in acked_staff]),
            "ack_count": len([p for p in players if p in acked_players]) + len([s for s in staff if s in acked_staff]),
            "pending": pending,
        }

    def list_alarms(self, viewer: str = "", scope: set | None = None) -> list[dict]:
        """Every reminder, newest first (coach management view), with how far
        it got. Each acknowledgement is flagged new until this viewer saw it."""
        staff_id = viewer.split(":", 1)[1] if viewer.startswith("staff:") else ""
        with self.lock:
            out = []
            for alarm in self.data["alarms"]:
                if not self._alarm_in_scope_unlocked(alarm, scope):
                    continue
                item = dict(alarm)
                item.setdefault("status", "sent")
                item["acks"] = [
                    {**{k: v for k, v in ack.items() if k != "seen_by"}, "new": viewer not in (ack.get("seen_by") or [])}
                    for ack in alarm.get("acks") or []
                ]
                if self._alarm_sent(alarm) and alarm.get("target") != "contacts":
                    item.update(self._alarm_progress_unlocked(alarm))
                if staff_id and self._alarm_targets_staff(alarm, staff_id):
                    item["for_me"] = True
                    item["read"] = f"staff:{staff_id}" in (alarm.get("reads") or [])
                    mine = next((a for a in alarm.get("acks") or [] if a.get("staff_id") == staff_id), None)
                    item["acknowledged_at"] = mine.get("at", "") if mine else ""
                item.pop("reads", None)
                out.append(item)
            return sorted(out, key=lambda a: a.get("sent_at") or a.get("send_at") or a.get("created_at", ""), reverse=True)

    def mark_alarm_acks_seen(self, viewer: str) -> None:
        with self.lock:
            changed = False
            for alarm in self.data["alarms"]:
                for ack in alarm.get("acks") or []:
                    seen = ack.setdefault("seen_by", [])
                    if viewer not in seen:
                        seen.append(viewer)
                        changed = True
            if changed:
                self._save()

    def acknowledge_alarm(self, alarm_id: str, player_id: str, by_name: str, by_role: str) -> dict:
        """Record that a player's family acknowledged a reminder (once per player)."""
        with self.lock:
            alarm = next((a for a in self.data["alarms"] if a.get("id") == alarm_id), None)
            if not alarm or not self._alarm_targets_player(alarm, player_id):
                raise KeyError("Reminder not found")
            acks = alarm.setdefault("acks", [])
            ack = next((a for a in acks if a.get("player_id") == player_id), None)
            if ack is None:
                player = self._player_unlocked(player_id)
                ack = {
                    "player_id": player_id,
                    "player_name": player.get("name", ""),
                    "by_name": by_name or player.get("name", ""),
                    "by_role": by_role,
                    "at": utc_now(),
                    "seen_by": [],
                }
                acks.append(ack)
            reads = alarm.setdefault("reads", [])
            if player_id not in reads:
                reads.append(player_id)
            self._save()
            return {"id": alarm_id, "acknowledged_at": ack["at"]}

    def acknowledge_alarm_staff(self, alarm_id: str, staff_id: str) -> dict:
        with self.lock:
            alarm = next((a for a in self.data["alarms"] if a.get("id") == alarm_id), None)
            if not alarm or not self._alarm_targets_staff(alarm, staff_id):
                raise KeyError("Reminder not found")
            acks = alarm.setdefault("acks", [])
            ack = next((a for a in acks if a.get("staff_id") == staff_id), None)
            if ack is None:
                member = next((s for s in self.data["staff"] if s.get("id") == staff_id), {})
                ack = {
                    "staff_id": staff_id,
                    "by_name": member.get("name", "Staff"),
                    "by_role": "staff",
                    "at": utc_now(),
                    "seen_by": [f"staff:{staff_id}"],
                }
                acks.append(ack)
            reads = alarm.setdefault("reads", [])
            if f"staff:{staff_id}" not in reads:
                reads.append(f"staff:{staff_id}")
            self._save()
            return {"id": alarm_id, "acknowledged_at": ack["at"]}

    def mark_staff_alarms_read(self, staff_id: str) -> None:
        with self.lock:
            changed = False
            for alarm in self.data["alarms"]:
                if not self._alarm_targets_staff(alarm, staff_id):
                    continue
                reads = alarm.setdefault("reads", [])
                if f"staff:{staff_id}" not in reads:
                    reads.append(f"staff:{staff_id}")
                    changed = True
            if changed:
                self._save()

    def _alarm_audience_unlocked(self, payload: dict, scope: set | None) -> dict:
        """The target fields of a new reminder, checked against the data and
        the sender's teams."""
        target = payload.get("target")
        if target in (None, "", "all"):
            if scope is not None:
                raise PermissionError("Pick one of your own teams")
            return {"target": "all", "target_name": "All players and families"}
        if target == "team":
            team = next((t for t in self.data["teams"] if t.get("id") == payload.get("team_id")), None)
            if not team:
                raise ValueError("Choose a valid team")
            if scope is not None and team.get("id") not in scope:
                raise PermissionError("Pick one of your own teams")
            return {"target": "team", "team_id": team["id"], "target_name": f"{team.get('name', 'Team')} players and families"}
        if target == "staff":
            return {"target": "staff", "target_name": "All staff"}
        wanted = payload.get("target_ids")
        if target in ("players", "staff_members", "contacts"):
            if not isinstance(wanted, list) or not wanted:
                raise ValueError("Choose at least one person")
            if len(wanted) > ALARM_MAX_PICKED:
                raise ValueError(f"Choose up to {ALARM_MAX_PICKED} people")
        if target == "players":
            by_id = {p.get("id"): p for p in self.data["players"]}
            picked = []
            for pid in wanted:
                player = by_id.get(pid)
                if not player:
                    raise ValueError("Choose a valid player")
                if scope is not None and player.get("team_id") not in scope:
                    raise PermissionError("Pick players on your own teams")
                if pid not in picked:
                    picked.append(pid)
            return {"target": "players", "target_ids": picked, "target_name": self._names_label([by_id[p].get("name", "") for p in picked])}
        if target == "staff_members":
            by_id = {s.get("id"): s for s in self.data["staff"]}
            picked = []
            for sid in wanted:
                if sid not in by_id:
                    raise ValueError("Choose a valid staff member")
                if sid not in picked:
                    picked.append(sid)
            return {"target": "staff_members", "target_ids": picked, "target_name": self._names_label([by_id[s].get("name", "") for s in picked])}
        if target == "contacts":
            by_id = {c.get("id"): c for c in self.data["contacts"]}
            picked = []
            for cid in wanted:
                if cid not in by_id:
                    raise ValueError("Choose a valid contact")
                if cid not in picked:
                    picked.append(cid)
            return {"target": "contacts", "target_ids": picked, "target_name": self._names_label([by_id[c].get("name", "") for c in picked])}
        player = next((p for p in self.data["players"] if p.get("id") == target), None)
        if not player:
            raise ValueError("Choose a valid player")
        if scope is not None and player.get("team_id") not in scope:
            raise PermissionError("Pick players on your own teams")
        return {"target": target, "target_name": player.get("name", "")}

    @staticmethod
    def _names_label(names: list[str]) -> str:
        return ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")

    def add_alarm(self, payload: dict, scope: set | None = None, by: str = "") -> dict:
        text = clean_text(payload.get("text"), "Reminder", MAX_ALARM_LEN)
        now = datetime.now(timezone.utc)
        send_at = None
        if payload.get("send_at"):
            send_at = parse_utc(payload.get("send_at"))
            if not send_at:
                raise ValueError("Choose when to send it")
            if send_at > now + timedelta(days=ALARM_MAX_AHEAD_DAYS):
                raise ValueError(f"Schedule it within {ALARM_MAX_AHEAD_DAYS} days")
        scheduled = bool(send_at and send_at > now + timedelta(seconds=30))
        repeat = None
        raw_repeat = payload.get("repeat")
        if isinstance(raw_repeat, dict) and raw_repeat.get("every"):
            if raw_repeat.get("every") not in ALARM_REPEATS:
                raise ValueError("Repeat daily or weekly")
            until = str(raw_repeat.get("until") or "")
            try:
                until_day = datetime.strptime(until, "%Y-%m-%d").date()
            except ValueError:
                raise ValueError("Choose when the reminder stops repeating") from None
            first = (send_at or now).date()
            if until_day < first:
                raise ValueError("The repeat end date is before the first reminder")
            if until_day > first + timedelta(days=ALARM_MAX_AHEAD_DAYS):
                raise ValueError(f"Repeat for up to {ALARM_MAX_AHEAD_DAYS} days")
            repeat = {"every": raw_repeat["every"], "until": until}
        follow_up = payload.get("follow_up_days") or 0
        if follow_up not in ALARM_FOLLOW_UP_DAYS:
            raise ValueError("Choose when to follow up")
        require_ack = payload.get("require_ack") is True
        if follow_up and not require_ack:
            raise ValueError("Follow-ups need the reminder to ask for an acknowledgement")
        notify = payload.get("notify") is True
        jobs: list = []
        with self.lock:
            audience = self._alarm_audience_unlocked(payload, scope)
            if audience["target"] == "contacts":
                notify = True
                if not (self.notifier.email_ready or self.notifier.text_ready):
                    raise ValueError("Set up email or texting in Admin → Email & texting to remind contacts")
            if audience["target"] == "contacts" and follow_up:
                raise ValueError("Contacts don't sign in, so they can't acknowledge a reminder")
            event = None
            if payload.get("event_id"):
                event = next((e for e in self.data["events"] if e.get("id") == payload.get("event_id")), None)
                if not event:
                    raise ValueError("That event is no longer on the schedule")
            alarm = {
                "id": new_id("alarm"),
                "text": text,
                **audience,
                "created_at": utc_now(),
                "created_by": by or "Coach",
                "status": "scheduled" if scheduled else "sent",
                "reads": [],
                "require_ack": require_ack,
                "notify": notify,
            }
            if scheduled:
                alarm["send_at"] = send_at.replace(microsecond=0).isoformat()
            else:
                alarm["sent_at"] = utc_now()
            if repeat:
                alarm["repeat"] = repeat
            if follow_up:
                alarm["follow_up_days"] = follow_up
            if event:
                alarm["event_id"] = event["id"]
                alarm["event_title"] = event.get("title", "")
            if not scheduled:
                jobs = self._alarm_send_unlocked(alarm)
                self._alarm_schedule_next_unlocked(alarm, now)
            self.data["alarms"].append(alarm)
            self._trim_alarms_unlocked()
            self._save()
            view = dict(alarm)
            view.pop("reads", None)
        if jobs:
            self._run_deliveries(alarm["id"], jobs, "alarms")
        return view

    def _trim_alarms_unlocked(self) -> None:
        if len(self.data["alarms"]) > MAX_BROADCASTS:
            keep_scheduled = [a for a in self.data["alarms"] if not self._alarm_sent(a)]
            sent = [a for a in self.data["alarms"] if self._alarm_sent(a)]
            sent = sent[-max(0, MAX_BROADCASTS - len(keep_scheduled)):] if MAX_BROADCASTS > len(keep_scheduled) else []
            self.data["alarms"] = sorted(sent + keep_scheduled, key=lambda a: a.get("created_at", ""))

    def _alarm_send_unlocked(self, alarm: dict, only: set | None = None) -> list:
        """Mark the reminder sent and return its email and text jobs."""
        alarm["status"] = "sent"
        alarm.setdefault("sent_at", utc_now())
        if not alarm.get("notify"):
            return []
        jobs = self._alarm_delivery_jobs_unlocked(alarm, only)
        alarm["delivery"] = {
            "email": sum(1 for j in jobs if j[0] == "email"),
            "text": sum(1 for j in jobs if j[0] == "text"),
            "sent": 0,
            "failed": 0,
            "done": not jobs,
        }
        return jobs

    def _alarm_delivery_jobs_unlocked(self, alarm: dict, only: set | None = None) -> list[tuple[str, str, str, str]]:
        """(channel, address, subject, body) for everyone the reminder emails or
        texts: opted-in family contacts of its players, staff by the contact
        on file, and each picked contact. `only` limits it to those player or
        staff ids (a follow-up to the people who haven't answered)."""
        club = self._branding_name_unlocked()
        sender = alarm.get("created_by") or "Coach"
        subject = f"Reminder from {sender}, {club}"
        footer = f"\n\nFrom {sender}, {club}."
        link = self._app_link_unlocked("alarms")
        if alarm.get("require_ack") and alarm.get("target") != "contacts":
            footer += f" Please acknowledge it in the team app: {link}" if link else " Please sign in to the team app to acknowledge it."
        elif link and alarm.get("target") != "contacts":
            footer += f" See it in the team app: {link}"
        text = f"Reminder: {alarm['text']}"
        if len(text) > MAX_TEXT_LEN:
            text = text[: MAX_TEXT_LEN - 20].rstrip() + "… (more in the app)"
        email_ok, text_ok = self.notifier.email_ready, self.notifier.text_ready
        jobs: list[tuple[str, str, str, str]] = []
        seen: set[str] = set()

        def add(email: str, phone: object) -> None:
            if email and email_ok and EMAIL_RE.match(email):
                key = "email:" + email.casefold()
                if key not in seen:
                    seen.add(key)
                    jobs.append(("email", email, subject, f"Reminder: {alarm['text']}" + footer))
            number = sms_number(phone)
            if number and text_ok:
                key = "text:" + number
                if key not in seen:
                    seen.add(key)
                    jobs.append(("text", number, "", text))

        players = set(self._alarm_player_recipients_unlocked(alarm))
        if only is not None:
            players &= only
        if players:
            for contact in self.data["contacts"]:
                if self._contact_kind(contact) != "family" or not players.intersection(contact.get("player_ids") or []):
                    continue
                add(contact.get("email", "") if contact.get("notify_email") else "", contact.get("phone") if contact.get("notify_text") else "")
        staff = set(self._alarm_staff_recipients_unlocked(alarm))
        if only is not None:
            staff &= only
        for member in self.data["staff"]:
            if member.get("id") in staff:
                add(*staff_reach(member))
        if alarm.get("target") == "contacts":
            wanted = set(alarm.get("target_ids") or [])
            for contact in self.data["contacts"]:
                if contact.get("id") in wanted:
                    add(contact.get("email", ""), contact.get("phone"))
        return jobs

    def _alarm_schedule_next_unlocked(self, alarm: dict, now: datetime) -> None:
        """For a repeating reminder that just went out, queue the next one."""
        repeat = alarm.get("repeat")
        if not repeat or alarm.get("next_id"):
            return
        step = timedelta(days=1 if repeat.get("every") == "day" else 7)
        base = parse_utc(alarm.get("send_at")) or parse_utc(alarm.get("sent_at")) or now
        nxt = base + step
        while nxt <= now:
            nxt += step
        try:
            until = datetime.strptime(repeat.get("until", ""), "%Y-%m-%d").date()
        except ValueError:
            return
        if nxt.date() > until:
            return
        copy = {
            k: v for k, v in alarm.items()
            if k not in ("id", "sent_at", "reads", "acks", "delivery", "nudges", "follow_up_sent_at", "next_id", "status", "send_at")
        }
        copy.update({
            "id": new_id("alarm"),
            "status": "scheduled",
            "send_at": nxt.replace(microsecond=0).isoformat(),
            "reads": [],
            "series_id": alarm.get("series_id") or alarm["id"],
            "created_at": utc_now(),
        })
        alarm["next_id"] = copy["id"]
        self.data["alarms"].append(copy)

    def _alarm_nudge_unlocked(self, alarm: dict, by: str) -> tuple[int, list]:
        """Remind everyone who hasn't acknowledged (or read) it yet: it shows
        as new again in their app, and is emailed or texted if the original was."""
        if not self._alarm_sent(alarm):
            raise ValueError("This reminder hasn't gone out yet")
        if alarm.get("target") == "contacts":
            raise ValueError("Contacts don't sign in, so there's no one to follow up with in the app")
        pending = self._alarm_progress_unlocked(alarm)["pending"]
        if not pending:
            return 0, []
        ids = {p["id"] for p in pending}
        reads = alarm.get("reads") or []
        alarm["reads"] = [r for r in reads if r not in ids and r.removeprefix("staff:") not in ids]
        alarm.setdefault("nudges", []).append({"at": utc_now(), "by": by, "count": len(pending)})
        jobs = self._alarm_delivery_jobs_unlocked(alarm, ids) if alarm.get("notify") else []
        return len(pending), jobs

    def nudge_alarm(self, alarm_id: str, scope: set | None, by: str) -> dict:
        with self.lock:
            alarm = next((a for a in self.data["alarms"] if a.get("id") == alarm_id), None)
            if not alarm or not self._alarm_in_scope_unlocked(alarm, scope):
                raise KeyError("Reminder not found")
            count, jobs = self._alarm_nudge_unlocked(alarm, by or "Coach")
            if count:
                self._save()
        if jobs:
            self._run_deliveries(alarm_id, jobs, "alarms")
        return {"id": alarm_id, "reminded": count, "email": sum(1 for j in jobs if j[0] == "email"), "text": sum(1 for j in jobs if j[0] == "text")}

    def send_alarm_now(self, alarm_id: str, scope: set | None) -> dict:
        with self.lock:
            alarm = next((a for a in self.data["alarms"] if a.get("id") == alarm_id), None)
            if not alarm or not self._alarm_in_scope_unlocked(alarm, scope):
                raise KeyError("Reminder not found")
            if self._alarm_sent(alarm):
                raise ValueError("This reminder already went out")
            now = datetime.now(timezone.utc)
            alarm["sent_at"] = utc_now()
            jobs = self._alarm_send_unlocked(alarm)
            self._alarm_schedule_next_unlocked(alarm, now)
            self._save()
            view = dict(alarm)
            view.pop("reads", None)
        if jobs:
            self._run_deliveries(alarm_id, jobs, "alarms")
        return view

    # -- fees and payments --------------------------------------------------
    # Only the organization account (the coach login) manages fees; families
    # see and pay their own. Amounts are whole cents. A fee's installments
    # add up to its per-player amount; a player's discounts scale them down.
    def _fees_unlocked(self) -> list[dict]:
        fees = self.data.get("fees")
        if not isinstance(fees, list):
            fees = self.data["fees"] = []
        return fees

    def _payments_unlocked(self) -> list[dict]:
        payments = self.data.get("payments")
        if not isinstance(payments, list):
            payments = self.data["payments"] = []
        return payments

    def _fee_settings_unlocked(self) -> dict:
        settings = self.data.get("fee_settings")
        if not isinstance(settings, dict):
            settings = self.data["fee_settings"] = {}
        settings.setdefault("methods", {})
        settings.setdefault("remind_before_days", 3)
        settings.setdefault("overdue_every_days", 7)
        sibling = settings.get("sibling")
        if not isinstance(sibling, dict):
            sibling = settings["sibling"] = {"kind": "percent", "value": 10}
        sibling.setdefault("order", "oldest")
        settings.setdefault("card_fee", {"mode": "absorb", "percent": 2.9, "fixed": 30})
        settings.setdefault("links", [])
        settings.setdefault("receipts", True)
        if not isinstance(settings.get("family_visible"), bool):
            settings["family_visible"] = True
        if settings.get("staff_view") not in FEE_STAFF_VIEWS:
            settings["staff_view"] = "status"
        return settings

    def fees_family_visible(self) -> bool:
        with self.lock:
            return self._fee_settings_unlocked()["family_visible"]

    def _fee_settings_view_unlocked(self, org: bool) -> dict:
        s = self._fee_settings_unlocked()
        view = {
            "methods": {k: v for k, v in (s.get("methods") or {}).items() if k in FEE_APP_METHODS and v},
            "instructions": s.get("instructions", ""),
            "card_ready": bool(s.get("stripe_key")),
            "card_fee": dict(s.get("card_fee") or {}),
            "links": [dict(link) for link in s.get("links") or []],
            "sibling": dict(s.get("sibling") or {}),
            "family_visible": s["family_visible"],
        }
        if org:
            view["receipts"] = bool(s.get("receipts", True))
            view["staff_view"] = s["staff_view"]
            view["remind_before_days"] = s.get("remind_before_days", 3)
            view["overdue_every_days"] = s.get("overdue_every_days", 7)
            key = str(s.get("stripe_key") or "")
            view["stripe_key_hint"] = f"…{key[-4:]}" if key else ""
        return view

    def update_fee_settings(self, payload: object) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the settings in the request body")
        with self.lock:
            s = self._fee_settings_unlocked()
            if "methods" in payload:
                methods = payload.get("methods")
                if not isinstance(methods, dict):
                    raise ValueError("Payment apps must be a list of handles")
                clean = {}
                for key, value in methods.items():
                    if key not in FEE_APP_METHODS:
                        raise ValueError("Unknown payment app")
                    text = str(value or "").strip()
                    if len(text) > 120:
                        raise ValueError("Payment handles must be 120 characters or fewer")
                    if text:
                        clean[key] = text
                s["methods"] = clean
            if "instructions" in payload:
                s["instructions"] = parse_optional_notes(payload.get("instructions"))
            for key in ("remind_before_days", "overdue_every_days"):
                if key in payload:
                    value = payload.get(key)
                    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 60:
                        raise ValueError("Reminder days must be between 0 and 60")
                    s[key] = value
            if "sibling" in payload:
                s["sibling"] = parse_sibling_discount(payload.get("sibling"), with_order=True)
            if "card_fee" in payload:
                card = payload.get("card_fee")
                if not isinstance(card, dict) or card.get("mode") not in ("absorb", "add"):
                    raise ValueError("Choose whether the organization or the family pays the card fee")
                percent = card.get("percent", 2.9)
                if not isinstance(percent, (int, float)) or isinstance(percent, bool) or not 0 <= percent <= 10:
                    raise ValueError("The card fee percent must be 0 to 10")
                fixed = parse_money(card.get("fixed", "0.30"), "Card fee per payment")
                if fixed > 500:
                    raise ValueError("The card fee per payment must be $5.00 or less")
                s["card_fee"] = {"mode": card["mode"], "percent": round(float(percent), 2), "fixed": fixed}
            if "links" in payload:
                links = payload.get("links")
                if not isinstance(links, list) or len(links) > MAX_FEE_LINKS:
                    raise ValueError(f"Add up to {MAX_FEE_LINKS} payment links")
                clean_links = []
                for link in links:
                    if not isinstance(link, dict):
                        raise ValueError("Each payment link needs a name and web address")
                    label = clean_text(link.get("label"), "Payment link name", 40)
                    url = str(link.get("url") or "").strip()
                    if len(url) > 500 or not re.fullmatch(r"https://[^\s<>\"']+", url):
                        raise ValueError(f"{label}: use a web address that starts with https://")
                    clean_links.append({"id": str(link.get("id") or "") if re.fullmatch(ID_RE, str(link.get("id") or "")) else new_id("link"), "label": label, "url": url})
                s["links"] = clean_links
            if "staff_view" in payload:
                if payload["staff_view"] not in FEE_STAFF_VIEWS:
                    raise ValueError("Choose what view-only staff can see")
                s["staff_view"] = payload["staff_view"]
            if "family_visible" in payload:
                if not isinstance(payload["family_visible"], bool):
                    raise ValueError("Showing fees to families must be on or off")
                s["family_visible"] = payload["family_visible"]
            if "receipts" in payload:
                if not isinstance(payload["receipts"], bool):
                    raise ValueError("Receipts must be on or off")
                s["receipts"] = payload["receipts"]
            if "stripe_key" in payload:
                key = str(payload.get("stripe_key") or "").strip()
                if key and not re.fullmatch(r"(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{8,200}", key):
                    raise ValueError("Paste the Stripe secret key that starts with sk_live_ or sk_test_")
                s["stripe_key"] = key
            self._save()
            return self._fee_settings_view_unlocked(True)

    def _fee_fields_unlocked(self, payload: dict, current: dict | None = None) -> dict:
        title = clean_text(payload.get("title", (current or {}).get("title")), "Fee name", MAX_FEE_TITLE_LEN)
        kind = payload.get("kind", (current or {}).get("kind", "dues"))
        if kind not in ("dues", "one_off"):
            raise ValueError("Choose dues or a one-off fee")
        target = payload.get("target", (current or {}).get("target", "team"))
        team_id = ""
        player_ids: list[str] = []
        if target == "team":
            team_id = str(payload.get("team_id", (current or {}).get("team_id")) or "")
            if not any(t.get("id") == team_id for t in self.data["teams"]):
                raise ValueError("Choose a team")
        elif target == "players":
            wanted = payload.get("player_ids", (current or {}).get("player_ids"))
            known = {p.get("id") for p in self.data["players"]}
            if not isinstance(wanted, list) or not wanted or any(pid not in known for pid in wanted):
                raise ValueError("Choose at least one player")
            player_ids = list(dict.fromkeys(wanted))
        else:
            raise ValueError("Charge a team or chosen players")
        amount = parse_money(payload["amount"], "Amount") if "amount" in payload or not current else int(current["amount"])
        if amount <= 0:
            raise ValueError("Enter an amount above $0")
        raw = payload.get("installments")
        if raw is None and current:
            raw = [{"due": i["due"], "amount": f"{i['amount'] / 100:.2f}"} for i in current["installments"]] if amount == current.get("amount") else None
        if raw is None:
            raw = [{"due": payload.get("due"), "amount": f"{amount / 100:.2f}"}]
        if not isinstance(raw, list) or not raw or len(raw) > MAX_FEE_INSTALLMENTS:
            raise ValueError(f"Use 1 to {MAX_FEE_INSTALLMENTS} installments")
        if kind == "one_off" and len(raw) > 1:
            raise ValueError("One-off fees have a single due date")
        old = {i["due"]: i["id"] for i in (current or {}).get("installments") or []}
        installments = []
        for item in raw:
            if not isinstance(item, dict):
                raise ValueError("Each installment needs a due date and amount")
            due = parse_event_date(item.get("due"), "Due date")
            part = parse_money(item.get("amount"), "Installment amount")
            if part <= 0:
                raise ValueError("Each installment needs an amount above $0")
            installments.append({"id": old.get(due) or new_id("inst"), "due": due, "amount": part})
        installments.sort(key=lambda i: i["due"])
        if len({i["due"] for i in installments}) != len(installments):
            raise ValueError("Give each installment its own due date")
        if sum(i["amount"] for i in installments) != amount:
            raise ValueError(f"The installments add up to {money_text(sum(i['amount'] for i in installments))}, not {money_text(amount)}")
        family = payload.get("family_discount", (current or {}).get("family_discount", False))
        if not isinstance(family, bool):
            raise ValueError("Family discount must be on or off")
        sibling = payload.get("sibling", (current or {}).get("sibling"))
        if sibling is not None:
            sibling = parse_sibling_discount(sibling)
        return {
            "title": title,
            "kind": kind,
            "target": target,
            "team_id": team_id,
            "player_ids": player_ids,
            "amount": amount,
            "installments": installments,
            "family_discount": family,
            "sibling": sibling,
            "notes": parse_optional_notes(payload.get("notes", (current or {}).get("notes"))),
        }

    def _fee_unlocked(self, fee_id: str) -> dict:
        fee = next((f for f in self._fees_unlocked() if f.get("id") == fee_id), None)
        if fee is None:
            raise KeyError("Fee not found")
        return fee

    def _fee_players_unlocked(self, fee: dict) -> list[dict]:
        if fee.get("target") == "team":
            players = [p for p in self.data["players"] if p.get("team_id") == fee.get("team_id")]
        else:
            wanted = set(fee.get("player_ids") or [])
            players = [p for p in self.data["players"] if p.get("id") in wanted]
        return sorted(players, key=lambda p: str(p.get("name") or "").casefold())

    def _families_unlocked(self) -> dict[str, str]:
        """Player id -> family key; players sharing a family contact share a key."""
        parent: dict[str, str] = {}

        def find(x: str) -> str:
            while parent.setdefault(x, x) != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for contact in self.data["contacts"]:
            if self._contact_kind(contact) != "family":
                continue
            ids = [pid for pid in contact.get("player_ids") or [] if pid]
            for pid in ids[1:]:
                parent[find(pid)] = find(ids[0])
        return {pid: find(pid) for pid in list(parent)}

    def _sibling_ranks_unlocked(self, order: str) -> dict[str, int]:
        """Player id -> place among their brothers and sisters (0 pays full).
        Ranked across the whole family, so a younger sibling on another team
        still gets the discount."""
        families = self._families_unlocked()
        groups: dict[str, list[dict]] = {}
        for player in self.data["players"]:
            fam = families.get(player.get("id"))
            if fam:
                groups.setdefault(fam, []).append(player)

        def key(p: dict) -> tuple:
            name = str(p.get("name") or "").casefold()
            year = str(p.get("grad_year") or "")
            if order == "alpha" or not year.isdigit():
                return (1 if order != "alpha" else 0, 0, name)
            return (0, int(year) if order == "oldest" else -int(year), name)

        ranks: dict[str, int] = {}
        for members in groups.values():
            for place, player in enumerate(sorted(members, key=key)):
                ranks[player.get("id")] = place
        return ranks

    def _fee_lines_unlocked(self, fee: dict, today: str) -> list[dict]:
        players = self._fee_players_unlocked(fee)
        org_sibling = self._fee_settings_unlocked().get("sibling") or {}
        sibling = fee.get("sibling") or org_sibling
        ranks = self._sibling_ranks_unlocked(org_sibling.get("order", "oldest")) if fee.get("family_discount") else {}
        adjust = fee.get("adjustments") or {}
        paid_by: dict[str, int] = {}
        reported_by: dict[str, int] = {}
        stale = datetime.now(timezone.utc) - timedelta(seconds=CARD_SESSION_SECONDS + 300)
        for pay in self._payments_unlocked():
            if pay.get("fee_id") != fee.get("id"):
                continue
            if pay.get("status") == "card_pending" and (parse_utc(pay.get("at")) or stale) <= stale:
                continue
            if pay.get("status") == "confirmed":
                paid_by[pay["player_id"]] = paid_by.get(pay["player_id"], 0) + pay["amount"]
            elif pay.get("status") in ("reported", "card_pending"):
                reported_by[pay["player_id"]] = reported_by.get(pay["player_id"], 0) + pay["amount"]
        lines = []
        for player in players:
            pid = player.get("id")
            base = fee["amount"]
            adj = adjust.get(pid) or {}
            sibling_off = 0
            place = ranks.get(pid, 0)
            if place:
                value = sibling.get("value") or 0
                if place >= 2 and sibling.get("value3") is not None:
                    value = sibling.get("value3") or 0
                if sibling.get("kind") == "amount":
                    sibling_off = min(base, int(value))
                else:
                    sibling_off = min(base, round(base * float(value) / 100))
            other_off = min(base - sibling_off, int(adj.get("discount") or 0))
            due_total = 0 if adj.get("waived") else max(0, base - sibling_off - other_off)
            paid = paid_by.get(pid, 0)
            left = paid
            parts = []
            running = 0
            for i, inst in enumerate(fee["installments"]):
                if i == len(fee["installments"]) - 1:
                    share = due_total - running
                else:
                    share = round(inst["amount"] * due_total / base) if base else 0
                running += share
                covered = min(left, share)
                left -= covered
                remaining = share - covered
                status = "paid" if remaining <= 0 else "overdue" if inst["due"] < today else "due"
                parts.append({"id": inst["id"], "due": inst["due"], "amount": share, "paid": covered, "remaining": remaining, "status": status})
            balance = max(0, due_total - paid)
            if adj.get("waived"):
                status = "waived"
            elif balance <= 0:
                status = "paid"
            elif any(p["status"] == "overdue" for p in parts):
                status = "overdue"
            elif paid:
                status = "partial"
            else:
                status = "due"
            next_due = next((p for p in parts if p["remaining"] > 0), None)
            lines.append({
                "player_id": pid,
                "player_name": player.get("name", ""),
                "number": player.get("number"),
                "team_id": player.get("team_id"),
                "base": base,
                "sibling_discount": sibling_off,
                "sibling_place": place + 1 if ranks.get(pid) is not None and fee.get("family_discount") else 0,
                "discount": other_off,
                "discount_note": adj.get("note", ""),
                "waived": bool(adj.get("waived")),
                "due_total": due_total,
                "paid": paid,
                "credit": max(0, paid - due_total),
                "awaiting": reported_by.get(pid, 0),
                "balance": balance,
                "status": status,
                "next_due": next_due["due"] if next_due else "",
                "next_amount": next_due["remaining"] if next_due else 0,
                "overdue_amount": sum(p["remaining"] for p in parts if p["status"] == "overdue"),
                "installments": parts,
            })
        return lines

    def _payment_view_unlocked(self, pay: dict) -> dict:
        fee = next((f for f in self._fees_unlocked() if f.get("id") == pay.get("fee_id")), {})
        player = next((p for p in self.data["players"] if p.get("id") == pay.get("player_id")), {})
        return {
            **{k: pay.get(k) for k in ("id", "fee_id", "player_id", "amount", "method", "provider", "surcharge", "date", "note", "status", "by", "at", "reported_by", "confirmed_by", "delivery")},
            "fee_title": fee.get("title", ""),
            "player_name": player.get("name", ""),
        }

    def _fee_view_unlocked(self, fee: dict, today: str, lines: list[dict] | None = None) -> dict:
        lines = self._fee_lines_unlocked(fee, today) if lines is None else lines
        team = next((t for t in self.data["teams"] if t.get("id") == fee.get("team_id")), {})
        return {
            **{k: fee.get(k) for k in ("id", "title", "kind", "target", "team_id", "player_ids", "amount", "installments", "family_discount", "sibling", "notes", "archived", "created_at", "by")},
            "team_name": team.get("name", ""),
            "lines": lines,
            "expected": sum(l["due_total"] for l in lines),
            "collected": sum(min(l["paid"], l["due_total"]) for l in lines),
            "outstanding": sum(l["balance"] for l in lines),
            "overdue": sum(l["overdue_amount"] for l in lines),
            "counts": {s: sum(1 for l in lines if l["status"] == s) for s in ("paid", "partial", "due", "overdue", "waived")},
        }

    def org_fees(self, today: str | None = None, manage: bool = True, scope: set | None = None) -> dict:
        """The fee ledger. Managers see everything; view-only staff see the
        fees of the players on their teams."""
        today = today or datetime.now().date().isoformat()
        with self.lock:
            fees = []
            for fee in self._fees_unlocked():
                lines = self._fee_scope_unlocked(fee, self._fee_lines_unlocked(fee, today), scope)
                if scope is not None and not lines:
                    continue
                fees.append(self._fee_view_unlocked(fee, today, lines))
            fees.sort(key=lambda f: (bool(f.get("archived")), -(f.get("overdue") or 0), str(f.get("created_at") or "")), reverse=False)
            visible = None if scope is None else {p.get("id") for p in self.data["players"] if p.get("team_id") in scope}
            payments = sorted(
                (self._payment_view_unlocked(p) for p in self._payments_unlocked() if visible is None or p.get("player_id") in visible),
                key=lambda p: (p.get("date") or "", p.get("at") or ""), reverse=True,
            )
            active = [f for f in fees if not f.get("archived")]
            extra = {}
            if manage:
                extra["staff"] = [
                    {"id": m["id"], "name": m.get("name", ""), "role": m.get("role", ""), "fees_access": m.get("fees_access", "view") if m.get("fees_access") in FEE_ACCESS_LEVELS else "view"}
                    for m in sorted(self.data["staff"], key=lambda m: str(m.get("name") or "").casefold())
                ]
            result = {
                **extra,
                "access": "manage" if manage else "view",
                "fees": fees,
                "to_confirm": [p for p in payments if p["status"] == "reported"],
                "payments": payments[:MAX_FEE_RECENT],
                "totals": {
                    "expected": sum(f["expected"] for f in active),
                    "collected": sum(f["collected"] for f in active),
                    "outstanding": sum(f["outstanding"] for f in active),
                    "overdue": sum(f["overdue"] for f in active),
                    "overdue_players": len({l["player_id"] for f in active for l in f["lines"] if l["status"] == "overdue"}),
                },
                "settings": self._fee_settings_view_unlocked(manage),
            }
            if not manage:
                result = self._fee_staff_redact(result, self._fee_settings_unlocked()["staff_view"])
            return result

    @staticmethod
    def _fee_staff_redact(result: dict, detail: str) -> dict:
        result["detail"] = detail
        result["settings"] = {"family_visible": (result.get("settings") or {}).get("family_visible", True)}
        if detail == "amounts":
            return result
        result["to_confirm"] = []
        result["payments"] = []
        money_line = ("base", "sibling_discount", "discount", "discount_note", "due_total", "paid", "credit", "awaiting", "balance", "next_amount", "overdue_amount", "installments", "sibling_place")
        for fee in result["fees"]:
            if detail == "totals":
                fee["lines"] = []
                continue
            for key in ("amount", "expected", "collected", "outstanding", "overdue", "notes"):
                fee.pop(key, None)
            fee["installments"] = [{"id": i["id"], "due": i["due"]} for i in fee.get("installments") or []]
            for line in fee["lines"]:
                for key in money_line:
                    line.pop(key, None)
        if detail == "status":
            result["totals"] = {"overdue_players": result["totals"]["overdue_players"]}
        return result

    def family_fees(self, player_ids: list[str], today: str | None = None) -> dict:
        today = today or datetime.now().date().isoformat()
        wanted = set(player_ids)
        with self.lock:
            items = []
            for fee in self._fees_unlocked():
                if fee.get("archived"):
                    continue
                for line in self._fee_lines_unlocked(fee, today):
                    if line["player_id"] in wanted:
                        items.append({
                            "fee_id": fee["id"],
                            "title": fee.get("title", ""),
                            "kind": fee.get("kind"),
                            "notes": fee.get("notes", ""),
                            **line,
                        })
            items.sort(key=lambda i: (i["balance"] <= 0, i["next_due"] or "9999", i["title"]))
            payments = sorted(
                (self._payment_view_unlocked(p) for p in self._payments_unlocked() if p.get("player_id") in wanted),
                key=lambda p: (p.get("date") or "", p.get("at") or ""), reverse=True,
            )
            return {
                "items": items,
                "payments": payments,
                "balance": sum(i["balance"] for i in items),
                "overdue": sum(i["overdue_amount"] for i in items),
                "settings": self._fee_settings_view_unlocked(False),
            }

    def add_fee(self, payload: object, by: str) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the fee in the request body")
        with self.lock:
            if len(self._fees_unlocked()) >= MAX_FEES:
                raise ValueError("Archive or delete old fees first")
            fee = {"id": new_id("fee"), **self._fee_fields_unlocked(payload), "adjustments": {}, "reminders": {}, "archived": False, "by": by, "created_at": utc_now()}
            self._fees_unlocked().append(fee)
            self._save()
            return self._fee_view_unlocked(fee, datetime.now().date().isoformat())

    def update_fee(self, fee_id: str, payload: object) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the fee in the request body")
        with self.lock:
            fee = self._fee_unlocked(fee_id)
            if set(payload) - {"archived"}:
                fee.update(self._fee_fields_unlocked(payload, fee))
            if "archived" in payload:
                if not isinstance(payload["archived"], bool):
                    raise ValueError("Archived must be true or false")
                fee["archived"] = payload["archived"]
            self._save()
            return self._fee_view_unlocked(fee, datetime.now().date().isoformat())

    def delete_fee(self, fee_id: str) -> None:
        with self.lock:
            fee = self._fee_unlocked(fee_id)
            if any(p.get("fee_id") == fee_id and p.get("status") == "confirmed" for p in self._payments_unlocked()):
                raise ValueError("This fee has payments; archive it instead")
            self._fees_unlocked().remove(fee)
            self.data["payments"] = [p for p in self._payments_unlocked() if p.get("fee_id") != fee_id]
            self._save()

    def adjust_fee_player(self, fee_id: str, player_id: str, payload: object) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the change in the request body")
        with self.lock:
            fee = self._fee_unlocked(fee_id)
            if not any(p.get("id") == player_id for p in self._fee_players_unlocked(fee)):
                raise KeyError("That player isn't charged this fee")
            adj = fee.setdefault("adjustments", {}).setdefault(player_id, {})
            if "waived" in payload:
                if not isinstance(payload["waived"], bool):
                    raise ValueError("Waived must be true or false")
                adj["waived"] = payload["waived"]
            if "discount" in payload:
                adj["discount"] = parse_money(payload.get("discount") or 0, "Discount")
            if "note" in payload:
                adj["note"] = clean_text(payload.get("note"), "Note", 200) if str(payload.get("note") or "").strip() else ""
            if not any(adj.values()):
                fee["adjustments"].pop(player_id, None)
            self._save()
            return self._fee_view_unlocked(fee, datetime.now().date().isoformat())

    def _check_fee_player_unlocked(self, fee_id: str, player_id: str) -> dict:
        fee = self._fee_unlocked(fee_id)
        if not any(p.get("id") == player_id for p in self._fee_players_unlocked(fee)):
            raise ValueError("That player isn't charged this fee")
        return fee

    def record_payment(self, payload: object, by: str) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the payment in the request body")
        method = payload.get("method")
        if method not in FEE_METHODS:
            raise ValueError("Choose how they paid")
        amount = parse_money(payload.get("amount"), "Amount")
        if amount <= 0:
            raise ValueError("Enter an amount above $0")
        day = parse_fee_date(payload.get("date"))
        with self.lock:
            self._check_fee_player_unlocked(str(payload.get("fee_id") or ""), str(payload.get("player_id") or ""))
            pay = {
                "id": new_id("pay"),
                "fee_id": payload["fee_id"],
                "player_id": payload["player_id"],
                "amount": amount,
                "method": method,
                "provider": parse_fee_provider(payload, method),
                "date": day,
                "note": parse_optional_notes(payload.get("note")),
                "status": "confirmed",
                "by": by,
                "confirmed_by": by,
                "at": utc_now(),
            }
            self._payments_unlocked().append(pay)
            jobs = self._fee_receipt_unlocked(pay)
            self._save()
            view = self._payment_view_unlocked(pay)
        self._run_deliveries(pay["id"], jobs, "payments")
        return view

    def report_payment(self, player_ids: list[str], payload: object, by: str) -> dict:
        """A family says they've sent money through a payment app; the
        organization confirms it once it arrives."""
        if not isinstance(payload, dict):
            raise ValueError("Send the payment in the request body")
        method = payload.get("method")
        if method not in FEE_APP_METHODS and method not in ("cash", "check", "online", "other"):
            raise ValueError("Choose how you paid")
        amount = parse_money(payload.get("amount"), "Amount")
        if amount <= 0:
            raise ValueError("Enter an amount above $0")
        pid = str(payload.get("player_id") or "")
        if pid not in player_ids:
            raise PermissionError("You can only report payments for your own player")
        with self.lock:
            self._check_fee_player_unlocked(str(payload.get("fee_id") or ""), pid)
            pending = sum(1 for p in self._payments_unlocked() if p.get("player_id") == pid and p.get("status") == "reported")
            if pending >= MAX_FEE_REPORTS:
                raise ValueError("You have several payments waiting to be confirmed; check with the team first")
            pay = {
                "id": new_id("pay"),
                "fee_id": payload["fee_id"],
                "player_id": pid,
                "amount": amount,
                "method": method,
                "provider": parse_fee_provider(payload, method),
                "date": datetime.now().date().isoformat(),
                "note": parse_optional_notes(payload.get("note")),
                "status": "reported",
                "reported_by": by,
                "by": by,
                "at": utc_now(),
            }
            self._payments_unlocked().append(pay)
            self._save()
            return self._payment_view_unlocked(pay)

    def review_payment(self, payment_id: str, payload: object, by: str) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the change in the request body")
        action = payload.get("action")
        jobs: list = []
        with self.lock:
            pay = next((p for p in self._payments_unlocked() if p.get("id") == payment_id), None)
            if pay is None:
                raise KeyError("Payment not found")
            if action == "confirm":
                if pay.get("status") != "reported":
                    raise ValueError("Only reported payments need confirming")
                if "amount" in payload:
                    amount = parse_money(payload.get("amount"), "Amount")
                    if amount <= 0:
                        raise ValueError("Enter an amount above $0")
                    pay["amount"] = amount
                pay["status"] = "confirmed"
                pay["confirmed_by"] = by
                pay["confirmed_at"] = utc_now()
                jobs = self._fee_receipt_unlocked(pay)
            elif action == "reject":
                if pay.get("status") != "reported":
                    raise ValueError("Only reported payments can be marked not received")
                pay["status"] = "rejected"
                pay["confirmed_by"] = by
                pay["confirmed_at"] = utc_now()
            else:
                raise ValueError("Confirm or reject the payment")
            self._save()
            view = self._payment_view_unlocked(pay)
        if action == "confirm":
            self._run_deliveries(pay["id"], jobs, "payments")
        return view

    def delete_payment(self, payment_id: str) -> None:
        with self.lock:
            pay = next((p for p in self._payments_unlocked() if p.get("id") == payment_id), None)
            if pay is None:
                raise KeyError("Payment not found")
            self._payments_unlocked().remove(pay)
            self._save()

    def _fee_receipt_unlocked(self, pay: dict) -> list:
        """Email and text jobs thanking the family for a confirmed payment."""
        settings = self._fee_settings_unlocked()
        if not settings.get("receipts", True) or not settings["family_visible"]:
            return []
        fee = next((f for f in self._fees_unlocked() if f.get("id") == pay.get("fee_id")), None)
        if fee is None:
            return []
        line = next((l for l in self._fee_lines_unlocked(fee, datetime.now().date().isoformat()) if l["player_id"] == pay.get("player_id")), None)
        if line is None:
            return []
        club = self._branding_name_unlocked()
        how = pay.get("provider") or {"cash": "cash", "check": "check", "venmo": "Venmo", "zelle": "Zelle", "paypal": "PayPal", "cashapp": "Cash App", "card": "card"}.get(pay.get("method"), "")
        day = datetime.strptime(pay.get("date") or datetime.now().date().isoformat(), "%Y-%m-%d")
        left = f"{money_text(line['balance'])} left to pay" if line["balance"] else "paid in full"
        if line["balance"] and line["next_due"]:
            nd = datetime.strptime(line["next_due"], "%Y-%m-%d")
            left += f", next {money_text(line['next_amount'])} due {nd:%b} {nd.day}"
        body = (
            f"Payment received: {money_text(pay['amount'])} for {fee['title']} ({line['player_name']})"
            f"{f' by {how}' if how else ''} on {day:%b} {day.day}, {day.year}.\n"
            f"Balance: {left}.\n\nReceipt #{pay['id'][-8:].upper()} from {club}. Thank you!"
        )
        link = self._app_link_unlocked("fees")
        if link:
            body += f"\n\nSee every fee and payment in the team app: {link}"
        text = f"{club}: received {money_text(pay['amount'])} for {fee['title']} ({line['player_name']}). {left[0].upper() + left[1:]}."
        subject = f"Payment received: {fee['title']}"
        jobs: list = []
        seen: set[str] = set()
        for contact in self.data["contacts"]:
            if self._contact_kind(contact) != "family" or pay.get("player_id") not in (contact.get("player_ids") or []):
                continue
            email = str(contact.get("email") or "")
            if contact.get("notify_email") and email and self.notifier.email_ready and EMAIL_RE.match(email) and "e:" + email.casefold() not in seen:
                seen.add("e:" + email.casefold())
                jobs.append(("email", email, subject, body))
            number = sms_number(contact.get("phone"))
            if contact.get("notify_text") and number and self.notifier.text_ready and "t:" + number not in seen:
                seen.add("t:" + number)
                jobs.append(("text", number, "", text[:MAX_TEXT_LEN]))
        pay["delivery"] = {"email": sum(1 for j in jobs if j[0] == "email"), "text": sum(1 for j in jobs if j[0] == "text"), "sent": 0, "failed": 0, "done": not jobs}
        return jobs

    def fee_access(self, session: dict | None) -> str:
        """manage | view | family | none. The organization login manages;
        staff see fees read-only unless the organization gives them more."""
        if not session:
            return "none"
        role = session.get("role")
        if role == "coach":
            return "manage"
        if role == "player":
            with self.lock:
                return "family" if self._fee_settings_unlocked()["family_visible"] else "none"
        if role == "staff":
            with self.lock:
                member = next((m for m in self.data["staff"] if m.get("id") == session.get("staff_id")), None)
                level = (member or {}).get("fees_access", "view")
            return level if level in FEE_ACCESS_LEVELS else "view"
        return "none"

    def set_staff_fee_access(self, staff_id: str, payload: object) -> dict:
        level = payload.get("fees_access") if isinstance(payload, dict) else None
        if level not in FEE_ACCESS_LEVELS:
            raise ValueError("Choose no access, view only, or manage")
        with self.lock:
            member = self._staff_unlocked(staff_id)
            member["fees_access"] = level
            self._save()
            return {"id": member["id"], "name": member.get("name", ""), "role": member.get("role", ""), "fees_access": level}

    def _fee_scope_unlocked(self, fee: dict, lines: list[dict], scope: set | None) -> list[dict]:
        if scope is None:
            return lines
        return [l for l in lines if l.get("team_id") in scope]

    def fee_staff_view(self) -> str:
        with self.lock:
            return self._fee_settings_unlocked()["staff_view"]

    def fee_export_csv(self, kind: str, scope: set | None = None, detail: str = "amounts") -> str:
        today = datetime.now().date().isoformat()
        out = io.StringIO()
        writer = csv.writer(out)
        with self.lock:
            teams = {t.get("id"): t.get("name", "") for t in self.data["teams"]}
            if detail == "status":
                writer.writerow(["Fee", "Player", "Team", "Next due", "Status"])
                for fee in self._fees_unlocked():
                    if fee.get("archived"):
                        continue
                    for l in self._fee_scope_unlocked(fee, self._fee_lines_unlocked(fee, today), scope):
                        writer.writerow([csv_cell(v) for v in (fee.get("title"), l["player_name"], teams.get(l.get("team_id"), ""), l["next_due"], FEE_STATUS_NAMES.get(l["status"], l["status"]))])
            elif kind == "payments":
                writer.writerow(["Date", "Player", "Team", "Fee", "Amount", "Method", "Status", "Recorded by", "Note"])
                players = {p.get("id"): p for p in self.data["players"]}
                fees = {f.get("id"): f for f in self._fees_unlocked()}
                for pay in sorted(self._payments_unlocked(), key=lambda p: (p.get("date") or "", p.get("at") or "")):
                    if pay.get("status") == "card_pending":
                        continue
                    player = players.get(pay.get("player_id"), {})
                    if scope is not None and player.get("team_id") not in scope:
                        continue
                    method = pay.get("provider") or FEE_METHOD_NAMES.get(pay.get("method"), pay.get("method"))
                    writer.writerow([csv_cell(v) for v in (pay.get("date"), player.get("name", ""), teams.get(player.get("team_id"), ""), fees.get(pay.get("fee_id"), {}).get("title", ""), f"{pay['amount'] / 100:.2f}", method, {"reported": "Waiting to confirm", "rejected": "Not received"}.get(pay.get("status"), "Confirmed"), pay.get("confirmed_by") or pay.get("by") or "", pay.get("note") or "")])
            else:
                writer.writerow(["Fee", "Player", "Team", "Charged", "Sibling discount", "Other discount", "Owes", "Paid", "Balance", "Overdue", "Next due", "Status"])
                for fee in self._fees_unlocked():
                    if fee.get("archived"):
                        continue
                    for l in self._fee_scope_unlocked(fee, self._fee_lines_unlocked(fee, today), scope):
                        writer.writerow([csv_cell(v) for v in (fee.get("title"), l["player_name"], teams.get(l.get("team_id"), ""), f"{l['base'] / 100:.2f}", f"{l['sibling_discount'] / 100:.2f}", f"{l['discount'] / 100:.2f}", f"{l['due_total'] / 100:.2f}", f"{l['paid'] / 100:.2f}", f"{l['balance'] / 100:.2f}", f"{l['overdue_amount'] / 100:.2f}", l["next_due"], FEE_STATUS_NAMES.get(l["status"], l["status"]))])
        return out.getvalue()

    def _fee_reminder_text(self, fee: dict, line: dict, kind: str, inst: dict) -> str:
        who = line["player_name"]
        day = datetime.strptime(inst["due"], "%Y-%m-%d")
        due = f"{day:%b} {day.day}"
        if kind == "before":
            return f"{fee['title']} for {who}: {money_text(inst['remaining'])} is due {due}. Pay or see the details under Fees."
        return f"{fee['title']} for {who}: {money_text(line['overdue_amount'])} was due {due} and is overdue. Pay under Fees, or reply if you've already paid."

    def remind_fee(self, fee_id: str, player_ids: list | None, by: str) -> int:
        today = datetime.now().date().isoformat()
        sends = []
        with self.lock:
            if not self._fee_settings_unlocked()["family_visible"]:
                raise ValueError("Fees are hidden from families. Turn them on in Site Admin, Payments & fees, to send reminders.")
            fee = self._fee_unlocked(fee_id)
            for line in self._fee_lines_unlocked(fee, today):
                if line["balance"] <= 0 or (player_ids and line["player_id"] not in player_ids):
                    continue
                inst = next((p for p in line["installments"] if p["remaining"] > 0), None)
                if inst:
                    kind = "overdue" if line["overdue_amount"] else "before"
                    sends.append((line["player_id"], self._fee_reminder_text(fee, line, kind, inst)))
        for pid, text in sends:
            self.add_alarm({"text": text, "target": "players", "target_ids": [pid], "notify": True}, None, by or "Fees")
        return len(sends)

    def deliver_fee_reminders(self, now: datetime | None = None) -> int:
        today_d = (now or datetime.now()).date()
        today = today_d.isoformat()
        sends = []
        with self.lock:
            settings = self._fee_settings_unlocked()
            before = int(settings.get("remind_before_days") or 0)
            every = int(settings.get("overdue_every_days") or 0)
            if (not before and not every) or not settings["family_visible"]:
                return 0
            changed = False
            for fee in self._fees_unlocked():
                if fee.get("archived"):
                    continue
                sent = fee.setdefault("reminders", {})
                for line in self._fee_lines_unlocked(fee, today):
                    if line["balance"] <= 0 or line["status"] == "waived":
                        continue
                    log = sent.setdefault(line["player_id"], {})
                    for inst in line["installments"]:
                        if inst["remaining"] <= 0:
                            continue
                        due = datetime.strptime(inst["due"], "%Y-%m-%d").date()
                        if before and due - timedelta(days=before) <= today_d <= due and not log.get(f"b:{inst['id']}"):
                            log[f"b:{inst['id']}"] = today
                            sends.append((line["player_id"], self._fee_reminder_text(fee, line, "before", inst)))
                            changed = True
                            break
                        if every and today_d > due:
                            last = log.get(f"o:{inst['id']}")
                            if not last or today_d >= datetime.strptime(last, "%Y-%m-%d").date() + timedelta(days=every):
                                log[f"o:{inst['id']}"] = today
                                sends.append((line["player_id"], self._fee_reminder_text(fee, line, "overdue", inst)))
                                changed = True
                            break
            if changed:
                self._save()
        for pid, text in sends:
            try:
                self.add_alarm({"text": text, "target": "players", "target_ids": [pid], "notify": True}, None, "Fees")
            except ValueError:
                pass
        return len(sends)

    def start_card_payment(self, player_ids: list[str], payload: object, base_url: str) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the payment in the request body")
        pid = str(payload.get("player_id") or "")
        if pid not in player_ids:
            raise PermissionError("You can only pay for your own player")
        today = datetime.now().date().isoformat()
        with self.lock:
            key = self._fee_settings_unlocked().get("stripe_key")
            if not key:
                raise ValueError("Card payments aren't set up yet")
            fee = self._check_fee_player_unlocked(str(payload.get("fee_id") or ""), pid)
            line = next(l for l in self._fee_lines_unlocked(fee, today) if l["player_id"] == pid)
            outstanding = line["balance"] - line["awaiting"]
            amount = parse_money(payload.get("amount"), "Amount") if payload.get("amount") not in (None, "") else outstanding
            if amount <= 0 or amount > outstanding:
                raise ValueError(f"Pay between $0.01 and {money_text(max(0, outstanding))}")
            title = f"{fee['title']} — {line['player_name']}"
            team = next((t for t in self.data["teams"] if t.get("id") == line.get("team_id")), {})
            surcharge = card_surcharge(amount, self._fee_settings_unlocked().get("card_fee") or {})
        session = self.stripe.create_session(key, {
            "amount": amount,
            "surcharge": surcharge,
            "name": title[:120],
            "description": team.get("name", ""),
            "success_url": f"{base_url}/#fees?card={{CHECKOUT_SESSION_ID}}",
            "cancel_url": f"{base_url}/#fees",
            "metadata": {"fee_id": fee["id"], "player_id": pid},
        })
        with self.lock:
            pay = {
                "id": new_id("pay"),
                "fee_id": fee["id"],
                "player_id": pid,
                "amount": amount,
                "method": "card",
                "date": today,
                "note": "",
                "surcharge": surcharge,
                "status": "card_pending",
                "stripe_session": session["id"],
                "by": "Card",
                "at": utc_now(),
            }
            self._payments_unlocked().append(pay)
            self._save()
        return {"url": session["url"], "payment_id": pay["id"], "surcharge": surcharge}

    def confirm_card_payment(self, session_id: str, player_ids: list[str] | None) -> dict:
        with self.lock:
            key = self._fee_settings_unlocked().get("stripe_key")
            pay = next((p for p in self._payments_unlocked() if p.get("stripe_session") == session_id), None)
            if pay is None or (player_ids is not None and pay.get("player_id") not in player_ids):
                raise KeyError("Payment not found")
            if pay.get("status") == "confirmed":
                return self._payment_view_unlocked(pay)
        if not key:
            raise ValueError("Card payments aren't set up yet")
        session = self.stripe.get_session(key, session_id)
        jobs: list = []
        with self.lock:
            if session.get("payment_status") == "paid" and pay.get("status") != "confirmed":
                pay["status"] = "confirmed"
                total = int(session.get("amount_total") or 0)
                if total:
                    pay["amount"] = max(0, total - int(pay.get("surcharge") or 0))
                pay["confirmed_by"] = "Card"
                pay["confirmed_at"] = utc_now()
                jobs = self._fee_receipt_unlocked(pay)
                self._save()
            elif session.get("status") == "expired" and pay.get("status") == "card_pending":
                pay["status"] = "rejected"
                self._save()
            view = self._payment_view_unlocked(pay)
        self._run_deliveries(pay["id"], jobs, "payments")
        return view

    # -- player goals and self-ratings ---------------------------------------
    # Coaches set a player's goals; the player may suggest more, which wait
    # for a coach. Players rate themselves on the same skills the coach rates
    # and answer a short check-in. A signed-in parent acts as the player.
    def _goals_unlocked(self) -> list[dict]:
        goals = self.data.get("goals")
        if not isinstance(goals, list):
            goals = self.data["goals"] = []
        return goals

    def _self_ratings_unlocked(self) -> list[dict]:
        found = self.data.get("self_ratings")
        if not isinstance(found, list):
            found = self.data["self_ratings"] = []
        return found

    def _checkin_requests_unlocked(self) -> list[dict]:
        found = self.data.get("checkin_requests")
        if not isinstance(found, list):
            found = self.data["checkin_requests"] = []
        return found

    def _player_skills_unlocked(self, player: dict) -> list[dict]:
        hidden = set(player.get("hidden_skill_ids") or [])
        return [s for s in self.data["skills"] if s.get("id") not in hidden]

    def _skill_now_unlocked(self, player: dict) -> dict[str, float]:
        ratings = [r for r in self.data["ratings"] if r.get("player_id") == player.get("id")]
        ratings.sort(key=lambda r: r.get("created_at", ""))
        return {item["skill_id"]: item.get("current") for item in build_progress(self._player_skills_unlocked(player), ratings)}

    def _goal_fields_unlocked(self, player: dict, payload: dict, current: dict | None) -> dict:
        cur = current or {}
        kind = payload.get("kind", cur.get("kind", "free"))
        if kind not in GOAL_KINDS:
            raise ValueError("Choose a measurement, skill, or other goal")
        fields: dict = {"kind": kind, "metric_key": "", "skill_id": "", "target": None, "start": None, "steps": []}
        if kind == "metric":
            key = payload.get("metric_key", cur.get("metric_key"))
            if key not in PR_METRICS:
                raise ValueError("Choose a measurement")
            target = payload.get("target", cur.get("target"))
            try:
                target = round(float(target), 2)
            except (TypeError, ValueError):
                raise ValueError("Enter a target number") from None
            if not 0 < target < 10000:
                raise ValueError("Enter a target number")
            start = cur.get("start") if cur.get("metric_key") == key else player.get(key)
            fields.update(metric_key=key, target=target, start=start)
        elif kind == "skill":
            skill_id = payload.get("skill_id", cur.get("skill_id"))
            if not any(s.get("id") == skill_id for s in self._player_skills_unlocked(player)):
                raise ValueError("Choose a skill")
            target = payload.get("target", cur.get("target"))
            if not isinstance(target, (int, float)) or isinstance(target, bool) or not 1 <= target <= 5 or (target * 2) % 1:
                raise ValueError("Choose a target rating from 1 to 5")
            start = cur.get("start") if cur.get("skill_id") == skill_id else self._skill_now_unlocked(player).get(skill_id)
            fields.update(skill_id=skill_id, target=float(target), start=start)
        steps = payload.get("steps", cur.get("steps") or [])
        if not isinstance(steps, list) or len(steps) > MAX_GOAL_STEPS:
            raise ValueError(f"Add up to {MAX_GOAL_STEPS} steps")
        old = {s.get("id"): s for s in cur.get("steps") or []}
        clean_steps = []
        for step in steps:
            if not isinstance(step, dict):
                raise ValueError("Each step needs text")
            text = str(step.get("text") or "").strip()
            if not text:
                continue
            if len(text) > 200:
                raise ValueError("Keep each step to 200 characters")
            prev = old.get(step.get("id")) or {}
            done = step.get("done", prev.get("done", False))
            clean_steps.append({"id": prev.get("id") or new_id("step"), "text": text, "done": bool(done)})
        fields["steps"] = clean_steps
        title = payload.get("title", cur.get("title"))
        if kind != "free" and not str(title or "").strip():
            title = self._goal_auto_title_unlocked(fields)
        fields["title"] = clean_text(title, "Goal", 120)
        due = payload.get("due", cur.get("due", ""))
        fields["due"] = parse_event_date(due, "Target date") if due else ""
        fields["notes"] = parse_optional_notes(payload.get("notes", cur.get("notes")))
        return fields

    def _goal_auto_title_unlocked(self, fields: dict) -> str:
        if fields["kind"] == "metric":
            meta = PR_METRICS[fields["metric_key"]]
            return f"{meta['label']} {fields['target']:g} {meta['unit']}"
        name = next((s.get("name", "Skill") for s in self.data["skills"] if s.get("id") == fields["skill_id"]), "Skill")
        return f"{name} to {fields['target']:g}"

    def _goal_view_unlocked(self, goal: dict, player: dict, skill_now: dict) -> dict:
        view = {k: goal.get(k) for k in ("id", "player_id", "kind", "title", "metric_key", "skill_id", "target", "start", "steps", "due", "notes", "status", "approval", "origin", "created_by", "created_at", "done_at", "decline_note", "reached_at", "team_goal", "by_parent")}
        current = None
        lower = False
        if goal.get("kind") == "metric":
            meta = PR_METRICS.get(goal.get("metric_key"), {})
            current = player.get(goal.get("metric_key"))
            lower = not meta.get("higher_better", True)
            view.update(label=meta.get("label", ""), unit=meta.get("unit", ""), lower_better=lower)
        elif goal.get("kind") == "skill":
            current = skill_now.get(goal.get("skill_id"))
            view["label"] = next((s.get("name", "") for s in self.data["skills"] if s.get("id") == goal.get("skill_id")), "")
        view["current"] = current
        pct = None
        reached = False
        if goal.get("kind") == "free":
            steps = goal.get("steps") or []
            if steps:
                pct = round(100 * sum(1 for s in steps if s.get("done")) / len(steps))
                reached = pct == 100
        elif isinstance(current, (int, float)) and isinstance(goal.get("target"), (int, float)):
            target = goal["target"]
            reached = current <= target if lower else current >= target
            start = goal.get("start")
            if isinstance(start, (int, float)) and start != target:
                pct = max(0, min(100, round(100 * (current - start) / (target - start))))
            else:
                pct = 100 if reached else 0
            if reached:
                pct = 100
        view["pct"] = pct
        view["reached"] = reached
        return view

    def _goal_reader(self, session: dict, player_id: str) -> str:
        role = session.get("role")
        if role == "player":
            if session.get("player_id") != player_id:
                raise PermissionError("Not allowed")
            return "parent" if session.get("parent_contact_id") else "player"
        if session_is_content(session):
            return "coach"
        return "staff"

    def player_goals(self, player_id: str, session: dict) -> dict:
        reader = self._goal_reader(session, player_id)
        scope = self.team_scope(session) if reader in ("coach", "staff") else None
        with self.lock:
            player = self._player_unlocked(player_id)
            if scope is not None and player.get("team_id") not in scope:
                raise PermissionError("Not allowed")
            skill_now = self._skill_now_unlocked(player)
            goals = [self._goal_view_unlocked(g, player, skill_now) for g in self._goals_unlocked() if g.get("player_id") == player_id]
            goals.sort(key=lambda g: ({"suggested": 0, "approved": 1, "declined": 2}.get(g.get("approval"), 1), g.get("status") == "done", g.get("due") or "9999", g.get("created_at") or ""))
            result = {
                "goals": goals,
                "reader": reader,
                "metrics": {k: {"label": v["label"], "unit": v["unit"], "lower_better": not v["higher_better"], "current": player.get(k)} for k, v in PR_METRICS.items()},
                "skills": [{"id": s["id"], "name": s.get("name", ""), "current": skill_now.get(s["id"])} for s in self._player_skills_unlocked(player)],
            }
            mine = sorted((r for r in self._self_ratings_unlocked() if r.get("player_id") == player_id), key=lambda r: r.get("at", ""), reverse=True)
            result["self_ratings"] = [dict(r) for r in mine[:MAX_SELF_RATING_VIEW]]
            result["request"] = self._open_checkin_unlocked(player, mine)
            if self._stamp_reached_unlocked():
                self._save()
            return result

    def _report_goals_unlocked(self, player: dict) -> list[dict]:
        skill_now = self._skill_now_unlocked(player)
        views = [
            self._goal_view_unlocked(g, player, skill_now)
            for g in self._goals_unlocked()
            if g.get("player_id") == player.get("id") and g.get("approval") == "approved" and g.get("status") in ("active", "done")
        ]
        views.sort(key=lambda g: (g["status"] == "done", g.get("due") or "9999"))
        return [
            {k: g.get(k) for k in ("title", "kind", "status", "pct", "reached", "current", "target", "unit", "due")}
            for g in views[:6]
        ]

    def _stamp_reached_unlocked(self) -> bool:
        """Note when an active goal is first reached so coaches get told once."""
        changed = False
        players = {p.get("id"): p for p in self.data["players"]}
        skill_cache: dict[str, dict] = {}
        for goal in self._goals_unlocked():
            if goal.get("approval") != "approved" or goal.get("status") != "active" or goal.get("reached_at"):
                continue
            player = players.get(goal.get("player_id"))
            if player is None:
                continue
            if player["id"] not in skill_cache:
                skill_cache[player["id"]] = self._skill_now_unlocked(player)
            if self._goal_view_unlocked(goal, player, skill_cache[player["id"]])["reached"]:
                goal["reached_at"] = utc_now()
                goal["reached_seen_by"] = []
                changed = True
        return changed

    def check_goals_reached(self) -> bool:
        with self.lock:
            changed = self._stamp_reached_unlocked()
            if changed:
                self._save()
            return changed

    def mark_goals_seen(self, viewer: str) -> None:
        with self.lock:
            changed = False
            for goal in self._goals_unlocked():
                if goal.get("reached_at") and viewer not in (goal.get("reached_seen_by") or []):
                    goal.setdefault("reached_seen_by", []).append(viewer)
                    changed = True
            if changed:
                self._save()

    def add_team_goal(self, payload: object, scope: set | None, by: str) -> dict:
        """One coach goal copied to every player on a team; each copy tracks
        its own starting point."""
        if not isinstance(payload, dict):
            raise ValueError("Send the goal in the request body")
        team_id = payload.get("team_id")
        fields_in = {k: v for k, v in payload.items() if k != "team_id"}
        with self.lock:
            team = next((t for t in self.data["teams"] if t.get("id") == team_id), None)
            if team is None or (scope is not None and team_id not in scope):
                raise KeyError("Team not found")
            players = [p for p in self.data["players"] if p.get("team_id") == team_id]
            if not players:
                raise ValueError("This team has no players yet")
            group = new_id("goalset")
            made, skipped = 0, []
            first_error = ""
            for player in players:
                if sum(1 for g in self._goals_unlocked() if g.get("player_id") == player["id"]) >= MAX_GOALS_PER_PLAYER:
                    skipped.append(player.get("name", ""))
                    continue
                try:
                    fields = self._goal_fields_unlocked(player, fields_in, None)
                except ValueError as exc:
                    first_error = first_error or str(exc)
                    skipped.append(player.get("name", ""))
                    continue
                self._goals_unlocked().append({
                    "id": new_id("goal"),
                    "player_id": player["id"],
                    **fields,
                    "status": "active",
                    "approval": "approved",
                    "origin": "coach",
                    "team_goal": group,
                    "created_by": by,
                    "created_at": utc_now(),
                    "done_at": "",
                })
                made += 1
            if not made:
                raise ValueError(first_error or "No players could take this goal")
            self._save()
            return {"created": made, "skipped": skipped, "team_name": team.get("name", "")}

    def _open_checkin_unlocked(self, player: dict, mine: list[dict]) -> dict | None:
        """The newest check-in request for this player that they haven't
        answered yet (requests lapse after CHECKIN_OPEN_DAYS)."""
        cutoff = (datetime.now(timezone.utc) - timedelta(days=CHECKIN_OPEN_DAYS)).isoformat()
        last = mine[0].get("at", "") if mine else ""
        for req in sorted(self._checkin_requests_unlocked(), key=lambda r: r.get("created_at", ""), reverse=True):
            if req.get("created_at", "") < cutoff:
                break
            if player.get("id") in (req.get("player_ids") or []):
                if last >= req.get("created_at", ""):
                    return None
                return {k: req.get(k) for k in ("id", "kind", "message", "created_at", "created_by", "event_title")}
        return None

    def add_goal(self, player_id: str, payload: object, session: dict, by: str) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the goal in the request body")
        reader = self._goal_reader(session, player_id)
        if reader == "staff":
            raise PermissionError("Only coaches and the player can add goals")
        # A parent signed in for a child (usually under 18) acts as the player.
        by_parent = session.get("parent_name", "") if reader == "parent" else ""
        if by_parent:
            reader = "player"
        with self.lock:
            player = self._player_unlocked(player_id)
            mine = [g for g in self._goals_unlocked() if g.get("player_id") == player_id]
            if len(mine) >= MAX_GOALS_PER_PLAYER:
                raise ValueError("This player has a lot of goals; finish or remove some first")
            if reader == "player" and sum(1 for g in mine if g.get("approval") == "suggested") >= MAX_GOAL_SUGGESTIONS:
                raise ValueError("You have suggestions waiting for your coach")
            fields = self._goal_fields_unlocked(player, payload, None)
            goal = {
                "id": new_id("goal"),
                "player_id": player_id,
                **fields,
                "status": "active",
                "approval": "approved" if reader == "coach" else "suggested",
                "origin": "coach" if reader == "coach" else "player",
                "created_by": by,
                "by_parent": by_parent,
                "created_at": utc_now(),
                "done_at": "",
            }
            self._goals_unlocked().append(goal)
            self._save()
            return self._goal_view_unlocked(goal, player, self._skill_now_unlocked(player))

    def update_goal(self, player_id: str, goal_id: str, payload: object, session: dict, by: str) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the change in the request body")
        reader = self._goal_reader(session, player_id)
        if reader == "staff":
            raise PermissionError("Only coaches and the player can change goals")
        if reader == "parent":
            reader = "player"
        with self.lock:
            player = self._player_unlocked(player_id)
            goal = next((g for g in self._goals_unlocked() if g.get("id") == goal_id and g.get("player_id") == player_id), None)
            if goal is None:
                raise KeyError("Goal not found")
            # {"steps": [{"id", "done"}]} ticks steps off without editing them.
            ticks = payload.get("steps") if set(payload) == {"steps"} else None
            step_ids = {s.get("id") for s in goal.get("steps") or []}
            if (
                isinstance(ticks, list)
                and ticks
                and all(isinstance(t, dict) and t.get("id") in step_ids and "text" not in t for t in ticks)
            ):
                done = {t["id"]: bool(t.get("done")) for t in ticks}
                for step in goal.get("steps") or []:
                    if step.get("id") in done:
                        step["done"] = done[step["id"]]
                self._save()
                return self._goal_view_unlocked(goal, player, self._skill_now_unlocked(player))
            if reader == "player":
                if goal.get("approval") != "suggested" or goal.get("origin") != "player":
                    raise PermissionError("Your coach manages this goal")
                if set(payload) - {"title", "kind", "metric_key", "skill_id", "target", "steps", "due", "notes"}:
                    raise PermissionError("Your coach manages this goal")
            approval = payload.get("approval")
            if approval is not None:
                if reader != "coach" or approval not in ("approved", "declined"):
                    raise ValueError("Approve or decline the suggestion")
                goal["approval"] = approval
                goal["reviewed_by"] = by
                goal["decline_note"] = parse_optional_notes(payload.get("decline_note")) if approval == "declined" else ""
            status = payload.get("status")
            if status is not None:
                if reader != "coach" or status not in GOAL_STATUSES:
                    raise ValueError("Mark the goal active, done or dropped")
                goal["status"] = status
                goal["done_at"] = utc_now() if status == "done" else ""
            edits = {k: v for k, v in payload.items() if k not in ("approval", "status", "decline_note")}
            if edits:
                goal.update(self._goal_fields_unlocked(player, edits, goal))
            self._save()
            return self._goal_view_unlocked(goal, player, self._skill_now_unlocked(player))

    def delete_goal(self, player_id: str, goal_id: str, session: dict) -> None:
        reader = self._goal_reader(session, player_id)
        with self.lock:
            goal = next((g for g in self._goals_unlocked() if g.get("id") == goal_id and g.get("player_id") == player_id), None)
            if goal is None:
                raise KeyError("Goal not found")
            own_pending = reader in ("player", "parent") and goal.get("origin") == "player" and goal.get("approval") == "suggested"
            if reader != "coach" and not own_pending:
                raise PermissionError("Only coaches can remove goals")
            self._goals_unlocked().remove(goal)
            self._save()

    def add_self_rating(self, player_id: str, payload: object, session: dict) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the ratings in the request body")
        if self._goal_reader(session, player_id) not in ("player", "parent"):
            raise PermissionError("Only the player or their family can check in")
        with self.lock:
            player = self._player_unlocked(player_id)
            skill_ids = {s["id"] for s in self._player_skills_unlocked(player)}
            raw = payload.get("skills") or {}
            if not isinstance(raw, dict):
                raise ValueError("Skills must be ratings")
            skills = {}
            for key, value in raw.items():
                if key not in skill_ids:
                    raise ValueError("Unknown skill")
                if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 5:
                    raise ValueError("Rate each skill from 1 to 5")
                skills[key] = value
            check = payload.get("checkin") or {}
            if not isinstance(check, dict):
                raise ValueError("Check-in must be answers")
            answers = {}
            for key in CHECKIN_QUESTIONS:
                if check.get(key) is not None:
                    value = check.get(key)
                    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 5:
                        raise ValueError("Answer each check-in question from 1 to 5")
                    answers[key] = value
            note = parse_optional_notes(check.get("note"))
            if len(note) > 600:
                raise ValueError("Keep the note to 600 characters")
            if not skills and not answers and not note:
                raise ValueError("Rate at least one skill or answer the check-in")
            mine = [r for r in self._self_ratings_unlocked() if r.get("player_id") == player_id]
            request = self._open_checkin_unlocked(player, sorted(mine, key=lambda r: r.get("at", ""), reverse=True))
            entry = {
                "id": new_id("self"),
                "player_id": player_id,
                "at": utc_now(),
                "skills": skills,
                "checkin": {**answers, "note": note} if answers or note else {},
                "request_id": request["id"] if request else "",
                "by_parent": session.get("parent_name", "") if session.get("parent_contact_id") else "",
            }
            self._self_ratings_unlocked().append(entry)
            if len(mine) + 1 > MAX_SELF_RATINGS:
                oldest = min(mine, key=lambda r: r.get("at", ""))
                self._self_ratings_unlocked().remove(oldest)
            self._save()
            return dict(entry)

    def delete_self_rating(self, player_id: str, entry_id: str, session: dict) -> None:
        if self._goal_reader(session, player_id) != "coach":
            raise PermissionError("Only coaches can remove a check-in")
        with self.lock:
            entry = next((r for r in self._self_ratings_unlocked() if r.get("id") == entry_id and r.get("player_id") == player_id), None)
            if entry is None:
                raise KeyError("Check-in not found")
            self._self_ratings_unlocked().remove(entry)
            self._save()

    def goals_overview(self, scope: set | None, team_ids: list[str] | None = None, viewer: str = "") -> dict:
        """Suggestions waiting for a coach, goals players just reached, each
        player's latest check-in, and each team's check-in schedule."""
        with self.lock:
            if self._stamp_reached_unlocked():
                self._save()
            reached = []
            teams = [t for t in self.data["teams"] if (scope is None or t.get("id") in scope) and (not team_ids or t.get("id") in team_ids)]
            team_set = {t.get("id") for t in teams}
            players = [p for p in self.data["players"] if p.get("team_id") in team_set]
            by_player: dict[str, list[dict]] = {}
            for entry in self._self_ratings_unlocked():
                by_player.setdefault(entry.get("player_id"), []).append(entry)
            goals_by: dict[str, list[dict]] = {}
            for goal in self._goals_unlocked():
                goals_by.setdefault(goal.get("player_id"), []).append(goal)
            rows = []
            suggestions = []
            for player in sorted(players, key=lambda p: str(p.get("name") or "").casefold()):
                pid = player.get("id")
                mine = sorted(by_player.get(pid, []), key=lambda r: r.get("at", ""), reverse=True)
                skill_now = self._skill_now_unlocked(player)
                latest_skills = next((r for r in mine if r.get("skills")), None)
                latest_check = next((r for r in mine if r.get("checkin")), None)
                gap = None
                if latest_skills:
                    diffs = [v - skill_now[k] for k, v in latest_skills["skills"].items() if isinstance(skill_now.get(k), (int, float))]
                    gap = round(sum(diffs) / len(diffs), 1) if diffs else None
                goals = goals_by.get(pid, [])
                active = [g for g in goals if g.get("approval") == "approved" and g.get("status") == "active"]
                views = [self._goal_view_unlocked(g, player, skill_now) for g in active]
                for g in goals:
                    if g.get("approval") == "suggested":
                        suggestions.append({**self._goal_view_unlocked(g, player, skill_now), "player_name": player.get("name", "")})
                    elif g.get("reached_at") and g.get("approval") == "approved" and g.get("status") == "active":
                        reached.append({
                            **self._goal_view_unlocked(g, player, skill_now),
                            "player_name": player.get("name", ""),
                            "new": viewer not in (g.get("reached_seen_by") or []),
                        })
                rows.append({
                    "player_id": pid,
                    "name": player.get("name", ""),
                    "number": player.get("number"),
                    "team_id": player.get("team_id"),
                    "last_at": mine[0].get("at") if mine else "",
                    "checkin": (latest_check or {}).get("checkin") or {},
                    "checkin_at": (latest_check or {}).get("at", ""),
                    "self_gap": gap,
                    "open_request": bool(self._open_checkin_unlocked(player, mine)),
                    "goals_active": len(active),
                    "goals_reached": sum(1 for v in views if v["reached"]),
                })
            schedules = [{"team_id": t["id"], "team_name": t.get("name", ""), **self._checkin_schedule_unlocked(t)} for t in teams]
            reached.sort(key=lambda g: g.get("reached_at", ""), reverse=True)
            return {
                "rows": rows,
                "suggestions": suggestions,
                "reached": reached[:50],
                "schedules": schedules,
                "metrics": {k: {"label": v["label"], "unit": v["unit"]} for k, v in PR_METRICS.items()},
                "skills": [{"id": sk["id"], "name": sk.get("name", "")} for sk in self.data["skills"]],
            }

    def _checkin_schedule_unlocked(self, team: dict) -> dict:
        sched = team.get("checkins") if isinstance(team.get("checkins"), dict) else {}
        return {"every": sched.get("every", "off"), "kind": sched.get("kind", "both"), "notify": bool(sched.get("notify")), "last_at": sched.get("last_at", "")}

    def set_checkin_schedule(self, team_id: str, payload: object, scope: set | None) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the schedule in the request body")
        every = payload.get("every", "off")
        kind = payload.get("kind", "both")
        if every not in CHECKIN_EVERY:
            raise ValueError("Choose how often players check in")
        if kind not in CHECKIN_KINDS:
            raise ValueError("Choose what players answer")
        with self.lock:
            team = next((t for t in self.data["teams"] if t.get("id") == team_id), None)
            if team is None or (scope is not None and team_id not in scope):
                raise KeyError("Team not found")
            sched = team.get("checkins") if isinstance(team.get("checkins"), dict) else {}
            if sched.get("every") != every:
                sched["last_at"] = utc_now()
            sched.update(every=every, kind=kind, notify=payload.get("notify") is True)
            team["checkins"] = sched
            self._save()
            return {"team_id": team_id, "team_name": team.get("name", ""), **self._checkin_schedule_unlocked(team)}

    def request_checkin(self, payload: object, scope: set | None, by: str) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the request in the request body")
        kind = payload.get("kind", "both")
        if kind not in CHECKIN_KINDS:
            raise ValueError("Choose what players answer")
        message = parse_optional_notes(payload.get("message"))
        if len(message) > 300:
            raise ValueError("Keep the message to 300 characters")
        with self.lock:
            if payload.get("player_ids"):
                wanted = payload.get("player_ids")
                if not isinstance(wanted, list):
                    raise ValueError("Players must be a list")
                players = [p for p in self.data["players"] if p.get("id") in set(wanted)]
            else:
                team_id = payload.get("team_id")
                players = [p for p in self.data["players"] if p.get("team_id") == team_id]
            if scope is not None:
                players = [p for p in players if p.get("team_id") in scope]
            if not players:
                raise ValueError("Choose a team or players")
            req = self._new_checkin_request_unlocked([p["id"] for p in players], kind, message, by, notify=payload.get("notify") is True)
            self._save()
        self._send_checkin_alarm(req)
        return {"id": req["id"], "sent": len(req["player_ids"])}

    def _new_checkin_request_unlocked(
        self, player_ids: list[str], kind: str, message: str, by: str, event: dict | None = None, notify: bool = False
    ) -> dict:
        req = {
            "id": new_id("checkin"),
            "player_ids": player_ids,
            "kind": kind,
            "message": message,
            "created_at": utc_now(),
            "created_by": by,
            "event_title": (event or {}).get("title", ""),
            "notify": notify,
        }
        found = self._checkin_requests_unlocked()
        found.append(req)
        if len(found) > MAX_CHECKIN_REQUESTS:
            del found[: len(found) - MAX_CHECKIN_REQUESTS]
        return req

    def _send_checkin_alarm(self, req: dict) -> None:
        what = {"skills": "rate your skills", "checkin": "answer a quick check-in", "both": "rate your skills and answer a quick check-in"}[req["kind"]]
        lead = f"How did {req['event_title']} go? " if req.get("event_title") else ""
        text = f"{lead}Your coach would like you to {what}. Open My Development and tap Check in."
        if req.get("message"):
            text += f"\n\n{req['message']}"
        try:
            self.add_alarm(
                {"text": text, "target": "players", "target_ids": req["player_ids"], "notify": bool(req.get("notify"))},
                None,
                req.get("created_by") or "Coach",
            )
        except ValueError:
            pass

    def deliver_checkin_prompts(self, now: datetime | None = None) -> int:
        """Ask teams on a schedule to check in: every week or two, or after
        each game once it has ended."""
        now = now or datetime.now()
        now_utc = now.astimezone(timezone.utc) if now.tzinfo else datetime.now(timezone.utc)
        local = now.replace(tzinfo=None) if now.tzinfo else now
        made = []
        with self.lock:
            for team in self.data["teams"]:
                sched = team.get("checkins") if isinstance(team.get("checkins"), dict) else {}
                every = sched.get("every", "off")
                if every == "off":
                    continue
                players = [p["id"] for p in self.data["players"] if p.get("team_id") == team.get("id")]
                if not players:
                    continue
                if every in ("week", "2weeks"):
                    last = parse_utc(sched.get("last_at"))
                    gap = timedelta(days=7 if every == "week" else 14)
                    if last and now_utc - last < gap:
                        continue
                    sched["last_at"] = now_utc.replace(microsecond=0).isoformat()
                    made.append(self._new_checkin_request_unlocked(players, sched.get("kind", "both"), "", "Coach", notify=bool(sched.get("notify"))))
                else:
                    done = sched.setdefault("games", [])
                    for event in self.data["events"]:
                        if event.get("team_id") != team.get("id") or event.get("type") != "game" or event.get("cancelled") or event.get("id") in done:
                            continue
                        try:
                            day = datetime.strptime(event.get("end_date") or event.get("date") or "", "%Y-%m-%d")
                        except ValueError:
                            continue
                        end = event.get("end_time") or ""
                        if re.fullmatch(r"\d{2}:\d{2}", end) and not event.get("all_day"):
                            ends = day.replace(hour=int(end[:2]), minute=int(end[3:]))
                        else:
                            ends = day + timedelta(hours=20)
                        if not ends <= local <= ends + timedelta(days=2):
                            continue
                        done.append(event["id"])
                        del done[:-50]
                        made.append(self._new_checkin_request_unlocked(players, sched.get("kind", "both"), "", "Coach", event, notify=bool(sched.get("notify"))))
                team["checkins"] = sched
            if made:
                self._save()
        for req in made:
            self._send_checkin_alarm(req)
        return len(made)

    # -- tryouts and evaluations ---------------------------------------------
    # A tryout has its own rubric. New players sign up through a public link
    # or are typed in by a coach; returning players come from the roster.
    # Each evaluator scores on their own and the board averages them.
    # Evaluator notes are for staff only: families never see any of this.
    def _tryouts_unlocked(self) -> list[dict]:
        found = self.data.get("tryouts")
        if not isinstance(found, list):
            found = self.data["tryouts"] = []
        return found

    def _tryout_entries_unlocked(self) -> list[dict]:
        found = self.data.get("tryout_entries")
        if not isinstance(found, list):
            found = self.data["tryout_entries"] = []
        return found

    def _tryout_scores_unlocked(self) -> list[dict]:
        found = self.data.get("tryout_scores")
        if not isinstance(found, list):
            found = self.data["tryout_scores"] = []
        return found

    def _tryout_unlocked(self, tryout_id: str, scope: set | None) -> dict:
        tryout = next((t for t in self._tryouts_unlocked() if t.get("id") == tryout_id), None)
        if tryout is None or not self._tryout_in_scope(tryout, scope):
            raise KeyError("Tryout not found")
        return tryout

    @staticmethod
    def _tryout_in_scope(tryout: dict, scope: set | None) -> bool:
        teams = tryout.get("team_ids") or []
        return scope is None or not teams or bool(set(teams) & scope)

    @staticmethod
    def _parse_rubric(raw: object) -> list[dict]:
        if not isinstance(raw, list) or not raw:
            raise ValueError("Add at least one thing to score")
        if len(raw) > MAX_RUBRIC_ITEMS:
            raise ValueError(f"Keep the rubric to {MAX_RUBRIC_ITEMS} items")
        items, names = [], set()
        for entry in raw:
            if not isinstance(entry, dict):
                raise ValueError("Each rubric item needs a name")
            name = clean_text(entry.get("name"), "Rubric item", 60)
            if name.casefold() in names:
                raise ValueError(f"“{name}” is in the rubric twice")
            names.add(name.casefold())
            kind = entry.get("kind", "score")
            if kind not in TRYOUT_ITEM_KINDS:
                raise ValueError("Rubric items are scored 1–5 or measured")
            item = {"id": entry.get("id") if isinstance(entry.get("id"), str) and re.fullmatch(ID_RE, entry.get("id")) else new_id("item"), "name": name, "kind": kind}
            if kind == "score":
                weight = entry.get("weight", 1)
                if not isinstance(weight, (int, float)) or isinstance(weight, bool) or not 0 < weight <= 5:
                    raise ValueError("Weights must be more than 0 and at most 5")
                item["weight"] = weight
            else:
                item["unit"] = clean_optional_text(entry.get("unit"), 16)
                item["higher_better"] = entry.get("higher_better") is not False
            items.append(item)
        return items

    def _tryout_contact_unlocked(self, player: dict) -> dict:
        for contact in self.data["contacts"]:
            if contact.get("kind", "family") == "family" and player.get("id") in (contact.get("player_ids") or []):
                return {"parent_name": contact.get("name", ""), "email": contact.get("email", ""), "phone": contact.get("phone", "")}
        return {"parent_name": "", "email": "", "phone": ""}

    def _next_bib_unlocked(self, tryout_id: str) -> int:
        used = [e.get("bib") for e in self._tryout_entries_unlocked() if e.get("tryout_id") == tryout_id and isinstance(e.get("bib"), int)]
        return max(used, default=0) + 1

    def _tryout_summary_unlocked(self, tryout: dict) -> dict:
        entries = [e for e in self._tryout_entries_unlocked() if e.get("tryout_id") == tryout["id"]]
        return {
            **{k: tryout.get(k) for k in ("id", "name", "date", "location", "team_ids", "signup_open", "created_at")},
            "players": len(entries),
            "checked_in": sum(1 for e in entries if e.get("checked_in_at")),
            "offers": sum(1 for e in entries if (e.get("offer") or {}).get("status") not in (None, "", "not_selected")),
        }

    def _tryout_analysis(self, scope: set | None) -> list[dict]:
        """Every tryout's board for the Reports page: averaged scores, check-in
        and offers per player. Evaluator notes stay on the Tryouts page."""
        with self.lock:
            tryouts = [t for t in self._tryouts_unlocked() if self._tryout_in_scope(t, scope)]
        out = []
        for tryout in tryouts:
            detail = self.tryout_detail(tryout["id"], scope, "")
            out.append({
                **{k: detail.get(k) for k in ("id", "name", "date", "location", "team_ids", "rubric")},
                "entries": [
                    {k: e.get(k) for k in ("id", "name", "birth_year", "positions", "bib", "source", "player_id", "averages", "overall", "evaluators")}
                    | {
                        "checked_in": bool(e.get("checked_in_at")),
                        "disagree": len(e.get("disagree") or []),
                        "offer": (e.get("offer") or {}).get("status", "") if isinstance(e.get("offer"), dict) else "",
                        "offer_team": (e.get("offer") or {}).get("team_name", "") if isinstance(e.get("offer"), dict) else "",
                    }
                    for e in detail.get("entries", [])
                ],
            })
        out.sort(key=lambda t: (t.get("date") or "", t.get("name") or ""), reverse=True)
        return out

    def can_send_tryout_letters(self, session: dict | None, tryout_id: str) -> bool:
        if not session:
            return False
        if session.get("role") == "coach":
            return True
        if session.get("role") != "staff" or not session_is_content(session):
            return False
        with self.lock:
            member = next((m for m in self.data["staff"] if m.get("id") == session.get("staff_id")), None)
            if member is None or str(member.get("role") or "").strip().lower() not in HEAD_COACH_ROLES:
                return False
            tryout = next((t for t in self._tryouts_unlocked() if t.get("id") == tryout_id), None)
            mine = member.get("team_ids") if isinstance(member.get("team_ids"), list) else []
            teams = (tryout or {}).get("team_ids") or []
            return not mine or not teams or bool(set(mine) & set(teams))

    def list_tryouts(self, scope: set | None) -> dict:
        with self.lock:
            rows = [self._tryout_summary_unlocked(t) for t in self._tryouts_unlocked() if self._tryout_in_scope(t, scope)]
        rows.sort(key=lambda t: (t.get("date") or "", t.get("created_at") or ""), reverse=True)
        return {"tryouts": rows, "default_rubric": [dict(i) for i in DEFAULT_TRYOUT_RUBRIC]}

    def tryout_detail(self, tryout_id: str, scope: set | None, viewer: str) -> dict:
        with self.lock:
            tryout = self._tryout_unlocked(tryout_id, scope)
            rubric = tryout.get("rubric") or []
            scores = [s for s in self._tryout_scores_unlocked() if s.get("tryout_id") == tryout_id]
            entries = []
            for entry in self._tryout_entries_unlocked():
                if entry.get("tryout_id") != tryout_id:
                    continue
                mine = [s for s in scores if s.get("entry_id") == entry["id"]]
                averages, spread = {}, {}
                for item in rubric:
                    values = [s["scores"][item["id"]] for s in mine if isinstance((s.get("scores") or {}).get(item["id"]), (int, float))]
                    if values:
                        averages[item["id"]] = round(sum(values) / len(values), 2)
                        spread[item["id"]] = round(max(values) - min(values), 2)
                weighted = [(averages[i["id"]], i.get("weight", 1)) for i in rubric if i["kind"] == "score" and i["id"] in averages]
                overall = round(sum(v * w for v, w in weighted) / sum(w for _, w in weighted), 2) if weighted else None
                entries.append({
                    **{k: entry.get(k) for k in ("id", "name", "birth_year", "positions", "parent_name", "email", "phone", "bib", "checked_in_at", "source", "player_id", "offer", "delivery", "result_sent_at", "created_at")},
                    "reach": self._tryout_reach_unlocked(entry),
                    "parent_names": self._tryout_family_names_unlocked(entry),
                    "history": [dict(h) for h in entry.get("history") or []],
                    "averages": averages,
                    "overall": overall,
                    "evaluators": len(mine),
                    "disagree": [i["name"] for i in rubric if i["kind"] == "score" and spread.get(i["id"], 0) >= TRYOUT_DISAGREE],
                    "mine": next(({"scores": dict(s.get("scores") or {}), "note": s.get("note", "")} for s in mine if s.get("evaluator") == viewer), None),
                    "evaluations": [
                        {"evaluator_name": s.get("evaluator_name", ""), "scores": dict(s.get("scores") or {}), "note": s.get("note", ""), "updated_at": s.get("updated_at", "")}
                        for s in sorted(mine, key=lambda s: s.get("updated_at", ""))
                    ],
                })
            entries.sort(key=lambda e: (e.get("bib") is None, e.get("bib") or 0, str(e.get("name") or "").casefold()))
            return {
                **{k: tryout.get(k) for k in ("id", "name", "date", "location", "team_ids", "signup_open", "signup_token", "notes", "created_at", "created_by")},
                "rubric": [dict(i) for i in rubric],
                "entries": entries,
                "delivery": {"email": self.notifier.email_ready, "text": self.notifier.text_ready},
            }

    def save_tryout(self, payload: object, scope: set | None, by: str, tryout_id: str | None = None) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the tryout in the request body")
        with self.lock:
            if tryout_id:
                tryout = self._tryout_unlocked(tryout_id, scope)
            else:
                if len(self._tryouts_unlocked()) >= MAX_TRYOUTS:
                    raise ValueError("Remove an old tryout before adding another")
                tryout = {"id": new_id("tryout"), "signup_token": secrets.token_urlsafe(18), "signup_open": True, "created_at": utc_now(), "created_by": by}
            if "name" in payload or not tryout_id:
                tryout["name"] = clean_text(payload.get("name"), "Tryout name", 80)
            if "date" in payload:
                date = str(payload.get("date") or "")
                if date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
                    raise ValueError("Pick the tryout date")
                tryout["date"] = date
            if "location" in payload:
                tryout["location"] = clean_optional_text(payload.get("location"), 120)
            if "notes" in payload:
                tryout["notes"] = clean_optional_text(payload.get("notes"), 400)
            if "team_ids" in payload:
                teams = payload.get("team_ids") or []
                known = {t.get("id") for t in self.data["teams"]}
                if not isinstance(teams, list) or any(t not in known for t in teams):
                    raise ValueError("Unknown team")
                if scope is not None and any(t not in scope for t in teams):
                    raise PermissionError("Not allowed")
                tryout["team_ids"] = list(dict.fromkeys(teams))
            if "signup_open" in payload:
                tryout["signup_open"] = payload.get("signup_open") is True
            if "rubric" in payload or not tryout_id:
                tryout["rubric"] = self._parse_rubric(payload.get("rubric") if "rubric" in payload else [dict(i) for i in DEFAULT_TRYOUT_RUBRIC])
            if payload.get("new_link"):
                tryout["signup_token"] = secrets.token_urlsafe(18)
            tryout["updated_at"] = utc_now()
            if not tryout_id:
                self._tryouts_unlocked().append(tryout)
            self._save()
        return self.tryout_detail(tryout["id"], scope, "")

    def delete_tryout(self, tryout_id: str, scope: set | None) -> None:
        with self.lock:
            tryout = self._tryout_unlocked(tryout_id, scope)
            self._tryouts_unlocked().remove(tryout)
            self.data["tryout_entries"] = [e for e in self._tryout_entries_unlocked() if e.get("tryout_id") != tryout_id]
            self.data["tryout_scores"] = [s for s in self._tryout_scores_unlocked() if s.get("tryout_id") != tryout_id]
            self._save()

    def _entry_fields(self, payload: dict, partial: bool) -> dict:
        out = {}
        if "name" in payload or not partial:
            out["name"] = clean_text(payload.get("name"), "Player name", 80)
        if "birth_year" in payload:
            year = payload.get("birth_year")
            if year in (None, ""):
                out["birth_year"] = None
            else:
                try:
                    year = int(year)
                except (TypeError, ValueError):
                    raise ValueError("Birth year must be a year like 2013") from None
                if not 1990 <= year <= datetime.now().year:
                    raise ValueError("Birth year must be a year like 2013")
                out["birth_year"] = year
        if "positions" in payload:
            out["positions"] = clean_optional_text(payload.get("positions"), 80)
        if "parent_name" in payload:
            out["parent_name"] = clean_optional_text(payload.get("parent_name"), 80)
        if "email" in payload:
            email = clean_optional_text(payload.get("email"), 160)
            if email and not EMAIL_RE.match(email):
                raise ValueError("Check the email address")
            out["email"] = email
        if "phone" in payload:
            phone = clean_optional_text(payload.get("phone"), 30)
            if phone and not sms_number(phone):
                raise ValueError("Check the phone number")
            out["phone"] = phone
        return out

    def add_tryout_entries(self, tryout_id: str, payload: object, scope: set | None, by: str) -> dict:
        """A coach adds one new player, or returning players from the roster."""
        if not isinstance(payload, dict):
            raise ValueError("Send the player in the request body")
        with self.lock:
            self._tryout_unlocked(tryout_id, scope)
            entries = self._tryout_entries_unlocked()
            here = [e for e in entries if e.get("tryout_id") == tryout_id]
            added = []
            if payload.get("player_ids"):
                wanted = payload.get("player_ids")
                if not isinstance(wanted, list):
                    raise ValueError("Players must be a list")
                taken = {e.get("player_id") for e in here}
                for player in self.data["players"]:
                    if player.get("id") not in wanted or player["id"] in taken:
                        continue
                    if scope is not None and player.get("team_id") not in scope:
                        continue
                    added.append({
                        "name": player.get("name", ""),
                        "player_id": player["id"],
                        "positions": ", ".join(p for p in (player.get("position"), player.get("secondary_position")) if p),
                        "source": "returning",
                        **self._tryout_contact_unlocked(player),
                    })
            else:
                fields = self._entry_fields(payload, partial=False)
                added.append({"positions": "", "parent_name": "", "email": "", "phone": "", "birth_year": None, **fields, "source": "coach"})
            if not added:
                raise ValueError("Those players are already in this tryout")
            if len(here) + len(added) > MAX_TRYOUT_ENTRIES:
                raise ValueError(f"A tryout holds up to {MAX_TRYOUT_ENTRIES} players")
            for item in added:
                entries.append({"id": new_id("entry"), "tryout_id": tryout_id, "bib": None, "checked_in_at": "", "created_at": utc_now(), "created_by": by, **item})
            self._save()
        return {"added": len(added)}

    def update_tryout_entry(self, tryout_id: str, entry_id: str, payload: object, scope: set | None, by: str = "") -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the change in the request body")
        with self.lock:
            self._tryout_unlocked(tryout_id, scope)
            entry = next((e for e in self._tryout_entries_unlocked() if e.get("id") == entry_id and e.get("tryout_id") == tryout_id), None)
            if entry is None:
                raise KeyError("Player not found in this tryout")
            entry.update(self._entry_fields(payload, partial=True))
            if "bib" in payload:
                bib = payload.get("bib")
                if bib in (None, ""):
                    entry["bib"] = None
                else:
                    if not isinstance(bib, int) or isinstance(bib, bool) or not 1 <= bib <= 9999:
                        raise ValueError("Tryout numbers run from 1 to 9999")
                    if any(e.get("bib") == bib and e["id"] != entry_id for e in self._tryout_entries_unlocked() if e.get("tryout_id") == tryout_id):
                        raise ValueError(f"Number {bib} is already taken")
                    entry["bib"] = bib
            if "checked_in" in payload:
                if payload.get("checked_in") is True:
                    entry["checked_in_at"] = entry.get("checked_in_at") or utc_now()
                    if entry.get("bib") is None:
                        entry["bib"] = self._next_bib_unlocked(tryout_id)
                else:
                    entry["checked_in_at"] = ""
            if "offer_status" in payload:
                status = payload.get("offer_status")
                if status not in TRYOUT_OFFER_STATUSES:
                    raise ValueError("Unknown offer status")
                offer = entry.get("offer") if isinstance(entry.get("offer"), dict) else {}
                if offer.get("status", "") != status:
                    self._tryout_history_unlocked(entry, {"by": by, "kind": "status", "status": status})
                offer["status"] = status
                offer["updated_at"] = utc_now()
                entry["offer"] = offer if status else None
            self._save()
            return {k: entry.get(k) for k in ("id", "name", "bib", "checked_in_at", "offer")}

    def delete_tryout_entry(self, tryout_id: str, entry_id: str, scope: set | None) -> None:
        with self.lock:
            self._tryout_unlocked(tryout_id, scope)
            entries = self._tryout_entries_unlocked()
            entry = next((e for e in entries if e.get("id") == entry_id and e.get("tryout_id") == tryout_id), None)
            if entry is None:
                raise KeyError("Player not found in this tryout")
            entries.remove(entry)
            self.data["tryout_scores"] = [s for s in self._tryout_scores_unlocked() if s.get("entry_id") != entry_id]
            self._save()

    def save_tryout_score(self, tryout_id: str, entry_id: str, payload: object, scope: set | None, viewer: str, name: str) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the scores in the request body")
        with self.lock:
            tryout = self._tryout_unlocked(tryout_id, scope)
            if not any(e.get("id") == entry_id and e.get("tryout_id") == tryout_id for e in self._tryout_entries_unlocked()):
                raise KeyError("Player not found in this tryout")
            items = {i["id"]: i for i in tryout.get("rubric") or []}
            raw = payload.get("scores") or {}
            if not isinstance(raw, dict):
                raise ValueError("Scores must be a list of ratings")
            scores = {}
            for key, value in raw.items():
                item = items.get(key)
                if item is None:
                    raise ValueError("That item isn't on this tryout's rubric")
                if value is None or value == "":
                    continue
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise ValueError(f"Enter a number for {item['name']}")
                if item["kind"] == "score" and not (1 <= value <= 5 and value * 2 == int(value * 2)):
                    raise ValueError(f"Score {item['name']} from 1 to 5")
                if item["kind"] == "number" and not 0 <= value <= 100000:
                    raise ValueError(f"Check the {item['name']} measurement")
                scores[key] = value
            note = parse_optional_notes(payload.get("note"))
            if len(note) > 1000:
                raise ValueError("Keep the note to 1000 characters")
            found = self._tryout_scores_unlocked()
            record = next((s for s in found if s.get("entry_id") == entry_id and s.get("evaluator") == viewer), None)
            if record is None:
                record = {"id": new_id("score"), "tryout_id": tryout_id, "entry_id": entry_id, "evaluator": viewer}
                found.append(record)
            record.update(scores=scores, note=note, evaluator_name=name, updated_at=utc_now())
            if not scores and not note:
                found.remove(record)
            self._save()
            return {"scores": scores, "note": note}

    # -- tryout result emails ------------------------------------------------
    # Two built-in letters (made the team / didn't) that coaches can edit,
    # copy and restore. Every change is logged, and every send, status change
    # and family reply lands in the player's tryout history.
    def _tryout_templates_unlocked(self) -> list[dict]:
        found = self.data.get("tryout_templates")
        if not isinstance(found, list):
            found = self.data["tryout_templates"] = [
                {**dict(t), "builtin": True, "created_at": utc_now(), "created_by": "Cutnine", "updated_at": "", "updated_by": ""}
                for t in DEFAULT_TRYOUT_TEMPLATES
            ]
        return found

    def _tryout_template_log_unlocked(self) -> list[dict]:
        found = self.data.get("tryout_template_log")
        if not isinstance(found, list):
            found = self.data["tryout_template_log"] = []
        return found

    def _log_template_unlocked(self, template: dict, action: str, by: str, fields: list[str] | None = None) -> None:
        log = self._tryout_template_log_unlocked()
        log.append({"id": new_id("tlog"), "at": utc_now(), "by": by, "template_id": template["id"], "template_name": template.get("name", ""), "action": action, "fields": fields or []})
        del log[:-MAX_TRYOUT_TEMPLATE_LOG]

    @staticmethod
    def _parse_template_fields(payload: dict, base: dict) -> dict:
        out = {}
        if "name" in payload or not base.get("name"):
            out["name"] = clean_text(payload.get("name"), "Template name", 60)
        if "kind" in payload:
            if payload.get("kind") not in TRYOUT_TEMPLATE_KINDS:
                raise ValueError("Pick who the template is for")
            out["kind"] = payload["kind"]
        for key, label, limit, block in TRYOUT_TEMPLATE_FIELDS:
            if key not in payload:
                continue
            value = payload.get(key)
            if key in ("subject", "body"):
                out[key] = (clean_text_block if block else clean_text)(value, label, limit)
            elif block:
                text = "" if value in (None, "") else clean_text_block(value, label, limit)
                out[key] = text
            else:
                text = " ".join(str(value or "").split())
                if len(text) > limit:
                    raise ValueError(f"{label} must be {limit} characters or fewer")
                out[key] = text
        return out

    def _template_view(self, template: dict) -> dict:
        return {k: template.get(k, "") for k in ("id", "kind", "name", "builtin", "copied_from", "imported_from", "created_at", "created_by", "updated_at", "updated_by")} | {
            key: template.get(key, "") for key, *_ in TRYOUT_TEMPLATE_FIELDS
        } | {"builtin": bool(template.get("builtin")), "greeting": template.get("greeting", DEFAULT_GREETING)}

    def list_tryout_templates(self) -> dict:
        with self.lock:
            templates = [self._template_view(t) for t in self._tryout_templates_unlocked()]
            log = list(reversed(self._tryout_template_log_unlocked()))[:200]
        return {
            "templates": templates,
            "log": [dict(e) for e in log],
            "tokens": [{"token": t, "label": label} for t, label in TRYOUT_TEMPLATE_TOKENS],
            "fields": [{"key": k, "label": label, "max": limit, "multiline": block} for k, label, limit, block in TRYOUT_TEMPLATE_FIELDS],
            "kinds": [{"id": k, "label": TEMPLATE_KIND_LABELS[k]} for k in TRYOUT_TEMPLATE_KINDS],
            "import_types": list(letter_import.IMPORT_TYPES),
        }

    def _tryout_template_unlocked(self, template_id: str) -> dict:
        template = next((t for t in self._tryout_templates_unlocked() if t.get("id") == template_id), None)
        if template is None:
            raise KeyError("Template not found")
        return template

    def save_tryout_template(self, payload: object, by: str, template_id: str | None = None) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the template in the request body")
        with self.lock:
            templates = self._tryout_templates_unlocked()
            if template_id:
                template = self._tryout_template_unlocked(template_id)
                fields = self._parse_template_fields(payload, template)
                changed = [k for k, v in fields.items() if template.get(k, "") != v]
                if changed:
                    template.update(fields, updated_at=utc_now(), updated_by=by)
                    self._log_template_unlocked(template, "edited", by, changed)
            else:
                if len(templates) >= MAX_TRYOUT_TEMPLATES:
                    raise ValueError("Delete a template you don't use before adding another")
                source = self._tryout_template_unlocked(payload["copy_of"]) if payload.get("copy_of") else {}
                base = {k: source.get(k, "") for k in ("kind", *(f[0] for f in TRYOUT_TEMPLATE_FIELDS))}
                base["kind"] = base["kind"] or "offer"
                if source and "name" not in payload:
                    payload = {**payload, "name": f"{source.get('name', 'Template')} (copy)"[:60]}
                imported = clean_optional_text(payload.get("imported_from"), 120) if not source else ""
                template = {"id": new_id("tpl"), **base, "greeting": source.get("greeting", DEFAULT_GREETING), "builtin": False, "copied_from": source.get("name", ""), "imported_from": imported, "created_at": utc_now(), "created_by": by, "updated_at": "", "updated_by": ""}
                template.update(self._parse_template_fields(payload, {}))
                for key in ("subject", "body"):
                    if not template.get(key):
                        raise ValueError(f"{'Subject' if key == 'subject' else 'Letter'} is required")
                templates.append(template)
                action = f"copied from {source.get('name')}" if source else f"imported from {imported}" if imported else "created"
                self._log_template_unlocked(template, action, by)
            self._save()
            return self._template_view(template)

    def import_tryout_template(self, filename: str, data: bytes) -> dict:
        """A draft template read from an uploaded letter (not saved yet)."""
        name = clean_optional_text(filename, 120)
        if data and len(data) > letter_import.MAX_IMPORT_BYTES:
            raise ValueError("That file is too big to import (15 MB at most)")
        if not data:
            raise ValueError("Choose a file or paste the letter")
        try:
            text = letter_import.extract_text(name, data)
        except letter_import.ImportError_ as exc:
            raise ValueError(str(exc)) from None
        except Exception:  # a damaged or unusual file
            raise ValueError("Couldn't read that file. Try saving it again as .docx or PDF, or paste the text.") from None
        parsed = letter_import.parse_letter(text)
        found = parsed["fields"]
        kind = found.get("kind", "general")
        builtin = next((t for t in DEFAULT_TRYOUT_TEMPLATES if t["kind"] == kind), None)
        draft = {key: "" for key, *_ in TRYOUT_TEMPLATE_FIELDS}
        defaults_used = []
        for key, *_ in TRYOUT_TEMPLATE_FIELDS:
            if found.get(key):
                draft[key] = found[key]
            elif key.startswith(("sign_", "foot_")) or key in ("closing", "greeting"):
                draft[key] = _TRYOUT_LETTER_SHARED.get(key, "")
                if key.startswith(("sign_", "foot_")) and draft[key]:
                    defaults_used.append(key)
        draft["subject"] = (builtin or {}).get("subject") or "A note from {club}"
        first_sentence = re.split(r"(?<=[.!?])\s", draft["body"].replace("\n", " "), maxsplit=1)[0]
        draft["text"] = (builtin or {}).get("text") or first_sentence[:200]
        for key, *_rest in TRYOUT_TEMPLATE_FIELDS:
            limit = _rest[1]
            draft[key] = draft[key][:limit]
        stem = re.sub(r"\.[A-Za-z0-9]{2,5}$", "", name).replace("_", " ").strip()
        draft.update(kind=kind, name=(stem or TEMPLATE_KIND_LABELS[kind])[:60], imported_from=name or "pasted text")
        notes = [f"Looks like: {TEMPLATE_KIND_LABELS[kind]}. Change “Who it's for” if that's wrong."] + parsed["notes"]
        if any(k.startswith("sign_") for k in defaults_used):
            notes.append("Parts of the signature weren't in the file, so the club's usual signature fills those in.")
        if any(k.startswith("foot_") for k in defaults_used):
            notes.append("The footer uses the club's usual address and contacts where the file had none.")
        return {"draft": draft, "notes": notes, "text": text}

    @property
    def template_image_dir(self) -> Path:
        return self.path.parent / "template_images"

    def save_template_image(self, stream, length: int) -> dict:
        """Keep an image pasted into a template's letter. The returned marker
        goes in the letter where the image should show."""
        if length <= 0:
            raise ValueError("The image is empty")
        if length > MAX_TEMPLATE_IMAGE_BYTES:
            raise ValueError(f"Images can be at most {MAX_TEMPLATE_IMAGE_BYTES // (1024 * 1024)} MB")
        data = stream.read(length)
        if len(data) < length:
            raise ValueError("The upload was interrupted; try again")
        kind = sniff_image_type(data[:16])
        if kind not in TEMPLATE_IMAGE_TYPES:
            raise ValueError("Paste a PNG, JPG or GIF image")
        image_id = f"timg-{secrets.token_hex(12)}"
        folder = self.template_image_dir
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"{image_id}.{TEMPLATE_IMAGE_TYPES[kind]}"
        tmp = target.with_name(target.name + ".part")
        try:
            tmp.write_bytes(data)
            os.replace(tmp, target)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        return {"id": image_id, "marker": f"[image:{image_id}]", "type": kind, "size": len(data)}

    def _template_images(self, template: dict) -> list[tuple[str, bytes, str]]:
        """(id, data, subtype) for each image the letter shows that's still on disk."""
        found = []
        for image_id in dict.fromkeys(TEMPLATE_IMAGE_RE.findall(template.get("body") or "")):
            for ext in TEMPLATE_IMAGE_TYPES.values():
                path = self.template_image_dir / f"{image_id}.{ext}"
                try:
                    data = path.read_bytes()
                except OSError:
                    continue
                found.append((image_id, data, "jpeg" if ext == "jpg" else ext))
                break
        return found

    def delete_tryout_template(self, template_id: str, by: str) -> None:
        with self.lock:
            template = self._tryout_template_unlocked(template_id)
            if template.get("builtin"):
                raise ValueError("The built-in templates can't be deleted; edit them or restore the original")
            self._tryout_templates_unlocked().remove(template)
            self._log_template_unlocked(template, "deleted", by)
            self._save()

    def restore_tryout_template(self, template_id: str, by: str) -> dict:
        with self.lock:
            template = self._tryout_template_unlocked(template_id)
            original = next((dict(t) for t in DEFAULT_TRYOUT_TEMPLATES if t["id"] == template_id), None)
            if original is None:
                raise ValueError("Only the built-in templates have an original to restore")
            changed = [k for k, v in original.items() if template.get(k, "") != v]
            template.update(original, updated_at=utc_now(), updated_by=by)
            self._log_template_unlocked(template, "restored the original", by, changed)
            self._save()
            return self._template_view(template)

    def _tryout_roster_player_unlocked(self, entry: dict) -> dict | None:
        """The roster player a tryout entry is: the one it was added from, or
        a returning player who signed up under the same name (only when
        exactly one roster player has it)."""
        if entry.get("player_id"):
            player = next((p for p in self.data["players"] if p.get("id") == entry["player_id"]), None)
            if player is not None:
                return player
        key = " ".join(str(entry.get("name") or "").lower().split())
        if not key:
            return None
        same = [p for p in self.data["players"] if " ".join(str(p.get("name") or "").lower().split()) == key]
        return same[0] if len(same) == 1 else None

    def _tryout_families_unlocked(self, entry: dict) -> list[dict]:
        player = self._tryout_roster_player_unlocked(entry)
        if player is None:
            return []
        return [c for c in self.data["contacts"] if c.get("kind", "family") == "family" and player["id"] in (c.get("player_ids") or [])]

    def _tryout_reach_unlocked(self, entry: dict) -> dict:
        """Where a family's letters go: what they gave at tryout signup, plus
        the roster family contacts of a returning player."""
        emails, phones, family = [], [], []
        def take(email: object, phone: object, source: str) -> None:
            email = str(email or "").strip()
            if email and EMAIL_RE.match(email) and email.lower() not in (e.lower() for e in emails) and len(emails) < MAX_TRYOUT_REACH:
                emails.append(email)
                if source:
                    family.append(email)
            number = sms_number(phone)
            if number and number not in phones and len(phones) < MAX_TRYOUT_REACH:
                phones.append(number)
                if source:
                    family.append(number)
        take(entry.get("email"), entry.get("phone"), "")
        for contact in self._tryout_families_unlocked(entry):
            take(contact.get("email"), contact.get("phone"), "family")
        return {"emails": emails, "phones": phones, "from_family": family}

    def _tryout_family_names_unlocked(self, entry: dict) -> list[str]:
        names = []
        for name in [entry.get("parent_name") or ""] + [c.get("name", "") for c in self._tryout_families_unlocked(entry)]:
            if name and name.lower() not in (n.lower() for n in names):
                names.append(name)
        return names

    def _tryout_values_unlocked(self, tryout: dict, entry: dict | None, team_label: str, coach: str) -> dict:
        name = (entry or {}).get("name") or "Jordan Taylor"
        first = name.split(" ")[0]
        parents = self._tryout_family_names_unlocked(entry) if entry else ["Alex and Sam Taylor"]
        day = tryout.get("date") or ""
        return {
            "player": first,
            "player_full": name,
            "family": family_greeting(parents, first),
            "team": team_label or "the team",
            "tryout": tryout.get("name") or "tryout",
            "tryout_date": letter_date(datetime.strptime(day, "%Y-%m-%d"))[0] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) else "",
            "club": self._branding_name_unlocked(),
            "coach": coach,
        }

    def _send_template_unlocked(self, payload: dict, kind: str) -> dict:
        """The template for a send, with this send's own edits on top."""
        if isinstance(payload.get("template"), dict):
            template = {"kind": kind, **self._parse_template_fields({"name": "Preview", **payload["template"]}, {})}
        else:
            template = dict(self._tryout_template_unlocked(str(payload.get("template_id") or "")))
            if template.get("kind") != kind:
                raise ValueError("That template is for the other result")
        template.update({k: v for k, v in self._parse_template_fields({k: payload[k] for k in ("subject", "body", "text") if k in payload}, template).items()})
        return template

    def preview_tryout_letter(self, payload: object, scope: set | None, coach: str) -> dict:
        """The letter as one family would get it (or a sample family)."""
        if not isinstance(payload, dict):
            raise ValueError("Send the template in the request body")
        kind = payload.get("kind") if payload.get("kind") in TRYOUT_TEMPLATE_KINDS else "offer"
        brand = self.branding()
        with self.lock:
            template = self._send_template_unlocked(payload, kind)
            tryout, entry = {"name": "12U team tryout"}, None
            if payload.get("tryout_id"):
                tryout = self._tryout_unlocked(str(payload["tryout_id"]), scope)
                entry = next((e for e in self._tryout_entries_unlocked() if e.get("id") == payload.get("entry_id") and e.get("tryout_id") == tryout["id"]), None)
            team_label = clean_optional_text(payload.get("team_label"), 120) or template.get("team_name") or "Alpha 12U"
            values = self._tryout_values_unlocked(tryout, entry, team_label, coach)
        logo = brand_logo_path(brand, "light")
        links = {"page": "#", "accept": "#", "decline": "#"} if kind == "offer" else None
        srcs = {i: f"data:image/{sub};base64,{base64.b64encode(data).decode()}" for i, data, sub in self._template_images(template)}
        letter = tryout_letter(brand, template, values, logo, links, srcs)
        # The app's own pages forbid inline styles, so the preview is served
        # from its own URL with a policy that allows them (and nothing else).
        preview_id = secrets.token_urlsafe(12)
        with self.lock:
            previews = self.__dict__.setdefault("_letter_previews", {})
            previews[preview_id] = letter["html"]
            for stale in list(previews)[:-30]:
                previews.pop(stale, None)
        return {**letter, "preview_url": f"/api/tryout-templates/preview/{preview_id}"}

    def letter_preview_html(self, preview_id: str) -> str:
        with self.lock:
            found = self.__dict__.get("_letter_previews", {}).get(preview_id)
        if found is None:
            raise KeyError("Preview expired")
        return found

    def _tryout_history_unlocked(self, entry: dict, event: dict) -> dict:
        history = entry.get("history") if isinstance(entry.get("history"), list) else []
        event = {"id": new_id("note"), "at": utc_now(), **event}
        history.append(event)
        entry["history"] = history[-MAX_TRYOUT_HISTORY:]
        return event

    def send_tryout_offers(self, tryout_id: str, payload: object, scope: set | None, by: str, origin: str = "") -> dict:
        """Email or text each chosen family an offer, a not-selected letter
        or any message, and record who sent what to whom."""
        if not isinstance(payload, dict):
            raise ValueError("Send the offer in the request body")
        kind = payload.get("kind", "offer")
        if kind not in TRYOUT_SEND_KINDS:
            raise ValueError("Choose an offer, a not-selected letter or a message")
        templated = kind != "message" and bool(payload.get("template_id"))
        message = "" if templated else clean_text_block(payload.get("message"), "Message", 1500)
        channels = payload.get("channels") or ["email", "text"]
        if not isinstance(channels, list) or not channels or any(c not in ("email", "text") for c in channels):
            raise ValueError("Choose email, text or both")
        copies = {k: v for k, v in (("cc", parse_copy_emails(payload.get("cc"), "CC")), ("bcc", parse_copy_emails(payload.get("bcc"), "BCC"))) if v}
        if sum(len(v) for v in copies.values()) > MAX_LETTER_COPIES:
            raise ValueError(f"Copy at most {MAX_LETTER_COPIES} people")
        brand = self.branding() if templated else {}
        logo = self._email_logo(brand) if templated else None
        with self.lock:
            tryout = self._tryout_unlocked(tryout_id, scope)
            template = self._send_template_unlocked(payload, kind) if templated else None
            pasted = self._template_images(template) if template else []
            team_name = ""
            if payload.get("team_id"):
                team = next((t for t in self.data["teams"] if t.get("id") == payload.get("team_id")), None)
                if team is None:
                    raise ValueError("Unknown team")
                team_name = team.get("name", "")
            if kind == "offer" and templated and not team_name:
                raise ValueError("Choose the team you're offering")
            team_label = clean_optional_text(payload.get("team_label"), 120) or (template or {}).get("team_name") or team_name
            wanted = payload.get("entry_ids") or []
            if not isinstance(wanted, list) or not wanted:
                raise ValueError("Choose who to send it to")
            club = self._branding_name_unlocked()
            sent_to, skipped, batches = 0, [], []
            for entry in self._tryout_entries_unlocked():
                if entry.get("tryout_id") != tryout_id or entry.get("id") not in wanted:
                    continue
                first = (entry.get("name") or "").split(" ")[0]
                reach = self._tryout_reach_unlocked(entry)
                can_email = "email" in channels and bool(reach["emails"]) and self.notifier.email_ready
                can_text = "text" in channels and bool(reach["phones"]) and self.notifier.text_ready
                record = {"by": by, "kind": kind, "template": (template or {}).get("name", ""), "team_name": team_label, **({k: list(v) for k, v in copies.items()} if can_email else {})}
                if not can_email and not can_text:
                    skipped.append(entry.get("name", ""))
                    self._tryout_history_unlocked(entry, {**record, "deliveries": [], "skipped": "No email or phone that can be reached"})
                    continue
                token = secrets.token_urlsafe(18) if kind == "offer" else ""
                jobs = []
                if template:
                    links = None
                    if token:
                        page = f"{origin}/static/offer.html?t={token}"
                        links = {"page": page, "accept": f"{page}&a=accept", "decline": f"{page}&a=decline"}
                    letter = tryout_letter(brand, template, self._tryout_values_unlocked(tryout, entry, team_label, by), "cid:club-logo" if logo else "", links,
                                           {i: f"cid:{i}" for i, *_ in pasted})
                    images = (((*logo, "club-logo"),) if logo else ()) + tuple((data, sub, i) for i, data, sub in pasted)
                    record["subject"] = letter["subject"]
                    if can_email:
                        jobs += [("email", email, letter["subject"], letter["text"], letter["html"], images, copies) for email in reach["emails"]]
                    if can_text:
                        jobs += [("text", phone, "", letter["sms"], "", (), {}) for phone in reach["phones"]]
                else:
                    body = message.replace("{player}", first).replace("{team}", team_label or "the team")
                    record["subject"] = f"{club}: {tryout.get('name', 'Tryout')} results for {first}"
                    if can_email:
                        jobs += [("email", email, record["subject"], body, None, (), copies) for email in reach["emails"]]
                    if can_text:
                        jobs += [("text", phone, "", f"{club}: {body}"[:MAX_TEXT_LEN], "", (), {}) for phone in reach["phones"]]
                sent_to += 1
                now = utc_now()
                if kind == "offer":
                    entry["offer"] = {"status": "offered", "team_id": payload.get("team_id") or "", "team_name": team_name, "team_label": team_label, "sent_at": now, "sent_by": by, "updated_at": now, "token": token}
                elif kind == "cut":
                    entry["offer"] = {"status": "not_selected", "team_id": "", "team_name": "", "sent_at": now, "sent_by": by, "updated_at": now}
                    entry["result_sent_at"] = now
                else:
                    entry["result_sent_at"] = now
                entry["delivery"] = {"sent": 0, "failed": 0, "done": False}
                event = self._tryout_history_unlocked(entry, {**record, "deliveries": [{"channel": j[0], "to": j[1], "status": "sending"} for j in jobs]})
                batches.append((entry["id"], event["id"], jobs))
            if not sent_to and not skipped:
                raise ValueError("Choose who to send it to")
            signed = str((template or {}).get("sign_email") or "").strip()
            sender = (getattr(self.notifier, "smtp_from", "") or "").strip().casefold()
            if EMAIL_RE.match(signed) and signed.casefold() != sender:
                reply_to = signed
            else:
                reply_to = self._reply_to_unlocked(self._message_author_key_unlocked({"created_by": by}))
            self._save()
        for entry_id, event_id, jobs in batches:
            self._run_tryout_deliveries(entry_id, event_id, jobs, reply_to)
        return {"sent": sent_to, "skipped": skipped}

    def _run_tryout_deliveries(self, entry_id: str, event_id: str, jobs: list, reply_to: str = "") -> None:
        ref = {"kind": "tryout", "id": entry_id, "event": event_id}

        def work() -> None:
            results = []
            refused_copies: dict[str, str] = {}
            for channel, address, subject, body, html_body, images, copies in jobs:
                try:
                    refused = []
                    if channel == "text":
                        self.notifier.send_text(address, body)
                    elif html_body is None:
                        refused = self.send_branded_email(address, subject, body, copies, ref, reply_to)
                    else:
                        refused = self._send_email(address, subject, body, html_body, images, copies, ref, reply_to)
                    folded = {r.casefold() for r in refused}
                    if address.casefold() in folded:
                        results.append(("failed", REFUSED_TEXT))
                        self.support.error("Email", f"Couldn't send to {address}: {REFUSED_TEXT}")
                    else:
                        results.append(("sent", ""))
                        self.support.mark(f"{channel}_sent")
                    for copy in (*copies.get("cc", ()), *copies.get("bcc", ())):
                        if copy.casefold() in folded and copy.casefold() not in refused_copies:
                            refused_copies[copy.casefold()] = copy
                            self.support.error("Email", f"Couldn't send a copy to {copy}: {REFUSED_TEXT}")
                except Exception as exc:  # one bad address must not stop the rest
                    reason = delivery_error_text(exc)
                    results.append(("failed", reason))
                    self.support.error("Email" if channel == "email" else "Text", f"Couldn't send to {address}: {reason}")
            with self.lock:
                entry = next((e for e in self._tryout_entries_unlocked() if e.get("id") == entry_id), None)
                if entry is None:
                    return
                failed = sum(1 for r in results if r[0] == "failed") + len(refused_copies)
                entry["delivery"] = {"sent": sum(1 for r in results if r[0] == "sent"), "failed": failed, "done": True}
                event = next((h for h in entry.get("history") or [] if h.get("id") == event_id), None)
                if event:
                    now = utc_now()
                    for row, (status, reason) in zip(event.get("deliveries") or [], results):
                        row.update(status=status, at=now, **({"error": reason} if reason else {}))
                    for copy in refused_copies.values():
                        kind = "bcc" if any(copy.casefold() == c.casefold() for c in event.get("bcc") or []) else "cc"
                        event.setdefault("deliveries", []).append({"channel": "email", "to": copy, "copy": kind, "status": "failed", "at": now, "error": REFUSED_TEXT})
                self._save()

        if self.notify_async:
            threading.Thread(target=work, daemon=True).start()
        else:
            work()

    def _offer_entry_unlocked(self, token: str) -> tuple[dict, dict]:
        for entry in self._tryout_entries_unlocked():
            offer = entry.get("offer") if isinstance(entry.get("offer"), dict) else {}
            if token and offer.get("token") and hmac.compare_digest(offer["token"], token):
                tryout = next((t for t in self._tryouts_unlocked() if t.get("id") == entry.get("tryout_id")), None)
                if tryout is not None:
                    return entry, tryout
        raise KeyError("This link isn't valid anymore. Contact the club.")

    def _public_offer_view(self, entry: dict, tryout: dict) -> dict:
        offer = entry["offer"]
        return {
            "club": self._branding_name_unlocked(),
            "player": (entry.get("name") or "").split(" ")[0],
            "team": offer.get("team_label") or offer.get("team_name") or "",
            "tryout": tryout.get("name", ""),
            "status": offer.get("status", ""),
            "responded_at": offer.get("responded_at", ""),
        }

    def public_offer(self, token: str) -> dict:
        with self.lock:
            return self._public_offer_view(*self._offer_entry_unlocked(token))

    def public_offer_reply(self, token: str, payload: object) -> dict:
        answer = payload.get("answer") if isinstance(payload, dict) else None
        if answer not in ("accept", "decline"):
            raise ValueError("Choose accept or decline")
        with self.lock:
            entry, tryout = self._offer_entry_unlocked(token)
            offer = entry["offer"]
            if offer.get("status") not in ("offered", "accepted", "declined"):
                raise ValueError("This offer is closed. Contact the club.")
            status = "accepted" if answer == "accept" else "declined"
            now = utc_now()
            offer.update(status=status, responded_at=now, updated_at=now)
            who = entry.get("parent_name") or "Family"
            self._tryout_history_unlocked(entry, {"by": f"{who} (reply link)", "kind": "response", "status": status})
            self._save()
            return self._public_offer_view(entry, tryout)

    # Public sign-up: anyone with the link may add a player, nothing else.
    def public_tryout(self, token: str) -> dict:
        with self.lock:
            tryout = next((t for t in self._tryouts_unlocked() if token and hmac.compare_digest(t.get("signup_token", ""), token)), None)
            if tryout is None:
                raise KeyError("This sign-up link isn't valid anymore")
            return {
                "name": tryout.get("name", ""),
                "date": tryout.get("date", ""),
                "location": tryout.get("location", ""),
                "notes": tryout.get("notes", ""),
                "open": bool(tryout.get("signup_open")),
                "club": self._branding_name_unlocked(),
            }

    def public_tryout_signup(self, token: str, payload: object) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Fill in the form")
        if payload.get("website"):
            return {"ok": True}
        fields = {"birth_year": None, "positions": "", "parent_name": "", "email": "", "phone": "", **self._entry_fields(payload, partial=False)}
        if not fields.get("parent_name"):
            raise ValueError("Add a parent or guardian name")
        if not fields.get("email") and not fields.get("phone"):
            raise ValueError("Add an email or phone so the club can reach you")
        with self.lock:
            tryout = next((t for t in self._tryouts_unlocked() if token and hmac.compare_digest(t.get("signup_token", ""), token)), None)
            if tryout is None:
                raise KeyError("This sign-up link isn't valid anymore")
            if not tryout.get("signup_open"):
                raise ValueError("Sign-ups for this tryout are closed")
            entries = self._tryout_entries_unlocked()
            here = [e for e in entries if e.get("tryout_id") == tryout["id"]]
            key = (fields["name"].casefold(), (fields.get("email") or fields.get("phone") or "").casefold())
            if any((e.get("name", "").casefold(), (e.get("email") or e.get("phone") or "").casefold()) == key for e in here):
                return {"ok": True}
            if len(here) >= MAX_TRYOUT_ENTRIES:
                raise ValueError("This tryout is full")
            entries.append({"id": new_id("entry"), "tryout_id": tryout["id"], "bib": None, "checked_in_at": "", "created_at": utc_now(), "source": "signup", **fields})
            self._save()
        return {"ok": True}

    def deliver_due_alarms(self, now: datetime | None = None) -> int:
        """Send scheduled reminders that came due, queue the next repeat, and
        follow up with people who still haven't acknowledged."""
        now = now or datetime.now(timezone.utc)
        batches: list[tuple[str, list]] = []
        done = 0
        with self.lock:
            changed = False
            for alarm in list(self.data["alarms"]):
                if alarm.get("status") == "scheduled":
                    at = parse_utc(alarm.get("send_at"))
                    if not at or at > now:
                        continue
                    alarm["sent_at"] = now.replace(microsecond=0).isoformat()
                    batches.append((alarm["id"], self._alarm_send_unlocked(alarm)))
                    self._alarm_schedule_next_unlocked(alarm, now)
                    changed = True
                    done += 1
                    continue
                days = alarm.get("follow_up_days")
                if not days or alarm.get("follow_up_sent_at") or not self._alarm_sent(alarm):
                    continue
                sent = parse_utc(alarm.get("sent_at") or alarm.get("created_at"))
                if not sent or sent + timedelta(days=days) > now:
                    continue
                alarm["follow_up_sent_at"] = now.replace(microsecond=0).isoformat()
                count, jobs = self._alarm_nudge_unlocked(alarm, "Automatic follow-up")
                if jobs:
                    batches.append((alarm["id"], jobs))
                changed = True
                done += bool(count)
            if changed:
                self._trim_alarms_unlocked()
                self._save()
        for alarm_id, jobs in batches:
            if jobs:
                self._run_deliveries(alarm_id, jobs, "alarms")
        return done

    def delete_alarm(self, alarm_id: str, scope: set | None = None) -> None:
        with self.lock:
            alarm = next((a for a in self.data["alarms"] if a.get("id") == alarm_id), None)
            if not alarm or not self._alarm_in_scope_unlocked(alarm, scope):
                raise KeyError("Alarm not found")
            self.data["alarms"] = [a for a in self.data["alarms"] if a.get("id") != alarm_id]
            for other in self.data["alarms"]:
                if other.get("next_id") == alarm_id:
                    other.pop("next_id", None)
            self._save()

    def alarms_for_player(self, player_id: str) -> list[dict]:
        """Alarms visible to a player, each annotated with a read flag."""
        with self.lock:
            result = []
            for alarm in self.data["alarms"]:
                if not self._alarm_targets_player(alarm, player_id):
                    continue
                item = {k: v for k, v in alarm.items() if k not in ("reads", "acks", "target_ids", "nudges", "delivery", "notify", "next_id", "series_id")}
                item["read"] = player_id in (alarm.get("reads") or [])
                mine = next((a for a in alarm.get("acks") or [] if a.get("player_id") == player_id), None)
                item["acknowledged_at"] = mine.get("at", "") if mine else ""
                result.append(item)
            result.sort(key=lambda a: a.get("sent_at") or a.get("created_at", ""), reverse=True)
            return result

    def mark_alarm_read(self, alarm_id: str, player_id: str) -> None:
        with self.lock:
            alarm = next(
                (a for a in self.data["alarms"] if a.get("id") == alarm_id), None
            )
            if not alarm or not self._alarm_targets_player(alarm, player_id):
                raise KeyError("Alarm not found")
            reads = alarm.setdefault("reads", [])
            if player_id not in reads:
                reads.append(player_id)
                self._save()

    def mark_all_alarms_read(self, player_id: str) -> None:
        with self.lock:
            changed = False
            for alarm in self.data["alarms"]:
                if not self._alarm_targets_player(alarm, player_id):
                    continue
                reads = alarm.setdefault("reads", [])
                if player_id not in reads:
                    reads.append(player_id)
                    changed = True
            if changed:
                self._save()

    # -- messages (coach -> player / team / staff) -------------------------
    def _message_recipients_unlocked(self, message: dict) -> list[str]:
        return [p.get("id") for p in self.data["players"] if self._message_targets_player(message, p.get("id"), p.get("team_id"))]

    def _staff_board_readers_unlocked(self) -> dict:
        """Everyone an "All staff" message goes to, by viewer key: the coach
        account and every staff member."""
        readers = {"coach": "Coach"}
        for s in self.data["staff"]:
            if s.get("id"):
                readers[f"staff:{s['id']}"] = s.get("name") or "Staff"
        return readers

    def _message_author_key_unlocked(self, message: dict) -> str:
        key = message.get("created_by_key")
        if key:
            return key
        by = message.get("created_by") or ""
        if by == "Coach":
            return "coach"
        member = next((s for s in self.data["staff"] if s.get("name") == by), None)
        return f"staff:{member['id']}" if member and member.get("id") else ""

    def list_messages(self, scope: set | None = None, viewer: str = "") -> list[dict]:
        """Every message, newest first (coach outbox view), with read counts.
        Team-limited staff see staff messages and those sent to their teams.
        "All staff" messages also say who has read them and whether the
        viewer has."""
        with self.lock:
            team_of = {p.get("id"): p.get("team_id") for p in self.data["players"]}
            readers = self._staff_board_readers_unlocked()
            out = []
            for m in reversed(self.data["messages"]):
                if m.get("from_family") and not self._family_thread_visible_unlocked(m, viewer):
                    continue
                item = dict(m)
                if m.get("audience") == "staff":
                    author = self._message_author_key_unlocked(m)
                    recipients = [k for k in readers if k != author]
                    reads = set(m.get("staff_reads") or [])
                    item["recipient_count"] = len(recipients)
                    item["read_names"] = [readers[k] for k in recipients if k in reads]
                    item["read_count"] = len(item["read_names"])
                    item["mine"] = bool(viewer) and viewer == author
                    item["viewer_read"] = item["mine"] or viewer in reads
                item.pop("staff_reads", None)
                item.pop("created_by_key", None)
                if m.get("audience") in ("team", "player", "players"):
                    recipients = self._message_recipients_unlocked(m)
                    if scope is not None and m.get("audience") != "team" and not any(team_of.get(r) in scope for r in recipients):
                        continue
                    if scope is not None and m.get("audience") == "team" and m.get("team_id") and m.get("team_id") not in scope:
                        continue
                    item["recipient_count"] = len(recipients)
                    item["read_count"] = len([r for r in m.get("reads") or [] if r in recipients])
                item.pop("reads", None)
                if isinstance(item.get("attachment"), dict):
                    item["attachment"] = {k: v for k, v in item["attachment"].items() if k != "file"}
                item.pop("archived_by", None)
                item.pop("deleted_by", None)
                item["can_edit"] = self._viewer_can_edit_message_unlocked(m, viewer)
                by_thread = self._new_by_thread_unlocked(m, viewer)
                if by_thread:
                    item["new_replies"] = sum(by_thread.values())
                    item["new_by_thread"] = by_thread
                item.pop("staff_reply_seen", None)
                item.pop("staff_thread_seen", None)
                item.pop("resource_ids", None)
                links = self._message_resource_links_unlocked(m, scope=scope)
                if links:
                    item["resource_links"] = links
                item["replies"] = [dict(r) for r in m.get("replies") or []]
                out.append(item)
        out.sort(key=lambda m: m.get("created_at", ""), reverse=True)
        out.sort(key=lambda m: not m.get("pinned"))
        return out

    def _message_letter_setup(self, payload: dict) -> dict | None:
        """For a message that uses an "Other club email" template: the
        template, club branding, logo and pasted images its emails need.
        Gathered before the store lock is taken, since branding takes it."""
        template_id = payload.get("template_id")
        if not template_id:
            return None
        with self.lock:
            template = dict(self._tryout_template_unlocked(str(template_id)))
        if template.get("kind") != "general":
            raise ValueError("Pick one of the Other club email templates")
        brand = self.branding()
        return {"template": template, "brand": brand, "logo": self._email_logo(brand),
                "pasted": self._template_images({"body": str(payload.get("body") or "")})}

    def _letter_values_unlocked(self, player: dict | None, team_name: str, by: str) -> dict:
        if player is None:
            return {"player": "your player", "player_full": "your player", "family": "Family", "team": team_name or "the team",
                    "tryout": "", "tryout_date": "", "club": self._branding_name_unlocked(), "coach": by}
        name = player.get("name") or "your player"
        first = name.split(" ")[0]
        parents = [c.get("name", "") for c in self.data["contacts"]
                   if self._contact_kind(c) == "family" and player.get("id") in (c.get("player_ids") or [])]
        team = team_name or next((t.get("name", "") for t in self.data["teams"] if t.get("id") == player.get("team_id")), "")
        return {"player": first, "player_full": name, "family": family_greeting(parents, first), "team": team or "the team",
                "tryout": "", "tryout_date": "", "club": self._branding_name_unlocked(), "coach": by}

    def _letter_message_text_unlocked(self, text: str, audience: str, recipient_id: str | None, team_id: str | None, by: str) -> str:
        """The in-app copy of a template message: fill-ins filled for one
        player, or with general wording for a group. Pasted images only go
        in the email."""
        team_name = next((t.get("name", "") for t in self.data["teams"] if t.get("id") == team_id), "") if team_id else ""
        player = next((p for p in self.data["players"] if p.get("id") == recipient_id), None) if audience == "player" else None
        filled = fill_tokens(TEMPLATE_IMAGE_RE.sub("", text), self._letter_values_unlocked(player, team_name, by))
        return re.sub(r"\n{3,}", "\n\n", filled).strip() or "(see the email)"

    def _letter_delivery_jobs_unlocked(self, message: dict, jobs: list, letter: dict, text: str, by: str) -> list:
        """Swap each family email for the template letter on the club
        letterhead, filled in for that family's player, and texts for the
        template's text version when it has one."""
        template = {**letter["template"], "body": text}
        logo, pasted = letter["logo"], letter["pasted"]
        images = (((*logo, "club-logo"),) if logo else ()) + tuple((data, sub, i) for i, data, sub in pasted)
        recipients = set(self._message_recipients_unlocked(message))
        by_id = {p.get("id"): p for p in self.data["players"]}
        team_name = next((t.get("name", "") for t in self.data["teams"] if t.get("id") == message.get("team_id")), "") if message.get("team_id") else ""
        player_for = {}
        for contact in self.data["contacts"]:
            if self._contact_kind(contact) != "family" or not contact.get("email"):
                continue
            pid = next((pid for pid in contact.get("player_ids") or [] if pid in recipients), None)
            if pid:
                player_for.setdefault(contact["email"].casefold(), by_id.get(pid))
        sms = fill_tokens(template.get("text") or "", self._letter_values_unlocked(None, team_name, by)).strip()
        club = self._branding_name_unlocked()
        out = []
        for channel, address, subject, body in jobs:
            if channel == "email":
                built = tryout_letter(letter["brand"], template, self._letter_values_unlocked(player_for.get(address.casefold()), team_name, by),
                                      "cid:club-logo" if logo else "", None, {i: f"cid:{i}" for i, *_ in pasted})
                out.append((channel, address, built["subject"], built["text"], (built["html"], images)))
            elif sms:
                out.append((channel, address, subject, f"{club}: {sms}"[:MAX_TEXT_LEN]))
            else:
                out.append((channel, address, subject, body))
        return out

    def add_message(self, payload: dict, scope: set | None = None, by: str = "", attachment: dict | None = None, by_key: str = "") -> dict:
        letter = self._message_letter_setup(payload)
        body = clean_text_block(payload.get("body"), "Message", TEMPLATE_BODY_LIMIT if letter else MAX_MESSAGE_LEN)
        audience = payload.get("audience")
        if audience not in MESSAGE_AUDIENCES:
            raise ValueError("Choose who to message")
        if letter and audience not in ("team", "player", "players"):
            raise ValueError("Templates are for messages to players and families")
        with self.lock:
            recipient_id = None
            recipient_ids = None
            team_id = None
            if audience == "team":
                team_id = payload.get("team_id") or None
                if team_id:
                    team = next((t for t in self.data["teams"] if t.get("id") == team_id), None)
                    if not team:
                        raise ValueError("Choose a valid team")
                    if scope is not None and team_id not in scope:
                        raise PermissionError("Pick one of your own teams")
                    recipient_name = f"{team.get('name', 'Team')} players and families"
                else:
                    if scope is not None:
                        raise PermissionError("Pick one of your own teams")
                    recipient_name = "Entire team"
            elif audience == "staff":
                recipient_name = "All staff"
            elif audience in ("player", "players"):
                wanted = payload.get("recipient_ids") if audience == "players" else [payload.get("recipient_id")]
                if not isinstance(wanted, list):
                    raise ValueError("Choose at least one player")
                by_id = {p.get("id"): p for p in self.data["players"]}
                picked = []
                for pid in wanted:
                    player = by_id.get(pid)
                    if not player:
                        raise ValueError("Choose a valid player")
                    if scope is not None and player.get("team_id") not in scope:
                        raise PermissionError("Pick players on your own teams")
                    if pid not in picked:
                        picked.append(pid)
                if not picked:
                    raise ValueError("Choose at least one player")
                if audience == "player" or len(picked) == 1:
                    audience = "player"
                    recipient_id = picked[0]
                    recipient_name = by_id[picked[0]].get("name", "")
                else:
                    recipient_ids = picked
                    names = [by_id[pid].get("name", "") for pid in picked]
                    recipient_name = ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")
            else:  # staff_member(s)
                wanted = payload.get("recipient_ids") if audience == "staff_members" else [payload.get("recipient_id")]
                if not isinstance(wanted, list):
                    raise ValueError("Choose at least one staff member")
                by_id = {s.get("id"): s for s in self.data["staff"]}
                picked = []
                for sid in wanted:
                    if sid not in by_id:
                        raise ValueError("Choose a valid staff member")
                    if sid not in picked:
                        picked.append(sid)
                if not picked:
                    raise ValueError("Choose at least one staff member")
                if len(picked) == 1:
                    audience = "staff_member"
                    recipient_id = picked[0]
                    recipient_name = by_id[picked[0]].get("name", "")
                else:
                    recipient_ids = picked
                    names = [by_id[sid].get("name", "") for sid in picked]
                    recipient_name = ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")
            resource_ids = self._message_resource_ids_unlocked(payload.get("resource_ids"), scope)
            upload = None if attachment else self._claim_message_upload_check(payload)
            letter_body = body
            if letter:
                body = self._letter_message_text_unlocked(letter_body, audience, recipient_id, team_id, by)
            message = {
                "id": new_id("msg"),
                "body": body,
                "audience": audience,
                "recipient_id": recipient_id,
                "recipient_name": recipient_name,
                "created_at": utc_now(),
                "created_by": by,
                "reads": [],
                "replies": [],
                "pinned": False,
            }
            if recipient_ids:
                message["recipient_ids"] = recipient_ids
            if by_key:
                message["created_by_key"] = by_key
            if audience == "staff" and by_key:
                message["staff_reads"] = []
            if payload.get("kind") == "report":
                message["kind"] = "report"
                message["report_days"] = parse_report_days(payload.get("report_days"))
                if payload.get("report_summary") is True:
                    message["report_summary"] = True
                if payload.get("report_design") in REPORT_DESIGNS:
                    message["report_design"] = payload["report_design"]
            if team_id:
                message["team_id"] = team_id
            if letter:
                message["template_id"] = letter["template"]["id"]
                message["template_name"] = letter["template"].get("name", "")
            if attachment:
                message["attachment"] = dict(attachment)
            if resource_ids:
                message["resource_ids"] = resource_ids
            if upload:
                message["attachment"] = self._claim_message_upload(upload)
            jobs = []
            if payload.get("notify_family") and audience in ("team", "player", "players"):
                jobs = self._family_delivery_jobs_unlocked(message)
                if letter:
                    jobs = self._letter_delivery_jobs_unlocked(message, jobs, letter, letter_body, by)
                message["delivery"] = {
                    "email": sum(1 for j in jobs if j[0] == "email"),
                    "text": sum(1 for j in jobs if j[0] == "text"),
                    "sent": 0,
                    "failed": 0,
                    "done": not jobs,
                }
            self.data["messages"].append(message)
            dropped = []
            if len(self.data["messages"]) > MAX_BROADCASTS:
                dropped = self.data["messages"][:-MAX_BROADCASTS]
                self.data["messages"] = self.data["messages"][-MAX_BROADCASTS:]
            self._save()
            view = self._message_public(message)
            view.pop("reads", None)
            view.pop("resource_ids", None)
            links = self._message_resource_links_unlocked(message, scope=scope)
            if links:
                view["resource_links"] = links
        self._remove_message_files(dropped)
        if jobs:
            self._run_deliveries(message["id"], jobs, attachment=message.get("attachment"))
        return view

    @property
    def message_file_dir(self) -> Path:
        return self.path.parent / "message_files"

    @property
    def message_upload_dir(self) -> Path:
        return self.message_file_dir / "pending"

    def save_message_upload(self, file_name: str, stream, length: int) -> dict:
        """Hold a photo or PDF for a message that is still being written. The
        returned token goes in the message's attachment_token."""
        name = re.sub(r"\s+", " ", Path(str(file_name or "")).name).strip()
        ext = Path(name).suffix.lower()
        if not name or ext not in MESSAGE_FILE_TYPES:
            raise ValueError("Attach a PDF or a photo (JPG, PNG, GIF or WebP)")
        if length <= 0:
            raise ValueError("The file is empty")
        if length > MAX_MESSAGE_FILE_BYTES:
            raise ValueError(f"Attachments can be at most {MAX_MESSAGE_FILE_BYTES // (1024 * 1024)} MB")
        data = stream.read(length)
        if len(data) < length:
            raise ValueError("The upload was interrupted; try again")
        kind = MESSAGE_FILE_TYPES[ext]
        if kind == "application/pdf":
            if not data.lstrip()[:5] == b"%PDF-":
                raise ValueError("That file doesn't look like a PDF")
        elif sniff_image_type(data[:16]) != kind:
            raise ValueError("That file isn't the kind of photo its name says")
        folder = self.message_upload_dir
        folder.mkdir(parents=True, exist_ok=True)
        cutoff = time.time() - MESSAGE_UPLOAD_KEEP_HOURS * 3600
        for old in folder.iterdir():
            try:
                if old.is_file() and old.stat().st_mtime < cutoff:
                    old.unlink()
            except OSError:
                pass
        token = f"{uuid.uuid4().hex}{ext}"
        tmp = folder / f"{token}.part"
        try:
            tmp.write_bytes(data)
            os.replace(tmp, folder / token)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        return {"token": token, "name": name[:120], "type": kind, "size": length}

    def _claim_message_upload_check(self, payload: dict) -> dict | None:
        token = payload.get("attachment_token")
        if not token:
            return None
        if not isinstance(token, str) or not MESSAGE_UPLOAD_TOKEN_RE.fullmatch(token):
            raise ValueError("The attached file expired; attach it again")
        path = self.message_upload_dir / token
        if not path.is_file():
            raise ValueError("The attached file expired; attach it again")
        name = re.sub(r"\s+", " ", Path(str(payload.get("attachment_name") or "")).name).strip()[:120]
        ext = "." + token.rsplit(".", 1)[1]
        return {"token": token, "path": path, "name": name or f"attachment{ext}", "type": MESSAGE_FILE_TYPES[ext]}

    def _claim_message_upload(self, upload: dict) -> dict:
        self.message_file_dir.mkdir(parents=True, exist_ok=True)
        stored = upload["token"]
        os.replace(upload["path"], self.message_file_dir / stored)
        return {
            "file": stored,
            "name": upload["name"],
            "type": upload["type"],
            "size": (self.message_file_dir / stored).stat().st_size,
            "kind": "file",
        }

    def _message_resource_ids_unlocked(self, value: object, scope: set | None) -> list[str]:
        if value in (None, "", []):
            return []
        if not isinstance(value, list) or len(value) > MAX_MESSAGE_RESOURCES:
            raise ValueError(f"Link at most {MAX_MESSAGE_RESOURCES} resources to a message")
        picked: list[str] = []
        for rid in value:
            try:
                item = self._resource_unlocked(str(rid), scope)
            except KeyError:
                raise ValueError("One of the linked resources is gone; pick it again") from None
            if item["id"] not in picked:
                picked.append(item["id"])
        return picked

    def _message_resource_links_unlocked(self, message: dict, player: dict | None = None, scope: set | None = None) -> list[dict]:
        """The Resources items a message links to, as each viewer may see them:
        a family sees only those shared with that player."""
        keep = ("id", "library", "title", "category", "kind", "url", "file_name", "file_ext", "file_size", "notes", "team_id")
        ids = list(message.get("resource_ids") or [])
        if message.get("resource_id"):
            ids.append(message["resource_id"])
        prog = next((p for p in self.data["programs"] if p.get("id") == message.get("program_id")), None) if message.get("program_id") else None
        labels = {}
        if prog:
            for r, label in self._program_resources_unlocked(prog):
                ids.append(r.get("id"))
                if label:
                    labels[r.get("id")] = label
        links = []
        for rid in dict.fromkeys(ids):
            item = next((r for r in self.data["resources"] if r.get("id") == rid and not r.get("deleted_at")), None)
            if not item:
                continue
            if player is not None and not self._resource_reaches_player(item, player):
                continue
            if scope is not None and item.get("team_id") and item.get("team_id") not in scope:
                continue
            link = {k: item.get(k) for k in keep if k in item}
            if player is None:
                link["shared"] = item.get("shared") or "none"
            if rid in labels:
                link["label"] = labels[rid]
            links.append(link)
        return links

    @staticmethod
    def _message_public(message: dict) -> dict:
        view = dict(message)
        if isinstance(view.get("attachment"), dict):
            view["attachment"] = {k: v for k, v in view["attachment"].items() if k != "file"}
        return view

    def _remove_message_files(self, messages: list) -> None:
        for message in messages or []:
            stored = (message.get("attachment") or {}).get("file")
            if stored:
                (self.message_file_dir / Path(stored).name).unlink(missing_ok=True)

    def send_player_card(self, player_id: str, front: bytes, back: bytes, note: object, notify: bool,
                         scope: set | None, by: str) -> dict:
        """Message a player's family her card (front and back) as a printable PDF."""
        for side, data in (("front", front), ("back", back)):
            if not data:
                raise ValueError(f"The card {side} is empty")
            if len(data) > MAX_SAVED_CARD_BYTES:
                raise ValueError(f"Each side can be at most {MAX_SAVED_CARD_BYTES // (1024 * 1024)} MB")
            if sniff_image_type(data[:16]) != "image/jpeg":
                raise ValueError(f"The card {side} must be a JPEG")
        with self.lock:
            player = dict(self._player_unlocked(player_id))
        if scope is not None and player.get("team_id") not in scope:
            raise PermissionError("Pick players on your own teams")
        name = player.get("name", "") or "Player"
        pdf = player_card_pdf(name, front, back)
        self.message_file_dir.mkdir(parents=True, exist_ok=True)
        stored = f"{uuid.uuid4().hex}.pdf"
        tmp = self.message_file_dir / f"{stored}.part"
        try:
            tmp.write_bytes(pdf)
            os.replace(tmp, self.message_file_dir / stored)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        base = re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-") or "player"
        text = " ".join(str(note or "").split())[:MAX_REPORT_NOTE_LEN]
        body = f"Here's {name}'s player card. Download the PDF to keep it or print it." + (f"\n\n{text}" if text else "")
        try:
            return self.add_message(
                {"audience": "player", "recipient_id": player_id, "body": body, "notify_family": notify},
                scope, by,
                attachment={"file": stored, "name": f"{base}-player-card.pdf", "type": "application/pdf", "size": len(pdf), "kind": "card"},
            )
        except BaseException:
            (self.message_file_dir / stored).unlink(missing_ok=True)
            raise

    def message_attachment(self, message_id: str, session: dict | None, scope: set | None) -> tuple[Path, dict]:
        with self.lock:
            message = next((m for m in self.data["messages"] if m.get("id") == message_id), None)
            entry = dict((message or {}).get("attachment") or {})
            if not message or not entry:
                raise KeyError("Attachment not found")
            if session and session.get("role") == "player":
                pid = session.get("player_id", "")
                if not self._message_targets_player(message, pid, self._player_team_unlocked(pid)) or pid in (message.get("deleted_by") or []):
                    raise KeyError("Attachment not found")
            elif scope is not None and message.get("audience") != "staff":
                team_of = {p.get("id"): p.get("team_id") for p in self.data["players"]}
                recipients = self._message_recipients_unlocked(message)
                if message.get("audience") == "team":
                    allowed = not message.get("team_id") or message.get("team_id") in scope
                else:
                    allowed = any(team_of.get(r) in scope for r in recipients)
                if not allowed:
                    raise KeyError("Attachment not found")
        path = self.message_file_dir / Path(entry.get("file", "x")).name
        if not path.is_file():
            raise KeyError("The attachment is missing from the message_files folder")
        return path, entry

    # -- team channel (one group chat per team) ------------------------------
    def _channel_viewer_unlocked(self, session: dict | None) -> dict:
        """Who is reading the team channel and what they may do there. A team
        record is one season, so past seasons (archived teams) are read-only
        and staff only get the current ones."""
        if not session or session.get("role") not in ("coach", "staff", "player"):
            raise PermissionError("Please sign in")
        role = session.get("role")
        live = [t.get("id") for t in self.data["teams"] if not t.get("archived")]
        if role == "player":
            pid = session.get("player_id", "")
            player = next((p for p in self.data["players"] if p.get("id") == pid), None)
            if not player:
                raise PermissionError("Only a player's family login can use this")
            parent = bool(session.get("parent_contact_id"))
            return {
                "key": f"parent:{session['parent_contact_id']}" if parent else f"player:{pid}",
                "name": (session.get("parent_name") if parent else "") or player.get("name") or "Family",
                "role": "parent" if parent else "player",
                "player_id": pid,
                "teams": [player.get("team_id")] if player.get("team_id") else [],
                "post": True,
                "moderate": False,
                "staff": False,
            }
        if role == "coach":
            return {"key": "coach", "name": "Coach", "role": "coach", "player_id": "", "teams": live, "post": True, "moderate": True, "staff": True}
        member = next((s for s in self.data["staff"] if s.get("id") == session.get("staff_id")), None)
        if not member:
            raise PermissionError("Not allowed")
        level = session.get("access_level") or member.get("access_level") or ""
        teams = live if level in STAFF_ADMIN_LEVELS else [t for t in live if self._staff_covers_team(member, t)]
        return {
            "key": f"staff:{member['id']}",
            "name": member.get("name") or "Staff",
            "role": "staff",
            "player_id": "",
            "teams": teams,
            "post": level in STAFF_FAMILY_LEVELS,
            "moderate": level in STAFF_CONTENT_LEVELS,
            "staff": True,
        }

    def _channel_team_unlocked(self, viewer: dict, team_id: object) -> str:
        if team_id in (None, "") and len(viewer["teams"]) == 1:
            return viewer["teams"][0]
        if not isinstance(team_id, str) or team_id not in viewer["teams"]:
            raise PermissionError("You're not on that team's channel")
        return team_id

    def _channel_muted_unlocked(self, team_id: str, player_id: str) -> dict | None:
        return next(
            (m for m in self.data["team_channel"]["mutes"] if m.get("team_id") == team_id and m.get("player_id") == player_id),
            None,
        )

    def _channel_can_post_unlocked(self, viewer: dict, team_id: str) -> bool:
        team = next((t for t in self.data["teams"] if t.get("id") == team_id), None)
        if not viewer["post"] or not team or team.get("archived"):
            return False
        return not (viewer["player_id"] and self._channel_muted_unlocked(team_id, viewer["player_id"]))

    def _channel_family_name_unlocked(self, player_id: str) -> str:
        player = next((p for p in self.data["players"] if p.get("id") == player_id), None)
        name = str((player or {}).get("name") or "").split()
        return f"{name[-1]} family" if name else "This family"

    def _channel_role_unlocked(self, post: dict) -> tuple[str, str]:
        """The tag beside an author's name, worked out now so a renamed player
        or a changed access level shows up on old posts too."""
        role = post.get("by_role")
        if role == "coach":
            return "Coach", "coach"
        if role == "staff":
            member = next((s for s in self.data["staff"] if f"staff:{s.get('id')}" == post.get("by_key")), None)
            if member and "coach" in str(member.get("role") or "").lower():
                return "Coach", "coach"
            level = (member or {}).get("access_level") or ""
            return (f"Staff · {level}" if level else "Staff"), "staff"
        if role == "player":
            return "Player", "player"
        player = next((p for p in self.data["players"] if p.get("id") == post.get("player_id")), None)
        if not player:
            return "Parent", ""
        first = (str(player.get("name") or "").split() or ["player"])[0]
        number = player.get("number")
        return (f"Parent of {first} #{number}" if number not in (None, "") else f"Parent of {first}"), ""

    def _channel_seen_unlocked(self, viewer: dict, team_id: str) -> str:
        seen = (self.data["team_channel"]["seen"].get(viewer["key"]) or {}).get(team_id) or ""
        floor = (datetime.now(timezone.utc) - timedelta(days=CHANNEL_UNREAD_DAYS)).isoformat(timespec="microseconds")
        return max(seen, floor)

    def _channel_unread_unlocked(self, viewer: dict, team_id: str) -> int:
        seen = self._channel_seen_unlocked(viewer, team_id)
        return sum(
            1 for p in self.data["team_channel"]["posts"]
            if p.get("team_id") == team_id and p.get("by_key") != viewer["key"] and (p.get("created_at") or "") > seen
        )

    def channel_summary(self, session: dict | None) -> dict:
        """Unread team channel posts for each of the viewer's teams (for the
        Team tab and, for families, the Messages badge)."""
        with self.lock:
            try:
                viewer = self._channel_viewer_unlocked(session)
            except PermissionError:
                return {"teams": [], "unread": 0}
            names = {t.get("id"): t.get("name", "") for t in self.data["teams"]}
            teams = [{"id": t, "name": names.get(t, "Team"), "unread": self._channel_unread_unlocked(viewer, t)} for t in viewer["teams"]]
            return {"teams": teams, "unread": sum(t["unread"] for t in teams)}

    def _channel_post_view_unlocked(self, post: dict, viewer: dict, pinned: str) -> dict:
        label, kind = self._channel_role_unlocked(post)
        mine = post.get("by_key") == viewer["key"]
        view = {
            "id": post.get("id"),
            "body": post.get("body", ""),
            "created_at": post.get("created_at", ""),
            "by_name": post.get("by_name", ""),
            "by_role": post.get("by_role", ""),
            "role_label": label,
            "role_kind": kind,
            "mine": mine,
            "pinned": post.get("id") == pinned,
            "can_delete": mine or viewer["moderate"],
            "can_edit": mine and self._channel_can_post_unlocked(viewer, post.get("team_id", "")),
        }
        if post.get("edited_at"):
            view["edited_at"] = post["edited_at"]
        if viewer["staff"] and post.get("player_id"):
            view["player_id"] = post["player_id"]
        if isinstance(post.get("attachment"), dict):
            view["attachment"] = {k: v for k, v in post["attachment"].items() if k != "file"}
        return view

    def channel_view(self, session: dict | None, team_id: object = None) -> dict:
        """One team's channel as this viewer sees it, oldest post first."""
        with self.lock:
            viewer = self._channel_viewer_unlocked(session)
            if not viewer["teams"]:
                return {"team": None, "teams": [], "posts": [], "can": {"post": False, "moderate": False}}
            if team_id in (None, ""):
                team_id = viewer["teams"][0]
            team_id = self._channel_team_unlocked(viewer, team_id)
            channel = self.data["team_channel"]
            team = next((t for t in self.data["teams"] if t.get("id") == team_id), {})
            pinned = channel["pins"].get(team_id, "")
            posts = [self._channel_post_view_unlocked(p, viewer, pinned) for p in channel["posts"] if p.get("team_id") == team_id]
            roster = [p for p in self.data["players"] if p.get("team_id") == team_id]
            staff_n = 1 + sum(1 for s in self.data["staff"] if self._staff_covers_team(s, team_id))
            names = {t.get("id"): t.get("name", "") for t in self.data["teams"]}
            out = {
                "team": {"id": team_id, "name": team.get("name", "Team"), "archived": bool(team.get("archived"))},
                "teams": [{"id": t, "name": names.get(t, "Team"), "unread": self._channel_unread_unlocked(viewer, t)} for t in viewer["teams"]],
                "counts": {"players": len(roster), "staff": staff_n},
                "posts": posts,
                "pinned": next((p for p in posts if p["id"] == pinned), None),
                "last_seen": self._channel_seen_unlocked(viewer, team_id),
                "can": {
                    "post": self._channel_can_post_unlocked(viewer, team_id),
                    "moderate": viewer["moderate"],
                },
            }
            if viewer["player_id"]:
                out["muted"] = bool(self._channel_muted_unlocked(team_id, viewer["player_id"]))
            if viewer["staff"]:
                out["mutes"] = [
                    {
                        "player_id": m.get("player_id"),
                        "family": self._channel_family_name_unlocked(m.get("player_id", "")),
                        "player_name": next((p.get("name", "") for p in roster if p.get("id") == m.get("player_id")), ""),
                        "at": m.get("at", ""),
                        "by": m.get("by", ""),
                    }
                    for m in channel["mutes"] if m.get("team_id") == team_id
                ]
                muted = {m["player_id"] for m in out["mutes"]}
                notes = [n for n in channel["notes"] if n.get("team_id") == team_id]
                latest_mute = {}
                for n in notes:
                    if n.get("kind") == "muted":
                        latest_mute[n.get("player_id")] = n.get("id")
                out["notes"] = [
                    {
                        "id": n.get("id"),
                        "kind": n.get("kind"),
                        "at": n.get("at", ""),
                        "by": n.get("by", ""),
                        "mine": n.get("by_key") == viewer["key"],
                        "subject": n.get("subject", ""),
                        "player_id": n.get("player_id", ""),
                        "active": n.get("kind") == "muted" and n.get("player_id") in muted and latest_mute.get(n.get("player_id")) == n.get("id"),
                    }
                    for n in notes
                ]
            return out

    def _channel_note_unlocked(self, viewer: dict, team_id: str, kind: str, subject: str, player_id: str = "") -> None:
        notes = self.data["team_channel"]["notes"]
        notes.append({
            "id": new_id("chn"), "team_id": team_id, "kind": kind, "at": channel_now(),
            "by": viewer["name"], "by_key": viewer["key"], "subject": subject, "player_id": player_id,
        })
        if len(notes) > MAX_CHANNEL_NOTES:
            del notes[:-MAX_CHANNEL_NOTES]

    def channel_can_upload(self, session: dict | None) -> None:
        with self.lock:
            viewer = self._channel_viewer_unlocked(session)
            if not any(self._channel_can_post_unlocked(viewer, t) for t in viewer["teams"]):
                raise PermissionError("You can't post in the team channel")

    def add_channel_post(self, session: dict | None, payload: object) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the post in the request body")
        raw = payload.get("body")
        has_file = bool(payload.get("attachment_token"))
        body = "" if has_file and (raw is None or (isinstance(raw, str) and not raw.strip())) else clean_text_block(raw, "Message", MAX_MESSAGE_LEN)
        with self.lock:
            viewer = self._channel_viewer_unlocked(session)
            team_id = self._channel_team_unlocked(viewer, payload.get("team_id"))
            if not viewer["post"]:
                raise PermissionError("Read-only staff can read the team channel but not post")
            if viewer["player_id"] and self._channel_muted_unlocked(team_id, viewer["player_id"]):
                raise PermissionError("Posting is turned off for your family by the coach")
            if not self._channel_can_post_unlocked(viewer, team_id):
                raise PermissionError("This season has ended, so its channel is read-only")
            since = (datetime.now(timezone.utc) - timedelta(seconds=CHANNEL_RATE_SECONDS)).isoformat(timespec="microseconds")
            recent = sum(1 for p in self.data["team_channel"]["posts"] if p.get("by_key") == viewer["key"] and (p.get("created_at") or "") >= since)
            if recent >= CHANNEL_RATE_POSTS:
                raise ValueError("You're posting a lot right now. Wait a few minutes and try again.")
            upload = self._claim_message_upload_check(payload)
            post = {
                "id": new_id("chp"),
                "team_id": team_id,
                "body": body,
                "created_at": channel_now(),
                "by_key": viewer["key"],
                "by_name": viewer["name"],
                "by_role": viewer["role"],
            }
            if viewer["player_id"]:
                post["player_id"] = viewer["player_id"]
            if upload:
                post["attachment"] = self._claim_message_upload(upload)
            posts = self.data["team_channel"]["posts"]
            posts.append(post)
            ours = [p for p in posts if p.get("team_id") == team_id]
            dropped = ours[:-MAX_CHANNEL_POSTS] if len(ours) > MAX_CHANNEL_POSTS else []
            if dropped:
                gone = {id(p) for p in dropped}
                self.data["team_channel"]["posts"] = [p for p in posts if id(p) not in gone]
            seen = self.data["team_channel"]["seen"].setdefault(viewer["key"], {})
            seen[team_id] = max(seen.get(team_id) or "", post["created_at"])
            self._save()
            view = self._channel_post_view_unlocked(post, viewer, self.data["team_channel"]["pins"].get(team_id, ""))
        self._remove_message_files(dropped)
        return view

    def _channel_post_unlocked(self, viewer: dict, post_id: str) -> dict:
        post = next((p for p in self.data["team_channel"]["posts"] if p.get("id") == post_id), None)
        if not post or post.get("team_id") not in viewer["teams"]:
            raise KeyError("Post not found")
        return post

    def edit_channel_post(self, session: dict | None, post_id: str, payload: object) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the new text in the request body")
        with self.lock:
            viewer = self._channel_viewer_unlocked(session)
            post = self._channel_post_unlocked(viewer, post_id)
            if post.get("by_key") != viewer["key"]:
                raise PermissionError("You can only edit your own posts")
            if not self._channel_can_post_unlocked(viewer, post["team_id"]):
                raise PermissionError("You can't post in this channel right now")
            raw = payload.get("body")
            body = "" if post.get("attachment") and isinstance(raw, str) and not raw.strip() else clean_text_block(raw, "Message", MAX_MESSAGE_LEN)
            if body != post.get("body"):
                post["body"] = body
                post["edited_at"] = channel_now()
                self._save()
            return self._channel_post_view_unlocked(post, viewer, self.data["team_channel"]["pins"].get(post["team_id"], ""))

    def delete_channel_post(self, session: dict | None, post_id: str) -> dict:
        """The author, or a coach or staff member with message access on that
        team, removes a post for everyone."""
        with self.lock:
            viewer = self._channel_viewer_unlocked(session)
            post = self._channel_post_unlocked(viewer, post_id)
            mine = post.get("by_key") == viewer["key"]
            if not mine and not viewer["moderate"]:
                raise PermissionError("Only the coach can delete other people's posts")
            channel = self.data["team_channel"]
            channel["posts"] = [p for p in channel["posts"] if p.get("id") != post_id]
            if channel["pins"].get(post["team_id"]) == post_id:
                channel["pins"].pop(post["team_id"], None)
            if not mine:
                self._channel_note_unlocked(viewer, post["team_id"], "deleted", post.get("by_name", ""), post.get("player_id", ""))
            self._save()
        self._remove_message_files([post])
        return {"ok": True, "subject": "" if mine else post.get("by_name", "")}

    def set_channel_mute(self, session: dict | None, payload: object, muted: bool) -> dict:
        """Turn posting off (or back on) for one family on a team. They can
        still read the channel."""
        if not isinstance(payload, dict):
            raise ValueError("Send the family in the request body")
        with self.lock:
            viewer = self._channel_viewer_unlocked(session)
            team_id = self._channel_team_unlocked(viewer, payload.get("team_id"))
            if not viewer["moderate"]:
                raise PermissionError("Only the coach can turn posting off or on")
            pid = payload.get("player_id")
            if not isinstance(pid, str) or not any(p.get("id") == pid and p.get("team_id") == team_id for p in self.data["players"]):
                raise ValueError("Choose a family on this team")
            family = self._channel_family_name_unlocked(pid)
            current = self._channel_muted_unlocked(team_id, pid)
            channel = self.data["team_channel"]
            if muted and not current:
                channel["mutes"].append({"team_id": team_id, "player_id": pid, "at": channel_now(), "by": viewer["name"], "by_key": viewer["key"]})
                self._channel_note_unlocked(viewer, team_id, "muted", family, pid)
                self._save()
            elif not muted and current:
                channel["mutes"] = [m for m in channel["mutes"] if m is not current]
                self._channel_note_unlocked(viewer, team_id, "unmuted", family, pid)
                self._save()
            return {"ok": True, "muted": muted, "family": family}

    def set_channel_pin(self, session: dict | None, payload: object, pinned: bool) -> dict:
        """Pin one post to the top of a team's channel, or clear the pin."""
        if not isinstance(payload, dict):
            raise ValueError("Send the post in the request body")
        with self.lock:
            viewer = self._channel_viewer_unlocked(session)
            if not viewer["moderate"]:
                raise PermissionError("Only the coach can pin posts")
            pins = self.data["team_channel"]["pins"]
            if pinned:
                post = self._channel_post_unlocked(viewer, str(payload.get("post_id") or ""))
                pins[post["team_id"]] = post["id"]
            else:
                team_id = self._channel_team_unlocked(viewer, payload.get("team_id"))
                pins.pop(team_id, None)
            self._save()
            return {"ok": True}

    def mark_channel_seen(self, session: dict | None, payload: object) -> dict:
        """The viewer has read a team's channel up to `at` (the newest post
        they were shown), or up to now."""
        if not isinstance(payload, dict):
            raise ValueError("Send the team in the request body")
        now = channel_now()
        at = payload.get("at")
        if at in (None, ""):
            at = now
        if not isinstance(at, str) or not CHANNEL_STAMP_RE.fullmatch(at):
            raise ValueError("Send the time of the newest post")
        with self.lock:
            viewer = self._channel_viewer_unlocked(session)
            team_id = self._channel_team_unlocked(viewer, payload.get("team_id"))
            seen = self.data["team_channel"]["seen"].setdefault(viewer["key"], {})
            stamp = min(at, now)
            if stamp > (seen.get(team_id) or ""):
                seen[team_id] = stamp
                self._save()
            return {"ok": True, "unread": self._channel_unread_unlocked(viewer, team_id)}

    def channel_attachment(self, session: dict | None, post_id: str) -> tuple[Path, dict]:
        with self.lock:
            viewer = self._channel_viewer_unlocked(session)
            post = self._channel_post_unlocked(viewer, post_id)
            entry = dict(post.get("attachment") or {})
        if not entry:
            raise KeyError("Attachment not found")
        path = self.message_file_dir / Path(entry.get("file", "x")).name
        if not path.is_file():
            raise KeyError("The attachment is missing from the message_files folder")
        return path, entry

    # -- email & texting settings ------------------------------------------
    # -- baseball cards -------------------------------------------------------
    def _cards_unlocked(self) -> dict:
        cards = self.data["cards"]
        cards.setdefault("custom", [])
        cards.setdefault("taglines", {})
        cards.setdefault("team_lines", {})
        cards.setdefault("canva", {})
        if not isinstance(cards.get("saved"), dict):
            cards["saved"] = {}
        return cards

    def _canva_view_unlocked(self) -> dict:
        canva = self._cards_unlocked()["canva"]
        return {
            "client_id": canva.get("client_id", ""),
            "has_secret": bool(canva.get("client_secret")),
            "connected": bool(canva.get("access_token")),
            "account": canva.get("account", ""),
            "connected_at": canva.get("connected_at", ""),
            "template_id": canva.get("template_id", ""),
            "template_title": canva.get("template_title", ""),
            "template_thumbnail": canva.get("template_thumbnail", ""),
            "field_map": dict(canva.get("field_map") or {}),
        }

    def card_settings(self) -> dict:
        with self.lock:
            cards = self._cards_unlocked()
            valid = {p.get("id") for p in self.data["players"]}
            return {
                "template": cards.get("template") or "lightning",
                "accent": cards.get("accent", ""),
                "stats": list(cards.get("stats") or CARD_DEFAULT_STATS),
                "season": cards.get("season", ""),
                "taglines": {k: v for k, v in cards["taglines"].items() if k in valid},
                "team_lines": {k: dict(v) for k, v in cards["team_lines"].items() if k in valid},
                "custom": [
                    {"id": t["id"], "name": t.get("name", ""), "layout": t.get("layout", "frame"), "version": t.get("version", "")}
                    for t in cards["custom"]
                ],
                "canva": self._canva_view_unlocked(),
            }

    def update_card_settings(self, payload: object) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the card settings in the request body")
        with self.lock:
            cards = self._cards_unlocked()
            if "template" in payload:
                template = str(payload.get("template") or "")
                custom_ids = {t["id"] for t in cards["custom"]}
                if not (
                    template in CARD_TEMPLATES
                    or (template.startswith("custom:") and template[7:] in custom_ids)
                    or template == "canva"
                ):
                    raise ValueError("Choose a card template")
                cards["template"] = template
            if "accent" in payload:
                accent = str(payload.get("accent") or "").strip()
                if accent and not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
                    raise ValueError("Pick a color")
                cards["accent"] = accent.lower()
            if "stats" in payload:
                stats = payload.get("stats")
                if not isinstance(stats, list) or not 1 <= len(stats) <= 4 or any(s not in CARD_STAT_KEYS for s in stats):
                    raise ValueError("Pick up to four stats for the front of the card")
                cards["stats"] = list(dict.fromkeys(stats))
            if "season" in payload:
                cards["season"] = clean_optional_text(payload.get("season"), 20)
            if "tagline" in payload:
                item = payload.get("tagline")
                if not isinstance(item, dict):
                    raise ValueError("Send a player and a tagline")
                pid = str(item.get("player_id") or "")
                self._player_unlocked(pid)
                text = clean_optional_text(item.get("text"), 40)
                if text:
                    cards["taglines"][pid] = text
                else:
                    cards["taglines"].pop(pid, None)
            if "team_line" in payload:
                item = payload.get("team_line")
                if not isinstance(item, dict):
                    raise ValueError("Send a player and a team line")
                pid = str(item.get("player_id") or "")
                self._player_unlocked(pid)
                text = clean_optional_text(item.get("text"), 40)
                hide = item.get("hide") is True
                if text or hide:
                    cards["team_lines"][pid] = {"text": text, "hide": hide}
                else:
                    cards["team_lines"].pop(pid, None)
            if "canva_template" in payload:
                item = payload.get("canva_template")
                if not isinstance(item, dict):
                    raise ValueError("Choose a Canva template")
                canva = cards["canva"]
                canva["template_id"] = clean_optional_text(item.get("id"), 120)
                canva["template_title"] = clean_optional_text(item.get("title"), 200)
                thumb = str(item.get("thumbnail") or "")
                canva["template_thumbnail"] = thumb if thumb.startswith("https://") and len(thumb) <= 2000 else ""
                fields = item.get("field_map")
                if fields is not None:
                    if not isinstance(fields, dict) or len(fields) > 60:
                        raise ValueError("Match each Canva field to player information")
                    canva["field_map"] = {
                        str(k)[:100]: str(v) for k, v in fields.items() if str(v) in CARD_FIELD_SOURCES
                    }
            self._save()
        return self.card_settings()

    @property
    def card_template_dir(self) -> Path:
        return self.path.parent / "card_templates"

    def add_card_template(self, name: object, layout: object, data: bytes) -> dict:
        title = clean_optional_text(name, 60) or "My design"
        layout = str(layout or "frame")
        if layout not in ("frame", "window"):
            raise ValueError("Choose how the photo sits in the design")
        if not data:
            raise ValueError("The file is empty")
        if len(data) > MAX_STORE_IMAGE_BYTES:
            raise ValueError(f"Designs can be at most {MAX_STORE_IMAGE_BYTES // (1024 * 1024)} MB")
        kind = sniff_image_type(data[:16])
        if kind not in PLAYER_PHOTO_TYPES:
            raise ValueError("Export the design as a PNG (or JPEG) and upload that")
        with self.lock:
            cards = self._cards_unlocked()
            if len(cards["custom"]) >= MAX_CARD_TEMPLATES:
                raise ValueError(f"Keep at most {MAX_CARD_TEMPLATES} designs; remove one first")
            self.card_template_dir.mkdir(parents=True, exist_ok=True)
            stored = f"{uuid.uuid4().hex}{PLAYER_PHOTO_TYPES[kind]}"
            tmp = self.card_template_dir / f"{stored}.part"
            try:
                tmp.write_bytes(data)
                os.replace(tmp, self.card_template_dir / stored)
            except BaseException:
                tmp.unlink(missing_ok=True)
                raise
            entry = {
                "id": new_id("card"),
                "name": title,
                "layout": layout,
                "stored": stored,
                "type": kind,
                "version": uuid.uuid4().hex[:12],
                "created_at": utc_now(),
            }
            cards["custom"].append(entry)
            cards["template"] = f"custom:{entry['id']}"
            self._save()
        return self.card_settings()

    def remove_card_template(self, template_id: str) -> dict:
        with self.lock:
            cards = self._cards_unlocked()
            entry = next((t for t in cards["custom"] if t.get("id") == template_id), None)
            if not entry:
                raise KeyError("Design not found")
            cards["custom"].remove(entry)
            if cards.get("template") == f"custom:{template_id}":
                cards["template"] = "lightning"
            self._save()
        (self.card_template_dir / Path(entry.get("stored", "x")).name).unlink(missing_ok=True)
        return self.card_settings()

    def card_template_image(self, template_id: str) -> tuple[Path, dict]:
        with self.lock:
            entry = next((dict(t) for t in self._cards_unlocked()["custom"] if t.get("id") == template_id), None)
        if not entry:
            raise KeyError("Design not found")
        path = self.card_template_dir / Path(entry["stored"]).name
        if not path.is_file():
            raise KeyError("The design file is missing from the card_templates folder")
        return path, entry

    @property
    def saved_card_dir(self) -> Path:
        return self.path.parent / "saved_cards"

    @staticmethod
    def _saved_card_view(player_id: str, entry: dict) -> dict:
        return {
            "player_id": player_id,
            "template": entry.get("template", ""),
            "template_name": entry.get("template_name", ""),
            "season": entry.get("season", ""),
            "by": entry.get("by", ""),
            "at": entry.get("at", ""),
            "version": entry.get("version", ""),
            "size": int(entry.get("size") or 0),
        }

    def _remove_saved_card_files(self, entry: dict | None) -> None:
        for key in ("front", "back"):
            stored = (entry or {}).get(key)
            if stored:
                (self.saved_card_dir / Path(stored).name).unlink(missing_ok=True)

    def saved_cards(self, scope: set | None = None) -> dict:
        with self.lock:
            saved = self._cards_unlocked()["saved"]
            teams = {p.get("id"): p.get("team_id") for p in self.data["players"]}
            return {
                pid: self._saved_card_view(pid, entry)
                for pid, entry in saved.items()
                if pid in teams and (scope is None or teams[pid] in scope)
            }

    def save_player_card(self, player_id: str, front: bytes, back: bytes, template: object = "",
                         template_name: object = "", season: object = "", by: str = "") -> dict:
        """Keep the finished card (front and back PNGs) for a player,
        replacing the one saved before."""
        for side, data in (("front", front), ("back", back)):
            if not data:
                raise ValueError(f"The card {side} is empty")
            if len(data) > MAX_SAVED_CARD_BYTES:
                raise ValueError(f"Each side can be at most {MAX_SAVED_CARD_BYTES // (1024 * 1024)} MB")
            if sniff_image_type(data[:16]) != "image/png":
                raise ValueError(f"The card {side} must be a PNG")
        with self.lock:
            self._player_unlocked(player_id)
            cards = self._cards_unlocked()
            self.saved_card_dir.mkdir(parents=True, exist_ok=True)
            stored = {}
            try:
                for side, data in (("front", front), ("back", back)):
                    name = f"{uuid.uuid4().hex}.png"
                    tmp = self.saved_card_dir / f"{name}.part"
                    try:
                        tmp.write_bytes(data)
                        os.replace(tmp, self.saved_card_dir / name)
                    except BaseException:
                        tmp.unlink(missing_ok=True)
                        raise
                    stored[side] = name
            except BaseException:
                self._remove_saved_card_files(stored)
                raise
            old = cards["saved"].get(player_id)
            entry = {
                **stored,
                "template": clean_optional_text(template, 80),
                "template_name": clean_optional_text(template_name, 80),
                "season": clean_optional_text(season, 20),
                "by": clean_optional_text(by, 80),
                "at": utc_now(),
                "version": uuid.uuid4().hex[:12],
                "size": len(front) + len(back),
            }
            cards["saved"][player_id] = entry
            self._save()
        self._remove_saved_card_files(old)
        return self._saved_card_view(player_id, entry)

    def remove_saved_card(self, player_id: str) -> dict:
        with self.lock:
            entry = self._cards_unlocked()["saved"].pop(player_id, None)
            if not entry:
                raise KeyError("No saved card for this player")
            self._save()
        self._remove_saved_card_files(entry)
        return {"ok": True}

    def saved_card_image(self, player_id: str, side: str) -> tuple[Path, dict]:
        if side not in ("front", "back"):
            raise KeyError("Card side not found")
        with self.lock:
            entry = dict(self._cards_unlocked()["saved"].get(player_id) or {})
            player = next((p for p in self.data["players"] if p.get("id") == player_id), None)
        if not entry or not player:
            raise KeyError("No saved card for this player")
        path = self.saved_card_dir / Path(entry.get(side, "x")).name
        if not path.is_file():
            raise KeyError("The card file is missing from the saved_cards folder")
        return path, {**entry, "player_name": player.get("name", "")}

    def save_canva_app(self, payload: object) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the Canva app details in the request body")
        with self.lock:
            canva = self._cards_unlocked()["canva"]
            if payload.get("clear"):
                self.data["cards"]["canva"] = {}
                self._save()
                return self._canva_view_unlocked()
            client_id = str(payload.get("client_id") or "").strip()
            secret = str(payload.get("client_secret") or "").strip()
            if not re.fullmatch(r"[A-Za-z0-9_-]{6,100}", client_id):
                raise ValueError("Paste the Client ID from your Canva integration")
            if not secret and not canva.get("client_secret"):
                raise ValueError("Paste the Client secret from your Canva integration")
            if client_id != canva.get("client_id"):
                for key in ("access_token", "refresh_token", "expires_at", "account"):
                    canva.pop(key, None)
            canva["client_id"] = client_id
            if secret:
                if len(secret) > 500:
                    raise ValueError("That Client secret is too long")
                canva["client_secret"] = secret
            self._save()
            return self._canva_view_unlocked()

    def canva_start(self, redirect_uri: str) -> str:
        with self.lock:
            canva = self._cards_unlocked()["canva"]
            if not canva.get("client_id") or not canva.get("client_secret"):
                raise ValueError("Save your Canva Client ID and secret first")
            verifier = secrets.token_urlsafe(64)[:96]
            state = secrets.token_urlsafe(32)
            self._canva_pending = {"state": state, "verifier": verifier, "redirect": redirect_uri, "at": time.time()}
            client_id = canva["client_id"]
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        return self.canva.authorize_url(client_id, redirect_uri, state, challenge)

    def canva_finish(self, state: str, code: str) -> str:
        with self.lock:
            pending = getattr(self, "_canva_pending", None) or {}
            self._canva_pending = None
            canva = self._cards_unlocked()["canva"]
            client_id, secret = canva.get("client_id", ""), canva.get("client_secret", "")
        if (
            not pending
            or not state
            or not hmac.compare_digest(str(pending.get("state", "")), str(state))
            or time.time() - pending.get("at", 0) > 600
        ):
            raise ValueError(f"That Canva sign-in link expired. Go back to {APP_NAME} and click Connect Canva again.")
        if not code:
            raise ValueError("Canva didn't send a sign-in code")
        tokens = self.canva.exchange(client_id, secret, code, pending["verifier"], pending["redirect"])
        if not tokens.get("access_token"):
            raise ValueError("Canva didn't send an access token")
        account = self.canva.profile_name(tokens["access_token"])
        with self.lock:
            canva = self._cards_unlocked()["canva"]
            canva["access_token"] = tokens["access_token"]
            canva["refresh_token"] = tokens.get("refresh_token", "")
            canva["expires_at"] = time.time() + float(tokens.get("expires_in") or 3600) - 60
            canva["account"] = account
            canva["connected_at"] = utc_now()
            self._save()
        return account

    def canva_disconnect(self) -> dict:
        with self.lock:
            canva = self._cards_unlocked()["canva"]
            for key in ("access_token", "refresh_token", "expires_at", "account", "connected_at"):
                canva.pop(key, None)
            self._save()
            return self._canva_view_unlocked()

    def _canva_token(self) -> str:
        with self.lock:
            canva = dict(self._cards_unlocked()["canva"])
        if not canva.get("access_token"):
            raise ValueError("Connect Canva first")
        if time.time() < float(canva.get("expires_at") or 0):
            return canva["access_token"]
        if not canva.get("refresh_token"):
            self.canva_disconnect()
            raise ValueError("The Canva connection expired; connect again")
        try:
            tokens = self.canva.refresh(canva["client_id"], canva["client_secret"], canva["refresh_token"])
        except ValueError as exc:
            self.canva_disconnect()
            raise ValueError("The Canva connection expired; connect again") from exc
        with self.lock:
            live = self._cards_unlocked()["canva"]
            live["access_token"] = tokens.get("access_token", "")
            live["refresh_token"] = tokens.get("refresh_token") or canva["refresh_token"]
            live["expires_at"] = time.time() + float(tokens.get("expires_in") or 3600) - 60
            self._save()
            return live["access_token"]

    def _canva_call(self, fn, *args):
        token = self._canva_token()
        try:
            return fn(token, *args)
        except CanvaAuthError as exc:
            self.canva_disconnect()
            raise ValueError(f"Canva signed {APP_NAME} out; connect again") from exc

    def canva_templates(self) -> list[dict]:
        return self._canva_call(self.canva.brand_templates)

    def canva_dataset(self, template_id: str) -> dict:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,120}", template_id or ""):
            raise ValueError("Choose a Canva template")
        return self._canva_call(self.canva.dataset, template_id)

    def canva_autofill(self, payload: object) -> dict:
        """Fill the chosen Canva brand template for one player and return the
        new design's links. Text values come from the browser; the photo is
        the player's original file."""
        if not isinstance(payload, dict):
            raise ValueError("Send the card details in the request body")
        pid = str(payload.get("player_id") or "")
        values = payload.get("values")
        if not isinstance(values, dict) or len(values) > 60:
            raise ValueError("Send the card text")
        with self.lock:
            canva = dict(self._cards_unlocked()["canva"])
            player = self._player_unlocked(pid)
            name = player.get("name", "Player")
        template_id = canva.get("template_id")
        if not template_id:
            raise ValueError("Choose a Canva template first")
        fields = self.canva_dataset(template_id)
        data: dict = {}
        for field, kind in fields.items():
            source = (canva.get("field_map") or {}).get(field, "")
            if kind == "text" and field in values:
                data[field] = {"type": "text", "text": str(values[field])[:500]}
            elif kind == "image" and source == "photo":
                try:
                    path, _kind, _photo = self.player_photo(pid, full=True)
                except KeyError:
                    continue
                asset = self._canva_call(self.canva.upload_asset, path.read_bytes(), f"{name} photo")
                data[field] = {"type": "image", "asset_id": asset}
        if not data:
            raise ValueError("None of the template's fields are matched to player information")
        title = f"{name} {canva.get('template_title') or 'card'}".strip()
        return self._canva_call(self.canva.autofill, template_id, title, data)

    def delivery_settings(self) -> dict:
        n = self.notifier
        with self.lock:
            saved = self.data["delivery"]
            email = saved.get("email") if isinstance(saved.get("email"), dict) else {}
            text = saved.get("text") if isinstance(saved.get("text"), dict) else {}
        sid = getattr(n, "twilio_sid", "")
        return {
            "email": {
                "ready": bool(n.email_ready),
                "source": getattr(n, "email_source", ""),
                "host": getattr(n, "smtp_host", ""),
                "port": getattr(n, "smtp_port", 587),
                "user": getattr(n, "smtp_user", ""),
                "from": getattr(n, "smtp_from", ""),
                "has_password": bool(getattr(n, "smtp_password", "")),
                "saved": bool(email.get("host")),
            },
            "text": {
                "ready": bool(n.text_ready),
                "source": getattr(n, "text_source", ""),
                "sid": sid,
                "from": getattr(n, "twilio_from", ""),
                "has_token": bool(getattr(n, "twilio_token", "")),
                "saved": bool(text.get("sid")),
            },
            "bounces": self.bounce_status(),
        }

    def update_delivery_settings(self, payload: object) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the email and texting settings in the request body")
        with self.lock:
            saved = dict(self.data["delivery"])
            email_in = payload.get("email")
            if isinstance(email_in, dict):
                current = saved.get("email") if isinstance(saved.get("email"), dict) else {}
                if email_in.get("clear"):
                    saved.pop("email", None)
                else:
                    host = str(email_in.get("host") or "").strip().lower()
                    if not DELIVERY_HOST_RE.fullmatch(host):
                        raise ValueError("Enter the mail server, e.g. smtp.gmail.com")
                    try:
                        port = int(email_in.get("port") or 587)
                    except (TypeError, ValueError) as exc:
                        raise ValueError("The port is a number, usually 587 or 465") from exc
                    if not 1 <= port <= 65535:
                        raise ValueError("The port is a number, usually 587 or 465")
                    user = str(email_in.get("user") or "").strip()[:200]
                    sender = str(email_in.get("from") or "").strip()[:200] or user
                    if not EMAIL_RE.fullmatch(sender):
                        raise ValueError("Enter the email address messages come from")
                    password = str(email_in.get("password") or "")
                    if not password and current.get("host"):
                        password = current.get("password", "")
                    if user and not password:
                        raise ValueError("Enter the email password (or app password)")
                    saved["email"] = {"host": host, "port": port, "user": user, "password": password[:500], "from": sender}
            text_in = payload.get("text")
            if isinstance(text_in, dict):
                current = saved.get("text") if isinstance(saved.get("text"), dict) else {}
                if text_in.get("clear"):
                    saved.pop("text", None)
                else:
                    sid = str(text_in.get("sid") or "").strip()
                    if not TWILIO_SID_RE.fullmatch(sid):
                        raise ValueError("The Twilio Account SID starts with AC and is 34 characters")
                    token = str(text_in.get("token") or "").strip() or current.get("token", "")
                    if not token:
                        raise ValueError("Enter the Twilio Auth Token")
                    sender = str(text_in.get("from") or "").strip().replace(" ", "")
                    if not (TWILIO_SERVICE_RE.fullmatch(sender) or re.fullmatch(r"\+[1-9]\d{7,14}", sender)):
                        sender = sms_number(sender) or ""
                    if not sender:
                        raise ValueError("Enter your Twilio phone number, like +15551234567")
                    saved["text"] = {"sid": sid, "token": token[:200], "from": sender}
            self.data["delivery"] = saved
            self.notifier.configure(saved)
            self._save()
        return self.delivery_settings()

    def test_delivery(self, payload: object, by: str = "") -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the test details in the request body")
        channel = payload.get("channel")
        to = str(payload.get("to") or "").strip()
        try:
            if channel == "email":
                if not self.notifier.email_ready:
                    raise ValueError("Save the email settings first")
                if not EMAIL_RE.fullmatch(to):
                    raise ValueError("Enter an email address to send the test to")
                self.send_branded_email(
                    to, f"Test email from {self.branding()['club_name']}",
                    f"Email is set up. Families who opt in will get messages and progress reports at their email address.\n\nSent by {by or 'an admin'}.",
                )
            elif channel == "text":
                if not self.notifier.text_ready:
                    raise ValueError("Save the texting settings first")
                number = sms_number(to)
                if not number:
                    raise ValueError("Enter a mobile number to send the test to")
                to = number
                self.notifier.send_text(number, f"Test text from {self.branding()['club_name']}: texting is set up.")
            else:
                raise ValueError("Choose email or text")
        except ValueError:
            raise
        except Exception as exc:  # report the mail server's or Twilio's reason
            self.support.error(
                "Email" if channel == "email" else "Text",
                f"Test to {to} didn't go through: {delivery_error_text(exc)}",
            )
            raise ValueError(f"The test didn't go through: {delivery_error_text(exc)}") from exc
        self.support.mark(f"{channel}_sent")
        return {"ok": True, "to": to}

    def _branded_email(self, body: str) -> tuple[str, tuple]:
        """The HTML version of an email and its inline logo."""
        brand = self.branding()
        logo = self._email_logo(brand)
        if not logo:
            return branded_email_html(brand, body), ()
        return branded_email_html(brand, body, "club-logo"), ((*logo, "club-logo"),)

    def _email_logo(self, brand: dict) -> tuple[bytes, str] | None:
        """The club logo's bytes and image subtype, for an inline email image.
        Emails are white, so the logo made for light backgrounds wins."""
        logo = STATIC_DIR / "logo.png"
        subtype = "png"
        for kind in ("logo_light", "logo"):
            if not brand.get(f"{kind}_version"):
                continue
            try:
                logo, image_type, _v = self.brand_image(kind)
                subtype = image_type.split("/", 1)[1]
                break
            except KeyError:
                logo = STATIC_DIR / "logo.png"
        try:
            data = logo.read_bytes()
        except OSError:
            data = b""
        return (data, subtype) if data else None

    def send_branded_email(
        self, to: str, subject: str, body: str, copies: dict | None = None, ref: dict | None = None, reply_to: str = "",
        files: tuple = (),
    ) -> list[str]:
        html_body, images = self._branded_email(body)
        return self._send_email(to, subject, body, html_body, images, copies, ref, reply_to, files)

    def _send_email(
        self, to: str, subject: str, body: str, html_body: str, images: tuple,
        copies: dict | None = None, ref: dict | None = None, reply_to: str = "", files: tuple = (),
    ) -> list[str]:
        """Send one email, tagged so a bounce can be traced back to it.
        Addresses that bounced before are skipped until they're changed or
        allowed again in Site Admin."""
        with self.lock:
            hit = self._bounced_unlocked(to)
            copies = {
                kind: tuple(a for a in (copies or {}).get(kind, ()) if not self._bounced_unlocked(a))
                for kind in ("cc", "bcc") if (copies or {}).get(kind)
            }
        if hit:
            raise BouncedAddressError(
                f"skipped: an earlier email to this address bounced ({hit.get('reason') or 'no such mailbox'}). "
                "Fix the address, or allow it again in Site Admin → Email & texting"
            )
        domain = (getattr(self.notifier, "smtp_from", "") or "").rpartition("@")[2].strip(" >") or "idev.local"
        message_id = email.utils.make_msgid(APP_NAME, domain=domain)
        copies = {k: v for k, v in copies.items() if v}
        extra = {"reply_to": reply_to} if reply_to else {}
        if files:
            extra["files"] = tuple(files)
        refused = refused_addresses(self.notifier.send_email(to, subject, body, html_body, images, message_id=message_id, **copies, **extra))
        with self.lock:
            self._remember_sent_unlocked(message_id, [to, *copies.get("cc", ()), *copies.get("bcc", ())], subject, ref)
        return refused

    def _reply_to_unlocked(self, author_key: str) -> str:
        """The email of the staff member behind `author_key`, for Reply-To.
        Empty for the main coach login, which sends from its own mailbox."""
        if not author_key.startswith("staff:"):
            return ""
        member = next((s for s in self.data["staff"] if f"staff:{s.get('id')}" == author_key), None)
        address = staff_reach(member)[0].strip() if member else ""
        sender = (getattr(self.notifier, "smtp_from", "") or "").strip().casefold()
        return address if EMAIL_RE.match(address) and address.casefold() != sender else ""

    def _app_link_unlocked(self, view: str) -> str:
        """A link to a page of the app for an email, or "" when the app has no
        address that works away from this computer."""
        origin = str(self.link_origin() or "").rstrip("/")
        return f"{origin}/#{view}" if origin.startswith(("https://", "http://")) else ""

    def _bounced_unlocked(self, address: str) -> dict | None:
        return (self.data.get("bounced_emails") or {}).get(str(address or "").strip().casefold())

    def _remember_sent_unlocked(self, message_id: str, to: list[str], subject: str, ref: dict | None) -> None:
        """Kept in memory and written with the next save, so sending a batch
        doesn't rewrite the data file once per email."""
        log = self.data.setdefault("sent_mail", [])
        log.append({
            "id": message_id, "to": [a.strip().casefold() for a in to if a], "at": utc_now(),
            "subject": subject[:160], **({"ref": ref} if ref else {}),
        })
        cutoff = (datetime.now(timezone.utc) - timedelta(days=SENT_MAIL_DAYS)).isoformat()
        if len(log) > SENT_MAIL_KEEP or (log and log[0].get("at", "") < cutoff):
            self.data["sent_mail"] = [e for e in log if e.get("at", "") >= cutoff][-SENT_MAIL_KEEP:]

    def _bounce_state_unlocked(self) -> dict:
        state = self.data.get("bounce_check")
        if not isinstance(state, dict):
            state = self.data["bounce_check"] = {}
        return state

    def bounce_status(self) -> dict:
        n = self.notifier
        host = bounce_check.imap_host_for(getattr(n, "smtp_host", ""))
        with self.lock:
            state = dict(self._bounce_state_unlocked())
            skipping = sorted((self.data.get("bounced_emails") or {}).values(), key=lambda b: b.get("at", ""), reverse=True)
            tracked = len(self.data.get("sent_mail") or [])
        ready = bool(n.email_ready and getattr(n, "smtp_user", "") and getattr(n, "smtp_password", ""))
        return {
            "ready": ready,
            "supported": bool(host),
            "host": host or "",
            "every_hours": BOUNCE_CHECK_HOURS,
            "checked_at": state.get("checked_at", ""),
            "error": state.get("error", ""),
            "found": list(state.get("found") or []),
            "skipping": [dict(b) for b in skipping],
            "tracked": tracked,
        }

    def run_due_bounce_check(self) -> dict | None:
        n = self.notifier
        if not (n.email_ready and getattr(n, "smtp_user", "") and getattr(n, "smtp_password", "")):
            return None
        if not bounce_check.imap_host_for(getattr(n, "smtp_host", "")):
            return None
        with self.lock:
            if not self.data.get("sent_mail"):
                return None
            last = self._bounce_state_unlocked().get("checked_at", "")
        if last:
            try:
                if datetime.now(timezone.utc) - datetime.fromisoformat(last) < timedelta(hours=BOUNCE_CHECK_HOURS):
                    return None
            except ValueError:
                pass
        try:
            return self.check_bounces()
        except ValueError:
            return None  # recorded in the status Site Admin shows

    def check_bounces(self) -> dict:
        """Read new bounce reports from the sending mailbox (read-only) and
        apply them. Raises ValueError with a plain reason when it can't."""
        n = self.notifier
        user, password = getattr(n, "smtp_user", ""), getattr(n, "smtp_password", "")
        if not (n.email_ready and user and password):
            raise ValueError("Save the email settings, with the app password, first")
        host = bounce_check.imap_host_for(getattr(n, "smtp_host", ""))
        if not host:
            raise ValueError("Reading bounces from Outlook or Microsoft 365 isn't available yet")
        if not self.bounce_lock.acquire(blocking=False):
            raise ValueError("A bounce check is already running")
        try:
            with self.lock:
                state = dict(self._bounce_state_unlocked())
                sent = self.data.get("sent_mail") or []
                first = sent[0].get("at", "") if sent else ""
            try:
                since = datetime.fromisoformat(first).date() if first else datetime.now(timezone.utc).date()
            except ValueError:
                since = datetime.now(timezone.utc).date()
            since -= timedelta(days=1)
            try:
                result = bounce_check.fetch_bounces(
                    host, user, password, int(state.get("last_uid") or 0), str(state.get("uidvalidity") or ""),
                    since, connect=self.imap_connect,
                )
            except (OSError, imaplib.IMAP4.error, ssl.SSLError) as exc:
                reason = bounce_error_text(exc, host)
                with self.lock:
                    live = self._bounce_state_unlocked()
                    live.update(checked_at=utc_now(), error=reason)
                    self._save()
                self.support.error("Email", f"Couldn't check for bounced email: {reason}")
                raise ValueError(f"Couldn't check for bounced email: {reason}") from exc
            applied = []
            with self.lock:
                for _uid, raw in result["reports"]:
                    try:
                        bounces = bounce_check.parse_bounce(raw)
                    except Exception:  # noqa: BLE001 - one odd message must not stop the rest
                        continue
                    for bounce in bounces:
                        found = self._apply_bounce_unlocked(bounce)
                        if found:
                            applied.append(found)
                live = self._bounce_state_unlocked()
                live.update(
                    checked_at=utc_now(), error="", host=host,
                    last_uid=result["last_uid"], uidvalidity=result["uidvalidity"],
                )
                self._save()
            for found in applied:
                self.support.error("Email", f"Email to {found['to']} bounced: {found['reason']}")
            return {"found": len(applied), "status": self.bounce_status()}
        finally:
            self.bounce_lock.release()

    def _apply_bounce_unlocked(self, bounce: bounce_check.Bounce) -> dict | None:
        """Match a bounce to the email it answers and record it. Bounces for
        mail idev didn't send (the mailbox may be someone's own) are ignored."""
        ids = set(bounce.message_ids)
        recipient = bounce.recipient.casefold()
        guess_after = (datetime.now(timezone.utc) - timedelta(days=BOUNCE_GUESS_DAYS)).isoformat()
        record = None
        for entry in reversed(self.data.get("sent_mail") or []):
            if recipient not in entry.get("to", []):
                continue
            if (ids and entry.get("id") in ids) or (not ids and entry.get("at", "") >= guess_after):
                record = entry
                break
        if record is None or recipient in record.get("bounced", []):
            return None
        record.setdefault("bounced", []).append(recipient)
        now = utc_now()
        reason = bounce.reason
        self._mark_bounced_delivery_unlocked(record.get("ref") or {}, recipient, f"bounced: {reason}")
        found = {
            "at": now, "to": recipient, "reason": reason, "status": bounce.status,
            "subject": record.get("subject", ""), "sent_at": record.get("at", ""), "permanent": bounce.permanent,
        }
        state = self._bounce_state_unlocked()
        state["found"] = [found, *(state.get("found") or [])][:MAX_BOUNCES_SHOWN]
        if bounce.permanent:
            self.data.setdefault("bounced_emails", {})[recipient] = {
                "address": recipient, "at": now, "reason": reason, "status": bounce.status, "subject": record.get("subject", ""),
            }
        return found

    def _mark_bounced_delivery_unlocked(self, ref: dict, recipient: str, reason: str) -> None:
        """Turn a "sent" into "failed" on the message, reminder, fee or tryout
        letter the bounced email belonged to."""
        kind, item_id = ref.get("kind"), ref.get("id")
        if kind in ("messages", "alarms", "payments"):
            item = next((m for m in self.data.get(kind) or [] if m.get("id") == item_id), None)
            delivery = item.get("delivery") if item else None
            if isinstance(delivery, dict):
                delivery["sent"] = max(0, int(delivery.get("sent") or 0) - 1)
                delivery["failed"] = int(delivery.get("failed") or 0) + 1
                problems = delivery.setdefault("problems", [])
                if len(problems) < MAX_DELIVERY_PROBLEMS:
                    problems.append({"channel": "email", "to": recipient, "error": reason})
        elif kind == "tryout":
            entry = next((e for e in self._tryout_entries_unlocked() if e.get("id") == item_id), None)
            if entry is None:
                return
            event = next((h for h in entry.get("history") or [] if h.get("id") == ref.get("event")), None)
            row = next((
                r for r in (event or {}).get("deliveries") or []
                if r.get("channel") == "email" and str(r.get("to", "")).casefold() == recipient and r.get("status") != "failed"
            ), None)
            if row is None:
                return
            row.update(status="failed", error=reason)
            delivery = entry.get("delivery")
            if isinstance(delivery, dict) and not row.get("copy"):
                delivery["sent"] = max(0, int(delivery.get("sent") or 0) - 1)
                delivery["failed"] = int(delivery.get("failed") or 0) + 1

    def allow_bounced_address(self, payload: object) -> dict:
        address = str((payload or {}).get("address") or "").strip().casefold() if isinstance(payload, dict) else ""
        with self.lock:
            if not (self.data.get("bounced_emails") or {}).pop(address, None):
                raise KeyError("That address isn't being skipped")
            self._save()
        return self.bounce_status()

    def _family_delivery_jobs_unlocked(self, message: dict) -> list[tuple[str, str, str, str]]:
        """(channel, address, subject, body) for each opted-in family contact
        of the message's players, one per address."""
        recipients = set(self._message_recipients_unlocked(message))
        team_ids = {message.get("team_id")} if message.get("team_id") else {
            p.get("team_id") for p in self.data["players"] if p.get("id") in recipients
        }
        team_name = ""
        if len(team_ids) == 1:
            only = next(iter(team_ids))
            team_name = next((t.get("name", "") for t in self.data["teams"] if t.get("id") == only), "")
        if not team_name:
            team_name = str((self.data["teams"][0] if self.data["teams"] else {}).get("name") or "Your team")
        sender = message.get("created_by") or "Coach"
        link = self._app_link_unlocked("messages")
        in_app = f"reply in the team app: {link}" if link else "sign in to the team app to reply."
        if self._reply_to_unlocked(self._message_author_key_unlocked(message)):
            reply = f"Reply to this email to reach {sender} directly, or {in_app}"
        else:
            reply = in_app[0].upper() + in_app[1:]
        footer = f"\n\nFrom {sender}, {self._branding_name_unlocked()}. {reply}"
        subject = f"{team_name}: message from {sender}"
        text = f"{team_name}: {message['body']}"
        titles = [link.get("title") or "Resource" for link in self._message_resource_links_unlocked(message)]
        attached = message.get("attachment") or {}
        file_name = attached.get("name") if attached.get("kind") == "file" else ""
        lines = []
        if file_name:
            lines.append(f"Attached: {file_name}")
        if titles:
            lines.append("Resources: " + ", ".join(titles))
        if lines:
            many = (1 if file_name else 0) + len(titles) > 1
            footer = "\n\n" + "\n".join(lines) + f"\n{'Open' if link else 'Sign in to the team app to open'} {'them' if many else 'it'}{' in the team app' if link else ''}." + footer
            text += " (" + ("file and resources" if file_name and titles else "file" if file_name else "resources") + " in the app)"
        if len(text) > MAX_TEXT_LEN:
            text = text[: MAX_TEXT_LEN - 20].rstrip() + "… (more in the app)"
        jobs: list[tuple[str, str, str, str]] = []
        seen: set[str] = set()
        for contact in self.data["contacts"]:
            if self._contact_kind(contact) != "family" or not recipients.intersection(contact.get("player_ids") or []):
                continue
            if contact.get("notify_email") and contact.get("email") and self.notifier.email_ready:
                key = "email:" + contact["email"].casefold()
                if key not in seen:
                    seen.add(key)
                    jobs.append(("email", contact["email"], subject, message["body"] + footer))
            number = sms_number(contact.get("phone"))
            if contact.get("notify_text") and number and self.notifier.text_ready:
                key = "text:" + number
                if key not in seen:
                    seen.add(key)
                    jobs.append(("text", number, "", text))
        return jobs

    def _email_files(self, attachment: dict | None) -> tuple:
        """A message's photo or PDF as an email attachment, or nothing when
        the file is gone or too big to mail (families can still open it in
        the app)."""
        entry = attachment or {}
        if not entry.get("file"):
            return ()
        path = self.message_file_dir / Path(str(entry["file"])).name
        try:
            if path.stat().st_size > MAX_EMAIL_FILE_BYTES:
                return ()
            data = path.read_bytes()
        except OSError:
            return ()
        return ((data, entry.get("name") or path.name, entry.get("type") or "application/octet-stream"),)

    def _run_deliveries(self, message_id: str, jobs: list, collection: str = "messages", attachment: dict | None = None) -> None:
        with self.lock:
            record = next((m for m in self.data.get(collection) or [] if m.get("id") == message_id), {})
            author = {"created_by": record.get("created_by") or record.get("confirmed_by") or record.get("by") or "", "created_by_key": record.get("created_by_key", "")}
            reply_to = self._reply_to_unlocked(self._message_author_key_unlocked(author))

        def work() -> None:
            sent = failed = 0
            problems = []
            files = self._email_files(attachment) if any(j[0] == "email" for j in jobs) else ()
            for channel, address, subject, body, *built in jobs:
                try:
                    if channel == "email" and built:
                        html_body, images = built[0]
                        refused = self._send_email(address, subject, body, html_body, images, None, {"kind": collection, "id": message_id}, reply_to, files)
                    elif channel == "email":
                        refused = self.send_branded_email(
                            address, subject, body, ref={"kind": collection, "id": message_id}, reply_to=reply_to, files=files,
                        )
                        if address.casefold() in {r.casefold() for r in refused}:
                            raise smtplib.SMTPRecipientsRefused({address: (550, b"refused")})
                    else:
                        self.notifier.send_text(address, body)
                    sent += 1
                    self.support.mark(f"{channel}_sent")
                except Exception as exc:  # one bad address must not stop the rest
                    failed += 1
                    reason = delivery_error_text(exc)
                    if len(problems) < MAX_DELIVERY_PROBLEMS:
                        problems.append({"channel": channel, "to": address, "error": reason})
                    self.support.error(
                        "Email" if channel == "email" else "Text",
                        f"Couldn't send to {address}: {reason}",
                    )
            with self.lock:
                for m in self.data[collection]:
                    if m.get("id") == message_id and isinstance(m.get("delivery"), dict):
                        m["delivery"].update({"sent": sent, "failed": failed, "done": True, "problems": problems})
                        self._save()
                        break

        if self.notify_async:
            threading.Thread(target=work, daemon=True).start()
        else:
            work()

    def add_message_reply(self, message_id: str, payload: dict, session: dict, by: str) -> dict:
        body = clean_text_block(payload.get("body"), "Reply", MAX_REPLY_LEN)
        with self.lock:
            message = next((m for m in self.data["messages"] if m.get("id") == message_id), None)
            if not message or message.get("audience") not in ("team", "player", "players"):
                raise KeyError("Message not found")
            if session.get("role") == "player":
                player_id = session.get("player_id", "")
                if not self._message_targets_player(message, player_id, self._player_team_unlocked(player_id)):
                    raise KeyError("Message not found")
                by_role = "parent" if session.get("parent_contact_id") else "player"
            else:
                if not session_is_content(session):
                    raise PermissionError("Not allowed")
                if message.get("from_family") and not self._family_thread_visible_unlocked(message, viewer_key_of(session)):
                    raise KeyError("Message not found")
                player_id = payload.get("player_id")
                started = message.get("from_family") and player_id == message.get("recipient_id")
                if not started and not any(r.get("player_id") == player_id for r in message.get("replies") or []):
                    raise ValueError("Reply to a family's message thread")
                by_role = "staff"
            replies = message.setdefault("replies", [])
            if len(replies) >= MAX_REPLIES:
                raise ValueError("This conversation is full. Start a new message.")
            reply = {
                "id": new_id("reply"),
                "player_id": player_id,
                "body": body,
                "by_role": by_role,
                "by_name": by,
                "created_at": utc_now(),
            }
            replies.append(reply)
            if by_role == "staff":
                message.setdefault("staff_thread_seen", {}).setdefault(viewer_key_of(session), {})[reply["player_id"]] = reply["created_at"]
                message["reads"] = [r for r in message.get("reads") or [] if r != player_id]
                # A new coach reply brings an archived or deleted thread back to that family's inbox.
                for key in ("archived_by", "deleted_by"):
                    if player_id in (message.get(key) or []):
                        message[key] = [r for r in message[key] if r != player_id]
            self._save()
            return dict(reply)

    def set_message_pinned(self, message_id: str, pinned: object) -> dict:
        with self.lock:
            message = next((m for m in self.data["messages"] if m.get("id") == message_id), None)
            if not message:
                raise KeyError("Message not found")
            message["pinned"] = bool(pinned)
            self._save()
            view = self._message_public(message)
            view.pop("reads", None)
            return view

    @staticmethod
    def _staff_covers_team(member: dict, team_id: str | None) -> bool:
        ids = member.get("team_ids")
        return not isinstance(ids, list) or not ids or team_id in ids

    def _head_coaches_unlocked(self, team_id: str | None) -> list[dict]:
        return [
            m for m in self.data["staff"]
            if str(m.get("role") or "").strip().lower() in HEAD_COACH_ROLES
            and m.get("password_hash") and self._staff_covers_team(m, team_id)
        ]

    def _family_thread_visible_unlocked(self, message: dict, viewer: str) -> bool:
        """A conversation a family started is seen by the main coach and by
        whoever it was addressed to, not by the rest of the staff."""
        if viewer in ("", "coach"):
            return True
        if message.get("to") == viewer:
            return True
        if message.get("to") != "head":
            return False
        team_id = self._player_team_unlocked(message.get("recipient_id") or "")
        return any(f"staff:{m.get('id')}" == viewer for m in self._head_coaches_unlocked(team_id))

    def family_message_contacts(self, player_id: str) -> list[dict]:
        """Who this player's family can start a conversation with: the head
        coach, plus any staff member the head coach has opened up."""
        with self.lock:
            team_id = self._player_team_unlocked(player_id)
            heads = self._head_coaches_unlocked(team_id)
            out = [{"key": "head", "name": "Head coach", "detail": ", ".join(m.get("name", "") for m in heads)}]
            for member in self.data["staff"]:
                if member in heads:
                    continue
                if member.get("family_contact") and member.get("password_hash") and self._staff_covers_team(member, team_id):
                    out.append({"key": f"staff:{member['id']}", "name": member.get("name") or "Staff", "detail": member.get("role") or ""})
            return out

    def add_family_message(self, session: dict, payload: object) -> dict:
        """A player or parent starts a private conversation with a coach."""
        if not isinstance(payload, dict):
            raise ValueError("Send the message in the request body")
        if not session or session.get("role") != "player":
            raise PermissionError("Only players and parents can start a conversation here")
        player_id = session.get("player_id", "")
        body = clean_text_block(payload.get("body"), "Message", MAX_REPLY_LEN)
        contacts = {c["key"]: c for c in self.family_message_contacts(player_id)}
        to = str(payload.get("to") or "head")
        if to not in contacts:
            raise ValueError("Choose who to write to")
        with self.lock:
            player = self._player_unlocked(player_id)
            since = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
            recent = sum(
                1 for m in self.data["messages"]
                if m.get("from_family") and m.get("recipient_id") == player_id and (m.get("created_at") or "") >= since
            )
            if recent >= MAX_FAMILY_STARTS_PER_DAY:
                raise ValueError("You've started several conversations today. Reply in one of them, or try again tomorrow.")
            by_role = "parent" if session.get("parent_contact_id") else "player"
            sender = (session.get("parent_name") if by_role == "parent" else "") or player.get("name") or "Family"
            message = {
                "id": new_id("msg"),
                "body": body,
                "audience": "player",
                "recipient_id": player_id,
                "recipient_name": player.get("name", ""),
                "created_at": utc_now(),
                "created_by": sender,
                "from_family": True,
                "family_role": by_role,
                "to": to,
                "to_name": contacts[to]["name"],
                "reads": [player_id],
                "replies": [],
                "pinned": False,
            }
            self.data["messages"].append(message)
            dropped = []
            if len(self.data["messages"]) > MAX_BROADCASTS:
                dropped = self.data["messages"][:-MAX_BROADCASTS]
                self.data["messages"] = self.data["messages"][-MAX_BROADCASTS:]
            self._save()
        self._remove_message_files(dropped)
        return next(m for m in self.messages_for_player(player_id) if m["id"] == message["id"])

    def _new_by_thread_unlocked(self, message: dict, viewer: str) -> dict:
        """Family replies (and a family-started message) this staff viewer
        hasn't looked at yet, counted per family thread (player id).
        Anything from before the feature began, or before the viewer last
        opened the message or that thread, doesn't count."""
        if not viewer:
            return {}
        seen = (message.get("staff_reply_seen") or {}).get(viewer) or ""
        base = max(seen, self.data.get("reply_badges_since") or "")
        threads = (message.get("staff_thread_seen") or {}).get(viewer) or {}
        entries = [(r.get("player_id"), r.get("created_at") or "") for r in message.get("replies") or [] if r.get("by_role") != "staff"]
        if message.get("from_family"):
            entries.append((message.get("recipient_id"), message.get("created_at") or ""))
        out: dict = {}
        for pid, at in entries:
            if at > max(base, threads.get(pid) or ""):
                out[pid] = out.get(pid, 0) + 1
        return out

    def _new_family_entries_unlocked(self, message: dict, viewer: str) -> int:
        return sum(self._new_by_thread_unlocked(message, viewer).values())

    def mark_replies_seen(self, viewer: str, ids: object, scope: set | None, threads: object = None) -> int:
        """The viewer has looked at these messages (every family thread) or at
        these threads ({"id", "player_id"}); clear their new-reply badges."""
        if not viewer:
            raise PermissionError("Not allowed")
        ids = [] if ids is None and threads is not None else ids
        if not isinstance(ids, list) or len(ids) > 500 or not all(isinstance(i, str) for i in ids):
            raise ValueError("Send the message ids")
        threads = threads or []
        if (
            not isinstance(threads, list)
            or len(threads) > 500
            or not all(isinstance(t, dict) and isinstance(t.get("id"), str) and isinstance(t.get("player_id"), str) for t in threads)
        ):
            raise ValueError("Send each thread as a message id and a player id")
        wanted = set(ids)
        wanted_threads: dict = {}
        for t in threads:
            wanted_threads.setdefault(t["id"], set()).add(t["player_id"])
        now = utc_now()
        marked = 0
        with self.lock:
            for message in self.data["messages"]:
                mid = message.get("id")
                if (mid not in wanted and mid not in wanted_threads) or not self._message_in_scope_unlocked(message, scope):
                    continue
                if message.get("from_family") and not self._family_thread_visible_unlocked(message, viewer):
                    continue
                if mid in wanted:
                    message.setdefault("staff_reply_seen", {})[viewer] = now
                for pid in wanted_threads.get(mid, ()):
                    message.setdefault("staff_thread_seen", {}).setdefault(viewer, {})[pid] = now
                marked += 1
            if marked:
                self._save()
        return marked

    def _viewer_can_edit_message_unlocked(self, message: dict, viewer: str) -> bool:
        if not viewer or message.get("kind") == "report" or message.get("from_family"):
            return False
        return viewer == "coach" or viewer == self._message_author_key_unlocked(message)

    def _message_in_scope_unlocked(self, message: dict, scope: set | None) -> bool:
        if scope is None or message.get("audience") == "staff":
            return True
        if message.get("audience") == "team":
            return not message.get("team_id") or message.get("team_id") in scope
        team_of = {p.get("id"): p.get("team_id") for p in self.data["players"]}
        return any(team_of.get(r) in scope for r in self._message_recipients_unlocked(message))

    def edit_message(self, message_id: str, payload: object, scope: set | None, by: str, viewer: str) -> dict:
        """Change the text of a sent message. Everyone who can see it gets the
        new text with an "edited" mark; emails and texts already sent stay as
        they were. The coach can edit any message, other staff their own."""
        if not isinstance(payload, dict):
            raise ValueError("Send the new text in the request body")
        body = clean_text_block(payload.get("body"), "Message", MAX_MESSAGE_LEN)
        with self.lock:
            message = next((m for m in self.data["messages"] if m.get("id") == message_id), None)
            if not message or not self._message_in_scope_unlocked(message, scope):
                raise KeyError("Message not found")
            if message.get("kind") == "report":
                raise ValueError("Progress report messages can't be edited")
            if not self._viewer_can_edit_message_unlocked(message, viewer):
                raise PermissionError("You can only edit messages you sent")
            if body != message.get("body"):
                message["body"] = body
                message["edited_at"] = utc_now()
                message["edited_by"] = by
                self._save()
            view = self._message_public(message)
            view.pop("reads", None)
            view.pop("resource_ids", None)
            view["can_edit"] = True
            return view

    def set_message_archived(self, message_id: str, archived: object) -> dict:
        """Archive a sent message for every coach and staff member. Families'
        inboxes are not affected."""
        if not isinstance(archived, bool):
            raise ValueError("Archived must be true or false")
        with self.lock:
            message = next((m for m in self.data["messages"] if m.get("id") == message_id), None)
            if not message:
                raise KeyError("Message not found")
            if archived:
                message["staff_archived"] = True
                message["pinned"] = False
            else:
                message.pop("staff_archived", None)
            self._save()
            view = self._message_public(message)
            view.pop("reads", None)
            return view

    def _player_team_unlocked(self, player_id: str) -> str | None:
        for player in self.data["players"]:
            if player.get("id") == player_id:
                return player.get("team_id")
        return None

    def delete_message(self, message_id: str) -> None:
        with self.lock:
            gone = [m for m in self.data["messages"] if m.get("id") == message_id]
            if not gone:
                raise KeyError("Message not found")
            self.data["messages"] = [
                m for m in self.data["messages"] if m.get("id") != message_id
            ]
            self._save()
        self._remove_message_files(gone)

    def delete_messages(self, ids: object) -> int:
        """Delete several messages in one save, for the inbox's Select mode.
        Ids already gone are skipped."""
        if not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids):
            raise ValueError("Choose the messages to delete")
        if len(ids) > MAX_BROADCASTS:
            raise ValueError(f"Delete at most {MAX_BROADCASTS} messages at a time")
        wanted = set(ids)
        with self.lock:
            gone = [m for m in self.data["messages"] if m.get("id") in wanted]
            if gone:
                self.data["messages"] = [m for m in self.data["messages"] if m.get("id") not in wanted]
                self._save()
        self._remove_message_files(gone)
        return len(gone)

    def _message_targets_player(self, message: dict, player_id: str, team_id: str | None = None) -> bool:
        if message.get("audience") == "team":
            return not message.get("team_id") or message.get("team_id") == team_id
        if message.get("audience") == "players":
            return player_id in (message.get("recipient_ids") or [])
        return (
            message.get("audience") == "player"
            and message.get("recipient_id") == player_id
        )

    def messages_for_player(self, player_id: str) -> list[dict]:
        with self.lock:
            team_id = self._player_team_unlocked(player_id)
            result = []
            for message in reversed(self.data["messages"]):
                if not self._message_targets_player(message, player_id, team_id):
                    continue
                if player_id in (message.get("deleted_by") or []):
                    continue
                item = {k: v for k, v in message.items() if k not in ("reads", "recipient_ids", "delivery", "created_by", "created_by_key", "archived_by", "deleted_by", "staff_archived", "edited_by")}
                item["read"] = player_id in (message.get("reads") or [])
                item["archived"] = player_id in (message.get("archived_by") or [])
                item.pop("resource_ids", None)
                links = self._message_resource_links_unlocked(message, player=self._player_unlocked(player_id))
                if links:
                    item["resource_links"] = links
                if isinstance(item.get("attachment"), dict):
                    item["attachment"] = {k: v for k, v in item["attachment"].items() if k != "file"}
                item["replies"] = [dict(r) for r in message.get("replies") or [] if r.get("player_id") == player_id]
                result.append(item)
            result.sort(key=lambda m: m.get("created_at", ""), reverse=True)
            result.sort(key=lambda m: not m.get("pinned"))
            return result

    def set_family_message_state(self, message_id: str, player_id: str, action: object) -> dict:
        """Archive, restore or delete a message for one family only; coaches and other families keep it."""
        if action not in ("archive", "unarchive", "delete"):
            raise ValueError("Choose archive, unarchive or delete")
        with self.lock:
            message = next((m for m in self.data["messages"] if m.get("id") == message_id), None)
            if (
                not message
                or not self._message_targets_player(message, player_id, self._player_team_unlocked(player_id))
                or player_id in (message.get("deleted_by") or [])
            ):
                raise KeyError("Message not found")
            archived = message.setdefault("archived_by", [])
            if action == "unarchive":
                if player_id in archived:
                    archived.remove(player_id)
            else:
                if player_id not in archived:
                    archived.append(player_id)
                reads = message.setdefault("reads", [])
                if player_id not in reads:
                    reads.append(player_id)
                if action == "delete":
                    archived.remove(player_id)
                    message.setdefault("deleted_by", []).append(player_id)
            self._save()
            return {"id": message_id, "archived": action == "archive", "deleted": action == "delete"}

    def mark_message_read(self, message_id: str, player_id: str) -> None:
        with self.lock:
            message = next(
                (m for m in self.data["messages"] if m.get("id") == message_id), None
            )
            if not message or not self._message_targets_player(message, player_id, self._player_team_unlocked(player_id)):
                raise KeyError("Message not found")
            reads = message.setdefault("reads", [])
            if player_id not in reads:
                reads.append(player_id)
                self._save()

    def mark_staff_messages_read(self, viewer: str, message_id: str = "") -> None:
        """Mark "All staff" messages read for a coach or staff viewer: one
        message, or every one when no id is given."""
        with self.lock:
            if viewer not in self._staff_board_readers_unlocked():
                return
            changed = False
            for message in self.data["messages"]:
                if message.get("audience") != "staff" or (message_id and message.get("id") != message_id):
                    continue
                reads = message.setdefault("staff_reads", [])
                if viewer not in reads:
                    reads.append(viewer)
                    changed = True
            if changed:
                self._save()

    def mark_all_messages_read(self, player_id: str) -> None:
        with self.lock:
            changed = False
            team_id = self._player_team_unlocked(player_id)
            for message in self.data["messages"]:
                if not self._message_targets_player(message, player_id, team_id):
                    continue
                reads = message.setdefault("reads", [])
                if player_id not in reads:
                    reads.append(player_id)
                    changed = True
            if changed:
                self._save()

    # -- resources (rule books, waivers, videos, links) --------------------
    @property
    def resource_dir(self) -> Path:
        return self.path.parent / "resource_files"

    def _resource_unlocked(self, resource_id: str, scope: set | None, deleted: bool | None = False) -> dict:
        """Find a resource. By default only live ones; deleted=True finds only
        ones in Recently deleted, deleted=None either."""
        for item in self.data["resources"]:
            if item.get("id") == resource_id:
                if deleted is not None and bool(item.get("deleted_at")) != deleted:
                    break
                if scope is not None and item.get("team_id") and item.get("team_id") not in scope:
                    break
                return item
        raise KeyError("Resource not found")

    def _resource_team_unlocked(self, value: object, scope: set | None) -> str:
        """Blank means every team; staff limited to some teams must pick one."""
        team_id = str(value or "").strip()
        if not team_id:
            if scope is not None:
                raise PermissionError("Choose one of your teams for this resource")
            return ""
        self._team_unlocked(team_id)
        if scope is not None and team_id not in scope:
            raise PermissionError("You can only add resources for your teams")
        return team_id

    def _resource_players_unlocked(self, item: dict, scope: set | None) -> list[dict]:
        team_id = item.get("team_id")
        return [
            p
            for p in self.data["players"]
            if (team_id and p.get("team_id") == team_id)
            or (not team_id and (scope is None or p.get("team_id") in scope))
        ]

    def _resource_reaches_player(self, item: dict, player: dict) -> bool:
        if item.get("deleted_at"):
            return False
        shared = item.get("shared")
        if shared == "team":
            return not item.get("team_id") or item.get("team_id") == player.get("team_id")
        if shared == "players":
            return player.get("id") in (item.get("shared_player_ids") or [])
        return False

    def _resource_view(self, item: dict, scope: set | None) -> dict:
        view = {k: v for k, v in item.items() if k not in ("stored", "seen_by")}
        seen = set(item.get("seen_by") or [])
        reached = [
            p.get("id")
            for p in self._resource_players_unlocked(item, scope)
            if self._resource_reaches_player(item, p)
        ]
        view["audience_count"] = len(reached)
        view["seen_count"] = sum(1 for pid in reached if pid in seen)
        view["seen_names"] = sorted(
            p.get("name", "") for p in self.data["players"] if p.get("id") in seen and p.get("id") in reached
        )
        return view

    def _resource_player_view(self, item: dict, player_id: str) -> dict:
        keep = ("id", "library", "title", "category", "kind", "url", "file_name", "file_ext", "file_size",
                "notes", "team_id", "pinned", "shared_at", "created_at", "updated_at")
        view = {k: item.get(k) for k in keep if k in item}
        view["seen"] = player_id in (item.get("seen_by") or [])
        return view

    def _active_resource_count(self, library: str = "resources") -> int:
        return sum(1 for r in self.data["resources"] if not r.get("deleted_at") and resource_library(r) == library)

    def purge_expired_resources(self, now: datetime | None = None) -> int:
        """Permanently remove resources deleted more than the retention window ago."""
        cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=RESOURCE_RETENTION_DAYS)
        with self.lock:
            expired = []
            for item in self.data["resources"]:
                when = parse_utc(item.get("deleted_at"))
                if when and when <= cutoff:
                    expired.append(item)
            if not expired:
                return 0
            gone = {r.get("id") for r in expired}
            self.data["resources"] = [r for r in self.data["resources"] if r.get("id") not in gone]
            self._save()
        for item in expired:
            self._remove_resource_file(item)
        return len(expired)

    def _remove_resource_file(self, item: dict) -> None:
        stored = item.get("stored")
        if stored:
            (self.resource_dir / Path(stored).name).unlink(missing_ok=True)

    def list_deleted_resources(self, session: dict | None, library: str = "resources") -> list[dict]:
        """Recently deleted, newest first, with the date each will be removed."""
        self.purge_expired_resources()
        scope = self.team_scope(session)
        with self.lock:
            items = []
            for item in self.data["resources"]:
                if not item.get("deleted_at") or resource_library(item) != library:
                    continue
                if scope is not None and item.get("team_id") and item.get("team_id") not in scope:
                    continue
                view = self._resource_view(item, scope)
                when = parse_utc(item.get("deleted_at"))
                if when:
                    view["purge_at"] = (when + timedelta(days=RESOURCE_RETENTION_DAYS)).replace(microsecond=0).isoformat()
                items.append(view)
        items.sort(key=lambda r: r.get("deleted_at", ""), reverse=True)
        return items

    def _custom_categories_unlocked(self, library: str) -> list[dict]:
        cats = self.data.get("resource_categories")
        if not isinstance(cats, dict):
            return []
        found = cats.get(library)
        return [c for c in found if isinstance(c, dict) and c.get("id") and c.get("label")] if isinstance(found, list) else []

    def _custom_category_labels_unlocked(self, library: str) -> dict:
        return {c["id"]: c["label"] for c in self._custom_categories_unlocked(library)}

    @staticmethod
    def _category_views(cats: list[dict]) -> list[dict]:
        return [{"id": c["id"], "label": c["label"]} for c in cats]

    def list_resource_categories(self, library: str = "resources") -> list[dict]:
        """Coach-added categories, each with how many resources use it
        (Recently deleted included, since restoring one brings it back)."""
        with self.lock:
            return self._category_list_unlocked(library)

    def _category_list_unlocked(self, library: str) -> list[dict]:
        views = self._category_views(self._custom_categories_unlocked(library))
        for view in views:
            view["count"] = self._category_use_unlocked(library, view["id"])
        return views

    def _category_use_unlocked(self, library: str, cat_id: str) -> int:
        return sum(1 for r in self.data["resources"] if resource_library(r) == library and r.get("category") == cat_id)

    def _custom_category_unlocked(self, library: str, cat_id: str) -> tuple[list[dict], dict]:
        custom = self._custom_categories_unlocked(library)
        found = next((c for c in custom if c["id"] == cat_id), None)
        if found is None:
            raise KeyError("Category not found")
        return custom, found

    def rename_resource_category(self, cat_id: str, payload: dict) -> dict:
        """Rename a coach-added category. Resources keep the category id, so
        every resource in it follows the new name."""
        library = parse_library(payload.get("library"))
        label = clean_text(payload.get("label"), "Category name", MAX_CATEGORY_LABEL_LEN)
        builtin = DRILL_CATEGORY_LABELS if library == "drills" else RESOURCE_CATEGORY_LABELS
        if any(label.casefold() == str(name).casefold() for name in builtin.values()):
            raise ValueError(f'"{label}" is already a category')
        with self.lock:
            custom, found = self._custom_category_unlocked(library, cat_id)
            if any(c is not found and c["label"].casefold() == label.casefold() for c in custom):
                raise ValueError(f'"{label}" is already a category')
            old = found["label"]
            found["label"] = label
            self._save()
            return {"category": {"id": cat_id, "label": label}, "old_label": old,
                    "categories": self._category_list_unlocked(library)}

    def delete_resource_category(self, cat_id: str, payload: dict) -> dict:
        """Delete a coach-added category. Resources still in it (Recently
        deleted included) move to `move_to` first: a built-in or another
        coach-added category."""
        library = parse_library(payload.get("library"))
        with self.lock:
            custom, found = self._custom_category_unlocked(library, cat_id)
            in_use = [r for r in self.data["resources"] if resource_library(r) == library and r.get("category") == cat_id]
            target = str(payload.get("move_to") or "").strip().casefold()
            if in_use:
                allowed = [c for c in RESOURCE_LIBRARIES[library] if not (library == "drills" and c in PLAN_CATEGORIES)]
                allowed += [c["id"] for c in custom if c["id"] != cat_id]
                if not target:
                    raise ValueError("Choose where to move its resources first")
                if target not in allowed:
                    raise ValueError("Choose another category to move its resources to")
                for item in in_use:
                    item["category"] = target
            cats = self.data["resource_categories"]
            cats[library] = [c for c in custom if c["id"] != cat_id]
            self._save()
            return {"deleted": found["label"], "moved": len(in_use), "moved_to": target if in_use else "",
                    "categories": self._category_list_unlocked(library)}

    def add_resource_category(self, payload: dict, by: str) -> dict:
        """Add a coach-defined category, or return the existing one with the same name."""
        library = parse_library(payload.get("library"))
        label = clean_text(payload.get("label"), "Category name", MAX_CATEGORY_LABEL_LEN)
        builtin = DRILL_CATEGORY_LABELS if library == "drills" else RESOURCE_CATEGORY_LABELS
        if any(label.casefold() == str(name).casefold() for name in builtin.values()):
            raise ValueError(f'"{label}" is already a category')
        with self.lock:
            custom = self._custom_categories_unlocked(library)
            same = next((c for c in custom if c["label"].casefold() == label.casefold()), None)
            if same:
                return {"category": {"id": same["id"], "label": same["label"]}, "categories": self._category_list_unlocked(library)}
            if len(custom) >= MAX_CUSTOM_CATEGORIES:
                raise ValueError(f"You can add at most {MAX_CUSTOM_CATEGORIES} categories")
            slug = re.sub(r"[^a-z0-9]+", "-", label.casefold()).strip("-")[:24] or "category"
            cat_id = f"x-{slug}"
            taken = {c["id"] for c in custom}
            n = 2
            while cat_id in taken:
                cat_id = f"x-{slug}-{n}"
                n += 1
            entry = {"id": cat_id, "label": label, "created_by": by, "created_at": utc_now()}
            cats = self.data.get("resource_categories")
            if not isinstance(cats, dict):
                cats = self.data["resource_categories"] = {}
            cats[library] = [*custom, entry]
            self._save()
            return {"category": {"id": cat_id, "label": label}, "categories": self._category_list_unlocked(library)}

    def list_resources(self, session: dict | None, library: str = "resources") -> list[dict]:
        if not session or session.get("role") != "player":
            self.purge_expired_resources()
        scope = self.team_scope(session)
        with self.lock:
            if session and session.get("role") == "player":
                pid = session.get("player_id", "")
                player = next((p for p in self.data["players"] if p.get("id") == pid), None)
                if not player:
                    return []
                items = [
                    self._resource_player_view(item, pid)
                    for item in self.data["resources"]
                    if resource_library(item) == library and self._resource_reaches_player(item, player)
                ]
            else:
                items = [
                    self._resource_view(item, scope)
                    for item in self.data["resources"]
                    if not item.get("deleted_at")
                    and resource_library(item) == library
                    and (scope is None or not item.get("team_id") or item.get("team_id") in scope)
                ]
        items.sort(key=lambda r: (not r.get("pinned"), r.get("title", "").casefold()))
        return items

    def _resource_fields(self, payload: dict, scope: set | None, library: str = "resources") -> dict:
        category = str(payload.get("category") or "").strip().casefold()
        if category not in RESOURCE_LIBRARIES[library] and category not in self._custom_category_labels_unlocked(library):
            raise ValueError("Choose a category")
        return {
            "library": library,
            "title": clean_text(payload.get("title"), "Title", MAX_RESOURCE_TITLE_LEN),
            "category": category,
            "notes": parse_optional_notes(payload.get("notes"))[:MAX_RESOURCE_NOTES_LEN],
            "team_id": self._resource_team_unlocked(payload.get("team_id"), scope),
        }

    def _new_resource_unlocked(self, fields: dict, by: str) -> dict:
        if self._active_resource_count(fields.get("library", "resources")) >= MAX_RESOURCES:
            raise ValueError(f"You can keep at most {MAX_RESOURCES} resources; delete old ones first")
        now = utc_now()
        return {
            "id": new_id("res"),
            **fields,
            "shared": "none",
            "shared_player_ids": [],
            "shared_at": "",
            "pinned": False,
            "flagged": False,
            "flag_note": "",
            "flagged_by": "",
            "flagged_at": "",
            "seen_by": [],
            "created_by": by,
            "created_at": now,
            "updated_at": now,
        }

    def seed_starter_resources(self) -> int:
        """Add the starter links (rule books, forms, safety, drills) not yet
        offered to this install. Returns how many were added."""
        with self.lock:
            done = set(self.data["seeded"])
            added = 0
            for seed in STARTER_RESOURCES:
                if seed["seed"] in done:
                    continue
                if self._active_resource_count() >= MAX_RESOURCES:
                    break
                fields = {
                    "title": seed["title"],
                    "category": seed["category"],
                    "notes": seed["notes"],
                    "team_id": "",
                    "kind": "link",
                    "url": seed["url"],
                }
                item = self._new_resource_unlocked(fields, "")
                item["pinned"] = seed["pinned"]
                item["seed"] = seed["seed"]
                self.data["resources"].append(item)
                self.data["seeded"].append(seed["seed"])
                added += 1
            if added:
                self._save()
            return added

    def add_resource_link(self, payload: object, scope: set | None, by: str) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the resource details in the request body")
        url = parse_resource_url(payload.get("url"))
        library = parse_library(payload.get("library"))
        with self.lock:
            fields = self._resource_fields(payload, scope, library)
            item = self._new_resource_unlocked({**fields, "kind": "link", "url": url}, by)
            self.data["resources"].append(item)
            self._save()
            return self._resource_view(item, scope)

    def add_resource_file(self, meta: dict, stream, length: int, scope: set | None, by: str) -> dict:
        """Save an uploaded document. The body is streamed to disk so large
        files never sit in memory; metadata arrives in the query string."""
        name = Path(str(meta.get("file_name") or "")).name.strip()
        ext = Path(name).suffix.lower()
        if not name or ext not in RESOURCE_FILE_TYPES:
            raise ValueError(
                "That file type isn't supported. Use PDF, Word, Excel, PowerPoint, text, image, video or audio files."
            )
        if length <= 0:
            raise ValueError("The file is empty")
        if length > MAX_RESOURCE_BYTES:
            raise ValueError(f"Files can be at most {MAX_RESOURCE_BYTES // (1024 * 1024)} MB. Add large videos as a link instead.")
        payload = {**meta, "title": meta.get("title") or Path(name).stem}
        library = parse_library(meta.get("library"))
        with self.lock:
            fields = self._resource_fields(payload, scope, library)
            if self._active_resource_count(library) >= MAX_RESOURCES:
                raise ValueError(f"You can keep at most {MAX_RESOURCES} resources; delete old ones first")
        self.resource_dir.mkdir(parents=True, exist_ok=True)
        stored = f"{uuid.uuid4().hex}{ext}"
        tmp = self.resource_dir / f"{stored}.part"
        remaining = length
        try:
            with open(tmp, "wb") as handle:
                while remaining > 0:
                    chunk = stream.read(min(remaining, 1024 * 1024))
                    if not chunk:
                        raise ValueError("The upload was interrupted; try again")
                    handle.write(chunk)
                    remaining -= len(chunk)
            os.replace(tmp, self.resource_dir / stored)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        with self.lock:
            item = self._new_resource_unlocked(
                {**fields, "kind": "file", "url": "", "file_name": name[:200], "file_ext": ext.lstrip("."),
                 "file_size": length, "stored": stored},
                by,
            )
            self.data["resources"].append(item)
            self._save()
            return self._resource_view(item, scope)

    def update_resource(self, resource_id: str, payload: object, scope: set | None) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the resource details in the request body")
        with self.lock:
            item = self._resource_unlocked(resource_id, scope)
            fields = self._resource_fields(payload, scope, resource_library(item))
            if item.get("kind") == "link":
                fields["url"] = parse_resource_url(payload.get("url", item.get("url")))
            if fields["team_id"] != item.get("team_id"):
                item["shared_player_ids"] = []
                if item.get("shared") == "players":
                    item["shared"] = "none"
            item.update(fields)
            item["updated_at"] = utc_now()
            self._save()
            return self._resource_view(item, scope)

    def flag_resource(self, resource_id: str, payload: object, scope: set | None, by: str) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the flag in the request body")
        flagged = payload.get("flagged")
        if not isinstance(flagged, bool):
            raise ValueError("Flagged must be true or false")
        note = parse_optional_name(payload.get("note"), "Review note", MAX_FLAG_NOTE_LEN) if flagged else ""
        with self.lock:
            item = self._resource_unlocked(resource_id, scope)
            item["flagged"] = flagged
            item["flag_note"] = note
            item["flagged_by"] = by if flagged else ""
            item["flagged_at"] = utc_now() if flagged else ""
            self._save()
            return self._resource_view(item, scope)

    def pin_resource(self, resource_id: str, payload: object, scope: set | None) -> dict:
        pinned = payload.get("pinned") if isinstance(payload, dict) else None
        if not isinstance(pinned, bool):
            raise ValueError("Pinned must be true or false")
        with self.lock:
            item = self._resource_unlocked(resource_id, scope)
            item["pinned"] = pinned
            self._save()
            return self._resource_view(item, scope)

    def share_resource(self, resource_id: str, payload: object, scope: set | None, by: str) -> dict:
        """Share with the whole team or chosen players (and message them), or
        stop sharing. Opening history is kept if it's shared again."""
        if not isinstance(payload, dict):
            raise ValueError("Send who to share with in the request body")
        audience = payload.get("audience")
        if audience not in ("team", "players", "none"):
            raise ValueError("Choose the team, some players, or stop sharing")
        notify = payload.get("notify", True)
        if not isinstance(notify, bool):
            raise ValueError("Notify must be true or false")
        note = parse_optional_notes(payload.get("message"))[:MAX_MESSAGE_LEN - 300]
        with self.lock:
            item = self._resource_unlocked(resource_id, scope)
            eligible = {p.get("id"): p for p in self._resource_players_unlocked(item, scope)}
            if audience == "players":
                ids = payload.get("player_ids")
                if not isinstance(ids, list) or not ids:
                    raise ValueError("Choose at least one player")
                if any(pid not in eligible for pid in ids):
                    raise ValueError("Choose players on this resource's team")
                before = set(item.get("shared_player_ids") or []) if item.get("shared") == "players" else set()
                item["shared"] = "players"
                item["shared_player_ids"] = sorted(before | set(ids))
                recipients = [pid for pid in eligible if pid in set(ids)]
            elif audience == "team":
                item["shared"] = "team"
                item["shared_player_ids"] = []
                recipients = list(eligible)
            else:
                item["shared"] = "none"
                item["shared_player_ids"] = []
                item["shared_at"] = ""
                self._save()
                return {**self._resource_view(item, scope), "notified": 0}
            item["shared_at"] = utc_now()
            notified = 0
            if notify and recipients:
                label = self._custom_category_labels_unlocked(resource_library(item)).get(item.get("category")) or resource_category_label(item)
                label = label.lower()
                page = RESOURCE_LIBRARY_PAGES[resource_library(item)]
                body = f'{by} shared a {label}: "{item.get("title")}". Open it on the {page} page.'
                if note:
                    body += f"\n\n{note}"
                team = next((t for t in self.data["teams"] if t.get("id") == item.get("team_id")), None)
                if audience == "team":
                    name = team.get("name", "Team") if team else "All teams"
                else:
                    name = eligible[recipients[0]].get("name", "") if len(recipients) == 1 else f"{len(recipients)} players"
                self.data["messages"].append(
                    {
                        "id": new_id("msg"),
                        "body": body[:MAX_MESSAGE_LEN],
                        "audience": "players",
                        "recipient_id": None,
                        "recipient_ids": recipients,
                        "recipient_name": name,
                        "resource_id": item.get("id"),
                        "created_at": utc_now(),
                        "reads": [],
                    }
                )
                if len(self.data["messages"]) > MAX_BROADCASTS:
                    self.data["messages"] = self.data["messages"][-MAX_BROADCASTS:]
                notified = len(recipients)
            self._save()
            return {**self._resource_view(item, scope), "notified": notified}

    def mark_resource_seen(self, resource_id: str, player_id: str) -> None:
        with self.lock:
            item = self._resource_unlocked(resource_id, None)
            player = next((p for p in self.data["players"] if p.get("id") == player_id), None)
            if not player or not self._resource_reaches_player(item, player):
                raise KeyError("Resource not found")
            seen = item.setdefault("seen_by", [])
            if player_id not in seen:
                seen.append(player_id)
                self._save()

    def delete_resource(self, resource_id: str, scope: set | None, by: str = "") -> dict:
        """Move a resource to Recently deleted. Players lose access at once; the
        file stays on disk until it's removed for good."""
        with self.lock:
            item = self._resource_unlocked(resource_id, scope)
            item["deleted_at"] = utc_now()
            item["deleted_by"] = by
            self._save()
            return self._resource_view(item, scope)

    def restore_resource(self, resource_id: str, scope: set | None) -> dict:
        with self.lock:
            item = self._resource_unlocked(resource_id, scope, deleted=True)
            if self._active_resource_count(resource_library(item)) >= MAX_RESOURCES:
                raise ValueError(f"You can keep at most {MAX_RESOURCES} resources; delete one before restoring")
            item.pop("deleted_at", None)
            item.pop("deleted_by", None)
            self._save()
            return self._resource_view(item, scope)

    def purge_resource(self, resource_id: str, scope: set | None) -> None:
        """Delete forever; only for something already in Recently deleted."""
        with self.lock:
            item = self._resource_unlocked(resource_id, scope, deleted=True)
            self.data["resources"] = [r for r in self.data["resources"] if r.get("id") != resource_id]
            self._save()
        self._remove_resource_file(item)

    def empty_deleted_resources(self, scope: set | None, library: str = "resources") -> int:
        with self.lock:
            gone = [
                r for r in self.data["resources"]
                if r.get("deleted_at") and resource_library(r) == library and (scope is None or not r.get("team_id") or r.get("team_id") in scope)
            ]
            if not gone:
                return 0
            ids = {r.get("id") for r in gone}
            self.data["resources"] = [r for r in self.data["resources"] if r.get("id") not in ids]
            self._save()
        for item in gone:
            self._remove_resource_file(item)
        return len(gone)

    def resource_file(self, resource_id: str, session: dict | None) -> tuple[Path, dict]:
        """The stored file for a download, if this viewer may open it."""
        scope = self.team_scope(session)
        with self.lock:
            if session and session.get("role") == "player":
                item = self._resource_unlocked(resource_id, None)
            else:
                item = self._resource_unlocked(resource_id, scope, deleted=None)
            if session and session.get("role") == "player":
                player = next((p for p in self.data["players"] if p.get("id") == session.get("player_id")), None)
                if not player or not self._resource_reaches_player(item, player):
                    raise KeyError("Resource not found")
            if item.get("kind") != "file" or not item.get("stored"):
                raise KeyError("This resource has no file")
            info = dict(item)
        path = self.resource_dir / Path(info["stored"]).name
        if not path.is_file():
            raise KeyError("The file is missing from the resources folder")
        return path, info

    # -- drills & plans: premade files and programs -------------------------
    def seed_drill_library(self) -> int:
        """Add the premade drills, plans and programs not yet offered to this
        install. Returns how many files were added."""
        with self.lock:
            done = set(self.data["seeded"])
        docs = [d for d in drill_library.seed_documents() if d["seed"] not in done]
        programs = [p for p in drill_library.seed_programs() if p["seed"] not in done]
        if not docs and not programs:
            return 0
        rendered = []
        if docs:
            self.resource_dir.mkdir(parents=True, exist_ok=True)
        for doc in docs:
            payload = drill_library.render(doc["doc"])
            stored = f"{uuid.uuid4().hex}.pdf"
            (self.resource_dir / stored).write_bytes(payload)
            rendered.append((doc, stored, len(payload)))
        added = 0
        unused = []
        with self.lock:
            for doc, stored, size in rendered:
                if doc["seed"] in self.data["seeded"] or self._active_resource_count("drills") >= MAX_RESOURCES:
                    unused.append(stored)
                    continue
                slug = re.sub(r"[^A-Za-z0-9]+", "-", doc["title"]).strip("-")[:80] or "drill"
                fields = {
                    "library": "drills",
                    "title": doc["title"][:MAX_RESOURCE_TITLE_LEN],
                    "category": doc["category"],
                    "notes": doc["notes"][:MAX_RESOURCE_NOTES_LEN],
                    "team_id": "",
                    "kind": "file",
                    "url": "",
                    "file_name": f"{slug}.pdf",
                    "file_ext": "pdf",
                    "file_size": size,
                    "stored": stored,
                }
                item = self._new_resource_unlocked(fields, "")
                item["seed"] = doc["seed"]
                self.data["resources"].append(item)
                self.data["seeded"].append(doc["seed"])
                added += 1
            by_seed = {
                r.get("seed"): r.get("id") for r in self.data["resources"]
                if r.get("seed") and not r.get("deleted_at") and resource_library(r) == "drills"
            }
            for prog in programs:
                if prog["seed"] in self.data["seeded"]:
                    continue
                items = [{"resource_id": by_seed[s], "label": label} for label, s in prog["items"] if s in by_seed]
                if items and len(self.data["programs"]) < MAX_PROGRAMS:
                    self.data["programs"].append(
                        self._new_program({"title": prog["title"], "description": prog["description"],
                                           "team_id": "", "items": items}, "")
                        | {"seed": prog["seed"]}
                    )
                self.data["seeded"].append(prog["seed"])
            self._save()
        for stored in unused:
            (self.resource_dir / stored).unlink(missing_ok=True)
        return added

    @staticmethod
    def _new_program(fields: dict, by: str) -> dict:
        now = utc_now()
        return {
            "id": new_id("prog"),
            **fields,
            "shared": "none",
            "shared_player_ids": [],
            "shared_at": "",
            "created_by": by,
            "created_at": now,
            "updated_at": now,
        }

    def _program_unlocked(self, program_id: str, scope: set | None) -> dict:
        for prog in self.data["programs"]:
            if prog.get("id") == program_id:
                if scope is not None and prog.get("team_id") and prog.get("team_id") not in scope:
                    break
                return prog
        raise KeyError("Program not found")

    def _program_resources_unlocked(self, prog: dict) -> list[tuple[dict, str]]:
        """The program's live files, in order, with their labels."""
        team_id = prog.get("team_id") or ""
        live = {
            r.get("id"): r for r in self.data["resources"]
            if not r.get("deleted_at") and resource_library(r) == "drills"
            and (not r.get("team_id") or r.get("team_id") == team_id)
        }
        return [
            (live[entry.get("resource_id")], entry.get("label") or "")
            for entry in prog.get("items") or []
            if entry.get("resource_id") in live
        ]

    def _program_view(self, prog: dict, scope: set | None) -> dict:
        view = {k: v for k, v in prog.items() if k != "items"}
        view["items"] = [
            {"resource_id": r.get("id"), "label": label or r.get("title", ""), "resource": self._resource_view(r, scope)}
            for r, label in self._program_resources_unlocked(prog)
        ]
        view["audience_count"] = sum(
            1 for p in self._resource_players_unlocked(prog, scope) if self._resource_reaches_player(prog, p)
        )
        return view

    def _program_player_view(self, prog: dict, player: dict) -> dict:
        pid = player.get("id", "")
        view = {k: prog.get(k) for k in ("id", "title", "description", "team_id", "shared_at", "created_at")}
        view["items"] = [
            {"resource_id": r.get("id"), "label": label or r.get("title", ""),
             "resource": self._resource_player_view(r, pid)}
            for r, label in self._program_resources_unlocked(prog)
            if self._resource_reaches_player(r, player)
        ]
        return view

    # -- practice plans: timed run sheets for practices -----------------------
    # A plan is a list of blocks. A "team" block is one activity for everyone;
    # a "stations" block lists stations that the plan's groups rotate through,
    # `minutes` per rotation, so it lasts minutes x stations.
    def _plans_unlocked(self) -> list[dict]:
        plans = self.data.get("practice_plans")
        if not isinstance(plans, list):
            plans = self.data["practice_plans"] = []
        return plans

    @staticmethod
    def plan_minutes(plan: dict) -> int:
        total = 0
        for block in plan.get("blocks") or []:
            if block.get("kind") == "stations":
                total += int(block.get("minutes") or 0) * max(1, len(block.get("stations") or []))
            else:
                total += int(block.get("minutes") or 0)
        return total

    def _plan_text(self, value: object, field: str, max_len: int) -> str:
        if value is None:
            return ""
        if not isinstance(value, str):
            raise ValueError(f"{field} must be text")
        text = value.strip()
        if len(text) > max_len:
            raise ValueError(f"{field} must be {max_len} characters or fewer")
        return text

    def _plan_drill_unlocked(self, value: object, team_id: str, scope: set | None) -> str:
        rid = str(value or "").strip()
        if not rid:
            return ""
        try:
            item = self._resource_unlocked(rid, scope)
        except KeyError:
            raise ValueError("One of the drills was deleted; refresh and try again") from None
        if resource_library(item) != "drills":
            raise ValueError("Pick drills from Drills & Plans")
        if item.get("team_id") and team_id and item.get("team_id") != team_id:
            raise ValueError(f'"{item.get("title")}" belongs to another team')
        return rid

    def _plan_activity_unlocked(self, raw: object, team_id: str, scope: set | None, label: str) -> dict:
        if not isinstance(raw, dict):
            raise ValueError(f"Each {label} needs a name or a drill")
        resource_id = self._plan_drill_unlocked(raw.get("resource_id"), team_id, scope)
        title = parse_optional_name(raw.get("title"), f"{label.capitalize()} name", MAX_PLAN_TITLE_LEN)
        if not title and resource_id:
            title = next((r.get("title", "") for r in self.data["resources"] if r.get("id") == resource_id), "")[:MAX_PLAN_TITLE_LEN]
        if not title:
            raise ValueError(f"Give each {label} a name or pick a drill")
        skill = parse_optional_name(raw.get("skill"), "Skill", MAX_PLAN_TITLE_LEN)
        return {
            "id": raw.get("id") if isinstance(raw.get("id"), str) and re.fullmatch(ID_RE, raw.get("id")) else new_id("blk"),
            "title": title,
            "resource_id": resource_id,
            "skill": skill,
            "coach": parse_optional_name(raw.get("coach"), "Coach", MAX_PLAN_TITLE_LEN),
            "notes": self._plan_text(raw.get("notes"), "Notes", MAX_PLAN_NOTE_LEN),
        }

    def _plan_fields_unlocked(self, payload: dict, team_id: str, scope: set | None) -> dict:
        groups_raw = payload.get("groups") if payload.get("groups") is not None else []
        if not isinstance(groups_raw, list) or len(groups_raw) > MAX_PLAN_GROUPS:
            raise ValueError(f"Use up to {MAX_PLAN_GROUPS} groups")
        roster = {p.get("id") for p in self.data["players"] if not team_id or p.get("team_id") == team_id}
        groups, placed = [], set()
        for index, raw in enumerate(groups_raw):
            if not isinstance(raw, dict):
                raise ValueError("Each group needs a name")
            name = parse_optional_name(raw.get("name"), "Group name", 40) or f"Group {chr(65 + index)}"
            ids = []
            for pid in raw.get("player_ids") or []:
                if pid in roster and pid not in placed:
                    ids.append(pid)
                    placed.add(pid)
            groups.append({"id": raw.get("id") if isinstance(raw.get("id"), str) and re.fullmatch(ID_RE, raw.get("id")) else new_id("grp"), "name": name, "player_ids": ids})
        blocks_raw = payload.get("blocks")
        if not isinstance(blocks_raw, list) or not blocks_raw:
            raise ValueError("Add at least one block to the plan")
        if len(blocks_raw) > MAX_PLAN_BLOCKS:
            raise ValueError(f"A plan can hold up to {MAX_PLAN_BLOCKS} blocks")
        blocks = []
        for raw in blocks_raw:
            if not isinstance(raw, dict):
                raise ValueError("Each block needs a name")
            try:
                minutes = int(raw.get("minutes"))
            except (TypeError, ValueError):
                raise ValueError("Give each block its minutes") from None
            if not 1 <= minutes <= 180:
                raise ValueError("Blocks run from 1 to 180 minutes")
            if raw.get("kind") == "stations":
                stations_raw = raw.get("stations")
                if not isinstance(stations_raw, list) or len(stations_raw) < 2:
                    raise ValueError("A stations block needs at least two stations")
                if len(stations_raw) > MAX_PLAN_STATIONS:
                    raise ValueError(f"Use up to {MAX_PLAN_STATIONS} stations in a block")
                block = {
                    "id": raw.get("id") if isinstance(raw.get("id"), str) and re.fullmatch(ID_RE, raw.get("id")) else new_id("blk"),
                    "kind": "stations",
                    "title": parse_optional_name(raw.get("title"), "Block name", MAX_PLAN_TITLE_LEN) or "Stations",
                    "minutes": minutes,
                    "notes": self._plan_text(raw.get("notes"), "Notes", MAX_PLAN_NOTE_LEN),
                    "stations": [self._plan_activity_unlocked(s, team_id, scope, "station") for s in stations_raw],
                }
            else:
                block = {"kind": "team", "minutes": minutes, **self._plan_activity_unlocked(raw, team_id, scope, "block")}
            blocks.append(block)
        return {
            "title": parse_optional_name(payload.get("title"), "Plan name", MAX_PLAN_TITLE_LEN),
            "notes": self._plan_text(payload.get("notes"), "Plan notes", MAX_PLAN_NOTE_LEN),
            "shared": payload.get("shared") is True,
            "groups": groups,
            "blocks": blocks,
        }

    def _plan_unlocked(self, plan_id: str, scope: set | None) -> dict:
        for plan in self._plans_unlocked():
            if plan.get("id") == plan_id:
                if scope is not None and plan.get("team_id") and plan.get("team_id") not in scope:
                    break
                return plan
        raise KeyError("Practice plan not found")

    def _plan_view_unlocked(self, plan: dict, staff: bool = True) -> dict:
        view = {k: v for k, v in plan.items() if k not in ("review", "player_notes")}
        view["total_minutes"] = self.plan_minutes(plan)
        event = next((e for e in self.data["events"] if e.get("id") == plan.get("event_id")), None) if plan.get("event_id") else None
        if event:
            view["event"] = {k: event.get(k) for k in ("id", "title", "type", "date", "start_time", "end_time", "all_day", "location", "cancelled")}
        drills = {r.get("id"): r for r in self.data["resources"] if resource_library(r) == "drills"}
        names = {p.get("id"): p.get("name", "") for p in self.data["players"]}
        view["groups"] = [{**g, "players": [{"id": pid, "name": names.get(pid, "")} for pid in g.get("player_ids") or [] if pid in names]} for g in plan.get("groups") or []]

        def drill(entry: dict) -> dict:
            item = drills.get(entry.get("resource_id"))
            return {**entry, "drill_title": item.get("title", "") if item else ""}

        view["blocks"] = [
            {**drill(b), "stations": [drill(s) for s in b.get("stations") or []]} if b.get("kind") == "stations" else drill(b)
            for b in plan.get("blocks") or []
        ]
        if staff:
            view["review"] = plan.get("review") or {}
            view["player_notes"] = [{**n, "player_name": names.get(n.get("player_id"), "")} for n in plan.get("player_notes") or []]
        return view

    def list_practice_plans(self, scope: set | None, player_id: str | None = None) -> list[dict]:
        """Staff get every plan and template for their teams; players and
        parents only shared plans for their team's practices."""
        with self.lock:
            team = self._player_team_unlocked(player_id) if player_id else None
            out = []
            for plan in self._plans_unlocked():
                if player_id is not None:
                    if plan.get("template") or not plan.get("shared") or plan.get("team_id") != team:
                        continue
                elif scope is not None and plan.get("team_id") and plan.get("team_id") not in scope:
                    continue
                out.append(self._plan_view_unlocked(plan, player_id is None))
            out.sort(key=lambda p: ((p.get("event") or {}).get("date", ""), p.get("updated_at", "")), reverse=True)
            return out

    def practice_plan(self, plan_id: str, scope: set | None, player_id: str | None = None) -> dict:
        if plan_id in STARTER_PLANS and player_id is None:
            return self._starter_view(plan_id)
        with self.lock:
            plan = self._plan_unlocked(plan_id, scope if player_id is None else None)
            if player_id is not None and (plan.get("template") or not plan.get("shared") or plan.get("team_id") != self._player_team_unlocked(player_id)):
                raise KeyError("Practice plan not found")
            return self._plan_view_unlocked(plan, player_id is None)

    @staticmethod
    def _starter_view(key: str) -> dict:
        starter = STARTER_PLANS[key]
        plan = {
            "id": key,
            "starter": True,
            "template": True,
            "team_id": "",
            "title": starter["title"],
            "notes": starter["notes"],
            "shared": False,
            "groups": [{"id": f"grp-starter-{i}", "name": f"Group {chr(65 + i)}", "player_ids": [], "players": []} for i in range(3)],
            "blocks": [
                {**b, "id": f"blk-{key}-{i}", "resource_id": "", "drill_title": "", "coach": "", "skill": b.get("skill", ""), "notes": b.get("notes", ""),
                 **({"stations": [{"id": f"blk-{key}-{i}-{j}", "resource_id": "", "drill_title": "", "coach": "", "skill": s.get("skill", ""), "notes": s.get("notes", ""), "title": s["title"]} for j, s in enumerate(b["stations"])]} if b.get("kind") == "stations" else {})}
                for i, b in enumerate(starter["blocks"])
            ],
        }
        plan["total_minutes"] = Store.plan_minutes(plan)
        return plan

    def starter_plans(self) -> list[dict]:
        return [self._starter_view(key) for key in STARTER_PLANS]

    @staticmethod
    def _plan_row_minutes(rows: list) -> list[int]:
        """Minutes for each schedule row: "0:10-0:20" ranges, or "-45 min"
        countdowns that run until the next row."""
        def clock(text: str) -> int | None:
            m = re.fullmatch(r"(\d+):(\d{2})", text.strip())
            return int(m.group(1)) * 60 + int(m.group(2)) if m else None

        out = []
        for index, (when, _name, _detail) in enumerate(rows):
            minutes = None
            span = when.split("-")
            if len(span) == 2 and clock(span[0]) is not None and clock(span[1]) is not None:
                minutes = clock(span[1]) - clock(span[0])
            else:
                m = re.fullmatch(r"-(\d+) min", when.strip())
                if m:
                    start = int(m.group(1))
                    nxt = re.fullmatch(r"-(\d+) min", rows[index + 1][0].strip()) if index + 1 < len(rows) else None
                    minutes = start - int(nxt.group(1)) if nxt else start
            out.append(max(1, min(180, minutes)) if minutes else 30)
        return out

    def _library_plan_source_unlocked(self, copy_from: str, team_id: str, scope: set | None, event: dict | None) -> dict:
        """A plan built from Drills & Plans: a premade practice plan becomes
        timed blocks (rotations become stations), any other file becomes a
        block linked to it, and a program becomes one block per file."""
        drills = [
            r for r in self.data["resources"]
            if not r.get("deleted_at") and resource_library(r) == "drills"
            and (not r.get("team_id") or not team_id or r.get("team_id") == team_id)
            and (scope is None or not r.get("team_id") or r.get("team_id") in scope)
        ]

        def norm(text: str) -> str:
            return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()

        named = [(norm(re.sub(r"\s+drill$", "", r.get("title", ""), flags=re.I)), r) for r in drills if r.get("category") not in ("practice", "workout", "program")]

        def linked(text: str) -> str:
            hay = f" {norm(text)} "
            hits = [(hay.find(f" {n} "), r) for n, r in named if n and f" {n} " in hay]
            return min(hits, key=lambda h: h[0])[1].get("id", "") if hits else ""

        kind, _, ref = copy_from.partition(":")
        if kind == "program":
            prog = self._program_unlocked(ref, scope)
            files = self._program_resources_unlocked(prog)[:MAX_PLAN_BLOCKS]
            if not files:
                raise ValueError("That program has no files left to plan from")
            blocks = [
                {"kind": "team", "minutes": 15, "title": (label or r.get("title", ""))[:MAX_PLAN_TITLE_LEN], "resource_id": r.get("id"),
                 "notes": (r.get("notes") or "")[:MAX_PLAN_NOTE_LEN]}
                for r, label in files
            ]
            return {"title": prog.get("title", ""), "notes": (prog.get("description") or "")[:MAX_PLAN_NOTE_LEN], "groups": [], "blocks": blocks}
        if kind != "resource":
            raise KeyError("Practice plan not found")
        item = next((r for r in drills if r.get("id") == ref), None)
        if not item:
            raise KeyError("That file isn't in Drills & Plans anymore")
        title = item.get("title", "")[:MAX_PLAN_TITLE_LEN]
        outline = drill_library.plan_outline(item.get("seed", "")) if item.get("seed") else None
        if outline and outline["rows"]:
            blocks = []
            for (when, name, detail), minutes in zip(outline["rows"], self._plan_row_minutes(outline["rows"])):
                rotation = re.search(r"\((\d+)\s*x\s*(\d+)\s*min\)", name)
                parts = []
                if rotation and detail:
                    first = detail.split(".")[0]
                    parts = [re.sub(r"^and\s+", "", p.strip(), flags=re.I) for p in first.split(",")]
                    parts = [p[:1].upper() + p[1:] for p in parts if p][:MAX_PLAN_STATIONS]
                if rotation and len(parts) >= 2:
                    rest = detail[len(detail.split(".")[0]) + 1:].strip()
                    blocks.append({
                        "kind": "stations",
                        "title": re.sub(r"\s*\(.*?\)", "", name).strip()[:MAX_PLAN_TITLE_LEN] or "Stations",
                        "minutes": max(1, min(180, int(rotation.group(2)))),
                        "notes": rest[:MAX_PLAN_NOTE_LEN],
                        "stations": [{"title": part[:MAX_PLAN_TITLE_LEN], "resource_id": linked(part)} for part in parts],
                    })
                else:
                    blocks.append({"kind": "team", "minutes": minutes, "title": name[:MAX_PLAN_TITLE_LEN],
                                   "resource_id": linked(f"{name} {detail}"), "notes": detail[:MAX_PLAN_NOTE_LEN]})
            notes = "\n\n".join(f"{heading}:\n" + "\n".join(f"- {line}" for line in lines) for heading, lines in outline["sections"])
            notes = f'From "{title}" in Drills & Plans.' + (f"\n\n{notes}" if notes else "")
            return {"title": title, "notes": notes[:MAX_PLAN_NOTE_LEN], "groups": [], "blocks": blocks[:MAX_PLAN_BLOCKS]}
        if item.get("category") in ("practice", "workout", "program"):
            length = 60
            if event and event.get("start_time") and event.get("end_time") and not event.get("all_day"):
                sh, sm = map(int, event["start_time"].split(":"))
                eh, em = map(int, event["end_time"].split(":"))
                length = max(1, min(180, (eh * 60 + em) - (sh * 60 + sm))) if (eh * 60 + em) > (sh * 60 + sm) else 60
            blocks = [{"kind": "team", "minutes": length, "title": title, "resource_id": item.get("id"),
                       "notes": "Open the file for the full plan, then split this into blocks."}]
        else:
            blocks = [
                {"kind": "team", "minutes": 10, "title": "Warm-up", "resource_id": linked("dynamic warm up")},
                {"kind": "team", "minutes": 15, "title": title, "resource_id": item.get("id"), "notes": (item.get("notes") or "")[:MAX_PLAN_NOTE_LEN]},
            ]
        return {"title": title, "notes": (item.get("notes") or "")[:MAX_PLAN_NOTE_LEN], "groups": [], "blocks": blocks}

    def add_practice_plan(self, payload: object, scope: set | None, by: str) -> dict:
        """New plan for a practice (event_id) or a template (template: true).
        `copy_from` starts from another plan or a starter template; "last"
        copies the team's latest earlier practice plan."""
        if not isinstance(payload, dict):
            raise ValueError("Send the plan in the request body")
        with self.lock:
            plans = self._plans_unlocked()
            if len(plans) >= MAX_PRACTICE_PLANS:
                raise ValueError(f"You can keep up to {MAX_PRACTICE_PLANS} practice plans; delete old ones first")
            event = None
            if payload.get("event_id"):
                event = self._event_unlocked(str(payload.get("event_id")))
                if scope is not None and event.get("team_id") not in scope:
                    raise KeyError("Event not found")
                if any(p.get("event_id") == event["id"] for p in plans):
                    raise ValueError("This practice already has a plan")
                team_id = event.get("team_id", "")
            elif payload.get("template") is True:
                team_id = self._resource_team_unlocked(payload.get("team_id"), scope)
            else:
                raise ValueError("Pick a practice on the Schedule, or save it as a template")
            source = None
            copy_from = payload.get("copy_from")
            if copy_from == "last":
                if not event:
                    raise ValueError("Copying the last plan needs a practice")
                earlier = [
                    p for p in plans
                    if p.get("event_id") and p.get("team_id") == team_id and not p.get("template")
                    and self._plan_event_date_unlocked(p) < event.get("date", "")
                ]
                if not earlier:
                    raise ValueError("There's no earlier practice plan for this team to copy")
                source = max(earlier, key=self._plan_event_date_unlocked)
            elif isinstance(copy_from, str) and copy_from in STARTER_PLANS:
                source = self._starter_view(copy_from)
            elif isinstance(copy_from, str) and copy_from.startswith(("resource:", "program:")):
                source = self._library_plan_source_unlocked(copy_from, team_id, scope, event)
            elif copy_from:
                source = self._plan_unlocked(str(copy_from), scope)
            body = dict(payload)
            if source is not None:
                body = {
                    "title": payload.get("title") or ("" if source.get("event_id") else source.get("title", "")),
                    "notes": source.get("notes", ""),
                    "shared": payload.get("shared", source.get("shared", False)) is True,
                    "groups": [{"name": g.get("name"), "player_ids": g.get("player_ids") or []} for g in source.get("groups") or []],
                    "blocks": [
                        {k: v for k, v in b.items() if k not in ("id", "drill_title")}
                        | ({"stations": [{k: v for k, v in s.items() if k not in ("id", "drill_title")} for s in b.get("stations") or []]} if b.get("kind") == "stations" else {})
                        for b in source.get("blocks") or []
                    ],
                }
                for block in body["blocks"]:
                    for entry in [block, *(block.get("stations") or [])]:
                        if entry.get("resource_id"):
                            try:
                                self._plan_drill_unlocked(entry["resource_id"], team_id, scope)
                            except ValueError:
                                entry["resource_id"] = ""
            fields = self._plan_fields_unlocked(body, team_id, scope)
            if not fields["title"]:
                fields["title"] = event.get("title", "Practice") if event else "Practice template"
            plan = {
                "id": new_id("plan"),
                "team_id": team_id,
                "event_id": event["id"] if event else "",
                "template": event is None,
                **fields,
                "created_by": by or "Coach",
                "created_at": utc_now(),
                "updated_at": utc_now(),
            }
            if plan["template"]:
                plan["shared"] = False
            plans.append(plan)
            self._save()
            return self._plan_view_unlocked(plan)

    def _plan_event_date_unlocked(self, plan: dict) -> str:
        event = next((e for e in self.data["events"] if e.get("id") == plan.get("event_id")), None)
        return f"{event.get('date', '')} {event.get('start_time', '')}" if event else ""

    def update_practice_plan(self, plan_id: str, payload: object, scope: set | None) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the plan in the request body")
        with self.lock:
            plan = self._plan_unlocked(plan_id, scope)
            fields = self._plan_fields_unlocked(payload, plan.get("team_id", ""), scope)
            if not fields["title"]:
                fields["title"] = plan.get("title") or "Practice"
            if plan.get("template"):
                fields["shared"] = False
            kept = {b["id"] for b in fields["blocks"]}
            review = plan.get("review") or {}
            if isinstance(review.get("blocks"), dict):
                review["blocks"] = {k: v for k, v in review["blocks"].items() if k in kept}
            plan.update(fields)
            plan["updated_at"] = utc_now()
            self._save()
            return self._plan_view_unlocked(plan)

    def review_practice_plan(self, plan_id: str, payload: object, scope: set | None, by: str) -> dict:
        """After practice: done or skipped and a note per block, plus a note
        for the whole practice."""
        if not isinstance(payload, dict):
            raise ValueError("Send the review in the request body")
        with self.lock:
            plan = self._plan_unlocked(plan_id, scope)
            if plan.get("template"):
                raise ValueError("Templates don't have a practice to review")
            ids = {b.get("id") for b in plan.get("blocks") or []}
            blocks = {}
            raw = payload.get("blocks") if isinstance(payload.get("blocks"), dict) else {}
            for block_id, entry in raw.items():
                if block_id not in ids or not isinstance(entry, dict):
                    continue
                status = entry.get("status") or ""
                if status not in ("", "done", "skipped"):
                    raise ValueError("Mark a block done or skipped")
                note = self._plan_text(entry.get("note"), "Block note", MAX_PLAN_NOTE_LEN)
                if status or note:
                    blocks[block_id] = {"status": status, "note": note}
            plan["review"] = {
                "blocks": blocks,
                "note": self._plan_text(payload.get("note"), "Practice note", MAX_PLAN_NOTE_LEN),
                "by": by or "Coach",
                "at": utc_now(),
            }
            self._save()
            return self._plan_view_unlocked(plan)

    def add_plan_player_note(self, plan_id: str, payload: object, scope: set | None, by: str) -> dict:
        """Write a note from this practice onto a player's development page."""
        if not isinstance(payload, dict):
            raise ValueError("Send the note in the request body")
        with self.lock:
            plan = self._plan_unlocked(plan_id, scope)
            if plan.get("template"):
                raise ValueError("Templates don't have a practice to note")
            pid = str(payload.get("player_id") or "")
            player = next((p for p in self.data["players"] if p.get("id") == pid), None)
            if not player or (plan.get("team_id") and player.get("team_id") != plan.get("team_id")):
                raise ValueError("Pick a player on this team")
            block = next((b for b in plan.get("blocks") or [] if b.get("id") == payload.get("block_id")), None)
            event = next((e for e in self.data["events"] if e.get("id") == plan.get("event_id")), {})
        text = clean_text(payload.get("text"), "Note", MAX_NOTE_LEN - 80)
        where = " · ".join(x for x in (event.get("date", ""), (block or {}).get("title", "")) if x)
        note = self.add_note(pid, {"text": f"Practice{f' ({where})' if where else ''}: {text}", "category": payload.get("category") or DEFAULT_NOTE_CATEGORY})
        with self.lock:
            plan = self._plan_unlocked(plan_id, scope)
            plan.setdefault("player_notes", []).append({
                "id": note["id"],
                "player_id": pid,
                "block_id": block.get("id", "") if block else "",
                "text": text,
                "category": note["category"],
                "by": by or "Coach",
                "at": note["created_at"],
            })
            self._save()
            return self._plan_view_unlocked(plan)

    def save_plan_as_template(self, plan_id: str, payload: object, scope: set | None, by: str) -> dict:
        title = parse_optional_name((payload or {}).get("title") if isinstance(payload, dict) else None, "Template name", MAX_PLAN_TITLE_LEN)
        with self.lock:
            source = self._plan_unlocked(plan_id, scope)
            body = {"template": True, "team_id": source.get("team_id", ""), "copy_from": plan_id, "title": title or f"{source.get('title', 'Practice')} template"}
        return self.add_practice_plan(body, scope, by)

    def delete_practice_plan(self, plan_id: str, scope: set | None) -> None:
        with self.lock:
            plan = self._plan_unlocked(plan_id, scope)
            self.data["practice_plans"] = [p for p in self._plans_unlocked() if p is not plan]
            self._save()

    def list_programs(self, session: dict | None) -> list[dict]:
        scope = self.team_scope(session)
        with self.lock:
            if session and session.get("role") == "player":
                player = next((p for p in self.data["players"] if p.get("id") == session.get("player_id")), None)
                if not player:
                    return []
                items = [
                    self._program_player_view(prog, player)
                    for prog in self.data["programs"]
                    if self._resource_reaches_player(prog, player)
                ]
                items = [view for view in items if view["items"]]
            else:
                items = [
                    self._program_view(prog, scope)
                    for prog in self.data["programs"]
                    if scope is None or not prog.get("team_id") or prog.get("team_id") in scope
                ]
        items.sort(key=lambda p: (not p.get("seed"), p.get("title", "").casefold()))
        return items

    def _program_fields(self, payload: dict, scope: set | None) -> dict:
        title = clean_text(payload.get("title"), "Program name", MAX_RESOURCE_TITLE_LEN)
        description = parse_optional_notes(payload.get("description"))[:MAX_PROGRAM_DESC_LEN]
        team_id = self._resource_team_unlocked(payload.get("team_id"), scope)
        raw = payload.get("items")
        if not isinstance(raw, list) or not raw:
            raise ValueError("Add at least one drill or plan to the program")
        if len(raw) > MAX_PROGRAM_ITEMS:
            raise ValueError(f"A program can hold at most {MAX_PROGRAM_ITEMS} files")
        items = []
        chosen = set()
        for entry in raw:
            if not isinstance(entry, dict):
                raise ValueError("Each program file needs a resource_id")
            rid = str(entry.get("resource_id") or "")
            if rid in chosen:
                continue
            try:
                item = self._resource_unlocked(rid, scope)
            except KeyError:
                raise ValueError("One of the program's files was deleted; refresh and try again") from None
            if resource_library(item) != "drills":
                raise ValueError("Programs can only hold files from Drills & Plans")
            if item.get("team_id") and item.get("team_id") != team_id:
                raise ValueError(f'"{item.get("title")}" belongs to another team')
            label = parse_optional_name(entry.get("label"), "File label", MAX_PROGRAM_LABEL_LEN)
            items.append({"resource_id": rid, "label": label})
            chosen.add(rid)
        return {"title": title, "description": description, "team_id": team_id, "items": items}

    def add_program(self, payload: object, scope: set | None, by: str) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the program in the request body")
        with self.lock:
            if len(self.data["programs"]) >= MAX_PROGRAMS:
                raise ValueError(f"You can keep at most {MAX_PROGRAMS} programs; delete old ones first")
            prog = self._new_program(self._program_fields(payload, scope), by)
            self.data["programs"].append(prog)
            self._save()
            return self._program_view(prog, scope)

    def update_program(self, program_id: str, payload: object, scope: set | None) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the program in the request body")
        with self.lock:
            prog = self._program_unlocked(program_id, scope)
            fields = self._program_fields(payload, scope)
            if fields["team_id"] != prog.get("team_id"):
                prog["shared_player_ids"] = []
                if prog.get("shared") == "players":
                    prog["shared"] = "none"
            prog.update(fields)
            prog["updated_at"] = utc_now()
            self._save()
            return self._program_view(prog, scope)

    def duplicate_program(self, program_id: str, scope: set | None, by: str) -> dict:
        """Copy a program (usually a premade one) so coaches can adapt it."""
        with self.lock:
            source = self._program_unlocked(program_id, scope)
            if len(self.data["programs"]) >= MAX_PROGRAMS:
                raise ValueError(f"You can keep at most {MAX_PROGRAMS} programs; delete old ones first")
            fields = {
                "title": f"Copy of {source.get('title', 'program')}"[:MAX_RESOURCE_TITLE_LEN],
                "description": source.get("description", ""),
                "team_id": source.get("team_id", ""),
                "items": [dict(entry) for entry in source.get("items") or []],
            }
            prog = self._new_program(fields, by)
            self.data["programs"].append(prog)
            self._save()
            return self._program_view(prog, scope)

    def delete_program(self, program_id: str, scope: set | None) -> None:
        """Remove the bundle only; its files stay in Drills & Plans."""
        with self.lock:
            prog = self._program_unlocked(program_id, scope)
            self.data["programs"] = [p for p in self.data["programs"] if p is not prog]
            self._save()

    def share_program(self, program_id: str, payload: object, scope: set | None, by: str) -> dict:
        """Share every file in the program with the team or chosen players and
        send one message, or stop sharing it."""
        if not isinstance(payload, dict):
            raise ValueError("Send who to share with in the request body")
        audience = payload.get("audience")
        if audience not in ("team", "players", "none"):
            raise ValueError("Choose the team, some players, or stop sharing")
        notify = payload.get("notify", True)
        if not isinstance(notify, bool):
            raise ValueError("Notify must be true or false")
        note = parse_optional_notes(payload.get("message"))[:MAX_MESSAGE_LEN - 300]
        with self.lock:
            prog = self._program_unlocked(program_id, scope)
            files = [r for r, _ in self._program_resources_unlocked(prog)]
            if audience == "none":
                still_shared = {
                    entry.get("resource_id")
                    for other in self.data["programs"]
                    if other is not prog and other.get("shared") in ("team", "players")
                    for entry in other.get("items") or []
                }
                for item in files:
                    if item.get("id") not in still_shared:
                        item["shared"] = "none"
                        item["shared_player_ids"] = []
                        item["shared_at"] = ""
                prog["shared"] = "none"
                prog["shared_player_ids"] = []
                prog["shared_at"] = ""
                self._save()
                return {**self._program_view(prog, scope), "notified": 0}
            if not files:
                raise ValueError("This program has no files to share")
            eligible = {p.get("id"): p for p in self._resource_players_unlocked(prog, scope)}
            if audience == "players":
                ids = payload.get("player_ids")
                if not isinstance(ids, list) or not ids:
                    raise ValueError("Choose at least one player")
                if any(pid not in eligible for pid in ids):
                    raise ValueError("Choose players on this program's team")
                before = set(prog.get("shared_player_ids") or []) if prog.get("shared") == "players" else set()
                prog["shared"] = "players"
                prog["shared_player_ids"] = sorted(before | set(ids))
                recipients = [pid for pid in eligible if pid in set(ids)]
            else:
                prog["shared"] = "team"
                prog["shared_player_ids"] = []
                recipients = list(eligible)
            now = utc_now()
            prog["shared_at"] = now
            for item in files:
                if audience == "team" and item.get("team_id") == prog.get("team_id"):
                    item["shared"] = "team"
                    item["shared_player_ids"] = []
                elif item.get("shared") != "team":
                    before = set(item.get("shared_player_ids") or []) if item.get("shared") == "players" else set()
                    item["shared"] = "players"
                    item["shared_player_ids"] = sorted(before | set(recipients))
                item["shared_at"] = now
            notified = 0
            if notify and recipients:
                count = f"{len(files)} file" + ("" if len(files) == 1 else "s")
                body = f'{by} shared the program "{prog.get("title")}" ({count}). Open it on the Drills & Plans page.'
                if note:
                    body += f"\n\n{note}"
                team = next((t for t in self.data["teams"] if t.get("id") == prog.get("team_id")), None)
                if audience == "team":
                    name = team.get("name", "Team") if team else "All teams"
                else:
                    name = eligible[recipients[0]].get("name", "") if len(recipients) == 1 else f"{len(recipients)} players"
                self.data["messages"].append(
                    {
                        "id": new_id("msg"),
                        "body": body[:MAX_MESSAGE_LEN],
                        "audience": "players",
                        "recipient_id": None,
                        "recipient_ids": recipients,
                        "recipient_name": name,
                        "program_id": prog.get("id"),
                        "created_at": now,
                        "reads": [],
                    }
                )
                if len(self.data["messages"]) > MAX_BROADCASTS:
                    self.data["messages"] = self.data["messages"][-MAX_BROADCASTS:]
                notified = len(recipients)
            self._save()
            return {**self._program_view(prog, scope), "notified": notified}

    # -- team store & fundraising ------------------------------------------
    def _team_sports_unlocked(self) -> dict:
        return {t.get("id"): t.get("sport") or DEFAULT_SPORT for t in self.data["teams"]}

    @staticmethod
    def _store_team_ids(entry: dict) -> list[str]:
        """The teams an entry is for. Entries saved before several teams could
        share one only have a single team_id."""
        ids = entry.get("team_ids")
        if isinstance(ids, list):
            return [t for t in ids if isinstance(t, str) and t]
        return [entry["team_id"]] if entry.get("team_id") else []

    def _store_reaches_player(self, entry: dict, player: dict, sports: dict) -> bool:
        """Team entries reach those teams; otherwise every team of the entry's
        sport, or everyone when no sport is set."""
        team_ids = self._store_team_ids(entry)
        if team_ids:
            return player.get("team_id") in team_ids
        sport = entry.get("sport")
        return not sport or sports.get(player.get("team_id")) == sport

    def _store_players_unlocked(self, entry: dict) -> list[dict]:
        sports = self._team_sports_unlocked()
        return [p for p in self.data["players"] if self._store_reaches_player(entry, p, sports)]

    def _store_visible_to_staff(self, entry: dict, scope: set | None) -> bool:
        """Staff see an entry when it's for any of their teams."""
        team_ids = self._store_team_ids(entry)
        if scope is None or not team_ids:
            return True
        return any(t in scope for t in team_ids)

    def _store_entry_unlocked(self, entry_id: str, scope: set | None) -> dict:
        for entry in self.data["store"]:
            if entry.get("id") == entry_id:
                if not self._store_visible_to_staff(entry, scope):
                    break
                team_ids = self._store_team_ids(entry)
                if scope is not None and not team_ids:
                    raise PermissionError("Only a coach or full-access staff can change items for every team")
                if scope is not None and any(t not in scope for t in team_ids):
                    raise PermissionError("This is shared with teams you don't manage; ask the coach or full-access staff to change it")
                return entry
        raise KeyError("Item not found")

    def _store_audience_unlocked(self, payload: dict, scope: set | None, kind: str) -> tuple[list[str], str]:
        wanted = payload.get("team_ids")
        if wanted is None:
            wanted = [payload.get("team_id")] if payload.get("team_id") else []
        if not isinstance(wanted, list) or not all(isinstance(t, str) for t in wanted):
            raise ValueError("Teams must be a list")
        team_ids = list(dict.fromkeys(t.strip() for t in wanted if t.strip()))
        if len(team_ids) > MAX_STORE_TEAMS:
            raise ValueError(f"Choose at most {MAX_STORE_TEAMS} teams")
        if team_ids:
            teams = [self._team_unlocked(t) for t in team_ids]
            if scope is not None and any(t not in scope for t in team_ids):
                raise PermissionError("You can only post for your teams")
            return team_ids, teams[0].get("sport") or DEFAULT_SPORT
        if kind == "fundraiser":
            raise ValueError("Choose at least one team for this fundraiser")
        if scope is not None:
            raise PermissionError("Choose one of your teams")
        sport = " ".join(str(payload.get("sport") or "").split())
        if not sport:
            return [], ""
        for known in SPORTS:
            if sport.casefold() == known.casefold():
                return [], known
        raise ValueError("Choose softball, baseball, or every sport")

    def _store_fields_unlocked(self, payload: object, scope: set | None, kind: str) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the details in the request body")
        team_ids, sport = self._store_audience_unlocked(payload, scope, kind)
        fields = {
            "title": clean_text(payload.get("title"), "Title", MAX_RESOURCE_TITLE_LEN),
            "notes": parse_optional_notes(payload.get("notes"))[:MAX_RESOURCE_NOTES_LEN],
            "team_id": team_ids[0] if team_ids else "",
            "team_ids": team_ids,
            "sport": sport,
        }
        if kind == "item":
            category = str(payload.get("category") or "").strip().casefold()
            if category not in STORE_CATEGORIES:
                raise ValueError("Choose a category")
            fields.update(
                category=category,
                url=parse_resource_url(payload.get("url")),
                price=" ".join(str(payload.get("price") or "").split())[:MAX_STORE_PRICE_LEN],
                deadline=parse_optional_date(payload.get("deadline"), "Order by"),
            )
        else:
            url = str(payload.get("url") or "").strip()
            goal = parse_optional_money(payload.get("goal"), "Goal")
            raised = parse_optional_money(payload.get("raised"), "Raised so far")
            starts = parse_optional_date(payload.get("starts"), "Start date")
            ends = parse_optional_date(payload.get("ends"), "End date")
            if starts and ends and ends < starts:
                raise ValueError("The end date must be on or after the start date")
            fields.update(
                url=parse_resource_url(url) if url else "",
                goal=goal,
                raised=raised or 0,
                starts=starts,
                ends=ends,
            )
        return fields

    def _store_audience_label_unlocked(self, entry: dict) -> str:
        team_ids = self._store_team_ids(entry)
        if team_ids:
            by_id = {t.get("id"): t.get("name", "Team") for t in self.data["teams"]}
            names = [by_id.get(t, "Team") for t in team_ids]
            if len(names) == 1:
                return names[0]
            current = {t.get("id") for t in self.data["teams"] if not t.get("archived")}
            if current and current <= set(team_ids):
                return "Every team"
            return ", ".join(names) if len(names) <= 3 else f"{len(names)} teams"
        return f"{entry['sport']} players" if entry.get("sport") else "Everyone"

    def _store_logo_view(self, entry: dict, view: dict) -> dict:
        view.pop("logo", None)
        logo = entry.get("logo")
        if logo:
            view["has_logo"] = True
            view["logo_version"] = hashlib.sha256(str(logo.get("stored")).encode()).hexdigest()[:12]
            view["logo_site"] = logo.get("site_name", "")
        return view

    def _store_view(self, entry: dict) -> dict:
        view = {k: v for k, v in entry.items() if k not in ("seen_by", "image")}
        players = self._store_players_unlocked(entry)
        reached = {p.get("id") for p in players}
        seen = set(entry.get("seen_by") or [])
        view["audience"] = self._store_audience_label_unlocked(entry)
        view["team_ids"] = self._store_team_ids(entry)
        view["audience_count"] = len(reached)
        view["seen_count"] = len(reached & seen)
        view["audience_players"] = sorted(
            ({"id": p.get("id"), "name": p.get("name", ""), "number": p.get("number", ""), "seen": p.get("id") in seen}
             for p in players),
            key=lambda p: str(p["name"]).casefold(),
        )
        if entry.get("id") in self._logo_pending:
            view["logo_pending"] = True
        view.update(self._store_image_view(entry))
        if entry.get("image"):
            view["image_name"] = entry["image"].get("name", "")
        return self._store_logo_view(entry, view)

    STORE_STAFF_ONLY = (
        "seen_by", "created_by", "notified_at", "notified_count", "status", "notify_at",
        "notify_note", "notify_on_post", "reminders", "reminder_note", "image",
    )

    def _store_player_view(self, entry: dict, player_id: str) -> dict:
        view = {k: v for k, v in entry.items() if k not in self.STORE_STAFF_ONLY}
        view["audience"] = self._store_audience_label_unlocked(entry)
        view["seen"] = player_id in (entry.get("seen_by") or [])
        view.update(self._store_image_view(entry))
        return self._store_logo_view(entry, view)

    # -- club branding -----------------------------------------------------

    @property
    def brand_dir(self) -> Path:
        return self.path.parent / "store_files" / "branding"

    # ----- Support -----
    def support_player_name(self, player_id: str) -> str:
        with self.lock:
            player = next((p for p in self.data["players"] if p.get("id") == player_id), None)
        return str(player.get("name") or "") if player else ""

    def _support_checks(self) -> list[dict]:
        """Health checks for Site Admin → Support. Each has a status of
        ok, warn, bad or off (not set up) and an optional `at` time."""
        checks = []

        def add(check_id: str, label: str, status: str, detail: str, at: str = "", at_label: str = "") -> None:
            checks.append({
                "id": check_id, "label": label, "status": status, "detail": detail,
                "at": at, "at_label": at_label if at else "",
            })

        try:
            size = self.path.stat().st_size
            saved = datetime.fromtimestamp(self.path.stat().st_mtime, timezone.utc).replace(microsecond=0).isoformat()
        except OSError:
            size, saved = 0, ""
        writable = os.access(self.path.parent, os.W_OK) and (not self.path.exists() or os.access(self.path, os.W_OK))
        add("data", "Data file", "ok" if writable else "bad",
            human_size(size) if writable else f"{human_size(size)}, can't be saved", saved, "Last saved")

        backups = self._backup_files()
        newest = ""
        if backups:
            try:
                newest = datetime.fromtimestamp(backups[0].stat().st_mtime, timezone.utc).replace(microsecond=0).isoformat()
            except OSError:
                pass
        add("backups", "Backups", "ok" if backups else "warn",
            f"{len(backups)} kept" if backups else "No backups yet. One is made each time something is saved.", newest, "Newest")

        with self.lock:
            backup = dict(self._backup_settings_unlocked())
        last = backup.get("last") if isinstance(backup.get("last"), dict) else None
        frequency = (backup.get("schedule") or {}).get("frequency", "off")
        if last and not last.get("ok") and last.get("kind") != "restore":
            add("site_backup", "Full backups", "bad", f"The last backup failed: {last.get('error', '')}", last.get("at", ""), "Failed")
        elif last and last.get("failed"):
            add("site_backup", "Full backups", "warn", f"The last backup didn't reach {last['error']}", last.get("at", ""), "Last backup")
        elif not backup.get("history"):
            add("site_backup", "Full backups", "off", "None yet. Set them up in Site Admin → Backups.")
        else:
            made = next((h for h in backup["history"] if h.get("ok") and h.get("kind") != "restore"), {})
            where = ", ".join(t["label"] for t in self._backup_targets()) or "nowhere yet"
            detail = f"{BACKUP_FREQUENCY_LABELS.get(frequency, 'Not scheduled')} to {where}"
            add("site_backup", "Full backups", "ok" if frequency != "off" else "warn", detail, made.get("at", ""), "Last backup")

        files_dir = self.path.parent / "store_files"
        files_ok = os.access(files_dir if files_dir.exists() else self.path.parent, os.W_OK)
        add("files", "Saved files", "ok" if files_ok else "bad",
            "Photos, logos and uploads can be saved" if files_ok else "The uploads folder can't be written")

        try:
            free = shutil.disk_usage(self.path.parent).free
            status = "bad" if free < 500 * 1024**2 else "warn" if free < 2 * 1024**3 else "ok"
            add("disk", "Disk space", status, f"{human_size(free)} free")
        except OSError:
            add("disk", "Disk space", "warn", "Couldn't read the free space")

        errors = self.support.recent("errors")
        for channel, label, ready in (
            ("email", "Email sending", self.notifier.email_ready),
            ("text", "Text messages", self.notifier.text_ready),
        ):
            area = "Email" if channel == "email" else "Text"
            last_ok = self.support.last(f"{channel}_sent")
            last_bad = next((e for e in errors if e.get("area") == area), None)
            if not ready:
                add(channel, label, "off", "Not set up. Add it in Site Admin → Email & texting.")
            elif last_bad and last_bad["at"] > last_ok:
                add(channel, label, "warn", f"The last send failed: {last_bad['message']}", last_bad["at"], "Failed")
            else:
                add(channel, label, "ok", "Set up" if last_ok else "Set up, nothing sent yet", last_ok, "Last sent")

        with self.lock:
            active = {t.get("id") for t in self.data["teams"] if not t.get("archived")}
            linked = [f for f in self._calendars_unlocked() if f.get("enabled", True) and f.get("team_id") in active]
            canva = self._canva_view_unlocked()
        if not linked:
            add("gamechanger", "GameChanger schedules", "off", "No calendars linked. Add them in Site Admin → Calendar sync.")
        else:
            failing = [f for f in linked if f.get("sync_error")]
            synced = max((f.get("synced_at") or "" for f in linked), default="")
            if failing:
                add("gamechanger", "GameChanger schedules", "warn",
                    f"{len(failing)} of {len(linked)} calendars failed: {failing[0]['sync_error']}", synced, "Last synced")
            else:
                add("gamechanger", "GameChanger schedules", "ok",
                    f"{len(linked)} calendar{'s' if len(linked) != 1 else ''} syncing", synced, "Last synced")
        add("canva", "Canva", "ok" if canva["connected"] else "off",
            f"Connected{' as ' + canva['account'] if canva['account'] else ''}" if canva["connected"] else "Not connected",
            canva["connected_at"] if canva["connected"] else "", "Since")

        version = app_version_info()
        if version["source"] == "launcher":
            add("updates", "Updates", "ok", f"Checked each time {APP_NAME} starts", version["updated_at"], "Last update")
        elif version["source"] == "git":
            add("updates", "Updates", "ok", f"Pulled from GitHub each time {APP_NAME} starts", version["updated_at"], "Last update")
        else:
            add("updates", "Updates", "warn", f"Start {APP_NAME} with Start idev to get updates automatically")
        return checks

    def support_overview(self) -> dict:
        week_errors = self.support.recent("errors", days=7)
        backups = self._backup_files()
        last_backup = ""
        if backups:
            try:
                last_backup = datetime.fromtimestamp(backups[0].stat().st_mtime, timezone.utc).replace(microsecond=0).isoformat()
            except OSError:
                pass
        errors = self.support.recent("errors", limit=SUPPORT_RECENT_ERRORS)
        for entry in errors:
            entry.pop("detail", None)
        return {
            "app": {**app_version_info(), "started_at": APP_STARTED_AT, "python": platform.python_version()},
            "errors_7d": len(week_errors),
            "last_backup": last_backup,
            "checks": self._support_checks(),
            "errors": errors,
            "activity": self.support.recent("activity", limit=SUPPORT_RECENT_ACTIVITY),
        }

    def support_bundle(self) -> dict:
        """Everything a developer needs to troubleshoot this install, and
        nothing about the players: no names, notes, ratings, photos or
        contact details, and no passwords or keys."""
        brand = self.branding()
        with self.lock:
            counts = {key: len(self.data.get(key) or []) for key in (
                "teams", "players", "staff", "events", "messages", "resources", "programs", "contacts",
            )}
            ai_providers = [pid for pid in AI_PROVIDERS if AI_PROVIDERS[pid]["kind"] != "chat" and self._ai_ready_unlocked(pid)]
        notifier = self.notifier
        errors = [
            {**e, "message": redact_contact_details(e.get("message")), "detail": redact_contact_details(e.get("detail"))}
            for e in self.support.recent("errors", days=SUPPORT_BUNDLE_DAYS)
        ]
        activity = []
        for e in self.support.recent("activity", days=SUPPORT_BUNDLE_DAYS):
            role = e.get("role", "")
            who = e.get("who", "") if role in ("coach", "staff") else role.title() or "Someone"
            activity.append({"at": e["at"], "who": redact_contact_details(who), "role": role, "action": e.get("action", "")})
        return {
            "generated_at": utc_now(),
            "app": {**app_version_info(), "started_at": APP_STARTED_AT, "python": platform.python_version(),
                    "platform": platform.platform(terse=True)},
            "checks": [{**c, "detail": redact_contact_details(c["detail"])} for c in self._support_checks()],
            "settings": {
                "branding": {k: brand[k] for k in ("club_name", "primary", "secondary", "accent", "mode")}
                | {"logo": bool(brand["logo_version"]), "logo_light": bool(brand["logo_light_version"]), "icon": bool(brand["icon_version"])},
                "email": {"set_up": notifier.email_ready, "host": getattr(notifier, "smtp_host", ""),
                          "port": getattr(notifier, "smtp_port", 0)},
                "text": {"set_up": notifier.text_ready},
                "ai_providers": ai_providers,
            },
            "counts": counts,
            "errors": errors,
            "activity": activity,
        }

    # ----- Site Admin: Backups -----
    def _backup_settings_unlocked(self) -> dict:
        settings = self.data.get("backup")
        if not isinstance(settings, dict):
            settings = self.data["backup"] = {}
        return settings

    def _backup_locations(self) -> dict:
        """Folder per kind of location; None when that cloud app isn't on this computer."""
        found = self.cloud_finder()
        cloud = {key: (Path(found[key]) / BACKUP_FOLDER_NAME if found.get(key) else None) for key in ("onedrive", "google")}
        return {"local": self.path.parent.parent / BACKUP_FOLDER_NAME, **cloud, "_roots": found}

    def _backup_location_records_unlocked(self) -> list[dict]:
        """The places backups go. Settings from before there could be more
        than one keep their single destination."""
        settings = self._backup_settings_unlocked()
        records = settings.get("locations")
        if not isinstance(records, list):
            kind = settings.get("destination") or "local"
            if kind not in site_backup.DESTINATIONS:
                kind = "local"
            folder = str(settings.get("folder") or "").strip()
            record = {"id": new_id("bkloc"), "kind": kind, "added_at": utc_now()}
            if kind == "folder":
                if folder:
                    record["folder"] = folder
                else:
                    record = {**record, "kind": "local"}
            records = settings["locations"] = [record]
            settings.pop("destination", None)
            settings.pop("folder", None)
        return [r for r in records if isinstance(r, dict) and r.get("kind") in site_backup.DESTINATIONS]

    def _backup_targets(self, records: list[dict] | None = None, locations: dict | None = None) -> list[dict]:
        if records is None:
            with self.lock:
                records = json.loads(json.dumps(self._backup_location_records_unlocked()))
        locations = locations or self._backup_locations()
        targets = []
        for record in records:
            kind = record["kind"]
            if kind == "folder":
                folder = str(record.get("folder") or "")
                path = Path(folder) if folder else None
                label = folder or "Another folder"
                problem = "" if path and path.is_dir() else "This folder can't be reached. Is the drive plugged in?"
            else:
                path = locations.get(kind)
                label = BACKUP_LOCATION_NAMES[kind]
                problem = "" if path else f"The {label} app isn't set up on this computer."
            targets.append({"id": record.get("id", ""), "kind": kind, "label": label, "path": path, "problem": problem})
        return targets

    def _backup_skip_folders(self) -> set[Path]:
        return {t["path"] for t in self._backup_targets() if t["path"]}

    def backup_view(self) -> dict:
        with self.lock:
            records = json.loads(json.dumps(self._backup_location_records_unlocked()))
            settings = json.loads(json.dumps(self._backup_settings_unlocked()))
        locations = self._backup_locations()
        targets = self._backup_targets(records, locations)
        files = []
        for target in targets:
            for path in site_backup.list_backups(target["path"])[:50]:
                try:
                    stat = path.stat()
                except OSError:
                    continue
                files.append({
                    "name": path.name,
                    "location": target["id"],
                    "location_label": target["label"],
                    "location_kind": target["kind"],
                    "size": stat.st_size,
                    "size_label": human_size(stat.st_size),
                    "at": datetime.fromtimestamp(stat.st_mtime, timezone.utc).replace(microsecond=0).isoformat(),
                    "protected": path.suffix == site_backup.ENCRYPTED_SUFFIX,
                })
        files.sort(key=lambda f: (f["at"], f["name"]), reverse=True)
        data_dir = self.path.parent.resolve()
        synced_by = ""
        for key in ("onedrive", "google"):
            root = locations["_roots"].get(key)
            if root and Path(root).resolve() in (data_dir, *data_dir.parents):
                synced_by = BACKUP_LOCATION_NAMES[key]
        schedule = settings.get("schedule") if isinstance(settings.get("schedule"), dict) else {}
        encrypt = settings.get("encrypt") if isinstance(settings.get("encrypt"), dict) else {}
        added = {t["kind"] for t in targets}
        return {
            "locations": [
                {"id": t["id"], "kind": t["kind"], "label": t["label"], "path": str(t["path"]) if t["path"] else "",
                 "problem": t["problem"], "backups": sum(1 for f in files if f["location"] == t["id"])}
                for t in targets
            ],
            "choices": {
                key: {"label": BACKUP_LOCATION_NAMES[key], "path": str(locations[key]) if locations[key] else "",
                      "found": bool(locations[key]), "added": key in added}
                for key in ("local", "onedrive", "google")
            },
            "max_locations": MAX_BACKUP_LOCATIONS,
            "schedule": {
                "frequency": schedule.get("frequency") or "off",
                "time": schedule.get("time") or "02:00",
                "weekday": int(schedule.get("weekday", 6)),
                "day": int(schedule.get("day", 1)),
            },
            "keep": int(settings.get("keep", 10)),
            "protected": bool(encrypt.get("key")),
            "password_set_at": encrypt.get("set_at", ""),
            "next_run": settings.get("next_run") or "",
            "last": settings.get("last") if isinstance(settings.get("last"), dict) else None,
            "history": list(settings.get("history") or [])[:BACKUP_HISTORY],
            "files": files[:100],
            "data_folder": str(self.path.parent),
            "data_synced_by": synced_by,
            "running": self.backup_lock.locked(),
        }

    def add_backup_location(self, payload: object) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the backup location in the request body")
        kind = str(payload.get("kind") or "")
        if kind not in site_backup.DESTINATIONS:
            raise ValueError("Choose a place for backups")
        locations = self._backup_locations()
        record = {"id": new_id("bkloc"), "kind": kind, "added_at": utc_now()}
        if kind == "folder":
            folder = str(payload.get("folder") or "").strip()[:500]
            if not folder or not Path(folder).is_absolute():
                raise ValueError(f"Enter the full path of a folder, e.g. E:\\{APP_NAME} backups or /Volumes/USB/{APP_NAME} backups")
            if Path(folder).resolve() == self.path.parent.resolve():
                raise ValueError(f"Choose a folder other than the {APP_NAME} data folder itself")
            try:
                Path(folder).mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                raise ValueError(f"{APP_NAME} can't use that folder: {exc.strerror or exc}") from exc
            record["folder"] = folder
            path = Path(folder).resolve()
        else:
            if not locations[kind]:
                label = BACKUP_LOCATION_NAMES[kind]
                raise ValueError(f"{label} isn't set up on this computer. Install the {label} app and sign in, then try again.")
            path = locations[kind].resolve()
        with self.lock:
            records = self._backup_location_records_unlocked()
            if len(records) >= MAX_BACKUP_LOCATIONS:
                raise ValueError(f"Backups can go to at most {MAX_BACKUP_LOCATIONS} places")
            for target in self._backup_targets(json.loads(json.dumps(records)), locations):
                if target["kind"] == kind and kind != "folder" or (target["path"] and target["path"].resolve() == path):
                    raise ValueError(f"Backups already go to {target['label']}")
            self._backup_settings_unlocked()["locations"] = [*records, record]
            self._save()
        return self.backup_view()

    def remove_backup_location(self, location_id: str) -> dict:
        """Stop backing up to a place. Backups already there stay put."""
        with self.lock:
            records = self._backup_location_records_unlocked()
            if not any(r.get("id") == location_id for r in records):
                raise KeyError("backup location not found")
            if len(records) == 1:
                raise ValueError("Backups need somewhere to go. Add another location before removing this one.")
            self._backup_settings_unlocked()["locations"] = [r for r in records if r.get("id") != location_id]
            self._save()
        return self.backup_view()

    def update_backup_settings(self, payload: object) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the backup settings in the request body")
        frequency = str(payload.get("frequency") or "off")
        if frequency not in site_backup.FREQUENCIES:
            raise ValueError("Choose how often to back up")
        at = str(payload.get("time") or "02:00")
        if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", at):
            raise ValueError("Enter the time as hours and minutes, e.g. 02:00")
        try:
            weekday = int(payload.get("weekday", 6))
            day = int(payload.get("day", 1))
            keep = int(payload.get("keep", 10))
        except (TypeError, ValueError) as exc:
            raise ValueError("Check the schedule and how many backups to keep") from exc
        if not 0 <= weekday <= 6 or not 1 <= day <= 28:
            raise ValueError("Choose a day of the week, or a day of the month from 1 to 28")
        if keep not in site_backup.KEEP_CHOICES:
            raise ValueError("Choose how many backups to keep")
        protect = bool(payload.get("protect"))
        password = str(payload.get("password") or "")
        key_record = None
        if protect and password:
            if len(password) < site_backup.MIN_PASSWORD:
                raise ValueError(f"Use a backup password of at least {site_backup.MIN_PASSWORD} characters")
            if len(password) > 200:
                raise ValueError("That backup password is too long")
            key_record = {**site_backup.new_key_record(password), "set_at": utc_now()}
        schedule = {"frequency": frequency, "time": at, "weekday": weekday, "day": day}
        upcoming = site_backup.next_run(schedule, datetime.now())
        with self.lock:
            settings = self._backup_settings_unlocked()
            self._backup_location_records_unlocked()
            if protect and not key_record and not settings.get("encrypt"):
                raise ValueError("Enter a password to protect the backups")
            settings.update({"schedule": schedule, "keep": keep})
            if key_record:
                settings["encrypt"] = key_record
            elif not protect:
                settings.pop("encrypt", None)
            settings["next_run"] = upcoming.astimezone().isoformat() if upcoming else ""
            self._save()
        return self.backup_view()

    def _build_site_archive(self, settings: dict, skip: set[Path]) -> tuple[Path, dict]:
        """The finished backup file (encrypted when a password is set), built
        in the data folder. The caller deletes it."""
        with self.lock:
            snapshot = json.loads(json.dumps(self.data))
            counts = {key: len(self.data.get(key) or []) for key in (
                "teams", "players", "staff", "contacts", "events", "messages", "resources", "programs", "store", "social",
            )}
            club = self._branding_name_unlocked()
        # The saved key would let anyone holding this file open the others.
        snapshot.get("backup", {}).pop("encrypt", None)
        manifest = {"app": "idev", "club": club, "created_at": utc_now(),
                    "version": app_version_info().get("version", ""), "commit": app_version_info().get("commit", ""),
                    "counts": counts}
        token = secrets.token_hex(6)
        work_zip = self.path.parent / f".backup-{token}.zip.tmp"
        out = self.path.parent / f".backup-{token}.out.tmp"
        try:
            info = site_backup.build_archive(json.dumps(snapshot, indent=2), self.path.parent, work_zip, manifest, skip)
            encrypt = settings.get("encrypt")
            if encrypt:
                site_backup.encrypt_file(work_zip, out, encrypt)
            else:
                work_zip.replace(out)
        except BaseException:
            out.unlink(missing_ok=True)
            raise
        finally:
            work_zip.unlink(missing_ok=True)
        return out, {**info, "counts": counts}

    @staticmethod
    def _place_archive(built: Path, folder: Path, name: str) -> Path:
        """Copy under a .part name first so a cloud folder never syncs a half-written file."""
        part = folder / f"{name}.part"
        try:
            shutil.copyfile(built, part)
            final = folder / name
            part.replace(final)
            return final
        finally:
            part.unlink(missing_ok=True)

    def _write_site_archive(self, folder: Path, settings: dict, name: str) -> tuple[Path, dict]:
        built, info = self._build_site_archive(settings, {folder, *self._backup_skip_folders()})
        try:
            return self._place_archive(built, folder, name), info
        finally:
            built.unlink(missing_ok=True)

    def _record_backup(self, entry: dict, scheduled: bool = False) -> None:
        with self.lock:
            settings = self._backup_settings_unlocked()
            settings["last"] = entry
            settings["history"] = [entry, *list(settings.get("history") or [])][:BACKUP_HISTORY]
            if scheduled:
                upcoming = site_backup.next_run(settings.get("schedule") or {}, datetime.now())
                if upcoming and (not entry.get("ok") or entry.get("failed")):
                    upcoming = min(upcoming, datetime.now() + BACKUP_RETRY)
                settings["next_run"] = upcoming.astimezone().isoformat() if upcoming else ""
            self._save()

    def run_backup(self, kind: str = "manual", by: str = "") -> dict:
        """Back up the whole site to every backup location now. It counts as
        made when at least one copy was saved; the others are listed as failed."""
        if not self.backup_lock.acquire(blocking=False):
            raise ValueError("A backup or restore is already running. Try again in a minute.")
        try:
            with self.lock:
                settings = json.loads(json.dumps(self._backup_settings_unlocked()))
                records = json.loads(json.dumps(self._backup_location_records_unlocked()))
            targets = self._backup_targets(records)
            entry = {"at": utc_now(), "kind": kind, "by": by, "where": ", ".join(t["label"] for t in targets),
                     "protected": bool(settings.get("encrypt"))}
            copies, failed = [], []
            built = None
            try:
                if not targets:
                    raise ValueError("Add a place for backups first")
                built, info = self._build_site_archive(settings, {t["path"] for t in targets if t["path"]})
                when = datetime.now()
                for target in targets:
                    try:
                        if target["path"] is None:
                            raise ValueError(target["problem"])
                        target["path"].mkdir(parents=True, exist_ok=True)
                        name = site_backup.backup_filename(when, bool(settings.get("encrypt")), target["path"])
                        path = self._place_archive(built, target["path"], name)
                        site_backup.prune(target["path"], int(settings.get("keep", 10)))
                        copies.append({"location": target["id"], "label": target["label"], "name": path.name})
                    except (OSError, ValueError) as exc:
                        message = str(getattr(exc, "strerror", None) or exc)[:300]
                        failed.append({"location": target["id"], "label": target["label"], "error": message})
                        self.support.error("Backups", f"Backup to {target['label']} failed: {message}")
                size = built.stat().st_size
                entry.update({"size": size, "size_label": human_size(size), "files": info["files"]})
                if copies:
                    entry.update({"ok": True, "name": copies[0]["name"], "copies": copies, "where": ", ".join(c["label"] for c in copies)})
                    if failed:
                        entry["failed"] = failed
                        entry["error"] = "; ".join(f"{f['label']}: {f['error']}" for f in failed)
                else:
                    entry.update({"ok": False, "failed": failed, "error": "; ".join(f"{f['label']}: {f['error']}" for f in failed)})
            except (OSError, ValueError) as exc:
                message = getattr(exc, "strerror", None) or str(exc)
                entry.update({"ok": False, "error": str(message)[:300]})
                self.support.error("Backups", f"Backup failed: {message}")
            finally:
                if built:
                    built.unlink(missing_ok=True)
            self._record_backup(entry, scheduled=kind == "scheduled")
            return entry
        finally:
            self.backup_lock.release()

    def run_due_backup(self) -> dict | None:
        with self.lock:
            settings = self._backup_settings_unlocked()
            frequency = (settings.get("schedule") or {}).get("frequency", "off")
            due = settings.get("next_run") or ""
        if frequency == "off" or not due:
            return None
        try:
            if datetime.fromisoformat(due) > datetime.now(timezone.utc):
                return None
        except ValueError:
            pass
        if self.backup_lock.locked():
            return None
        return self.run_backup("scheduled", "Schedule")

    def download_backup(self, by: str = "") -> tuple[Path, str]:
        """A fresh backup in a temporary file for the browser to download.
        The caller deletes the file once it is sent."""
        if not self.backup_lock.acquire(blocking=False):
            raise ValueError("A backup or restore is already running. Try again in a minute.")
        try:
            with self.lock:
                settings = json.loads(json.dumps(self._backup_settings_unlocked()))
            work = self.path.parent / f".download-{secrets.token_hex(6)}.tmp"
            work.mkdir(parents=True)
            name = site_backup.backup_filename(datetime.now(), bool(settings.get("encrypt")), work)
            path, info = self._write_site_archive(work, settings, name)
            self._record_backup({"at": utc_now(), "kind": "download", "by": by, "where": "Downloaded", "ok": True,
                                 "protected": bool(settings.get("encrypt")), "name": name,
                                 "size": path.stat().st_size, "size_label": human_size(path.stat().st_size), "files": info["files"]})
            return path, name
        finally:
            self.backup_lock.release()

    def backup_file(self, name: str, location_id: str = "") -> Path:
        """A backup in one of the backup locations, by file name."""
        if not site_backup.BACKUP_NAME_RE.fullmatch(name or ""):
            raise KeyError("backup not found")
        for target in self._backup_targets():
            if location_id and target["id"] != location_id:
                continue
            path = target["path"] / name if target["path"] else None
            if path and path.is_file():
                return path
        raise KeyError("backup not found")

    def restore_backup(self, source: Path, password: str = "", by: str = "") -> dict:
        """Replace everything with the backup in `source`. The current site is
        saved to data_backups/ first. Backup settings stay as they are now."""
        if not self.backup_lock.acquire(blocking=False):
            raise ValueError("A backup or restore is already running. Try again in a minute.")
        work = self.path.parent / f".restore-{secrets.token_hex(6)}.tmp"
        try:
            work.mkdir(parents=True)
            archive = source
            if site_backup.is_encrypted(source):
                if not password:
                    raise site_backup.BackupPasswordError("This backup is password protected. Enter its password.")
                archive = work / "backup.zip"
                site_backup.decrypt_file(source, archive, password)
            manifest, raw = site_backup.read_archive(archive)
            restored = self._normalize(raw)
            if restored is None:
                raise ValueError(f"This file isn't an {APP_NAME} backup")
            staged = work / "files"
            files = site_backup.extract_files(archive, staged)

            self.backup_dir.mkdir(parents=True, exist_ok=True)
            safety = site_backup.backup_filename(datetime.now(), False, self.backup_dir).replace("idev-backup-", "before-restore-")
            self._write_site_archive(self.backup_dir, {}, safety)
            for old in sorted(self.backup_dir.glob("before-restore-*.zip"), reverse=True)[BEFORE_RESTORE_KEEP:]:
                old.unlink(missing_ok=True)

            skip = self._backup_skip_folders()
            with self.lock:
                site_backup.swap_in_files(self.path.parent, staged, skip)
                restored["backup"] = self._backup_settings_unlocked()
                self.data = restored
                self._ensure_teams_unlocked()
                self._save()
            self.notifier.configure(self.data["delivery"])
            entry = {"at": utc_now(), "kind": "restore", "by": by, "where": "Restored", "ok": True,
                     "name": source.name if site_backup.BACKUP_NAME_RE.fullmatch(source.name) else "uploaded file",
                     "from": manifest.get("created_at", ""), "files": files}
            self._record_backup(entry)
            return {"restored": True, "made_at": manifest.get("created_at", ""), "club": manifest.get("club", ""),
                    "files": files, "safety_copy": safety, "counts": manifest.get("counts") or {}}
        finally:
            shutil.rmtree(work, ignore_errors=True)
            self.backup_lock.release()

    def restore_uploaded_backup(self, stream, length: int, password: str = "", by: str = "") -> dict:
        upload = self.path.parent / f".upload-{secrets.token_hex(6)}.tmp"
        try:
            remaining = length
            with open(upload, "wb") as handle:
                while remaining > 0:
                    chunk = stream.read(min(remaining, site_backup.CHUNK))
                    if not chunk:
                        raise ValueError("The upload was interrupted; try again")
                    handle.write(chunk)
                    remaining -= len(chunk)
            return self.restore_backup(upload, password, by)
        finally:
            upload.unlink(missing_ok=True)

    def _branding_unlocked(self) -> dict:
        branding = self.data.get("branding")
        if not isinstance(branding, dict):
            branding = self.data["branding"] = {}
        return branding

    def _branding_name_unlocked(self) -> str:
        name = str(self._branding_unlocked().get("club_name") or "").strip()
        return name[:MAX_CLUB_NAME] or BRAND_DEFAULTS["club_name"]

    def branding(self) -> dict:
        """The club's name, colors and mode, with defaults filled in, and
        which logo images are set. Safe to show before sign-in."""
        with self.lock:
            stored = dict(self._branding_unlocked())
        view = dict(BRAND_DEFAULTS)
        name = str(stored.get("club_name") or "").strip()
        if name:
            view["club_name"] = name[:MAX_CLUB_NAME]
        for key in BRAND_COLORS:
            value = str(stored.get(key) or "")
            if re.fullmatch(r"#[0-9a-f]{6}", value):
                view[key] = value
        if stored.get("mode") in BRAND_MODES:
            view["mode"] = stored["mode"]
        for kind in BRAND_IMAGES:
            image = stored.get(kind)
            view[f"{kind}_version"] = image.get("version", "") if isinstance(image, dict) and image.get("stored") else ""
        view["custom"] = any(
            stored.get(key) not in (None, "", BRAND_DEFAULTS.get(key)) for key in (*BRAND_DEFAULTS, *BRAND_IMAGES)
        )
        view["updated_at"] = str(stored.get("updated_at") or "")
        view["updated_by"] = str(stored.get("updated_by") or "")
        return view

    def update_branding(self, payload: dict, by: str = "") -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the branding settings")
        changes: dict = {}
        if "club_name" in payload:
            name = " ".join(str(payload.get("club_name") or "").split())
            if not name:
                raise ValueError("Enter the club name")
            if len(name) > MAX_CLUB_NAME:
                raise ValueError(f"Keep the club name to {MAX_CLUB_NAME} characters")
            changes["club_name"] = name
        for key in BRAND_COLORS:
            if key in payload:
                value = str(payload.get(key) or "").strip().lower()
                if not re.fullmatch(r"#[0-9a-f]{6}", value):
                    raise ValueError(f"The {key} color must look like #1a2b3c")
                changes[key] = value
        if "mode" in payload:
            if payload.get("mode") not in BRAND_MODES:
                raise ValueError("Pick a dark or light background")
            changes["mode"] = payload["mode"]
        with self.lock:
            branding = self._branding_unlocked()
            branding.update(changes)
            branding["updated_at"] = utc_now()
            branding["updated_by"] = str(by)[:80]
            self._save()
        return self.branding()

    def set_brand_image(self, kind: str, data: bytes, by: str = "") -> dict:
        if kind not in BRAND_IMAGES:
            raise KeyError("Unknown logo")
        if not data:
            raise ValueError("The file is empty")
        if len(data) > MAX_BRAND_IMAGE_BYTES:
            raise ValueError(f"Logos can be at most {MAX_BRAND_IMAGE_BYTES // (1024 * 1024)} MB")
        image_type = sniff_image_type(data[:16])
        if image_type not in BRAND_IMAGE_TYPES:
            raise ValueError("Use a PNG, JPEG or WebP image")
        stored = f"{kind}-{uuid.uuid4().hex}{BRAND_IMAGE_TYPES[image_type]}"
        self.brand_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.brand_dir / f"{stored}.part"
        try:
            tmp.write_bytes(data)
            os.replace(tmp, self.brand_dir / stored)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        with self.lock:
            branding = self._branding_unlocked()
            old = branding.get(kind)
            branding[kind] = {"stored": stored, "type": image_type, "size": len(data), "version": uuid.uuid4().hex[:12]}
            branding["updated_at"] = utc_now()
            branding["updated_by"] = str(by)[:80]
            self._save()
        self._remove_brand_file(old)
        return self.branding()

    def remove_brand_image(self, kind: str, by: str = "") -> dict:
        if kind not in BRAND_IMAGES:
            raise KeyError("Unknown logo")
        with self.lock:
            branding = self._branding_unlocked()
            old = branding.pop(kind, None)
            if old:
                branding["updated_at"] = utc_now()
                branding["updated_by"] = str(by)[:80]
                self._save()
        self._remove_brand_file(old)
        return self.branding()

    def reset_branding(self, by: str = "") -> dict:
        with self.lock:
            old = self._branding_unlocked()
            self.data["branding"] = {"updated_at": utc_now(), "updated_by": str(by)[:80]}
            self._save()
        for kind in BRAND_IMAGES:
            self._remove_brand_file(old.get(kind))
        return self.branding()

    def _remove_brand_file(self, image: object) -> None:
        if isinstance(image, dict) and image.get("stored"):
            (self.brand_dir / Path(str(image["stored"])).name).unlink(missing_ok=True)

    def brand_image(self, kind: str) -> tuple[Path, str, str]:
        """The uploaded logo or icon file, its type and version."""
        if kind not in BRAND_IMAGES:
            raise KeyError("Unknown logo")
        with self.lock:
            image = self._branding_unlocked().get(kind)
            image = dict(image) if isinstance(image, dict) else {}
        if not image.get("stored"):
            raise KeyError("No logo uploaded")
        path = self.brand_dir / Path(str(image["stored"])).name
        if not path.is_file():
            raise KeyError("The logo file is missing")
        return path, str(image.get("type") or ""), str(image.get("version") or path.stem)

    # -- fundraiser logos --------------------------------------------------
    @property
    def logo_dir(self) -> Path:
        return self.path.parent / "store_files" / "logos"

    def _remove_logo_file(self, logo: dict | None) -> None:
        if logo and logo.get("stored"):
            (self.logo_dir / Path(str(logo["stored"])).name).unlink(missing_ok=True)

    def _mark_logo_pending_unlocked(self, entry: dict) -> tuple[str, str, str]:
        token = secrets.token_hex(8)
        self._logo_pending[entry["id"]] = token
        return entry["id"], entry["url"], token

    def _run_logo_lookup(self, job: tuple[str, str, str] | None) -> None:
        if not job:
            return
        if self.logo_async:
            threading.Thread(target=self._lookup_logo, args=job, daemon=True).start()
        else:
            self._lookup_logo(*job)

    def _lookup_logo(self, entry_id: str, url: str, token: str) -> None:
        """Fetch and save a fundraiser's logo. Any failure just leaves none."""
        stored = ""
        try:
            found = self.logo_fetcher(url)
            data = found.get("data") if found else None
            kind = logo_image_type(data) if isinstance(data, bytes) and len(data) <= MAX_LOGO_BYTES else ""
            if kind:
                self.logo_dir.mkdir(parents=True, exist_ok=True)
                stored = f"{secrets.token_hex(16)}{LOGO_TYPES[kind]}"
                (self.logo_dir / stored).write_bytes(data)
        except Exception:
            stored = ""
        old = None
        with self.lock:
            if self._logo_pending.get(entry_id) == token:
                del self._logo_pending[entry_id]
            entry = next((e for e in self.data["store"] if e.get("id") == entry_id), None)
            if stored and entry and entry.get("url") == url:
                old = entry.get("logo")
                entry["logo"] = {
                    "stored": stored,
                    "type": kind,
                    "source": str(found.get("source") or "")[:2000],
                    "site_name": " ".join(str(found.get("site_name") or "").split())[:80],
                    "fetched_at": utc_now(),
                }
                stored = ""
                self._save()
        if stored:
            (self.logo_dir / stored).unlink(missing_ok=True)
        self._remove_logo_file(old)

    def refresh_store_logo(self, entry_id: str, scope: set | None) -> dict:
        with self.lock:
            entry = self._store_entry_unlocked(entry_id, scope)
            if entry.get("kind") != "fundraiser" or not entry.get("url"):
                raise ValueError("Add a link to the fundraiser first")
            job = self._mark_logo_pending_unlocked(entry)
            view = self._store_view(entry)
        self._run_logo_lookup(job)
        return view

    def store_logo(self, entry_id: str, session: dict | None) -> tuple[Path, str]:
        """The saved logo file, if this viewer may see the entry."""
        scope = self.team_scope(session)
        with self.lock:
            entry = next((e for e in self.data["store"] if e.get("id") == entry_id), None)
            if not entry:
                raise KeyError("Item not found")
            if session and session.get("role") == "player":
                player = next((p for p in self.data["players"] if p.get("id") == session.get("player_id")), None)
                if (not player or entry.get("status") == "draft"
                        or not self._store_reaches_player(entry, player, self._team_sports_unlocked())):
                    raise KeyError("Item not found")
            elif not self._store_visible_to_staff(entry, scope):
                raise KeyError("Item not found")
            logo = dict(entry.get("logo") or {})
        if logo.get("type") not in LOGO_TYPES or not logo.get("stored"):
            raise KeyError("No logo")
        path = self.logo_dir / Path(str(logo["stored"])).name
        if not path.is_file():
            raise KeyError("No logo")
        return path, logo["type"]


    def _store_image_view(self, entry: dict) -> dict:
        image = entry.get("image") or {}
        return {"has_image": bool(image.get("stored")), "image_version": image.get("version", "")}

    @property
    def store_image_dir(self) -> Path:
        return self.path.parent / "store_files"

    def _remove_store_image(self, image: dict | None) -> None:
        stored = (image or {}).get("stored")
        if stored:
            (self.store_image_dir / Path(stored).name).unlink(missing_ok=True)

    def set_store_image(self, entry_id: str, file_name: object, data: bytes, scope: set | None) -> dict:
        """Attach (or replace) the photo on a store item or fundraiser."""
        name = Path(str(file_name or "")).name.strip()
        if Path(name).suffix.lower() not in STORE_IMAGE_EXTS:
            raise ValueError("Use a JPEG, PNG, WebP or GIF photo")
        if not data:
            raise ValueError("The file is empty")
        if len(data) > MAX_STORE_IMAGE_BYTES:
            raise ValueError(f"Photos can be at most {MAX_STORE_IMAGE_BYTES // (1024 * 1024)} MB")
        kind = sniff_image_type(data[:16])
        if not kind:
            raise ValueError("That file isn't a JPEG, PNG, WebP or GIF image")
        with self.lock:
            entry = self._store_entry_unlocked(entry_id, scope)
            self.store_image_dir.mkdir(parents=True, exist_ok=True)
            stored = f"{uuid.uuid4().hex}{STORE_IMAGE_TYPES[kind]}"
            tmp = self.store_image_dir / f"{stored}.part"
            try:
                tmp.write_bytes(data)
                os.replace(tmp, self.store_image_dir / stored)
            except BaseException:
                tmp.unlink(missing_ok=True)
                raise
            old = entry.get("image")
            entry["image"] = {
                "stored": stored,
                "name": name[:200],
                "type": kind,
                "size": len(data),
                "version": uuid.uuid4().hex[:12],
            }
            entry["updated_at"] = utc_now()
            self._save()
            view = self._store_view(entry)
        self._remove_store_image(old)
        return view

    def remove_store_image(self, entry_id: str, scope: set | None) -> dict:
        with self.lock:
            entry = self._store_entry_unlocked(entry_id, scope)
            old = entry.pop("image", None)
            if old:
                entry["updated_at"] = utc_now()
                self._save()
            view = self._store_view(entry)
        self._remove_store_image(old)
        return view

    def store_image(self, entry_id: str, session: dict | None) -> tuple[Path, dict]:
        """The photo file for a store entry, if this viewer may see the entry."""
        scope = self.team_scope(session)
        with self.lock:
            entry = next((e for e in self.data["store"] if e.get("id") == entry_id), None)
            if not entry:
                raise KeyError("Item not found")
            if session and session.get("role") == "player":
                player = next((p for p in self.data["players"] if p.get("id") == session.get("player_id")), None)
                if (
                    not player
                    or entry.get("status") == "draft"
                    or not self._store_reaches_player(entry, player, self._team_sports_unlocked())
                ):
                    raise KeyError("Item not found")
            elif not self._store_visible_to_staff(entry, scope):
                raise KeyError("Item not found")
            image = dict(entry.get("image") or {})
        if not image.get("stored"):
            raise KeyError("This item has no photo")
        path = self.store_image_dir / Path(image["stored"]).name
        if not path.is_file():
            raise KeyError("The photo is missing from the store folder")
        return path, image

    def list_store(self, session: dict | None) -> list[dict]:
        scope = self.team_scope(session)
        with self.lock:
            if session and session.get("role") == "player":
                pid = session.get("player_id", "")
                player = next((p for p in self.data["players"] if p.get("id") == pid), None)
                if not player:
                    return []
                sports = self._team_sports_unlocked()
                items = [
                    self._store_player_view(e, pid)
                    for e in self.data["store"]
                    if e.get("status") != "draft" and self._store_reaches_player(e, player, sports)
                ]
            else:
                items = [self._store_view(e) for e in self.data["store"] if self._store_visible_to_staff(e, scope)]
        items.sort(key=lambda e: e.get("created_at", ""), reverse=True)
        return items

    def _notify_store_unlocked(self, entry: dict, note: str, by: str, only: list[dict] | None = None) -> int:
        """Message everyone the entry reaches, or just the players in ``only``
        (for someone who joined after the first notice)."""
        reached = only if only is not None else self._store_players_unlocked(entry)
        recipients = [p.get("id") for p in reached]
        if not recipients:
            return 0
        title = entry.get("title", "")
        if entry.get("kind") == "fundraiser":
            body = f'{by} posted a fundraiser for {self._store_audience_label_unlocked(entry)}: "{title}"'
            if entry.get("goal"):
                body += f" (goal ${entry['goal']:,.0f})"
            if entry.get("ends"):
                body += f", running until {short_day(entry['ends'])}"
        else:
            body = f'{by} added to the Team store: "{title}"'
            if entry.get("price"):
                body += f" ({entry['price']})"
            if entry.get("deadline"):
                body += f". Order by {short_day(entry['deadline'])}"
        body += ". Open it on the Fundraising page." if entry.get("kind") == "fundraiser" else ". Open it on the Team store page."
        if note:
            body += f"\n\n{note}"
        self.data["messages"].append(
            {
                "id": new_id("msg"),
                "body": body[:MAX_MESSAGE_LEN],
                "audience": "players",
                "recipient_id": None,
                "recipient_ids": recipients,
                "recipient_name": ", ".join(p.get("name", "") for p in reached)
                if only is not None
                else self._store_audience_label_unlocked(entry),
                "store_id": entry.get("id"),
                "created_at": utc_now(),
                "reads": [],
            }
        )
        if len(self.data["messages"]) > MAX_BROADCASTS:
            self.data["messages"] = self.data["messages"][-MAX_BROADCASTS:]
        if only is None:
            entry["notified_at"] = utc_now()
            entry["notified_count"] = len(recipients)
        return len(recipients)

    def _store_note(self, payload: dict) -> str:
        return parse_optional_notes(payload.get("message"))[: MAX_MESSAGE_LEN - 400]

    def _store_notify_flag(self, payload: dict, default: bool) -> bool:
        notify = payload.get("notify", default)
        if not isinstance(notify, bool):
            raise ValueError("Notify must be true or false")
        return notify

    def _store_status(self, payload: dict, current: str) -> str:
        status = payload.get("status", current)
        if status not in ("draft", "posted"):
            raise ValueError("Status must be draft or posted")
        return status

    def _store_schedule_unlocked(self, entry: dict, payload: dict) -> None:
        """Apply the optional notify-later time and reminder times."""
        now = datetime.now(timezone.utc)
        if "notify_at" in payload:
            raw = payload.get("notify_at")
            entry["notify_at"] = parse_future_time(raw, "Notify later", now) if raw else ""
        if "notify_note" in payload:
            entry["notify_note"] = parse_optional_notes(payload.get("notify_note"))[: MAX_MESSAGE_LEN - 400]
        if "reminders" in payload:
            raw = payload.get("reminders")
            if not isinstance(raw, list):
                raise ValueError("Send reminders as a list of times")
            times = sorted({parse_future_time(t, "Each reminder", now) for t in raw})
            sent = [r for r in entry.get("reminders") or [] if r.get("sent_at")]
            if len(times) > MAX_STORE_REMINDERS:
                raise ValueError(f"Set at most {MAX_STORE_REMINDERS} reminders")
            entry["reminders"] = sent + [{"id": new_id("rem"), "at": t, "sent_at": ""} for t in times]
        if "reminder_note" in payload:
            entry["reminder_note"] = parse_optional_notes(payload.get("reminder_note"))[:300]

    def _post_store_unlocked(self, entry: dict, notify: bool, note: str, by: str) -> int:
        """Make a draft visible to players, notifying them if asked."""
        entry["status"] = "posted"
        entry["posted_at"] = utc_now()
        entry.pop("notify_on_post", None)
        return self._notify_store_unlocked(entry, note, by) if notify else 0

    def add_store_entry(self, payload: object, scope: set | None, by: str) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the details in the request body")
        kind = payload.get("kind")
        if kind not in STORE_KINDS:
            raise ValueError("Choose a store item or a fundraiser")
        notify = self._store_notify_flag(payload, False)
        status = self._store_status(payload, "posted")
        with self.lock:
            if len(self.data["store"]) >= MAX_STORE_ENTRIES:
                raise ValueError(f"You can keep at most {MAX_STORE_ENTRIES} store items and fundraisers")
            fields = self._store_fields_unlocked(payload, scope, kind)
            now = utc_now()
            entry = {"id": new_id("shop"), "kind": kind, **fields, "status": "draft", "created_at": now,
                     "updated_at": now, "created_by": by, "seen_by": []}
            self._store_schedule_unlocked(entry, payload)
            notified = 0
            if status == "posted":
                notified = self._post_store_unlocked(entry, notify, self._store_note(payload), by)
            elif notify:
                entry["notify_on_post"] = True
            self.data["store"].append(entry)
            job = self._mark_logo_pending_unlocked(entry) if kind == "fundraiser" and entry.get("url") else None
            self._save()
            result = {**self._store_view(entry), "notified": notified}
        self._run_logo_lookup(job)
        return result

    def update_store_entry(self, entry_id: str, payload: object, scope: set | None, by: str = "Coach") -> dict:
        payload = payload if isinstance(payload, dict) else {}
        with self.lock:
            entry = self._store_entry_unlocked(entry_id, scope)
            fields = self._store_fields_unlocked(payload, scope, entry.get("kind"))
            was = entry.get("status", "posted")
            status = self._store_status(payload, was)
            notify = self._store_notify_flag(payload, False)
            staged = dict(entry)
            self._store_schedule_unlocked(staged, payload)
            url_changed = fields.get("url", "") != entry.get("url", "")
            old_logo = staged.pop("logo", None) if url_changed else None
            entry.clear()
            entry.update(staged)
            entry.update(fields)
            job = None
            if url_changed:
                self._logo_pending.pop(entry_id, None)
                if entry.get("kind") == "fundraiser" and entry.get("url"):
                    job = self._mark_logo_pending_unlocked(entry)
            entry["updated_at"] = utc_now()
            notified = 0
            if status == "posted" and was == "draft":
                notified = self._post_store_unlocked(entry, notify, self._store_note(payload), by)
            elif status == "posted" and notify:
                notified = self._notify_store_unlocked(entry, self._store_note(payload), by)
            elif status == "draft":
                entry["status"] = "draft"
                if "notify" in payload:
                    entry["notify_on_post"] = notify
            self._save()
            result = {**self._store_view(entry), "notified": notified}
        self._remove_logo_file(old_logo)
        self._run_logo_lookup(job)
        return result

    def publish_store_entry(self, entry_id: str, payload: object, scope: set | None, by: str) -> dict:
        payload = payload if isinstance(payload, dict) else {}
        with self.lock:
            entry = self._store_entry_unlocked(entry_id, scope)
            if entry.get("status") != "draft":
                raise ValueError("This is already posted")
            notify = self._store_notify_flag(payload, bool(entry.get("notify_on_post")))
            notified = self._post_store_unlocked(entry, notify, self._store_note(payload), by)
            self._save()
            return {**self._store_view(entry), "notified": notified}

    def cancel_store_notice(self, entry_id: str, scope: set | None) -> dict:
        with self.lock:
            entry = self._store_entry_unlocked(entry_id, scope)
            entry["notify_at"] = ""
            entry["notify_note"] = ""
            self._save()
            return self._store_view(entry)

    def _store_reminder_text(self, entry: dict) -> str:
        title = entry.get("title", "")
        if entry.get("kind") == "fundraiser":
            text = f'Reminder: the "{title}" fundraiser'
            text += f" ends {short_day(entry['ends'])}" if entry.get("ends") else " is running now"
            if entry.get("goal"):
                text += f". ${entry.get('raised') or 0:,.0f} raised of ${entry['goal']:,.0f} so far"
        else:
            text = f'Reminder: order "{title}"'
            text += f" by {short_day(entry['deadline'])}" if entry.get("deadline") else " from the Team store"
        text += ". It's on the Fundraising page." if entry.get("kind") == "fundraiser" else ". It's on the Team store page."
        if entry.get("reminder_note"):
            text += f" {entry['reminder_note']}"
        return text[:MAX_ALARM_LEN]

    def _store_finished(self, entry: dict, today: str) -> bool:
        end = entry.get("ends") if entry.get("kind") == "fundraiser" else entry.get("deadline")
        return bool(end) and end < today

    # -- social posts & newsletters ----------------------------------------
    @property
    def social_image_dir(self) -> Path:
        return self.path.parent / "social_files"

    def _social_visible(self, post: dict, scope: set | None) -> bool:
        return scope is None or not post.get("team_id") or post.get("team_id") in scope

    def _social_post_unlocked(self, post_id: str, scope: set | None) -> dict:
        post = next((p for p in self.data["social"] if p.get("id") == post_id), None)
        if not post or not self._social_visible(post, scope):
            raise KeyError("Post not found")
        return post

    def _social_view(self, post: dict) -> dict:
        view = {k: v for k, v in post.items() if k != "image"}
        image = post.get("image") or {}
        view["has_image"] = bool(image.get("stored"))
        view["image_version"] = image.get("version", "")
        view["image_name"] = image.get("name", "")
        view["audience_label"] = self._social_audience_label_unlocked(post)
        view["audience_count"] = len(self._social_players_unlocked(post, None)) if post.get("target") in ("everyone", "players") else 0
        return view

    def _social_audience_label_unlocked(self, post: dict) -> str:
        target = post.get("target")
        if target == "public":
            return "Public only"
        if target == "staff":
            return "All staff"
        team = next((t for t in self.data["teams"] if t.get("id") == post.get("team_id")), None)
        group = f"{team.get('name', 'Team')} players and families" if team else "All players and families"
        return group + (" + staff" if target == "everyone" else "")

    def _social_players_unlocked(self, post: dict, scope: set | None) -> list[dict]:
        team_id = post.get("team_id")
        return [
            p for p in self.data["players"]
            if (not team_id or p.get("team_id") == team_id) and (scope is None or p.get("team_id") in scope)
        ]

    def _social_fields_unlocked(self, payload: dict, scope: set | None, current: dict | None = None) -> dict:
        current = current or {}
        kind = payload.get("kind", current.get("kind", "post"))
        if kind not in SOCIAL_KINDS:
            raise ValueError("Choose a post or a newsletter")
        title = clean_text(payload.get("title", current.get("title")), "Title", MAX_SOCIAL_TITLE)
        body = clean_text(payload.get("body", current.get("body")), "Message", MAX_SOCIAL_BODY)
        link_raw = payload.get("link", current.get("link", ""))
        link = parse_resource_url(link_raw) if str(link_raw or "").strip() else ""
        tags = " ".join(str(payload.get("hashtags", current.get("hashtags", "")) or "").split())[:MAX_SOCIAL_TAGS]
        channels = payload.get("channels", current.get("channels", ["app"]))
        if not isinstance(channels, list):
            raise ValueError("Choose where to share it")
        channels = [c for c in SOCIAL_CHANNELS if c in channels]
        if not channels:
            raise ValueError("Choose at least one place to share it")
        target = payload.get("target", current.get("target", "everyone"))
        if target not in SOCIAL_TARGETS:
            raise ValueError("Choose who gets it")
        if "app" not in channels:
            target = "public"
        elif target == "public":
            raise ValueError("Choose who gets it in the app")
        team_id = payload.get("team_id", current.get("team_id")) or None
        if team_id and not any(t.get("id") == team_id for t in self.data["teams"]):
            raise ValueError("Choose a valid team")
        if target in ("staff", "public"):
            team_id = None
        if scope is not None and target in ("everyone", "players") and team_id not in scope:
            raise PermissionError("You can only send to your own teams")
        wanted = payload.get("accounts", current.get("accounts", []))
        if not isinstance(wanted, list):
            raise ValueError("Choose which accounts to post from")
        accounts = []
        for account_id in wanted:
            account = self._social_account_unlocked(account_id, scope)
            if account.get("platform") in channels and account_id not in accounts:
                accounts.append(account_id)
        return {
            "kind": kind, "title": title, "body": body, "link": link, "hashtags": tags,
            "channels": channels, "target": target, "team_id": team_id, "accounts": accounts,
        }

    def _social_account_visible(self, account: dict, scope: set | None) -> bool:
        return scope is None or not account.get("team_id") or account.get("team_id") in scope

    def _social_account_unlocked(self, account_id: object, scope: set | None) -> dict:
        account = next((a for a in self.data["social_accounts"] if a.get("id") == account_id), None)
        if not account or not self._social_account_visible(account, scope):
            raise KeyError("Account not found")
        return account

    def _social_account_view(self, account: dict) -> dict:
        view = {k: account.get(k, "") for k in ("id", "platform", "name", "handle", "url", "team_id", "created_at", "last_post_at", "last_error")}
        fields = SOCIAL_DIRECT_FIELDS.get(account.get("platform"), ())
        creds = account.get("creds") or {}
        view["can_connect"] = bool(fields)
        view["connected"] = bool(fields) and all(creds.get(f) for f in fields)
        view["connected_as"] = creds.get("page_id") or creds.get("author") or ""
        team = next((t for t in self.data["teams"] if t.get("id") == account.get("team_id")), None)
        view["team_name"] = team.get("name", "") if team else ""
        return view

    def list_social_accounts(self, scope: set | None) -> list[dict]:
        with self.lock:
            views = [self._social_account_view(a) for a in self.data["social_accounts"] if self._social_account_visible(a, scope)]
        views.sort(key=lambda a: (SOCIAL_ACCOUNT_PLATFORMS.index(a["platform"]), a["name"].casefold()))
        return views

    def _social_account_fields_unlocked(self, payload: object, scope: set | None, current: dict | None = None) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Send the account details in the request body")
        current = current or {}
        platform = payload.get("platform", current.get("platform"))
        if platform not in SOCIAL_ACCOUNT_PLATFORMS:
            raise ValueError("Choose Facebook, Instagram, TikTok, X or LinkedIn")
        name = clean_text(payload.get("name", current.get("name")), "Account name", MAX_NAME_LEN)
        handle = " ".join(str(payload.get("handle", current.get("handle", "")) or "").split())[:MAX_NAME_LEN]
        url_raw = str(payload.get("url", current.get("url", "")) or "").strip()
        url = parse_resource_url(url_raw) if url_raw else ""
        team_id = payload.get("team_id", current.get("team_id")) or ""
        if team_id and not any(t.get("id") == team_id for t in self.data["teams"]):
            raise ValueError("Choose a valid team")
        if scope is not None and team_id not in scope:
            raise PermissionError("Choose one of your teams")
        fields = SOCIAL_DIRECT_FIELDS.get(platform, ())
        creds = {} if payload.get("disconnect") or platform != current.get("platform") else dict(current.get("creds") or {})
        sent = payload.get("creds") if isinstance(payload.get("creds"), dict) else {}
        for field in fields:
            value = str(sent.get(field) or "").strip()
            if len(value) > MAX_SOCIAL_SECRET_LEN:
                raise ValueError("That key is too long")
            if value:
                creds[field] = value
        creds = {f: creds[f] for f in fields if creds.get(f)}
        if creds and len(creds) != len(fields):
            raise ValueError("Fill in every connection field, or leave them all blank to share by hand")
        if creds.get("author") and not creds["author"].startswith("urn:li:"):
            raise ValueError("The LinkedIn author looks like urn:li:organization:12345 or urn:li:person:abc123")
        if creds.get("page_id") and not re.fullmatch(r"[0-9A-Za-z._-]{1,100}", creds["page_id"]):
            raise ValueError("Enter the Facebook Page ID (numbers from the Page's About section)")
        return {"platform": platform, "name": name, "handle": handle, "url": url, "team_id": team_id, "creds": creds}

    def add_social_account(self, payload: object, scope: set | None) -> dict:
        with self.lock:
            if len(self.data["social_accounts"]) >= MAX_SOCIAL_ACCOUNTS:
                raise ValueError(f"You can save at most {MAX_SOCIAL_ACCOUNTS} accounts")
            account = {"id": new_id("acct"), **self._social_account_fields_unlocked(payload, scope),
                       "created_at": utc_now(), "last_post_at": "", "last_error": ""}
            self.data["social_accounts"].append(account)
            self._save()
            return self._social_account_view(account)

    def update_social_account(self, account_id: str, payload: object, scope: set | None) -> dict:
        with self.lock:
            account = self._social_account_unlocked(account_id, scope)
            account.update(self._social_account_fields_unlocked(payload, scope, account))
            if not account["creds"]:
                account["last_error"] = ""
            self._save()
            return self._social_account_view(account)

    def delete_social_account(self, account_id: str, scope: set | None) -> None:
        with self.lock:
            self._social_account_unlocked(account_id, scope)
            self.data["social_accounts"] = [a for a in self.data["social_accounts"] if a.get("id") != account_id]
            for post in self.data["social"]:
                if account_id in (post.get("accounts") or []):
                    post["accounts"] = [a for a in post["accounts"] if a != account_id]
            self._save()

    def publish_social_post(self, post_id: str, account_id: object, scope: set | None, by: str) -> dict:
        """Post straight to a connected Facebook Page, X or LinkedIn account."""
        with self.lock:
            post = self._social_post_unlocked(post_id, scope)
            account = self._social_account_unlocked(account_id, scope)
            platform = account.get("platform")
            label = SOCIAL_PLATFORM_LABELS.get(platform, platform)
            if platform not in post.get("channels", []):
                raise ValueError(f"Tick {label} on the post first")
            if not self._social_account_view(account)["connected"]:
                raise ValueError(f"Connect {account.get('name')} first, or share it by hand")
            snapshot = {k: post.get(k, "") for k in ("title", "body", "link", "hashtags")}
            creds = dict(account["creds"])
            image_meta = dict(post.get("image") or {})
        image = None
        if platform == "facebook" and image_meta.get("stored"):
            path = self.social_image_dir / Path(image_meta["stored"]).name
            if path.is_file():
                image = (path.read_bytes(), image_meta.get("name") or path.name, image_meta.get("type") or "image/jpeg")
        try:
            url = self.social_publisher.publish(platform, creds, snapshot, image)
        except ValueError as exc:
            with self.lock:
                for acc in self.data["social_accounts"]:
                    if acc.get("id") == account_id:
                        acc["last_error"] = str(exc)[:200]
                self._save()
            raise ValueError(f"{label} didn't take the post: {exc}") from exc
        now = utc_now()
        with self.lock:
            post = self._social_post_unlocked(post_id, scope)
            post.setdefault("shares", {})[platform] = now
            post.setdefault("account_shares", {})[account_id] = {"at": now, "url": url, "mode": "direct", "by": by}
            for acc in self.data["social_accounts"]:
                if acc.get("id") == account_id:
                    acc["last_post_at"] = now
                    acc["last_error"] = ""
            if post.get("status") == "draft" and post.get("target") == "public":
                post["status"] = "sent"
                post["sent_at"] = now
            self._save()
            return self._social_view(post)

    def list_social(self, scope: set | None) -> list[dict]:
        with self.lock:
            posts = [self._social_view(p) for p in self.data["social"] if self._social_visible(p, scope)]
        posts.sort(key=lambda p: p.get("sent_at") or p.get("created_at", ""), reverse=True)
        return posts

    def add_social_post(self, payload: object, scope: set | None, by: str) -> dict:
        payload = payload if isinstance(payload, dict) else {}
        with self.lock:
            if len(self.data["social"]) >= MAX_SOCIAL_POSTS:
                raise ValueError("Delete some old posts before adding more")
            post = {
                "id": new_id("post"),
                **self._social_fields_unlocked(payload, scope),
                "status": "draft",
                "created_by": by,
                "created_at": utc_now(),
                "updated_at": utc_now(),
                "shares": {},
            }
            self.data["social"].append(post)
            if payload.get("send"):
                self._send_social_unlocked(post, scope)
            self._save()
            return self._social_view(post)

    def update_social_post(self, post_id: str, payload: object, scope: set | None) -> dict:
        payload = payload if isinstance(payload, dict) else {}
        with self.lock:
            post = self._social_post_unlocked(post_id, scope)
            post.update(self._social_fields_unlocked(payload, scope, post))
            post["updated_at"] = utc_now()
            if payload.get("send"):
                self._send_social_unlocked(post, scope)
            self._save()
            return self._social_view(post)

    def delete_social_post(self, post_id: str, scope: set | None) -> None:
        with self.lock:
            post = self._social_post_unlocked(post_id, scope)
            self.data["social"] = [p for p in self.data["social"] if p.get("id") != post_id]
            self._save()
        self._remove_social_image(post.get("image"))

    def _social_message_text(self, post: dict) -> str:
        text = f"{post.get('title', '')}\n\n{post.get('body', '')}"
        if post.get("link"):
            text += f"\n\n{post['link']}"
        if len(text) > MAX_MESSAGE_LEN:
            text = text[: MAX_MESSAGE_LEN - 1].rstrip() + "…"
        return text

    def _send_social_unlocked(self, post: dict, scope: set | None) -> int:
        if "app" not in post.get("channels", []):
            raise ValueError("Turn on In the app to send it to players, families or staff")
        target = post.get("target")
        text = self._social_message_text(post)
        sent = 0
        now = utc_now()
        if target in ("everyone", "players"):
            ids = [p.get("id") for p in self._social_players_unlocked(post, scope)]
            if ids:
                self.data["messages"].append({
                    "id": new_id("msg"), "body": text, "audience": "players", "recipient_id": None,
                    "recipient_ids": ids, "recipient_name": self._social_audience_label_unlocked(post).replace(" + staff", ""),
                    "social_id": post["id"], "created_at": now, "reads": [],
                })
                sent += len(ids)
        if target in ("everyone", "staff"):
            self.data["messages"].append({
                "id": new_id("msg"), "body": text, "audience": "staff", "recipient_id": None,
                "recipient_name": "All staff", "social_id": post["id"], "created_at": now, "reads": [],
            })
            sent += len(self.data["staff"])
        if not sent:
            raise ValueError("Nobody to send it to yet")
        if len(self.data["messages"]) > MAX_BROADCASTS:
            self.data["messages"] = self.data["messages"][-MAX_BROADCASTS:]
        post["status"] = "sent"
        post["sent_at"] = now
        post["sent_count"] = sent
        return sent

    def send_social_post(self, post_id: str, scope: set | None) -> dict:
        with self.lock:
            post = self._social_post_unlocked(post_id, scope)
            self._send_social_unlocked(post, scope)
            self._save()
            return self._social_view(post)

    def mark_social_shared(self, post_id: str, payload: object, scope: set | None, by: str = "") -> dict:
        payload = payload if isinstance(payload, dict) else {}
        channel = payload.get("channel")
        if channel not in SOCIAL_CHANNELS or channel == "app":
            raise ValueError("Choose a social site")
        with self.lock:
            post = self._social_post_unlocked(post_id, scope)
            account_id = payload.get("account_id")
            if account_id:
                account = self._social_account_unlocked(account_id, scope)
                if account.get("platform") != channel:
                    raise ValueError("That account is for a different site")
                post.setdefault("account_shares", {})[account_id] = {"at": utc_now(), "url": "", "mode": "manual", "by": by}
            post.setdefault("shares", {})[channel] = utc_now()
            if post.get("status") == "draft" and post.get("target") == "public":
                post["status"] = "sent"
                post["sent_at"] = utc_now()
            self._save()
            return self._social_view(post)

    def _remove_social_image(self, image: dict | None) -> None:
        stored = (image or {}).get("stored")
        if stored:
            (self.social_image_dir / Path(stored).name).unlink(missing_ok=True)

    def set_social_image(self, post_id: str, file_name: object, data: bytes, scope: set | None) -> dict:
        name = Path(str(file_name or "")).name.strip()
        if Path(name).suffix.lower() not in STORE_IMAGE_EXTS:
            raise ValueError("Use a JPEG, PNG, WebP or GIF image")
        if not data:
            raise ValueError("The file is empty")
        if len(data) > MAX_STORE_IMAGE_BYTES:
            raise ValueError(f"Images can be at most {MAX_STORE_IMAGE_BYTES // (1024 * 1024)} MB")
        kind = sniff_image_type(data[:16])
        if not kind:
            raise ValueError("That file isn't a JPEG, PNG, WebP or GIF image")
        with self.lock:
            post = self._social_post_unlocked(post_id, scope)
            self.social_image_dir.mkdir(parents=True, exist_ok=True)
            stored = f"{uuid.uuid4().hex}{STORE_IMAGE_TYPES[kind]}"
            (self.social_image_dir / stored).write_bytes(data)
            old = post.get("image")
            post["image"] = {"stored": stored, "name": name[:200], "type": kind, "size": len(data), "version": uuid.uuid4().hex[:12]}
            post["updated_at"] = utc_now()
            self._save()
            view = self._social_view(post)
        self._remove_social_image(old)
        return view

    def remove_social_image(self, post_id: str, scope: set | None) -> dict:
        with self.lock:
            post = self._social_post_unlocked(post_id, scope)
            old = post.pop("image", None)
            if old:
                post["updated_at"] = utc_now()
                self._save()
            view = self._social_view(post)
        self._remove_social_image(old)
        return view

    def social_image(self, post_id: str, scope: set | None) -> tuple[Path, dict]:
        with self.lock:
            image = dict(self._social_post_unlocked(post_id, scope).get("image") or {})
        if not image.get("stored"):
            raise KeyError("This post has no image")
        path = self.social_image_dir / Path(image["stored"]).name
        if not path.is_file():
            raise KeyError("The image is missing")
        return path, image

    def deliver_due_store_notices(self, now: datetime | None = None) -> int:
        """Send notify-later notices and reminders whose time has come."""
        now = now or datetime.now(timezone.utc)
        today = now.astimezone().date().isoformat()
        sent = 0
        with self.lock:
            changed = False
            for entry in self.data["store"]:
                when = parse_utc(entry.get("notify_at"))
                if when and when <= now:
                    if entry.get("status") == "draft":
                        entry["status"] = "posted"
                        entry["posted_at"] = utc_now()
                        entry.pop("notify_on_post", None)
                    sent += bool(self._notify_store_unlocked(entry, entry.get("notify_note", ""), entry.get("created_by") or "Coach"))
                    entry["notify_at"] = ""
                    entry["notify_note"] = ""
                    changed = True
                if entry.get("status") == "draft":
                    continue
                for reminder in entry.get("reminders") or []:
                    at = parse_utc(reminder.get("at"))
                    if reminder.get("sent_at") or not at or at > now:
                        continue
                    reminder["sent_at"] = utc_now()
                    changed = True
                    recipients = [p.get("id") for p in self._store_players_unlocked(entry)]
                    if self._store_finished(entry, today) or not recipients:
                        reminder["skipped"] = True
                        continue
                    self.data["alarms"].append(
                        {
                            "id": new_id("alarm"),
                            "text": self._store_reminder_text(entry),
                            "target": "players",
                            "target_ids": recipients,
                            "target_name": self._store_audience_label_unlocked(entry),
                            "store_id": entry.get("id"),
                            "created_at": utc_now(),
                            "reads": [],
                        }
                    )
                    if len(self.data["alarms"]) > MAX_BROADCASTS:
                        self.data["alarms"] = self.data["alarms"][-MAX_BROADCASTS:]
                    sent += 1
            if changed:
                self._save()
        return sent

    # Who saw it, when it was sent and its scheduled notices belong to the original.
    _STORE_COPY_SKIP = (
        "id", "seen_by", "created_at", "updated_at", "created_by", "posted_at", "notified_at", "notified_count",
        "notify_at", "notify_note", "notify_on_post", "reminders", "reminder_note", "image", "logo", "status",
    )

    def _copy_store_file(self, folder: Path, record: dict | None, name: str) -> dict | None:
        stored = (record or {}).get("stored")
        if not stored:
            return None
        source = folder / Path(str(stored)).name
        copy = f"{name}{source.suffix}"
        try:
            shutil.copyfile(source, folder / copy)
        except OSError:
            return None
        return {**record, "stored": copy, "version": uuid.uuid4().hex[:12]}

    def duplicate_store_entry(self, entry_id: str, scope: set | None, by: str) -> dict:
        """A draft copy of a store item or fundraiser, photo and logo included,
        placed right after the original so a near-identical one is quick to make."""
        with self.lock:
            source = self._store_entry_unlocked(entry_id, scope)
            if scope is not None and any(t not in scope for t in self._store_team_ids(source)):
                raise PermissionError("You can only post for your own teams")
            if len(self.data["store"]) >= MAX_STORE_ENTRIES:
                raise ValueError(f"You can keep at most {MAX_STORE_ENTRIES} store items and fundraisers")
            now = utc_now()
            copy = {k: json.loads(json.dumps(v)) for k, v in source.items() if k not in self._STORE_COPY_SKIP}
            copy.update({
                "id": new_id("shop"),
                "title": f"{source.get('title', '')} (copy)"[:MAX_RESOURCE_TITLE_LEN],
                "status": "draft",
                "created_at": now,
                "updated_at": now,
                "created_by": by,
                "seen_by": [],
            })
            if copy.get("kind") == "fundraiser":
                copy["raised"] = 0
            image = self._copy_store_file(self.store_image_dir, source.get("image"), uuid.uuid4().hex)
            if image:
                copy["image"] = image
            logo = self._copy_store_file(self.logo_dir, source.get("logo"), secrets.token_hex(16))
            if logo:
                copy["logo"] = logo
            at = self.data["store"].index(source)
            self.data["store"].insert(at + 1, copy)
            self._save()
            return self._store_view(copy)

    def delete_store_entry(self, entry_id: str, scope: set | None) -> None:
        with self.lock:
            entry = self._store_entry_unlocked(entry_id, scope)
            self.data["store"] = [e for e in self.data["store"] if e.get("id") != entry_id]
            self._logo_pending.pop(entry_id, None)
            self._save()
        self._remove_logo_file(entry.get("logo"))
        self._remove_store_image(entry.get("image"))

    def notify_store_entry(self, entry_id: str, payload: object, scope: set | None, by: str) -> dict:
        payload = payload if isinstance(payload, dict) else {}
        picked = payload.get("player_ids")
        if picked is not None and (
            not isinstance(picked, list) or not picked or not all(isinstance(pid, str) for pid in picked)
        ):
            raise ValueError("Choose a player to notify")
        with self.lock:
            entry = self._store_entry_unlocked(entry_id, scope)
            if picked is not None:
                if payload.get("at"):
                    raise ValueError("Notices to one player are sent right away")
                if entry.get("status") == "draft":
                    raise ValueError("Post it first, then notify the player")
                reached = {p.get("id"): p for p in self._store_players_unlocked(entry)}
                if any(pid not in reached for pid in picked):
                    raise ValueError("That player can't see this item. Check the item's team or sport.")
                only = [reached[pid] for pid in dict.fromkeys(picked)]
                notified = self._notify_store_unlocked(entry, self._store_note(payload), by, only)
                self._save()
                return {**self._store_view(entry), "notified": notified}
            if payload.get("at"):
                entry["notify_at"] = parse_future_time(payload.get("at"), "Notify later", datetime.now(timezone.utc))
                entry["notify_note"] = self._store_note(payload)
                self._save()
                return {**self._store_view(entry), "notified": 0}
            if entry.get("status") == "draft":
                raise ValueError("Post it first, or schedule the notice for later")
            notified = self._notify_store_unlocked(entry, self._store_note(payload), by)
            if not notified:
                raise ValueError("No players can see this yet")
            self._save()
            return {**self._store_view(entry), "notified": notified}

    def mark_store_seen(self, entry_id: str, player_id: str) -> None:
        with self.lock:
            player = next((p for p in self.data["players"] if p.get("id") == player_id), None)
            entry = next((e for e in self.data["store"] if e.get("id") == entry_id), None)
            if (
                not entry
                or not player
                or entry.get("status") == "draft"
                or not self._store_reaches_player(entry, player, self._team_sports_unlocked())
            ):
                raise KeyError("Item not found")
            seen = entry.setdefault("seen_by", [])
            if player_id not in seen:
                seen.append(player_id)
                self._save()

    # -- authentication ----------------------------------------------------
    def ensure_admin_password(self, env_password: str | None = None) -> str | None:
        """Ensure a coach password hash exists.

        If ``env_password`` is provided it always governs. Otherwise a fresh
        install, or one whose one-time password was never replaced, gets a new
        random one-time password, returned so startup can print it; only its
        hash is stored. An install still on the old default ``123`` keeps it
        but must choose a new password at its next sign-in. Returns the
        one-time plaintext when one was created, else None.
        """
        with self.lock:
            auth = self.data.setdefault("auth", {})
            if isinstance(env_password, str) and env_password:
                record = auth.get("admin")
                if not verify_password(env_password, record) or auth.get("admin_setup"):
                    auth["admin"] = hash_password(env_password)
                    auth.pop("admin_setup", None)
                    auth.pop("admin_one_time", None)
                    self._save()
                return None
            record = auth.get("admin")
            if isinstance(record, dict) and not auth.get("admin_one_time"):
                if not auth.get("admin_setup") and verify_password(DEFAULT_ADMIN_PASSWORD, record):
                    auth["admin_setup"] = True
                    self._save()
                return None
            secret = "-".join("".join(secrets.choice(ONE_TIME_ALPHABET) for _ in range(4)) for _ in range(3))
            auth["admin"] = hash_password(secret)
            auth["admin_setup"] = True
            auth["admin_one_time"] = True
            self._save()
            return secret

    def admin_setup_needed(self) -> bool:
        """True until the coach replaces a one-time or old default password."""
        with self.lock:
            return bool(self.data.get("auth", {}).get("admin_setup"))

    def admin_password_weak(self) -> bool:
        return self.admin_setup_needed() or self.verify_admin_password(DEFAULT_ADMIN_PASSWORD)

    def finish_admin_setup(self, password: object) -> None:
        """Replace the one-time or old default coach password with the coach's own."""
        if not isinstance(password, str) or len(password) < MIN_ADMIN_PASSWORD:
            raise ValueError(f"Use at least {MIN_ADMIN_PASSWORD} characters")
        if len(password) > 128:
            raise ValueError("Use 128 characters or fewer")
        if password.strip().casefold() in (DEFAULT_ADMIN_PASSWORD, ADMIN_USERNAME.casefold()):
            raise ValueError("Choose a password that's harder to guess")
        with self.lock:
            auth = self.data.setdefault("auth", {})
            if not auth.get("admin_setup"):
                raise PermissionError("The coach password is already set")
            if verify_password(password, auth.get("admin")):
                raise ValueError("Choose a new password, not the one you signed in with")
            auth["admin"] = hash_password(password)
            auth.pop("admin_setup", None)
            auth.pop("admin_one_time", None)
            self._save()
        self.support.activity("Coach", "coach", "Chose the coach password")

    # -- forgot password -----------------------------------------------------
    def _reset_account_unlocked(self, username: object) -> dict | None:
        """The staff member, player or parent a username signs in as, in the
        same order as sign-in, with where a reset code can be sent."""
        if not isinstance(username, str):
            return None
        wanted = username.strip().casefold()
        if not wanted or wanted == ADMIN_USERNAME.casefold():
            return None
        email_ok, text_ok = self.notifier.email_ready, self.notifier.text_ready

        def targets(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
            out: list[tuple[str, str]] = []
            for email, phone in pairs:
                email = str(email or "").strip()
                if email_ok and EMAIL_RE.match(email) and ("email", email.casefold()) not in [(c, a.casefold()) for c, a in out]:
                    out.append(("email", email))
                number = sms_number(phone)
                if text_ok and number and ("text", number) not in out:
                    out.append(("text", number))
            return out[:6]

        for member in self.data["staff"]:
            name = str(member.get("username", "")).strip().casefold() or str(member.get("name", "")).strip().casefold()
            if name == wanted and member.get("password_hash"):
                return {
                    "kind": "staff", "id": member["id"], "name": member.get("name", ""), "username": username.strip(),
                    "targets": targets([staff_reach(member)]),
                }
        for player in self.data["players"]:
            if str(player.get("username", "")).casefold() == wanted and player.get("password_hash"):
                family = [
                    (c.get("email"), c.get("phone")) for c in self.data["contacts"]
                    if self._contact_kind(c) == "family" and player["id"] in (c.get("player_ids") or [])
                ]
                return {
                    "kind": "player", "id": player["id"], "name": player.get("name", ""),
                    "username": player.get("username", ""), "targets": targets(family),
                }
        known = {p.get("id") for p in self.data["players"]}
        for contact in self.data["contacts"]:
            if str(contact.get("username", "")).casefold() == wanted and contact.get("password_hash"):
                if not any(pid in known for pid in contact.get("player_ids") or []):
                    continue
                return {
                    "kind": "parent", "id": contact["id"], "name": contact.get("name", ""),
                    "username": contact.get("username", ""), "targets": targets([(contact.get("email"), contact.get("phone"))]),
                }
        return None

    def password_reset_available(self) -> bool:
        return self.notifier.email_ready or self.notifier.text_ready

    def request_password_reset(self, username: object) -> None:
        """Send a reset code to the account's email or phone. Says nothing
        about whether the account exists, so the reply is always the same."""
        with self.lock:
            account = self._reset_account_unlocked(username)
            club = self._branding_name_unlocked()
        if not account:
            return
        who, role = account["name"] or account["username"], account["kind"]
        if not account["targets"]:
            self.support.activity(who, role, "Asked to reset a forgotten password, but has no email or phone on file")
            return
        code = self.resets.issue(f"{account['kind']}:{account['id']}")
        if not code:
            return
        first = (account["name"].split() or [account["username"]])[0]
        minutes = RESET_CODE_SECONDS // 60
        ignore = "If you didn't ask for this, ignore this message; the password stays the same."
        if account["kind"] == "player":
            subject = f"{club}: code to reset {first}'s password"
            body = (
                f"Someone asked to reset the password for {account['name']}'s {club} login (username {account['username']}).\n\n"
                f"The code is {code}. It works for {minutes} minutes.\n\n{ignore}"
            )
            text = f"{club}: the code to reset {first}'s password is {code}. It works for {minutes} minutes. Didn't ask? Ignore this."
        else:
            subject = f"{club}: your password reset code"
            body = (
                f"Hi {first},\n\nYour code to reset your {club} password is {code}. It works for {minutes} minutes.\n\n"
                f"Your username is {account['username']}.\n\n{ignore}"
            )
            text = f"{club}: your password reset code is {code}. It works for {minutes} minutes. Didn't ask? Ignore this."
        self.support.activity(who, role, "Asked for a password reset code")

        def work() -> None:
            for channel, address in account["targets"]:
                try:
                    if channel == "email":
                        self.send_branded_email(address, subject, body)
                    else:
                        self.notifier.send_text(address, text)
                    self.support.mark(f"{channel}_sent")
                except Exception as exc:  # one bad address must not stop the rest
                    self.support.error(
                        "Email" if channel == "email" else "Text",
                        f"Couldn't send a password reset code to {address}: {delivery_error_text(exc)}",
                    )

        if self.notify_async:
            threading.Thread(target=work, daemon=True).start()
        else:
            work()

    def reset_password(self, username: object, code: object, password: object) -> dict:
        """Set a new password when `code` is the account's live reset code."""
        secret = parse_login_password(password)
        with self.lock:
            account = self._reset_account_unlocked(username)
        wrong = "That code is wrong or has expired. Ask for a new one."
        if not account or not self.resets.check(f"{account['kind']}:{account['id']}", code):
            raise ResetCodeError(wrong)
        record = hash_password(secret)
        with self.lock:
            pool = {"staff": self.data["staff"], "player": self.data["players"], "parent": self.data["contacts"]}[account["kind"]]
            target = next((r for r in pool if r.get("id") == account["id"]), None)
            if not target or not target.get("password_hash"):
                raise ResetCodeError(wrong)
            target["password_hash"] = record
            target.pop("access_code_hash", None)
            self._save()
        self.support.activity(account["name"] or account["username"], account["kind"], "Reset a forgotten password with a code")
        return {"kind": account["kind"], "id": account["id"], "username": account["username"]}

    def _terms_owner_unlocked(self, session: dict) -> dict | None:
        """The parent contact or player login a family session signed in as."""
        if session.get("parent_contact_id"):
            return next((c for c in self.data["contacts"] if c.get("id") == session["parent_contact_id"]), None)
        return next((p for p in self.data["players"] if p.get("id") == session.get("player_id")), None)

    def terms_needed(self, session: dict | None) -> bool:
        if not session or session.get("role") != "player":
            return False
        with self.lock:
            owner = self._terms_owner_unlocked(session)
            return owner is not None and (owner.get("terms_accepted") or {}).get("version") != TERMS_VERSION

    def accept_terms(self, session: dict) -> None:
        if session.get("role") != "player":
            raise PermissionError("Only family logins agree to the terms here")
        with self.lock:
            owner = self._terms_owner_unlocked(session)
            if owner is None:
                raise KeyError("Account not found")
            owner["terms_accepted"] = {"version": TERMS_VERSION, "at": utc_now()}
            self._save()
            name = owner.get("name", "")
        self.support.activity(name or "Family", "parent" if session.get("parent_contact_id") else "player", "Agreed to the Privacy Policy and Terms")

    def verify_admin_password(self, password: object) -> bool:
        with self.lock:
            record = self.data.get("auth", {}).get("admin")
        return verify_password(password, record)

    def verify_admin_credentials(self, username: object, password: object) -> bool:
        """The coach signs in with the admin username and admin password."""
        if not isinstance(username, str):
            return False
        if username.strip().casefold() != ADMIN_USERNAME.casefold():
            return False
        return self.verify_admin_password(password)

    def find_staff_by_credentials(self, username: object, password: object) -> dict | None:
        """Return a public staff record when username + password match, else None.

        Staff sign in with the username a coach set for them. For legacy members
        created before usernames existed (no stored username), their name still
        works as the username. Matching is case-insensitive; only members with a
        stored password hash can sign in.
        """
        if not isinstance(username, str) or not isinstance(password, str):
            return None
        wanted = username.strip().casefold()
        if not wanted:
            return None
        with self.lock:
            candidates = [dict(m) for m in self.data["staff"]]
        for member in candidates:
            stored = str(member.get("username", "")).strip().casefold()
            # Fall back to the name only when no username has been set.
            identifier = stored or str(member.get("name", "")).strip().casefold()
            if identifier != wanted:
                continue
            record = member.get("password_hash")
            if record and verify_password(password, record):
                return public_staff(member)
        return None

    def _login_username_taken(
        self,
        folded: str,
        *,
        exclude_player: str | None = None,
        exclude_staff: str | None = None,
        exclude_contact: str | None = None,
    ) -> bool:
        """Whether a sign-in username is already used by a player or staff member.

        Usernames share one namespace so login (coach -> staff -> player) stays
        unambiguous. Caller must hold self.lock.
        """
        for player in self.data["players"]:
            if exclude_player is not None and player.get("id") == exclude_player:
                continue
            if str(player.get("username", "")).casefold() == folded:
                return True
        for member in self.data["staff"]:
            if exclude_staff is not None and member.get("id") == exclude_staff:
                continue
            if str(member.get("username", "")).casefold() == folded:
                return True
        for contact in self.data["contacts"]:
            if exclude_contact is not None and contact.get("id") == exclude_contact:
                continue
            if contact.get("password_hash") and str(contact.get("username", "")).casefold() == folded:
                return True
        return False

    def set_contact_login(self, contact_id: str, username: object, password: object) -> dict:
        """Give a family contact their own parent sign-in."""
        clean_username = parse_parent_username(username)
        secret = parse_login_password(password)
        folded = clean_username.casefold()
        if folded == ADMIN_USERNAME.casefold():
            raise ValueError("That username is reserved")
        with self.lock:
            contact = self._contact_unlocked(contact_id)
            if self._contact_kind(contact) != "family":
                raise ValueError("Only family contacts can have a parent login")
            if self._login_username_taken(folded, exclude_contact=contact_id):
                raise ValueError("That username is already taken")
            contact["username"] = clean_username
            contact["password_hash"] = hash_password(secret)
            self._save()
            return self._contact_public(contact)

    def clear_contact_login(self, contact_id: str) -> dict:
        with self.lock:
            contact = self._contact_unlocked(contact_id)
            contact.pop("username", None)
            contact.pop("password_hash", None)
            self._save()
            return self._contact_public(contact)

    def find_parent_by_login(self, username: object, password: object) -> dict | None:
        """The parent contact (id, name, player ids) for a username + password."""
        if not isinstance(username, str) or not isinstance(password, str):
            return None
        wanted = username.strip().casefold()
        if not wanted:
            return None
        with self.lock:
            known = {p.get("id") for p in self.data["players"]}
            for contact in self.data["contacts"]:
                if str(contact.get("username", "")).casefold() != wanted:
                    continue
                record = contact.get("password_hash")
                if record and verify_password(password, record):
                    ids = [pid for pid in contact.get("player_ids") or [] if pid in known]
                    if ids:
                        return {"id": contact["id"], "name": contact.get("name", ""), "player_ids": ids}
        return None

    def parent_players(self, contact_id: str) -> list[dict]:
        """Players a parent login may view; empty once the login is removed."""
        with self.lock:
            contact = next((c for c in self.data["contacts"] if c.get("id") == contact_id), None)
            if not contact or not contact.get("password_hash"):
                return []
            ids = contact.get("player_ids") or []
            return [
                {"id": p["id"], "name": p.get("name", ""), "team_id": p.get("team_id")}
                for p in self.data["players"]
                if p.get("id") in ids
            ]

    def parent_relationship(self, contact_id: str) -> str:
        with self.lock:
            contact = next((c for c in self.data["contacts"] if c.get("id") == contact_id), None)
            return (contact or {}).get("relationship", "")

    def set_player_login(self, player_id: str, username: object, password: object) -> dict:
        """Set a player's sign-in username and password (only a hash is stored)."""
        clean_username = parse_login_username(username)
        secret = parse_login_password(password)
        folded = clean_username.casefold()
        if folded == ADMIN_USERNAME.casefold():
            raise ValueError("That username is reserved")
        with self.lock:
            player = self._player_unlocked(player_id)
            if self._login_username_taken(folded, exclude_player=player_id):
                raise ValueError("That username is already taken")
            player["username"] = clean_username
            player["password_hash"] = hash_password(secret)
            # Drop any stale legacy access code.
            player.pop("access_code_hash", None)
            self._save()
            return public_player(player)

    def clear_player_login(self, player_id: str) -> dict:
        with self.lock:
            player = self._player_unlocked(player_id)
            player.pop("username", None)
            player.pop("password_hash", None)
            player.pop("access_code_hash", None)
            self._save()
            return public_player(player)

    def find_player_by_login(self, username: object, password: object) -> str | None:
        """Return a player id when username + password match, else None."""
        if not isinstance(username, str) or not isinstance(password, str):
            return None
        wanted = username.strip().casefold()
        if not wanted:
            return None
        match = None
        with self.lock:
            for player in self.data["players"]:
                if str(player.get("username", "")).casefold() != wanted:
                    continue
                record = player.get("password_hash")
                if record and verify_password(password, record):
                    match = player.get("id")
        return match


def build_progress(skills: list[dict], ratings: list[dict]) -> list[dict]:
    history_by_skill: dict[str, list[dict]] = {}
    for rating in ratings:
        skill_id = rating.get("skill_id")
        if not isinstance(skill_id, str):
            continue
        history_by_skill.setdefault(skill_id, []).append(
            {"score": rating.get("score"), "created_at": rating.get("created_at")}
        )
    progress = []
    for skill in skills:
        skill_id = skill.get("id")
        history = history_by_skill.get(skill_id, [])
        history.sort(key=lambda item: item.get("created_at") or "")
        current = history[-1]["score"] if history else None
        first = history[0]["score"] if history else None
        delta = None
        if isinstance(current, (int, float)) and isinstance(first, (int, float)):
            delta = round(current - first, 1)
            if float(delta).is_integer():
                delta = int(delta)
        progress.append(
            {
                "skill_id": skill_id,
                "skill_name": skill.get("name"),
                "current": current,
                "first": first,
                "delta": delta,
                "history": history,
            }
        )
    return progress


def _parse_timestamp(value: object) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp


def week_rating_change(
    ratings: list[dict], now: datetime | None = None
) -> tuple[float | None, float | None]:
    """Average rating change over the last 7 days for one player's ratings.

    For each skill, compare its latest score with its score as of 7 days ago
    and average across skills that have both. Returns ``(change, prior_avg)``,
    or ``(None, None)`` when no skill was rated before the cutoff.
    """
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=7)
    latest: dict[str, tuple[datetime, float]] = {}
    prior: dict[str, tuple[datetime, float]] = {}
    for rating in ratings:
        skill_id = rating.get("skill_id")
        score = rating.get("score")
        stamp = _parse_timestamp(rating.get("created_at"))
        if not isinstance(skill_id, str) or stamp is None:
            continue
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            continue
        if skill_id not in latest or stamp >= latest[skill_id][0]:
            latest[skill_id] = (stamp, float(score))
        if stamp <= cutoff and (skill_id not in prior or stamp >= prior[skill_id][0]):
            prior[skill_id] = (stamp, float(score))
    shared = [skill_id for skill_id in prior if skill_id in latest]
    if not shared:
        return None, None
    change = sum(latest[s][1] - prior[s][1] for s in shared) / len(shared)
    prior_avg = sum(prior[s][1] for s in shared) / len(shared)
    return round(change, 1) + 0.0, round(prior_avg, 2)


def parse_report_days(value: object) -> int:
    if value in (None, ""):
        return 30
    try:
        days = int(str(value))
    except ValueError as exc:
        raise ValueError("Choose a report period") from exc
    if days not in REPORT_PERIODS:
        raise ValueError("Choose a report period")
    return days


def _round_score(value: float | None) -> float | None:
    return None if value is None else round(value, 2) + 0.0


def rating_snapshot(ratings: list[dict], cutoff: datetime) -> dict:
    """Each skill's latest score, its score as of ``cutoff``, how many ratings
    came after the cutoff, and when the player was last rated."""
    now_map: dict[str, tuple[datetime, float]] = {}
    then_map: dict[str, tuple[datetime, float]] = {}
    recent = 0
    last = None
    for rating in ratings:
        skill_id = rating.get("skill_id")
        score = rating.get("score")
        stamp = _parse_timestamp(rating.get("created_at"))
        if not isinstance(skill_id, str) or stamp is None:
            continue
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            continue
        if skill_id not in now_map or stamp >= now_map[skill_id][0]:
            now_map[skill_id] = (stamp, float(score))
        if stamp <= cutoff:
            if skill_id not in then_map or stamp >= then_map[skill_id][0]:
                then_map[skill_id] = (stamp, float(score))
        else:
            recent += 1
        if last is None or stamp > last:
            last = stamp
    now = {k: v[1] for k, v in now_map.items()}
    then = {k: v[1] for k, v in then_map.items()}
    shared = [k for k in then if k in now]
    return {
        "now": now,
        "then": then,
        "avg": _round_score(sum(now.values()) / len(now)) if now else None,
        "avg_then": _round_score(sum(then[k] for k in shared) / len(shared)) if shared else None,
        "change": _round_score(sum(now[k] - then[k] for k in shared) / len(shared)) if shared else None,
        "recent": recent,
        "last_rated": last.isoformat() if last else "",
    }


def _fmt_rate(value: object) -> str:
    return "—" if not isinstance(value, (int, float)) else format_rate(value)


def _join_words(items: list[str]) -> str:
    items = [i for i in items if i]
    if len(items) < 3:
        return " and ".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def report_summary(report: dict) -> str:
    """A short, encouraging paragraph about how the player is doing, built
    only from the numbers in the report so preview, print and send match."""
    name = str(report["player"].get("name") or "").split()
    first = name[0] if name else "She"
    span = "this year" if report.get("days") == 365 else f"over the last {report.get('days', 30)} days"
    overall = report["overall"]
    now, change = overall.get("now"), overall.get("change")
    stats = report.get("stats") or {"counts": {}, "rates": {}}
    counts, rates = stats["counts"], stats["rates"]
    att = report["attendance"]
    sentences = []
    if now is None:
        sentences.append(f"{first} hasn't had her skills rated yet, so this update looks at her games and time with the team.")
    elif change is not None and change >= 0.05:
        sentences.append(f"{first} has had a strong stretch {span}, raising her overall rating by {change:.1f} to {now:.1f} out of 5.")
    elif change is not None and change <= -0.05:
        sentences.append(
            f"{first} is rated {now:.1f} out of 5 overall, down {abs(change):.1f} {span}, which is normal while she works on new skills."
        )
    elif change is not None:
        sentences.append(f"{first} is holding steady at {now:.1f} out of 5 overall {span}.")
    else:
        sentences.append(f"{first} is rated {now:.1f} out of 5 overall.")
    improved = sorted((s for s in report["skills"] if s.get("change") and s["change"] >= 0.5), key=lambda s: (-s["change"], s["name"]))
    gain = improved[0]["name"] if improved else ""
    strengths = report["strengths"][:2]
    if strengths and gain and gain not in strengths:
        sentences.append(f"She stands out in {_join_words(strengths)} and made her biggest gain in {gain}.")
    elif strengths:
        sentences.append(f"She stands out in {_join_words(strengths)}.")
    elif gain:
        sentences.append(f"Her biggest gain came in {gain}.")
    if counts.get("pa"):
        parts = []
        for key, one, many in (("h", "hit", "hits"), ("rbi", "RBI", "RBI"), ("sb", "stolen base", "stolen bases")):
            value = counts.get(key) or 0
            if value:
                parts.append(f"{value} {one if value == 1 else many}")
        line = f"At the plate she's hitting {_fmt_rate(rates.get('avg'))}"
        sentences.append(line + (f" with {_join_words(parts)}." if parts else "."))
    records = [m["label"] for m in report["metrics"] if m.get("pr_delta") is not None]
    if records:
        sentences.append(f"She set new personal bests in {_join_words(records)}.")
    if att.get("events"):
        yes, events = att.get("yes", 0), att["events"]
        if yes / events >= 0.9:
            sentences.append(f"She's said yes to {yes} of {events} team events, which shows great commitment.")
        elif yes / events >= 0.6:
            sentences.append(f"She's said yes to {yes} of {events} team events.")
        else:
            sentences.append(f"She's said yes to {yes} of {events} team events, and making more of them will help her keep improving.")
    if report["focus"]:
        sentences.append(f"Next, she's focusing on {_join_words(report['focus'][:2])}.")
    elif now is not None:
        sentences.append("Keep up the great work!")
    return " ".join(sentences)


def ai_report_system(report: dict) -> str:
    sport = str(report["player"].get("sport") or DEFAULT_SPORT).lower()
    return (
        f"You write short progress updates that youth {sport} coaches send to a player's family. "
        "Write one paragraph of 4 to 6 sentences in a positive, warm and encouraging voice. "
        "Celebrate specific progress using the facts given, describe lower ratings as skills she is still developing "
        "(never as failures or weaknesses), and close by encouraging her to keep working hard as a developing player. "
        "Use only the facts provided: don't invent numbers, games, plays or events, and skip anything that isn't listed. "
        "Refer to the player by her first name and she/her. "
        "Plain text only: no headings, lists, emojis, greetings or sign-off."
    )


def ai_report_facts(report: dict) -> str:
    """The report as plain facts for an AI model. Only the player's first name
    is included; her last name is removed from coach notes too."""
    who = report["player"]
    parts = str(who.get("name") or "").split()
    first = parts[0] if parts else "the player"

    def scrub(text: str) -> str:
        for token in parts[1:]:
            text = re.sub(rf"\b{re.escape(token)}\b", "", text, flags=re.IGNORECASE)
        return " ".join(text.split())

    lines = [f"Player: {first}"]
    role = ", ".join(x for x in (who.get("position"), who.get("sport")) if x)
    if role:
        lines[0] += f" ({role})"
    lines.append(f"Period: {'this year' if report.get('days') == 365 else 'the last %d days' % report.get('days', 30)}")
    overall = report["overall"]
    if overall.get("now") is not None:
        line = f"Overall skill rating: {overall['now']:.1f} out of 5"
        if overall.get("change") is not None and overall.get("then") is not None:
            line += f" (was {overall['then']:.1f} at the start of the period, change {overall['change']:+.1f})"
        lines.append(line)
    rated = [s for s in report["skills"] if s.get("now") is not None]
    if rated:
        lines.append("Skill ratings (1 to 5):")
        for s in rated:
            line = f"- {s['name']}: {s['now']:g}"
            if s.get("then") is not None:
                line += f" (was {s['then']:g}, change {s['change']:+g})"
            lines.append(line)
    else:
        lines.append("Skill ratings: not rated yet")
    if report["strengths"]:
        lines.append("Strongest skills: " + ", ".join(report["strengths"]))
    if report["focus"]:
        lines.append("Skills she is developing: " + ", ".join(report["focus"]))
    stats = report.get("stats") or {"counts": {}, "rates": {}}
    c, r = stats["counts"], stats["rates"]
    if c.get("pa"):
        lines.append(
            f"Season hitting: {c.get('pa', 0)} plate appearances, AVG {_fmt_rate(r.get('avg'))}, OBP {_fmt_rate(r.get('obp'))}, "
            f"SLG {_fmt_rate(r.get('slg'))}, {c.get('h', 0)} hits, {c.get('r', 0)} runs, {c.get('rbi', 0)} RBI, {c.get('sb', 0)} stolen bases"
        )
    if c.get("po", 0) + c.get("a", 0) + c.get("e", 0):
        lines.append(f"Season fielding: {c.get('po', 0)} putouts, {c.get('a', 0)} assists, {c.get('e', 0)} errors, fielding % {_fmt_rate(r.get('fpct'))}")
    for m in report["metrics"]:
        line = f"Measurable: {m['label']} {m['value']:g} {m['unit']}"
        if m.get("pr_delta") is not None:
            line += f" (new personal best this period, up {m['pr_delta']:g})"
        lines.append(line)
    att = report["attendance"]
    if att.get("events"):
        lines.append(f"Team events this period: said yes to {att['yes']} of {att['events']}")
    if report["drills"]:
        lines.append("Drills assigned to practice: " + ", ".join(d["name"] for d in report["drills"] if d.get("name")))
    notes = [scrub(n["text"]) for n in report["notes"] if n.get("text")]
    if notes:
        lines.append("Coach notes:")
        lines += [f"- {n}" for n in notes]
    return "\n".join(lines)


def ai_chat_prompt(report: dict) -> str:
    """One self-contained prompt to paste into a free AI chat website."""
    return f"{ai_report_system(report)}\n\nFacts:\n{ai_report_facts(report)}\n\nWrite the paragraph now."


def report_text(report: dict, note: str = "", summary: bool = False) -> str:
    """A plain-text progress report for a family message, email or text."""
    who = report["player"]
    lines = [f"Progress report for {who['name']} ({report['period_label']})"]
    if summary:
        lines.append((report.get("ai_summary") or {}).get("text") or report.get("summary") or report_summary(report))
        if note:
            lines += ["", f"From the coach: {note}"]
        lines += ["", "Open Reports in the team app for the full report."]
        return "\n".join(lines)
    overall = report["overall"]
    if overall["now"] is not None:
        line = f"Overall rating: {overall['now']:.1f} out of 5"
        if overall["change"]:
            line += f" ({'up' if overall['change'] > 0 else 'down'} {abs(overall['change']):.1f})"
        lines.append(line)
    if report["strengths"]:
        lines.append("Strengths: " + ", ".join(report["strengths"]))
    if report["focus"]:
        lines.append("Working on: " + ", ".join(report["focus"]))
    improved = [s for s in report["skills"] if s["change"] and s["change"] > 0]
    if improved:
        improved.sort(key=lambda s: -s["change"])
        lines.append("Most improved: " + ", ".join(f"{s['name']} (+{s['change']:g})" for s in improved[:3]))
    stats = report.get("stats")
    if stats and stats["counts"].get("pa"):
        c, r = stats["counts"], stats["rates"]
        lines.append(
            f"Season stats: AVG {_fmt_rate(r.get('avg'))} · OBP {_fmt_rate(r.get('obp'))} · OPS {_fmt_rate(r.get('ops'))}"
            f" · {c.get('h', 0)} H · {c.get('r', 0)} R · {c.get('rbi', 0)} RBI · {c.get('sb', 0)} SB"
        )
    records = [m for m in report["metrics"] if m.get("pr_delta") is not None]
    if records:
        lines.append("New personal records: " + ", ".join(f"{m['label']} {m['value']:g} {m['unit']}" for m in records))
    att = report["attendance"]
    if att["events"]:
        lines.append(f"Events: said yes to {att['yes']} of {att['events']}")
    if note:
        lines.append("")
        lines.append(f"From the coach: {note}")
    lines.append("")
    lines.append("Open Reports in the team app for the full report.")
    return "\n".join(lines)


def json_body(handler: BaseHTTPRequestHandler) -> dict:
    length_header = handler.headers.get("Content-Length", "0")
    try:
        length = int(length_header)
    except ValueError as exc:
        raise ValueError("Request is too large") from exc
    if length < 0 or length > MAX_BODY_BYTES:
        raise ValueError("Request is too large")
    raw = handler.rfile.read(length) if length else b"{}"
    try:
        payload = json.loads(raw.decode("utf-8") or "{}")
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Send JSON in the request body") from exc
    if not isinstance(payload, dict):
        raise ValueError("Send a JSON object")
    return payload


def send_json(
    handler: BaseHTTPRequestHandler,
    status: int,
    payload: object,
    extra_headers: list[tuple[str, str]] | None = None,
) -> None:
    body = json.dumps(payload).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("X-Content-Type-Options", "nosniff")
    for name, value in extra_headers or []:
        handler.send_header(name, value)
    handler.end_headers()
    handler.wfile.write(body)


def send_bytes(
    handler: BaseHTTPRequestHandler,
    status: int,
    body: bytes,
    content_type: str,
) -> None:
    handler.send_response(status)
    handler.send_header("Content-Type", content_type)
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.send_header("Cache-Control", "no-store")
    if content_type.startswith("text/html"):
        handler.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' blob: data: https://*.canva.com; "
            "frame-src 'self' https://www.youtube-nocookie.com https://player.vimeo.com; "
            "base-uri 'none'; object-src 'none'; frame-ancestors 'none'",
        )
        handler.send_header("Referrer-Policy", "no-referrer")
    handler.end_headers()
    handler.wfile.write(body)


def safe_static_path(url_path: str) -> Path | None:
    relative = unquote(url_path).lstrip("/")
    if relative in {"", "index.html"}:
        candidate = (STATIC_DIR / "index.html").resolve()
    elif relative.startswith("static/"):
        candidate = (STATIC_DIR / relative[len("static/") :]).resolve()
    else:
        return None
    try:
        candidate.relative_to(STATIC_DIR)
    except ValueError:
        return None
    if not candidate.is_file():
        return None
    return candidate


CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".woff2": "font/woff2",
}


class IdevHandler(BaseHTTPRequestHandler):
    store: Store
    session_manager: SessionManager
    rate_limiter: LoginRateLimiter
    tunnel: public_tunnel.Tunnel | None = None

    def log_message(self, format: str, *args: object) -> None:
        message = format % args
        safe = message.replace("\r", " ").replace("\n", " ")
        print(f"{self.address_string()} {safe}", flush=True)

    # -- session helpers ---------------------------------------------------
    def _drain_body(self) -> None:
        """Discard an unread request body so keep-alive stays in sync.

        Rejecting a request (401/403/429) before json_body() runs would leave
        the POST/PUT body in the socket, corrupting the next keep-alive
        request on the connection.
        """
        try:
            length = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            length = 0
        if length <= 0:
            return
        if length > MAX_BODY_BYTES:
            self.close_connection = True
            return
        remaining = length
        while remaining > 0:
            chunk = self.rfile.read(min(remaining, 65536))
            if not chunk:
                break
            remaining -= len(chunk)

    def _reject(self, status: int, error: str) -> None:
        self._drain_body()
        send_json(self, status, {"error": error})

    def _client_key(self) -> str:
        address = self.client_address[0] if self.client_address else "unknown"
        # Everyone arriving through a tunnel (the quick public link, or a
        # permanent one behind IDEV_PUBLIC_URL) connects from this computer;
        # Cloudflare passes on who they really are.
        visitor = str(self.headers.get("CF-Connecting-IP") or "").strip()
        tunneled = bool(PUBLIC_URL_ENV) or (self.tunnel is not None and bool(self.tunnel.public_url()))
        if visitor and address in ("127.0.0.1", "::1") and tunneled:
            try:
                return str(ipaddress.ip_address(visitor))
            except ValueError:
                pass
        return address

    def _cookie_sid(self) -> str | None:
        raw = self.headers.get("Cookie")
        if not raw:
            return None
        try:
            jar = SimpleCookie()
            jar.load(raw)
        except CookieError:
            return None
        morsel = jar.get(SESSION_COOKIE)
        return morsel.value if morsel else None

    def _load_session(self) -> dict | None:
        sid = self._cookie_sid()
        if not sid:
            return None
        return self.session_manager.get(sid, self.headers.get("User-Agent", ""))

    def _session_cookie_header(self, sid: str) -> str:
        parts = [f"{SESSION_COOKIE}={sid}", "Path=/", "HttpOnly", "SameSite=Strict"]
        if COOKIE_SECURE:
            parts.append("Secure")
        return "; ".join(parts)

    def _clear_cookie_header(self) -> str:
        parts = [f"{SESSION_COOKIE}=", "Path=/", "HttpOnly", "SameSite=Strict", "Max-Age=0"]
        if COOKIE_SECURE:
            parts.append("Secure")
        return "; ".join(parts)

    def _csrf_ok(self, session: dict | None) -> bool:
        expected = session.get("csrf", "") if session else ""
        provided = self.headers.get("X-CSRF-Token", "")
        return bool(expected) and hmac.compare_digest(provided, expected)

    def _session_payload(self, session: dict | None) -> dict:
        if not session:
            return {"authenticated": False, "password_reset": self.store.password_reset_available()}
        payload = {"authenticated": True, "role": session["role"], "csrf": session["csrf"]}
        if session["role"] == "coach" and self.store.admin_setup_needed():
            payload["password_setup"] = True
        if self.store.terms_needed(session):
            payload["terms_needed"] = True
        if session["role"] == "player" and session.get("player_id"):
            try:
                player = self.store.get_player(session["player_id"])
                payload["player"] = {"id": player["id"], "name": player["name"]}
            except KeyError:
                payload["player"] = None
        if session.get("parent_contact_id"):
            payload["parent"] = {
                "name": session.get("parent_name", ""),
                "players": self.store.parent_players(session["parent_contact_id"]),
                "relationship": self.store.parent_relationship(session["parent_contact_id"]),
            }
        if session["role"] == "staff":
            payload["access_level"] = session.get("access_level", "")
            payload["staff_name"] = session.get("staff_name", "")
            payload["staff_id"] = session.get("staff_id", "")
        # Capability flags let the UI hide controls the role cannot use.
        if session_is_admin(session) and not session_is_site_admin(session):
            payload["site_admins"] = self.store.site_admin_names()
        payload["can"] = {
            "site_admin": session_is_site_admin(session),
            "admin": session_is_admin(session),
            "content": session_is_content(session),
            "fees": self.store.fee_access(session),
            "fees_shown": self.store.fees_family_visible(),
            "view_all": session_can_view_all(session),
            "family_view": session_can_view_family(session),
            "family_edit": session_is_admin(session),
        }
        return payload

    def _guard(self):
        """Enforce deny-by-default access control. Returns (session, perm, ok).

        On top of the role check, staff limited to some teams cannot reach a
        player on another team through any /api/players/<id> route."""
        session, perm, ok = self._guard_role()
        self._log_session = session
        if not ok or not session:
            return session, perm, ok
        match = re.match(rf"/api/players/({ID_RE})(?:/|$)", urlparse(self.path).path)
        if match and session.get("role") == "staff":
            scope = self.store.team_scope(session)
            if scope is not None and self.store.player_team_id(match.group(1)) not in scope:
                self._reject(403, "Not allowed")
                return session, perm, False
        return session, perm, ok

    def _guard_role(self):
        session = self._load_session()
        if session and session.get("parent_contact_id"):
            allowed = {p["id"] for p in self.store.parent_players(session["parent_contact_id"])}
            if session.get("player_id") not in allowed:
                self.session_manager.destroy(self._cookie_sid())
                session = None
        perm = required_permission(self.command, urlparse(self.path).path)
        if perm == PERM_PUBLIC:
            return session, perm, True
        if session is None:
            self._reject(401, "Please sign in")
            return session, perm, False
        if (
            session.get("role") == "coach"
            and urlparse(self.path).path not in ("/api/logout", "/api/password/setup")
            and self.store.admin_setup_needed()
        ):
            send_json(self, 403, {"error": "Choose a new coach password first", "password_setup": True})
            return session, perm, False
        if (
            session.get("role") == "player"
            and urlparse(self.path).path not in ("/api/logout", "/api/terms/accept")
            and self.store.terms_needed(session)
        ):
            send_json(self, 403, {"error": "Agree to the Privacy Policy and Terms first", "terms_needed": True})
            return session, perm, False
        if perm == PERM_AUTHED:
            return session, perm, True
        if perm == PERM_SITE_ADMIN:
            if not session_is_site_admin(session):
                self._reject(403, SITE_ADMIN_ONLY)
                return session, perm, False
            return session, perm, True
        if perm == PERM_VIEW:
            if not session_can_view_all(session):
                self._reject(403, "Not allowed")
                return session, perm, False
            return session, perm, True
        if perm == PERM_CONTENT:
            if not session_is_content(session):
                self._reject(403, "Not allowed")
                return session, perm, False
            return session, perm, True
        if perm == PERM_FAMILY_VIEW:
            if not session_can_view_family(session):
                self._reject(403, "Not allowed")
                return session, perm, False
            return session, perm, True
        if perm in (PERM_ADMIN, PERM_COACH):
            if not session_is_admin(session):
                self._reject(403, "Not allowed")
                return session, perm, False
            return session, perm, True
        # Tuple perms scoped to a specific player id.
        tier, player_id = perm
        if tier == PERM_PLAYER_VIEW:
            # Coaches and staff may view anyone; a player may view only their own.
            if session_can_view_all(session):
                return session, perm, True
            if session.get("role") == "player" and hmac.compare_digest(
                session.get("player_id", ""), player_id
            ):
                return session, perm, True
            self._reject(403, "Not allowed")
            return session, perm, False
        # (PERM_PLAYER_OWN, player_id): content staff/coach always; player own only.
        if session_is_content(session):
            return session, perm, True
        if session.get("role") == "player" and hmac.compare_digest(
            session.get("player_id", ""), player_id
        ):
            return session, perm, True
        self._reject(403, "Not allowed")
        return session, perm, False

    def _require_csrf(self, session: dict | None, perm: object) -> bool:
        if perm == PERM_PUBLIC:
            return True
        if not self._csrf_ok(session):
            self._reject(403, "Missing or invalid security token")
            return False
        return True

    # -- auth actions ------------------------------------------------------
    def _handle_login(self) -> None:
        key = self._client_key()
        if self.rate_limiter.is_blocked(key):
            self._reject(429, "Too many attempts. Wait a few minutes and try again.")
            return
        payload = json_body(self)
        username = payload.get("username")
        password = payload.get("password")
        role = None
        player_id = None
        staff_id = ""
        access_level = ""
        site_admin = False
        staff_name = ""
        parent_contact_id = ""
        parent_name = ""
        # One username + password box resolves to a role: coach, then staff,
        # then player, then parent (who browses as one of their players). First match wins so the check is deterministic.
        if self.store.verify_admin_credentials(username, password):
            role = "coach"
        else:
            member = self.store.find_staff_by_credentials(username, password)
            if member:
                role = "staff"
                staff_id = member["id"]
                access_level = member.get("access_level", "")
                site_admin = staff_is_site_admin(member)
                staff_name = member.get("name", "")
            else:
                found = self.store.find_player_by_login(username, password)
                if found:
                    role = "player"
                    player_id = found
                else:
                    parent = self.store.find_parent_by_login(username, password)
                    if parent:
                        role = "player"
                        player_id = parent["player_ids"][0]
                        parent_contact_id = parent["id"]
                        parent_name = parent["name"]
        if role is None:
            self.rate_limiter.record_failure(key)
            self.store.support.activity(str(username or "")[:40] or "(blank)", "", "Sign-in failed")
            send_json(self, 401, {"error": "Invalid sign-in details"})
            return
        self.rate_limiter.clear(key)
        # Regenerate the session identifier on login; drop any prior session.
        self.session_manager.destroy(self._cookie_sid())
        sid, created = self.session_manager.create(
            role,
            player_id,
            self.headers.get("User-Agent", ""),
            staff_id=staff_id,
            access_level=access_level,
            staff_name=staff_name,
            parent_contact_id=parent_contact_id,
            parent_name=parent_name,
            site_admin=site_admin,
        )
        self.store.support.activity(*self._support_who(created), "Signed in")
        send_json(
            self,
            200,
            self._session_payload(created),
            extra_headers=[("Set-Cookie", self._session_cookie_header(sid))],
        )

    def _handle_password_forgot(self) -> None:
        if not self.store.resets.client_allowed(self._client_key()):
            self._reject(429, "Too many requests. Wait a while and try again.")
            return
        payload = json_body(self)
        self.store.request_password_reset(payload.get("username"))
        send_json(self, 200, {"ok": True})

    def _handle_password_reset(self) -> None:
        key = self._client_key()
        if self.rate_limiter.is_blocked(key):
            self._reject(429, "Too many attempts. Wait a few minutes and try again.")
            return
        payload = json_body(self)
        try:
            account = self.store.reset_password(payload.get("username"), payload.get("code"), payload.get("password"))
        except ResetCodeError as exc:
            self.rate_limiter.record_failure(key)
            send_json(self, 400, {"error": str(exc)})
            return
        self.session_manager.destroy_account(account["kind"], account["id"])
        send_json(self, 200, {"ok": True, "username": account["username"]})

    def _handle_logout(self) -> None:
        session = self._load_session()
        if session:
            self.store.support.activity(*self._support_who(session), "Signed out")
        self.session_manager.destroy(self._cookie_sid())
        send_json(
            self,
            200,
            {"ok": True},
            extra_headers=[("Set-Cookie", self._clear_cookie_header())],
        )

    def do_GET(self) -> None:
        session, _perm, ok = self._guard()
        if not ok:
            return
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            if path == "/api/session":
                send_json(self, 200, self._session_payload(session))
                return
            if path == "/api/phone":
                send_json(self, 200, phone_view(self.server.server_address[1], self.store.admin_password_weak(), self.tunnel))
                return
            if path == "/api/health":
                send_json(self, 200, {"ok": True, "app": "idev", "instance": INSTANCE_NAME})
                return
            if path == "/api/public/tryout":
                token = parse_qs(parsed.query).get("t", [""])[0]
                send_json(self, 200, self.store.public_tryout(token))
                return
            if path == "/api/public/offer":
                token = parse_qs(parsed.query).get("t", [""])[0]
                send_json(self, 200, self.store.public_offer(token))
                return
            if path == "/api/branding":
                send_json(self, 200, self.store.branding())
                return
            if path == "/api/support":
                send_json(self, 200, self.store.support_overview())
                return
            if path == "/api/support/bundle":
                stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
                send_json(self, 200, self.store.support_bundle(), extra_headers=[
                    ("Content-Disposition", f'attachment; filename="idev-support-{stamp}.json"'),
                ])
                return
            brand_image = re.fullmatch(r"/api/branding/(logo|logo_light|icon)", path)
            if brand_image:
                self._send_brand_image(brand_image.group(1))
                return
            if path == "/api/backups":
                send_json(self, 200, self.store.backup_view())
                return
            if path == "/api/calendars":
                view = self.store.calendars_view()
                if not session_is_site_admin(session):
                    # A private calendar link works like a password.
                    for feed in view["calendars"]:
                        feed["url"] = mask_secret_url(feed["url"])
                send_json(self, 200, view)
                return
            if path == "/api/backups/download":
                file_path, name = self.store.download_backup(self._actor(session))
                try:
                    self._send_backup_file(file_path, name)
                finally:
                    shutil.rmtree(file_path.parent, ignore_errors=True)
                return
            backup_file = re.fullmatch(r"/api/backups/files/([^/]+)", path)
            if backup_file:
                location = parse_qs(parsed.query).get("location", [""])[0]
                file_path = self.store.backup_file(unquote(backup_file.group(1)), location)
                self._send_backup_file(file_path, file_path.name)
                return
            if path == "/api/skills":
                send_json(self, 200, {"skills": self.store.list_skills()})
                return
            if path == "/api/players":
                scope = self.store.team_scope(session)
                players = self.store.list_players()
                if scope is not None:
                    players = [p for p in players if p.get("team_id") in scope]
                send_json(self, 200, {"players": players})
                return
            if path == "/api/teams":
                send_json(self, 200, {"teams": self.store.list_teams(self.store.team_scope(session))})
                return
            if path == "/api/reports":
                days = parse_report_days(parse_qs(parsed.query).get("days", [""])[0])
                send_json(
                    self, 200,
                    {**self.store.reports(self.store.team_scope(session), days, session_can_view_family(session)),
                     "saved": self.store.saved_reports(self.store.team_scope(session))},
                )
                return
            if path == "/api/reports/schedules":
                send_json(self, 200, {"schedules": self.store.report_schedules(self.store.team_scope(session))})
                return
            if path == "/api/ai":
                send_json(self, 200, self.store.ai_settings())
                return
            if path == "/api/delivery":
                view = self.store.delivery_settings()
                if not session_is_site_admin(session):
                    view["text"]["sid"] = mask_secret(view["text"]["sid"])
                send_json(self, 200, view)
                return
            if path == "/api/cards":
                send_json(self, 200, self.store.card_settings())
                return
            if path == "/api/cards/canva/callback":
                self._canva_callback(parse_qs(parsed.query))
                return
            if path == "/api/cards/canva/templates":
                send_json(self, 200, {"templates": self.store.canva_templates()})
                return
            canva_tpl = re.fullmatch(r"/api/cards/canva/templates/([A-Za-z0-9_-]{1,120})", path)
            if canva_tpl:
                send_json(self, 200, {"fields": self.store.canva_dataset(canva_tpl.group(1))})
                return
            if path == "/api/cards/saved":
                send_json(self, 200, {"saved": self.store.saved_cards(self.store.team_scope(session))})
                return
            msg_file = re.fullmatch(rf"/api/messages/({ID_RE})/attachment", path)
            if msg_file:
                self._send_message_attachment(session, msg_file.group(1), "download" in parse_qs(parsed.query))
                return
            saved_img = re.fullmatch(rf"/api/cards/saved/({ID_RE})/(front|back)", path)
            if saved_img:
                self._send_saved_card(session, saved_img.group(1), saved_img.group(2), "download" in parse_qs(parsed.query))
                return
            card_img = re.fullmatch(rf"/api/cards/templates/({ID_RE})/image", path)
            if card_img:
                img_path, entry = self.store.card_template_image(card_img.group(1))
                self.send_response(200)
                self.send_header("Content-Type", entry.get("type") if entry.get("type") in PLAYER_PHOTO_TYPES else "application/octet-stream")
                self.send_header("Content-Length", str(img_path.stat().st_size))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Cache-Control", "private, max-age=86400")
                self.end_headers()
                with open(img_path, "rb") as handle:
                    shutil.copyfileobj(handle, self.wfile, 1024 * 1024)
                return
            photo_match = re.fullmatch(rf"/api/players/({ID_RE})/photo", path)
            if photo_match:
                query = parse_qs(parsed.query)
                self._send_player_photo(
                    self._photo_player_id(session, photo_match.group(1)),
                    full="full" in query or "download" in query,
                    download="download" in query,
                )
                return
            measure_match = re.fullmatch(rf"/api/players/({ID_RE})/measurements", path)
            if measure_match:
                player_view = session.get("role") == "player"
                scope = None if player_view else self.store.team_scope(session)
                send_json(self, 200, self.store.player_measurements(measure_match.group(1), scope, not player_view))
                return
            if path == "/api/measurement-types":
                send_json(self, 200, {"types": self.store.metric_types()})
                return
            team_measure = re.fullmatch(rf"/api/teams/({ID_RE})/measurements", path)
            if team_measure:
                send_json(self, 200, self.store.team_measurements(team_measure.group(1), self.store.team_scope(session)))
                return
            report_match = re.fullmatch(rf"/api/players/({ID_RE})/report", path)
            if report_match:
                pid = report_match.group(1)
                scope = self.store.team_scope(session)
                if session.get("role") != "player" and scope is not None and self.store.player_team_id(pid) not in scope:
                    raise KeyError("Player not found")
                days = parse_report_days(parse_qs(parsed.query).get("days", [""])[0])
                send_json(self, 200, self.store.player_report(pid, days))
                return
            if path == "/api/events":
                query = parse_qs(parsed.query)
                viewer = session.get("player_id") if session.get("role") == "player" else None
                events = self.store.list_events(
                    self.store.team_scope(session),
                    (query.get("from") or [None])[0],
                    (query.get("to") or [None])[0],
                    viewer,
                )
                send_json(self, 200, {"events": events})
                return
            if path == "/api/staff":
                send_json(self, 200, {"staff": self.store.list_staff()})
                return
            if path == "/api/team":
                send_json(self, 200, {"team": self.store.get_team()})
                return
            if path == "/api/fees":
                access = self.store.fee_access(session)
                if access == "family":
                    send_json(self, 200, self.store.family_fees(self._fee_family_ids(session)))
                elif access in ("manage", "view"):
                    if access == "manage":
                        self.store.deliver_fee_reminders()
                    scope = None if access == "manage" else self.store.team_scope(session)
                    send_json(self, 200, self.store.org_fees(manage=access == "manage", scope=scope))
                else:
                    raise PermissionError("You don't have access to fees")
                return
            if path == "/api/fees/export":
                access = self.store.fee_access(session)
                if access not in ("manage", "view"):
                    raise PermissionError("You don't have access to fees")
                kind = "payments" if parse_qs(parsed.query).get("kind", [""])[0] == "payments" else "balances"
                scope = None if access == "manage" else self.store.team_scope(session)
                detail = "amounts" if access == "manage" else self.store.fee_staff_view()
                if detail == "totals" or (detail == "status" and kind == "payments"):
                    raise PermissionError("The organization hasn't shared that with staff")
                body = ("\ufeff" + self.store.fee_export_csv(kind, scope, detail)).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Content-Disposition", f'attachment; filename="fees-{kind}-{datetime.now():%Y-%m-%d}.csv"')
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return
            if path == "/api/tryouts":
                send_json(self, 200, self.store.list_tryouts(self.store.team_scope(session)))
                return
            if path == "/api/tryout-templates":
                send_json(self, 200, self.store.list_tryout_templates())
                return
            preview_get = re.fullmatch(r"/api/tryout-templates/preview/([A-Za-z0-9_-]{8,40})", path)
            if preview_get:
                body = self.store.letter_preview_html(preview_get.group(1)).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'self'; base-uri 'none'; form-action 'none'")
                self.end_headers()
                self.wfile.write(body)
                return
            tryout_get = re.fullmatch(rf"/api/tryouts/({ID_RE})", path)
            if tryout_get:
                detail = self.store.tryout_detail(tryout_get.group(1), self.store.team_scope(session), self._viewer_key(session))
                send_json(self, 200, {**detail, **self._tryout_extras(session, detail)})
                return
            goals_get = re.fullmatch(rf"/api/players/({ID_RE})/goals", path)
            if goals_get:
                send_json(self, 200, self.store.player_goals(goals_get.group(1), session))
                return
            if path == "/api/goals":
                teams = [t for t in parse_qs(parsed.query).get("team", []) if t]
                send_json(self, 200, self.store.goals_overview(self.store.team_scope(session), teams, self._viewer_key(session)))
                return
            if path == "/api/alarms":
                self.store.deliver_due_store_notices()
                self.store.deliver_due_alarms()
                if session and session.get("role") == "player":
                    pid = session.get("player_id", "")
                    send_json(self, 200, {"alarms": self.store.alarms_for_player(pid)})
                else:
                    send_json(
                        self,
                        200,
                        {"alarms": self.store.list_alarms(self._viewer_key(session), self.store.team_scope(session))},
                    )
                return
            if path == "/api/messages":
                self.store.deliver_due_store_notices()
                if session and session.get("role") == "player":
                    pid = session.get("player_id", "")
                    send_json(self, 200, {"messages": self.store.messages_for_player(pid), "contacts": self.store.family_message_contacts(pid), "channel": self.store.channel_summary(session)})
                else:
                    send_json(
                        self,
                        200,
                        {
                            "messages": self.store.list_messages(self.store.team_scope(session), self._viewer_key(session)),
                            "channel": self.store.channel_summary(session),
                            "delivery": {
                                "email": self.store.notifier.email_ready,
                                "text": self.store.notifier.text_ready,
                            },
                        },
                    )
                return
            if path == "/api/channel":
                send_json(self, 200, self.store.channel_view(session, parse_qs(parsed.query).get("team", [""])[0]))
                return
            chan_file = re.fullmatch(rf"/api/channel/posts/({ID_RE})/attachment", path)
            if chan_file:
                file_path, entry = self.store.channel_attachment(session, chan_file.group(1))
                self._send_attachment_file(file_path, entry, "download" in parse_qs(parsed.query))
                return
            if path == "/api/contacts":
                send_json(
                    self,
                    200,
                    {
                        "contacts": self.store.list_contacts(
                            self.store.team_scope(session), session_can_view_family(session)
                        )
                    },
                )
                return
            if path == "/api/family":
                send_json(self, 200, {"contacts": self.store.family_for_player(self._family_player(session))})
                return
            player_match = re.fullmatch(r"/api/players/([a-zA-Z0-9_-]{8,64})", path)
            if player_match:
                season = parse_qs(parsed.query).get("season", [""])[0]
                if season and not SAFE_ID.match(season):
                    raise ValueError("Choose a team from the list")
                send_json(self, 200, self.store.get_player(player_match.group(1), season))
                return
            if path == "/api/resources":
                library = parse_library(parse_qs(parsed.query).get("library", [""])[0])
                send_json(self, 200, {"resources": self.store.list_resources(session, library), "categories": self.store.list_resource_categories(library)})
                return
            if path == "/api/programs":
                send_json(self, 200, {"programs": self.store.list_programs(session)})
                return
            if path == "/api/stats/imports":
                send_json(self, 200, {"imports": self.store.stats_imports()})
                return
            import_file = re.fullmatch(rf"/api/stats/imports/({ID_RE})/file", path)
            if import_file:
                name, text = self.store.stats_import_file(import_file.group(1))
                body = text.encode("utf-8")
                safe_name = re.sub(r'[^A-Za-z0-9._ -]', "_", name) or "gamechanger-stats.csv"
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Content-Disposition", f'attachment; filename="{safe_name}"')
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return
            if path == "/api/practice-plans":
                if session and session.get("role") == "player":
                    send_json(self, 200, {"plans": self.store.list_practice_plans(None, session.get("player_id", ""))})
                else:
                    send_json(self, 200, {"plans": self.store.list_practice_plans(self.store.team_scope(session)), "starters": self.store.starter_plans()})
                return
            plan_get = re.fullmatch(rf"/api/practice-plans/({ID_RE})", path)
            if plan_get:
                player_id = session.get("player_id", "") if session and session.get("role") == "player" else None
                send_json(self, 200, self.store.practice_plan(plan_get.group(1), self.store.team_scope(session), player_id))
                return
            if path == "/api/store":
                self.store.deliver_due_store_notices()
                send_json(self, 200, {"store": self.store.list_store(session)})
                return
            image_match = re.fullmatch(rf"/api/store/({ID_RE})/image", path)
            if image_match:
                self._send_store_image(image_match.group(1), session)
                return
            if path == "/api/social":
                send_json(self, 200, {"posts": self.store.list_social(self.store.team_scope(session))})
                return
            if path == "/api/social/accounts":
                send_json(self, 200, {"accounts": self.store.list_social_accounts(self.store.team_scope(session))})
                return
            social_image = re.fullmatch(rf"/api/social/({ID_RE})/image", path)
            if social_image:
                img_path, image = self.store.social_image(social_image.group(1), self.store.team_scope(session))
                download = "download" in parse_qs(parsed.query)
                self.send_response(200)
                self.send_header("Content-Type", image.get("type") if image.get("type") in STORE_IMAGE_TYPES else "application/octet-stream")
                self.send_header("Content-Length", str(img_path.stat().st_size))
                safe_name = re.sub(r"[^\w.-]+", "_", image.get("name") or "image") or "image"
                self.send_header("Content-Disposition", f'attachment; filename="{safe_name}"' if download else "inline")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Cache-Control", "private, no-cache")
                self.end_headers()
                with open(img_path, "rb") as handle:
                    shutil.copyfileobj(handle, self.wfile, 1024 * 1024)
                return
            if path == "/api/resources/deleted":
                send_json(
                    self, 200,
                    {
                        "resources": self.store.list_deleted_resources(
                            session, parse_library(parse_qs(parsed.query).get("library", [""])[0])
                        ),
                        "retention_days": RESOURCE_RETENTION_DAYS,
                    },
                )
                return
            logo_match = re.fullmatch(rf"/api/store/({ID_RE})/logo", path)
            if logo_match:
                logo_path, logo_type = self.store.store_logo(logo_match.group(1), session)
                body = logo_path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", logo_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Cache-Control", "private, max-age=86400")
                self.send_header("Content-Security-Policy", "default-src 'none'; sandbox")
                self.end_headers()
                self.wfile.write(body)
                return
            file_match = re.fullmatch(rf"/api/resources/({ID_RE})/file", path)
            if file_match:
                self._send_resource_file(file_match.group(1), session, "download" in parse_qs(parsed.query))
                return
            static_path = safe_static_path(path)
            if static_path:
                content_type = CONTENT_TYPES.get(static_path.suffix, "application/octet-stream")
                send_bytes(self, 200, static_path.read_bytes(), content_type)
                return
            send_json(self, 404, {"error": "Not found"})
        except PermissionError as exc:
            send_json(self, 403, {"error": str(exc)})
        except KeyError as exc:
            send_json(self, 404, {"error": str(exc)})
        except ValueError as exc:
            send_json(self, 400, {"error": str(exc)})

    @staticmethod
    def _family_player(session: dict | None) -> str:
        if not session or session.get("role") != "player" or not session.get("player_id"):
            raise PermissionError("Only a player's family login can use this")
        return session["player_id"]

    def _reply_name(self, session: dict) -> str:
        if session.get("parent_contact_id"):
            return session.get("parent_name") or "Parent"
        if session.get("role") == "player":
            try:
                return self.store.get_player(session.get("player_id", "")).get("name", "Player")
            except KeyError:
                return "Player"
        return self._actor(session)

    def _switch_parent_player(self, session: dict, payload: dict) -> None:
        if not session.get("parent_contact_id"):
            raise PermissionError("Only a parent login can switch players")
        wanted = payload.get("player_id")
        allowed = {p["id"] for p in self.store.parent_players(session["parent_contact_id"])}
        if wanted not in allowed:
            raise KeyError("Player not found")
        updated = self.session_manager.set_player(self._cookie_sid(), wanted)
        send_json(self, 200, self._session_payload(updated))

    @staticmethod
    def _viewer_key(session: dict | None) -> str:
        return viewer_key_of(session)

    def send_response(self, code: int, message: str | None = None) -> None:
        self._status = code
        super().send_response(code, message)

    def _support_who(self, session: dict) -> tuple[str, str]:
        role = session.get("role", "")
        if session.get("parent_contact_id"):
            return session.get("parent_name") or "Parent", "parent"
        if role == "staff":
            return session.get("staff_name") or "Staff", "staff"
        if role == "player":
            return self.store.support_player_name(session.get("player_id", "")) or "Player", "player"
        return "Coach", role or "coach"

    def _log_change(self) -> None:
        """Add a successful change request to Site Admin → Support → Activity."""
        session = getattr(self, "_log_session", None)
        if self.command not in ("POST", "PUT", "DELETE") or not session or not 200 <= self._status < 300:
            return
        path = urlparse(self.path).path
        action = support_action(self.command, path)
        if not action or path in ("/api/login", "/api/logout", "/api/password/forgot", "/api/password/reset", "/api/terms/accept"):
            return
        match = re.match(rf"/api/players/({ID_RE})(?:/|$)", path)
        subject = self.__dict__.pop("_log_subject", "") or (self.store.support_player_name(match.group(1)) if match else "")
        self.store.support.activity(*self._support_who(session), action, subject)

    def _require_site_admin_for_staff(self, session: dict, staff_id: str) -> None:
        """Full staff could otherwise take over a Site admin's login."""
        if self.store.staff_site_admin(staff_id) and not session_is_site_admin(session):
            raise PermissionError("Only a Site admin can change a Site admin's login")

    def _tunnel_action(self, payload: dict) -> dict:
        if self.tunnel is None:
            raise ValueError(f"The public link isn't available in this copy of {APP_NAME}")
        action = payload.get("action")
        if action == "start":
            if self.store.admin_password_weak():
                raise ValueError("Choose your own coach password first. With a public link, anyone on the internet could try the old one.")
            self.tunnel.start()
        elif action == "stop":
            self.tunnel.stop()
        else:
            raise ValueError("Choose start or stop")
        return phone_view(self.server.server_address[1], self.store.admin_password_weak(), self.tunnel)

    def _fee_family_ids(self, session: dict) -> list[str]:
        if session.get("role") != "player":
            raise PermissionError("Only families pay fees from this page")
        if session.get("parent_contact_id"):
            return [p["id"] for p in self.store.parent_players(session["parent_contact_id"])]
        return [session.get("player_id", "")]

    def _tryout_extras(self, session: dict, detail: dict) -> dict:
        """What the tryout page needs beyond the stored tryout: whether this
        login may send letters, and the sign-up link a phone can open."""
        origin = self._site_origin()
        url = f"{origin}/static/tryout.html?t={quote(str(detail.get('signup_token') or ''), safe='')}"
        host = urlparse(origin).hostname or ""
        return {
            "can_send_letters": self.store.can_send_tryout_letters(session, detail["id"]),
            "signup_url": url,
            "signup_qr": qr_rows(url),
            "signup_local": host in ("127.0.0.1", "localhost", "::1"),
        }

    def _site_origin(self) -> str:
        """The address to put in links that leave this computer (offer
        emails, payment pages)."""
        public = public_link_origin(self.tunnel)
        if public:
            return public
        host = str(self.headers.get("Host") or "")
        if not re.fullmatch(r"[A-Za-z0-9.\-]+(?::\d{1,5})?|\[[0-9a-fA-F:]+\](?::\d{1,5})?", host):
            host = f"127.0.0.1:{self.server.server_address[1]}"
        proto = "https" if str(self.headers.get("X-Forwarded-Proto") or "").lower() == "https" else "http"
        return f"{proto}://{host}"

    def _handle_fees_write(self, method: str, path: str, payload: dict, session: dict) -> None:
        access = self.store.fee_access(session)
        org = access == "manage"
        by = self._actor(session)
        if method == "POST" and path in ("/api/fees/report", "/api/fees/card") and session.get("role") == "player" and access != "family":
            raise PermissionError("Fees aren't shown to families right now")
        if method == "POST" and path == "/api/fees/report":
            name = session.get("parent_name") or ""
            if not name and session.get("player_id"):
                name = next((p.get("name", "") for p in self.store.data["players"] if p.get("id") == session["player_id"]), "")
            send_json(self, 201, self.store.report_payment(self._fee_family_ids(session), payload, name or "Family"))
            return
        if method == "POST" and path == "/api/fees/card":
            send_json(self, 200, self.store.start_card_payment(self._fee_family_ids(session), payload, self._site_origin()))
            return
        if method == "POST" and path == "/api/fees/card/confirm":
            ids = None if org else self._fee_family_ids(session)
            send_json(self, 200, self.store.confirm_card_payment(str(payload.get("session_id") or ""), ids))
            return
        if method == "PUT" and path == "/api/fees/settings":
            keys = set(payload) if isinstance(payload, dict) else set()
            # Organization-wide payment settings belong to Site admins. Who on
            # staff sees what (staff_view) stays with fee access, on the Fees page.
            if keys - {"staff_view"} and not session_is_site_admin(session):
                raise PermissionError("Only a Site admin can change payment settings")
            if keys == {"family_visible"}:
                settings = self.store.update_fee_settings(payload)
                send_json(self, 200, {"family_visible": settings["family_visible"]} if not org else settings)
                return
        if not org:
            raise PermissionError("Only the organization and people it gives fee access can change fees")
        access_match = re.fullmatch(rf"/api/fees/access/({ID_RE})", path)
        if access_match and method == "PUT":
            send_json(self, 200, self.store.set_staff_fee_access(access_match.group(1), payload))
            return
        if method == "POST" and path == "/api/fees":
            send_json(self, 201, self.store.add_fee(payload, by))
            return
        if method == "PUT" and path == "/api/fees/settings":
            send_json(self, 200, self.store.update_fee_settings(payload))
            return
        if method == "POST" and path == "/api/fees/payments":
            send_json(self, 201, self.store.record_payment(payload, by))
            return
        pay_match = re.fullmatch(rf"/api/fees/payments/({ID_RE})", path)
        if pay_match and method == "PUT":
            send_json(self, 200, self.store.review_payment(pay_match.group(1), payload, by))
            return
        if pay_match and method == "DELETE":
            self.store.delete_payment(pay_match.group(1))
            send_json(self, 200, {"ok": True})
            return
        remind = re.fullmatch(rf"/api/fees/({ID_RE})/remind", path)
        if remind and method == "POST":
            ids = payload.get("player_ids")
            if ids is not None and (not isinstance(ids, list) or not all(isinstance(i, str) for i in ids)):
                raise ValueError("Players must be a list")
            send_json(self, 200, {"sent": self.store.remind_fee(remind.group(1), ids, by)})
            return
        adjust = re.fullmatch(rf"/api/fees/({ID_RE})/players/({ID_RE})", path)
        if adjust and method == "PUT":
            send_json(self, 200, self.store.adjust_fee_player(adjust.group(1), adjust.group(2), payload))
            return
        fee_match = re.fullmatch(rf"/api/fees/({ID_RE})", path)
        if fee_match and method == "PUT":
            send_json(self, 200, self.store.update_fee(fee_match.group(1), payload))
            return
        if fee_match and method == "DELETE":
            self.store.delete_fee(fee_match.group(1))
            send_json(self, 200, {"ok": True})
            return
        raise KeyError("Not found")

    def _goal_actor(self, session: dict) -> str:
        if session.get("role") == "player":
            if session.get("parent_name"):
                return session["parent_name"]
            try:
                return self.store.get_player(session.get("player_id", ""))["name"]
            except KeyError:
                return "Player"
        return self._actor(session)

    _signup_hits: dict[str, list[float]] = {}
    _signup_lock = threading.Lock()

    def _handle_tryout_signup(self, query: str) -> None:
        key = self._client_key()
        now = time.time()
        with self._signup_lock:
            hits = [t for t in self._signup_hits.get(key, []) if now - t < 3600]
            if len(hits) >= TRYOUT_SIGNUPS_PER_HOUR:
                self._reject(429, "Too many sign-ups from here. Try again later.")
                return
            hits.append(now)
            self._signup_hits[key] = hits
        payload = json_body(self)
        token = parse_qs(query).get("t", [""])[0]
        send_json(self, 201, self.store.public_tryout_signup(token, payload))

    def _handle_offer_reply(self, query: str) -> None:
        key = self._client_key()
        now = time.time()
        with self._signup_lock:
            hits = [t for t in self._signup_hits.get(f"offer:{key}", []) if now - t < 3600]
            if len(hits) >= TRYOUT_SIGNUPS_PER_HOUR:
                self._reject(429, "Too many tries from here. Try again later.")
                return
            hits.append(now)
            self._signup_hits[f"offer:{key}"] = hits
        payload = json_body(self)
        token = parse_qs(query).get("t", [""])[0]
        send_json(self, 200, self.store.public_offer_reply(token, payload))

    def _handle_tryout_templates_write(self, method: str, path: str, payload: dict, session: dict) -> bool:
        if not path.startswith("/api/tryout-templates"):
            return False
        by = self._actor(session)
        if path == "/api/tryout-templates" and method == "POST":
            send_json(self, 201, self.store.save_tryout_template(payload, by))
            return True
        if path == "/api/tryout-templates/import" and method == "POST":
            send_json(self, 200, self.store.import_tryout_template("", str(payload.get("text") or "").encode("utf-8")))
            return True
        if path == "/api/tryout-templates/preview" and method == "POST":
            send_json(self, 200, self.store.preview_tryout_letter(payload, self.store.team_scope(session), by))
            return True
        match = re.fullmatch(rf"/api/tryout-templates/({ID_RE})(/restore)?", path)
        if not match:
            raise KeyError("Not found")
        tid, restore = match.groups()
        if restore and method == "POST":
            send_json(self, 200, self.store.restore_tryout_template(tid, by))
        elif not restore and method == "PUT":
            send_json(self, 200, self.store.save_tryout_template(payload, by, tid))
        elif not restore and method == "DELETE":
            self.store.delete_tryout_template(tid, by)
            send_json(self, 200, {"ok": True})
        else:
            raise KeyError("Not found")
        return True

    def _handle_tryouts_write(self, method: str, path: str, payload: dict, session: dict) -> bool:
        if not path.startswith("/api/tryouts"):
            return False
        scope = self.store.team_scope(session)
        by = self._actor(session)
        if path == "/api/tryouts" and method == "POST":
            send_json(self, 201, self.store.save_tryout(payload, scope, by))
            return True
        match = re.fullmatch(rf"/api/tryouts/({ID_RE})(?:/(entries|offers)(?:/({ID_RE})(/score)?)?)?", path)
        if not match:
            raise KeyError("Not found")
        tid, part, eid, score = match.groups()
        if not part and method == "PUT":
            send_json(self, 200, self.store.save_tryout(payload, scope, by, tid))
        elif not part and method == "DELETE":
            self.store.delete_tryout(tid, scope)
            send_json(self, 200, {"ok": True})
        elif part == "offers" and not eid and method == "POST":
            if payload.get("kind", "offer") in TRYOUT_LETTER_KINDS and not self.store.can_send_tryout_letters(session, tid):
                raise PermissionError("Only the head coach can send made-the-team and not-selected letters")
            send_json(self, 200, self.store.send_tryout_offers(tid, payload, scope, by, self._site_origin()))
        elif part == "entries" and not eid and method == "POST":
            send_json(self, 201, self.store.add_tryout_entries(tid, payload, scope, by))
        elif part == "entries" and eid and score and method == "PUT":
            send_json(self, 200, self.store.save_tryout_score(tid, eid, payload, scope, self._viewer_key(session), by))
        elif part == "entries" and eid and not score and method == "PUT":
            send_json(self, 200, self.store.update_tryout_entry(tid, eid, payload, scope, by))
        elif part == "entries" and eid and not score and method == "DELETE":
            self.store.delete_tryout_entry(tid, eid, scope)
            send_json(self, 200, {"ok": True})
        else:
            raise KeyError("Not found")
        return True

    def _handle_goals_write(self, method: str, path: str, payload: dict, session: dict) -> bool:
        match = re.fullmatch(rf"/api/players/({ID_RE})/(goals|self-ratings)(?:/({ID_RE}))?", path)
        if match:
            pid, what, item = match.groups()
            if what == "goals":
                if method == "POST" and not item:
                    send_json(self, 201, self.store.add_goal(pid, payload, session, self._goal_actor(session)))
                elif method == "PUT" and item:
                    send_json(self, 200, self.store.update_goal(pid, item, payload, session, self._goal_actor(session)))
                elif method == "DELETE" and item:
                    self.store.delete_goal(pid, item, session)
                    send_json(self, 200, {"ok": True})
                else:
                    raise KeyError("Not found")
            elif method == "POST" and not item:
                send_json(self, 201, self.store.add_self_rating(pid, payload, session))
            elif method == "DELETE" and item:
                self.store.delete_self_rating(pid, item, session)
                send_json(self, 200, {"ok": True})
            else:
                raise KeyError("Not found")
            return True
        if method == "POST" and path == "/api/goals/team":
            send_json(self, 201, self.store.add_team_goal(payload, self.store.team_scope(session), self._actor(session)))
            return True
        if method == "POST" and path == "/api/goals/seen":
            self.store.mark_goals_seen(self._viewer_key(session))
            send_json(self, 200, {"ok": True})
            return True
        if method == "POST" and path == "/api/goals/checkins":
            send_json(self, 201, self.store.request_checkin(payload, self.store.team_scope(session), self._actor(session)))
            return True
        sched = re.fullmatch(rf"/api/teams/({ID_RE})/checkins", path)
        if sched and method == "PUT":
            send_json(self, 200, self.store.set_checkin_schedule(sched.group(1), payload, self.store.team_scope(session)))
            return True
        return False

    def _actor(self, session: dict | None) -> str:
        if session and session.get("role") == "staff" and session.get("staff_name"):
            return session["staff_name"]
        return "Coach"

    def _send_resource_file(self, resource_id: str, session: dict | None, download: bool) -> None:
        path, info = self.store.resource_file(resource_id, session)
        ext = "." + str(info.get("file_ext") or "").lower()
        content_type, inline = RESOURCE_FILE_TYPES.get(ext, ("application/octet-stream", False))
        name = str(info.get("file_name") or f"resource{ext}")
        ascii_name = re.sub(r'[^A-Za-z0-9._ -]', "_", name) or "resource"
        disposition = "inline" if inline and not download else "attachment"
        size = path.stat().st_size
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(size))
        self.send_header(
            "Content-Disposition",
            f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}",
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        with open(path, "rb") as handle:
            shutil.copyfileobj(handle, self.wfile, 1024 * 1024)

    def _handle_template_import(self, query: str) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length < 0 or length > letter_import.MAX_IMPORT_BYTES:
            self.close_connection = True
            raise ValueError("That file is too big to import (15 MB at most)")
        data = self.rfile.read(length) if length else b""
        name = unquote(self.headers.get("X-File-Name", "") or parse_qs(query).get("name", [""])[0])
        send_json(self, 200, self.store.import_tryout_template(name, data))

    def _handle_template_image_upload(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length < 0 or length > MAX_TEMPLATE_IMAGE_BYTES:
            self.close_connection = True
        send_json(self, 201, self.store.save_template_image(self.rfile, length))

    def _handle_resource_upload(self, session: dict | None, query: str) -> None:
        params = {key: values[0] for key, values in parse_qs(query).items()}
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length > MAX_RESOURCE_BYTES or length < 0:
            self.close_connection = True
        try:
            item = self.store.add_resource_file(
                {**params, "file_name": unquote(self.headers.get("X-File-Name", "") or params.get("file_name", ""))},
                self.rfile,
                length,
                self.store.team_scope(session),
                self._actor(session),
            )
        except (ValueError, PermissionError, KeyError):
            # The body may be partly unread; don't reuse this connection.
            self.close_connection = True
            raise
        send_json(self, 201, item)

    def _send_store_image(self, entry_id: str, session: dict | None) -> None:
        path, image = self.store.store_image(entry_id, session)
        etag = f'"{image.get("version") or Path(image["stored"]).stem}"'
        if etag in [t.strip() for t in self.headers.get("If-None-Match", "").split(",")]:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", "private, no-cache")
            self.end_headers()
            return
        content_type = image.get("type") if image.get("type") in STORE_IMAGE_TYPES else "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(path.stat().st_size))
        self.send_header("Content-Disposition", "inline")
        self.send_header("X-Content-Type-Options", "nosniff")
        # Revalidate each time so a player loses access as soon as the item is hidden from them.
        self.send_header("Cache-Control", "private, no-cache")
        self.send_header("ETag", etag)
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        with open(path, "rb") as handle:
            shutil.copyfileobj(handle, self.wfile, 1024 * 1024)

    def _handle_card_template_upload(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length < 0 or length > MAX_STORE_IMAGE_BYTES:
            self.close_connection = True
            raise ValueError(f"Designs can be at most {MAX_STORE_IMAGE_BYTES // (1024 * 1024)} MB")
        data = self.rfile.read(length) if length else b""
        if len(data) < length:
            self.close_connection = True
            raise ValueError("The upload was interrupted; try again")
        name = unquote(self.headers.get("X-Template-Name", ""))
        layout = self.headers.get("X-Template-Layout", "frame")
        send_json(self, 201, self.store.add_card_template(name, layout, data))

    def _canva_callback(self, query: dict) -> None:
        error = (query.get("error_description") or query.get("error") or [""])[0]
        try:
            if error:
                raise ValueError(f"Canva said: {error[:200]}")
            account = self.store.canva_finish((query.get("state") or [""])[0], (query.get("code") or [""])[0])
            title, message = "Canva connected", f"{APP_NAME} is connected to Canva{' as ' + account if account else ''}. You can close this tab and go back to {APP_NAME}."
        except ValueError as exc:
            title, message = "Canva didn't connect", str(exc)
        body = (
            "<!doctype html><meta charset=utf-8><title>" + html.escape(title) + "</title>"
            "<body style=\"font:16px system-ui;background:#0b0f17;color:#e6edf6;display:grid;place-items:center;min-height:90vh\">"
            "<main style=\"max-width:28rem;text-align:center\"><h1>" + html.escape(title) + "</h1><p>" + html.escape(message) + "</p>"
            f"<p><a style=\"color:#22d3ee\" href=\"/\">Back to {html.escape(APP_NAME)}</a></p></main>"
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def _photo_player_id(self, session: dict | None, player_id: str) -> str:
        """Staff limited to some teams only reach those teams' players."""
        scope = self.store.team_scope(session)
        if (session or {}).get("role") != "player" and scope is not None and self.store.player_team_id(player_id) not in scope:
            raise KeyError("Player not found")
        return player_id

    def _send_player_photo(self, player_id: str, full: bool = False, download: bool = False) -> None:
        path, kind, photo = self.store.player_photo(player_id, full)
        etag = f'"{photo.get("version") or path.stem}{"-full" if full else ""}"'
        if not download and etag in [t.strip() for t in self.headers.get("If-None-Match", "").split(",")]:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", "private, no-cache")
            self.end_headers()
            return
        if download:
            base = re.sub(r"[^A-Za-z0-9]+", "-", photo.get("player_name") or "player").strip("-") or "player"
            disposition = f'attachment; filename="{base}{PLAYER_PHOTO_TYPES.get(kind, "")}"'
        else:
            disposition = "inline"
        self.send_response(200)
        self.send_header("Content-Type", kind if kind in PLAYER_PHOTO_TYPES else "application/octet-stream")
        self.send_header("Content-Length", str(path.stat().st_size))
        self.send_header("Content-Disposition", disposition)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "private, no-cache")
        self.send_header("ETag", etag)
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        with open(path, "rb") as handle:
            shutil.copyfileobj(handle, self.wfile, 1024 * 1024)

    def _handle_saved_card_upload(self, session: dict | None, player_id: str) -> None:
        """The body is the front PNG (X-Front-Length bytes) followed by the back."""
        try:
            length = int(self.headers.get("Content-Length", "0"))
            front_length = int(self.headers.get("X-Front-Length", "0") or 0)
        except ValueError:
            length, front_length = -1, 0
        if length < 0 or length > 2 * MAX_SAVED_CARD_BYTES:
            self.close_connection = True
            raise ValueError(f"Each side can be at most {MAX_SAVED_CARD_BYTES // (1024 * 1024)} MB")
        data = self.rfile.read(length) if length else b""
        if len(data) < length:
            self.close_connection = True
            raise ValueError("The upload was interrupted; try again")
        if not 0 < front_length < length:
            raise ValueError("Send both sides of the card")
        pid = self._photo_player_id(session, player_id)
        send_json(self, 200, self.store.save_player_card(
            pid, data[:front_length], data[front_length:],
            unquote(self.headers.get("X-Card-Template", "")),
            unquote(self.headers.get("X-Card-Template-Name", "")),
            unquote(self.headers.get("X-Card-Season", "")),
            self._actor(session),
        ))

    def _handle_card_send(self, session: dict | None, player_id: str) -> None:
        """The body is the front JPEG (X-Front-Length bytes) followed by the back."""
        try:
            length = int(self.headers.get("Content-Length", "0"))
            front_length = int(self.headers.get("X-Front-Length", "0") or 0)
        except ValueError:
            length, front_length = -1, 0
        if length < 0 or length > 2 * MAX_SAVED_CARD_BYTES:
            self.close_connection = True
            raise ValueError(f"Each side can be at most {MAX_SAVED_CARD_BYTES // (1024 * 1024)} MB")
        data = self.rfile.read(length) if length else b""
        if len(data) < length:
            self.close_connection = True
            raise ValueError("The upload was interrupted; try again")
        if not 0 < front_length < length:
            raise ValueError("Send both sides of the card")
        send_json(self, 201, self.store.send_player_card(
            player_id, data[:front_length], data[front_length:],
            unquote(self.headers.get("X-Card-Note", "")),
            self.headers.get("X-Notify-Family") == "1",
            self.store.team_scope(session),
            self._actor(session),
        ))

    def _handle_message_upload(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length < 0 or length > MAX_MESSAGE_FILE_BYTES:
            self.close_connection = True
            raise ValueError(f"Attachments can be at most {MAX_MESSAGE_FILE_BYTES // (1024 * 1024)} MB")
        try:
            result = self.store.save_message_upload(unquote(self.headers.get("X-File-Name", "")), self.rfile, length)
        except ValueError:
            self.close_connection = True
            raise
        send_json(self, 201, result)

    def _send_message_attachment(self, session: dict | None, message_id: str, download: bool) -> None:
        path, entry = self.store.message_attachment(message_id, session, self.store.team_scope(session))
        self._send_attachment_file(path, entry, download)

    def _send_attachment_file(self, path: Path, entry: dict, download: bool) -> None:
        name = re.sub(r'[^A-Za-z0-9._-]', "_", entry.get("name") or "attachment.pdf")
        content_type = entry.get("type") if entry.get("type") in MESSAGE_FILE_TYPES.values() else "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(path.stat().st_size))
        self.send_header("Content-Disposition", f'{"attachment" if download or content_type == "application/octet-stream" else "inline"}; filename="{name}"')
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "private, no-cache")
        self.end_headers()
        with open(path, "rb") as handle:
            shutil.copyfileobj(handle, self.wfile, 1024 * 1024)

    def _send_saved_card(self, session: dict | None, player_id: str, side: str, download: bool) -> None:
        path, entry = self.store.saved_card_image(self._photo_player_id(session, player_id), side)
        etag = f'"{entry.get("version", "")}-{side}"'
        if not download and etag in [t.strip() for t in self.headers.get("If-None-Match", "").split(",")]:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", "private, no-cache")
            self.end_headers()
            return
        base = re.sub(r"[^A-Za-z0-9]+", "-", entry.get("player_name") or "player").strip("-") or "player"
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Content-Length", str(path.stat().st_size))
        self.send_header("Content-Disposition", f'attachment; filename="{base}-card-{side}.png"' if download else "inline")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "private, no-cache")
        self.send_header("ETag", etag)
        self.end_headers()
        with open(path, "rb") as handle:
            shutil.copyfileobj(handle, self.wfile, 1024 * 1024)

    def _handle_player_photo_upload(self, session: dict | None, player_id: str) -> None:
        """The body is the small preview (X-Thumb-Length bytes, may be 0)
        followed by the original photo."""
        try:
            length = int(self.headers.get("Content-Length", "0"))
            thumb_length = int(self.headers.get("X-Thumb-Length", "0") or 0)
        except ValueError:
            length, thumb_length = -1, 0
        if length < 0 or length > MAX_PLAYER_PHOTO_BYTES + MAX_PLAYER_THUMB_BYTES:
            self.close_connection = True
            raise ValueError(f"Photos can be at most {MAX_PLAYER_PHOTO_BYTES // (1024 * 1024)} MB")
        data = self.rfile.read(length) if length else b""
        if len(data) < length:
            self.close_connection = True
            raise ValueError("The upload was interrupted; try again")
        if not 0 <= thumb_length <= min(length, MAX_PLAYER_THUMB_BYTES):
            raise ValueError("The photo preview couldn't be made; try again")
        by = "Family" if (session or {}).get("role") == "player" else self._actor(session)
        name = unquote(self.headers.get("X-File-Name", ""))
        send_json(
            self,
            200,
            self.store.set_player_photo(
                self._photo_player_id(session, player_id), data[thumb_length:], by, data[:thumb_length], name,
                self.headers.get("X-Photo-Width"), self.headers.get("X-Photo-Height"),
            ),
        )

    def _handle_store_image_upload(self, session: dict | None, entry_id: str) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length > MAX_STORE_IMAGE_BYTES or length < 0:
            # The body is left unread; don't reuse this connection.
            self.close_connection = True
            raise ValueError(f"Photos can be at most {MAX_STORE_IMAGE_BYTES // (1024 * 1024)} MB")
        data = self.rfile.read(length) if length else b""
        if len(data) < length:
            self.close_connection = True
            raise ValueError("The upload was interrupted; try again")
        name = unquote(self.headers.get("X-File-Name", ""))
        send_json(self, 200, self.store.set_store_image(entry_id, name, data, self.store.team_scope(session)))

    def _send_backup_file(self, path: Path, name: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "application/zip" if name.endswith(".zip") else "application/octet-stream")
        self.send_header("Content-Length", str(path.stat().st_size))
        self.send_header("Content-Disposition", f'attachment; filename="{name}"')
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        with open(path, "rb") as handle:
            shutil.copyfileobj(handle, self.wfile, 1024 * 1024)

    def _handle_backup_restore_upload(self, session: dict | None) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length > MAX_RESTORE_BYTES or length <= 0:
            self.close_connection = True
            raise ValueError(f"Choose an {APP_NAME} backup file to restore")
        password = unquote(self.headers.get("X-Backup-Password", ""))
        try:
            result = self.store.restore_uploaded_backup(self.rfile, length, password, self._actor(session))
        except ValueError:
            self.close_connection = True
            raise
        send_json(self, 200, result)

    def _handle_brand_image_upload(self, session: dict | None, kind: str) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length > MAX_BRAND_IMAGE_BYTES or length < 0:
            self.close_connection = True
            raise ValueError(f"Logos can be at most {MAX_BRAND_IMAGE_BYTES // (1024 * 1024)} MB")
        data = self.rfile.read(length) if length else b""
        if len(data) < length:
            self.close_connection = True
            raise ValueError("The upload was interrupted; try again")
        send_json(self, 200, self.store.set_brand_image(kind, data, self._actor(session)))

    def _send_brand_image(self, kind: str) -> None:
        path, image_type, version = self.store.brand_image(kind)
        etag = f'"{version}"'
        if etag in [t.strip() for t in self.headers.get("If-None-Match", "").split(",")]:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", image_type if image_type in BRAND_IMAGE_TYPES else "application/octet-stream")
        self.send_header("Content-Length", str(path.stat().st_size))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("ETag", etag)
        self.end_headers()
        with open(path, "rb") as handle:
            shutil.copyfileobj(handle, self.wfile, 1024 * 1024)

    def _handle_social_image_upload(self, session: dict | None, post_id: str) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length > MAX_STORE_IMAGE_BYTES or length < 0:
            self.close_connection = True
            raise ValueError(f"Images can be at most {MAX_STORE_IMAGE_BYTES // (1024 * 1024)} MB")
        data = self.rfile.read(length) if length else b""
        if len(data) < length:
            self.close_connection = True
            raise ValueError("The upload was interrupted; try again")
        name = unquote(self.headers.get("X-File-Name", ""))
        send_json(self, 200, self.store.set_social_image(post_id, name, data, self.store.team_scope(session)))

    def do_POST(self) -> None:
        session, perm, ok = self._guard()
        if not ok:
            return
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            if path == "/api/login":
                self._handle_login()
                return
            if path == "/api/logout":
                self._handle_logout()
                return
            if path == "/api/password/forgot":
                self._handle_password_forgot()
                return
            if path == "/api/password/reset":
                self._handle_password_reset()
                return
            if path == "/api/public/tryout":
                self._handle_tryout_signup(parsed.query)
                return
            if path == "/api/public/offer":
                self._handle_offer_reply(parsed.query)
                return
            if not self._require_csrf(session, perm):
                return
            if path == "/api/resources/upload":
                self._handle_resource_upload(session, parsed.query)
                return
            if path == "/api/messages/upload":
                self._handle_message_upload()
                return
            if path == "/api/channel/upload":
                try:
                    self.store.channel_can_upload(session)
                except PermissionError:
                    self.close_connection = True
                    raise
                self._handle_message_upload()
                return
            if path == "/api/tryout-templates/import-file":
                self._handle_template_import(parsed.query)
                return
            if path == "/api/tryout-templates/images":
                self._handle_template_image_upload()
                return
            brand_image = re.fullmatch(r"/api/branding/(logo|logo_light|icon)", path)
            if brand_image:
                self._handle_brand_image_upload(session, brand_image.group(1))
                return
            if path == "/api/backups/restore-upload":
                self._handle_backup_restore_upload(session)
                return
            image_match = re.fullmatch(rf"/api/store/({ID_RE})/image", path)
            if image_match:
                self._handle_store_image_upload(session, image_match.group(1))
                return
            social_image = re.fullmatch(rf"/api/social/({ID_RE})/image", path)
            if social_image:
                self._handle_social_image_upload(session, social_image.group(1))
                return
            photo_match = re.fullmatch(rf"/api/players/({ID_RE})/photo", path)
            if photo_match:
                self._handle_player_photo_upload(session, photo_match.group(1))
                return
            if path == "/api/cards/templates":
                self._handle_card_template_upload()
                return
            saved_match = re.fullmatch(rf"/api/cards/saved/({ID_RE})", path)
            if saved_match:
                self._handle_saved_card_upload(session, saved_match.group(1))
                return
            send_card = re.fullmatch(rf"/api/cards/send/({ID_RE})", path)
            if send_card:
                self._handle_card_send(session, send_card.group(1))
                return
            payload = json_body(self)
            if path == "/api/fees" or path.startswith("/api/fees/"):
                self._handle_fees_write("POST", path, payload, session)
                return
            if self._handle_tryouts_write("POST", path, payload, session):
                return
            if self._handle_tryout_templates_write("POST", path, payload, session):
                return
            if self._handle_goals_write("POST", path, payload, session):
                return
            if path == "/api/cards/canva/connect":
                port = self.server.server_address[1]
                redirect = f"http://127.0.0.1:{port}/api/cards/canva/callback"
                send_json(self, 200, {"url": self.store.canva_start(redirect), "redirect_uri": redirect})
                return
            if path == "/api/cards/canva/autofill":
                send_json(self, 200, self.store.canva_autofill(payload))
                return
            if path == "/api/social":
                send_json(self, 201, self.store.add_social_post(payload, self.store.team_scope(session), self._actor(session)))
                return
            if path == "/api/social/accounts":
                send_json(self, 201, self.store.add_social_account(payload, self.store.team_scope(session)))
                return
            social_match = re.fullmatch(rf"/api/social/({ID_RE})/(send|shared|publish)", path)
            if social_match:
                pid, action = social_match.groups()
                scope = self.store.team_scope(session)
                if action == "send":
                    send_json(self, 200, self.store.send_social_post(pid, scope))
                elif action == "publish":
                    send_json(self, 200, self.store.publish_social_post(pid, payload.get("account_id"), scope, self._actor(session)))
                else:
                    send_json(self, 200, self.store.mark_social_shared(pid, payload, scope, self._actor(session)))
                return
            if path == "/api/session/player":
                self._switch_parent_player(session, payload)
                return
            if path == "/api/email/check":
                send_json(self, 200, check_email_payload(payload))
                return
            if path == "/api/password/setup":
                if session.get("role") != "coach":
                    raise PermissionError("Not allowed")
                self.store.finish_admin_setup(payload.get("password"))
                send_json(self, 200, self._session_payload(session))
                return
            if path == "/api/terms/accept":
                self.store.accept_terms(session)
                send_json(self, 200, self._session_payload(session))
                return
            reply_match = re.fullmatch(rf"/api/messages/({ID_RE})/replies", path)
            if reply_match:
                send_json(
                    self,
                    201,
                    self.store.add_message_reply(reply_match.group(1), payload, session, self._reply_name(session)),
                )
                return
            if path == "/api/contacts":
                send_json(
                    self,
                    201,
                    self.store.add_contact(
                        payload, self._actor(session), session_is_admin(session), self.store.team_scope(session)
                    ),
                )
                return
            if path == "/api/family":
                send_json(self, 201, self.store.add_family_contact(self._family_player(session), payload))
                return
            if path == "/api/resources":
                send_json(
                    self, 201,
                    self.store.add_resource_link(payload, self.store.team_scope(session), self._actor(session)),
                )
                return
            if path == "/api/resources/categories":
                send_json(self, 201, self.store.add_resource_category(payload, self._actor(session)))
                return
            cat_delete = re.fullmatch(rf"/api/resources/categories/({CATEGORY_ID_RE})/delete", path)
            if cat_delete:
                result = self.store.delete_resource_category(cat_delete.group(1), payload)
                self._log_subject = result["deleted"]
                send_json(self, 200, result)
                return
            if path == "/api/store":
                send_json(self, 201, self.store.add_store_entry(payload, self.store.team_scope(session), self._actor(session)))
                return
            shop_match = re.fullmatch(rf"/api/store/({ID_RE})/(notify|seen|publish|logo|duplicate)", path)
            if shop_match:
                sid, action = shop_match.groups()
                if action == "duplicate":
                    send_json(
                        self, 201,
                        self.store.duplicate_store_entry(sid, self.store.team_scope(session), self._actor(session)),
                    )
                elif action == "logo":
                    send_json(self, 200, self.store.refresh_store_logo(sid, self.store.team_scope(session)))
                elif action == "publish":
                    send_json(
                        self, 200,
                        self.store.publish_store_entry(sid, payload, self.store.team_scope(session), self._actor(session)),
                    )
                elif action == "seen":
                    if session.get("role") == "player":
                        self.store.mark_store_seen(sid, session.get("player_id", ""))
                    send_json(self, 200, {"ok": True})
                else:
                    send_json(
                        self, 200,
                        self.store.notify_store_entry(sid, payload, self.store.team_scope(session), self._actor(session)),
                    )
                return
            if path == "/api/programs":
                send_json(self, 201, self.store.add_program(payload, self.store.team_scope(session), self._actor(session)))
                return
            if path == "/api/practice-plans":
                send_json(self, 201, self.store.add_practice_plan(payload, self.store.team_scope(session), self._actor(session)))
                return
            plan_post = re.fullmatch(rf"/api/practice-plans/({ID_RE})/(player-notes|template)", path)
            if plan_post:
                plan_id, action = plan_post.groups()
                scope = self.store.team_scope(session)
                if action == "template":
                    send_json(self, 201, self.store.save_plan_as_template(plan_id, payload, scope, self._actor(session)))
                else:
                    send_json(self, 200, self.store.add_plan_player_note(plan_id, payload, scope, self._actor(session)))
                return
            prog_match = re.fullmatch(rf"/api/programs/({ID_RE})/(share|duplicate)", path)
            if prog_match:
                pid, action = prog_match.groups()
                scope = self.store.team_scope(session)
                if action == "share":
                    send_json(self, 200, self.store.share_program(pid, payload, scope, self._actor(session)))
                else:
                    send_json(self, 201, self.store.duplicate_program(pid, scope, self._actor(session)))
                return
            restore_match = re.fullmatch(rf"/api/resources/({ID_RE})/restore", path)
            if restore_match:
                send_json(self, 200, self.store.restore_resource(restore_match.group(1), self.store.team_scope(session)))
                return
            res_match = re.fullmatch(rf"/api/resources/({ID_RE})/(share|flag|pin|seen)", path)
            if res_match:
                rid, action = res_match.groups()
                scope = self.store.team_scope(session)
                if action == "seen":
                    if session.get("role") == "player":
                        self.store.mark_resource_seen(rid, session.get("player_id", ""))
                    send_json(self, 200, {"ok": True})
                elif action == "share":
                    send_json(self, 200, self.store.share_resource(rid, payload, scope, self._actor(session)))
                elif action == "flag":
                    send_json(self, 200, self.store.flag_resource(rid, payload, scope, self._actor(session)))
                else:
                    send_json(self, 200, self.store.pin_resource(rid, payload, scope))
                return
            if path == "/api/players/import":
                result = self.store.import_roster(payload)
                send_json(self, 200 if result["preview"] else 201, result)
                return
            if path == "/api/stats/import":
                send_json(self, 200, self.store.import_stats(payload, self._actor(session)))
                return
            undo_import = re.fullmatch(rf"/api/stats/imports/({ID_RE})/undo", path)
            if undo_import:
                send_json(self, 200, self.store.undo_stats_import(undo_import.group(1)))
                return
            restore_import = re.fullmatch(rf"/api/stats/imports/({ID_RE})/restore", path)
            if restore_import:
                send_json(self, 200, self.store.restore_stats_import(restore_import.group(1), self._actor(session)))
                return
            if path == "/api/players":
                send_json(self, 201, self.store.add_player(payload))
                return
            if path == "/api/staff":
                member = self.store.add_staff(payload, by_site_admin=session_is_site_admin(session))
                if member["site_admin"]:
                    self.store.support.activity(*self._support_who(session), "Gave the Site admin role", member.get("name", ""))
                send_json(self, 201, member)
                return
            if path == "/api/teams":
                send_json(self, 201, self.store.add_team(payload))
                return
            if path == "/api/measurement-types":
                send_json(self, 201, self.store.add_metric_type(payload, self._actor(session)))
                return
            testing_match = re.fullmatch(rf"/api/teams/({ID_RE})/testing-day", path)
            if testing_match:
                send_json(self, 201, self.store.record_testing_day(testing_match.group(1), payload, self.store.team_scope(session), self._actor(session)))
                return
            add_measure = re.fullmatch(rf"/api/players/({ID_RE})/measurements", path)
            if add_measure:
                send_json(self, 201, self.store.add_measurements(add_measure.group(1), payload, self.store.team_scope(session), self._actor(session)))
                return
            undo_promote = re.fullmatch(rf"/api/teams/({ID_RE})/undo-promote", path)
            if undo_promote:
                send_json(self, 200, self.store.undo_promote_team(undo_promote.group(1)))
                return
            promote_match = re.fullmatch(rf"/api/teams/({ID_RE})/promote", path)
            if promote_match:
                send_json(self, 201, self.store.promote_team(promote_match.group(1), payload))
                return
            if path == "/api/calendars":
                send_json(self, 201, self.store.add_calendar(payload))
                return
            if path == "/api/calendars/sync":
                send_json(self, 200, self.store.sync_all_calendars())
                return
            feed_sync = re.fullmatch(rf"/api/calendars/({ID_RE})/sync", path)
            if feed_sync:
                send_json(self, 200, self.store.sync_calendar(feed_sync.group(1)))
                return
            cal_match = re.fullmatch(rf"/api/teams/({ID_RE})/calendar/(sync|import)", path)
            if cal_match:
                if cal_match.group(2) == "sync":
                    send_json(self, 200, self.store.sync_team_calendar(cal_match.group(1)))
                else:
                    send_json(self, 200, self.store.import_team_calendar(cal_match.group(1), payload))
                return
            if path == "/api/events":
                send_json(self, 201, self.store.add_event(payload, self.store.team_scope(session)))
                return
            rsvp_match = re.fullmatch(rf"/api/events/({ID_RE})/rsvp", path)
            if rsvp_match:
                if session.get("role") != "player":
                    send_json(self, 403, {"error": "Only players answer for themselves"})
                    return
                send_json(
                    self,
                    200,
                    self.store.set_rsvp(rsvp_match.group(1), session.get("player_id", ""), payload.get("status")),
                )
                return
            if path == "/api/skills":
                send_json(self, 201, self.store.add_skill(payload.get("name")))
                return
            rating_match = re.fullmatch(
                r"/api/players/([a-zA-Z0-9_-]{8,64})/ratings", path
            )
            if rating_match:
                send_json(self, 201, self.store.add_rating(rating_match.group(1), payload))
                return
            note_match = re.fullmatch(r"/api/players/([a-zA-Z0-9_-]{8,64})/notes", path)
            if note_match:
                send_json(self, 201, self.store.add_note(note_match.group(1), payload))
                return
            activity_match = re.fullmatch(
                r"/api/players/([a-zA-Z0-9_-]{8,64})/activity", path
            )
            if activity_match:
                send_json(
                    self, 201, self.store.add_activity(activity_match.group(1), payload)
                )
                return
            drill_match = re.fullmatch(
                r"/api/players/([a-zA-Z0-9_-]{8,64})/drills", path
            )
            if drill_match:
                send_json(self, 201, self.store.add_drill(drill_match.group(1), payload))
                return
            if path == "/api/alarms":
                send_json(self, 201, self.store.add_alarm(payload, self.store.team_scope(session), self._actor(session)))
                return
            alarm_action = re.fullmatch(rf"/api/alarms/({ID_RE})/(nudge|send)", path)
            if alarm_action:
                alarm_id, action = alarm_action.groups()
                scope = self.store.team_scope(session)
                if action == "nudge":
                    send_json(self, 200, self.store.nudge_alarm(alarm_id, scope, self._actor(session)))
                else:
                    send_json(self, 200, self.store.send_alarm_now(alarm_id, scope))
                return
            if path == "/api/messages/family":
                send_json(self, 201, self.store.add_family_message(session, payload))
                return
            if path == "/api/channel/posts":
                send_json(self, 201, self.store.add_channel_post(session, payload))
                return
            if path in ("/api/channel/mute", "/api/channel/unmute"):
                result = self.store.set_channel_mute(session, payload, path.endswith("/mute"))
                self._log_subject = result["family"]
                send_json(self, 200, result)
                return
            if path in ("/api/channel/pin", "/api/channel/unpin"):
                send_json(self, 200, self.store.set_channel_pin(session, payload, path.endswith("/pin")))
                return
            if path == "/api/channel/seen":
                send_json(self, 200, self.store.mark_channel_seen(session, payload))
                return
            if path == "/api/messages/seen":
                if not session or session.get("role") == "player":
                    raise PermissionError("Not allowed")
                send_json(self, 200, {"marked": self.store.mark_replies_seen(
                    self._viewer_key(session), payload.get("ids"), self.store.team_scope(session), payload.get("threads"))})
                return
            if path == "/api/messages/delete":
                send_json(self, 200, {"deleted": self.store.delete_messages(payload.get("ids"))})
                return
            if path == "/api/messages":
                send_json(
                    self,
                    201,
                    self.store.add_message(payload, self.store.team_scope(session), self._actor(session), by_key=self._viewer_key(session)),
                )
                return
            if path == "/api/reports/saved":
                send_json(self, 201, self.store.add_saved_report(payload, self.store.team_scope(session), self._actor(session)))
                return
            if path == "/api/reports/schedules":
                send_json(self, 201, self.store.add_report_schedule(payload, self.store.team_scope(session), self._actor(session)))
                return
            schedule_run = re.fullmatch(rf"/api/reports/schedules/({ID_RE})/run", path)
            if schedule_run:
                send_json(self, 200, self.store.run_report_schedule(schedule_run.group(1), self.store.team_scope(session)))
                return
            if path == "/api/reports/send":
                send_json(
                    self,
                    200,
                    self.store.send_progress_reports(payload, self.store.team_scope(session), self._actor(session)),
                )
                return
            if path == "/api/delivery/test":
                send_json(self, 200, self.store.test_delivery(payload, self._actor(session)))
                return
            if path == "/api/delivery/bounces/check":
                send_json(self, 200, self.store.check_bounces())
                return
            if path == "/api/delivery/bounces/allow":
                send_json(self, 200, self.store.allow_bounced_address(payload))
                return
            if path == "/api/phone/tunnel":
                send_json(self, 200, self._tunnel_action(payload))
                return
            if path == "/api/backups/locations":
                send_json(self, 201, self.store.add_backup_location(payload))
                return
            if path == "/api/backups/run":
                entry = self.store.run_backup("manual", self._actor(session))
                if not entry.get("ok"):
                    send_json(self, 400, {"error": f"The backup didn't finish: {entry.get('error', '')}"})
                    return
                send_json(self, 200, {**self.store.backup_view(), "made": entry})
                return
            if path == "/api/backups/restore":
                source = self.store.backup_file(str(payload.get("name") or ""), str(payload.get("location") or ""))
                send_json(self, 200, self.store.restore_backup(source, str(payload.get("password") or ""), self._actor(session)))
                return
            summary_match = re.fullmatch(rf"/api/players/({ID_RE})/report-summary/(prompt|generate)", path)
            if summary_match:
                pid, action = summary_match.groups()
                scope = self.store.team_scope(session)
                if action == "prompt":
                    send_json(self, 200, self.store.report_summary_prompt(pid, payload, scope))
                else:
                    send_json(self, 200, self.store.generate_report_summary(pid, payload, scope, self._actor(session)))
                return
            if path == "/api/alarms/read":
                pid = session.get("player_id") if session else None
                if pid:
                    self.store.mark_all_alarms_read(pid)
                elif session and session.get("role") == "staff" and session.get("staff_id"):
                    self.store.mark_staff_alarms_read(session["staff_id"])
                send_json(self, 200, {"ok": True})
                return
            if path == "/api/messages/read":
                pid = session.get("player_id") if session else None
                if pid:
                    self.store.mark_all_messages_read(pid)
                elif session and session.get("role") != "player":
                    self.store.mark_staff_messages_read(self._viewer_key(session))
                send_json(self, 200, {"ok": True})
                return
            if path == "/api/alarms/acks/seen":
                if not session or session.get("role") == "player":
                    raise PermissionError("Only coaches and staff can do that")
                self.store.mark_alarm_acks_seen(self._viewer_key(session))
                send_json(self, 200, {"ok": True})
                return
            alarm_ack = re.fullmatch(rf"/api/alarms/({ID_RE})/ack", path)
            if alarm_ack:
                if session and session.get("role") == "staff" and session.get("staff_id"):
                    send_json(self, 200, self.store.acknowledge_alarm_staff(alarm_ack.group(1), session["staff_id"]))
                    return
                pid = self._family_player(session)
                by_role = "parent" if session.get("parent_contact_id") else "player"
                send_json(self, 200, self.store.acknowledge_alarm(alarm_ack.group(1), pid, session.get("parent_name", ""), by_role))
                return
            alarm_read = re.fullmatch(
                r"/api/alarms/([a-zA-Z0-9_-]{8,64})/read", path
            )
            if alarm_read:
                pid = session.get("player_id") if session else None
                if pid:
                    self.store.mark_alarm_read(alarm_read.group(1), pid)
                send_json(self, 200, {"ok": True})
                return
            family_msg = re.fullmatch(rf"/api/messages/({ID_RE})/family", path)
            if family_msg:
                pid = self._family_player(session)
                send_json(self, 200, self.store.set_family_message_state(family_msg.group(1), pid, payload.get("action")))
                return
            message_read = re.fullmatch(
                r"/api/messages/([a-zA-Z0-9_-]{8,64})/read", path
            )
            if message_read:
                pid = session.get("player_id") if session else None
                if pid:
                    self.store.mark_message_read(message_read.group(1), pid)
                elif session and session.get("role") != "player":
                    self.store.mark_staff_messages_read(self._viewer_key(session), message_read.group(1))
                send_json(self, 200, {"ok": True})
                return
            send_json(self, 404, {"error": "Not found"})
        except PermissionError as exc:
            send_json(self, 403, {"error": str(exc)})
        except KeyError as exc:
            send_json(self, 404, {"error": str(exc)})
        except ValueError as exc:
            send_json(self, 400, {"error": str(exc)})

    def do_PUT(self) -> None:
        session, perm, ok = self._guard()
        if not ok:
            return
        if not self._require_csrf(session, perm):
            return
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            payload = json_body(self)
            if path == "/api/fees" or path.startswith("/api/fees/"):
                self._handle_fees_write("PUT", path, payload, session)
                return
            if self._handle_tryouts_write("PUT", path, payload, session):
                return
            if self._handle_tryout_templates_write("PUT", path, payload, session):
                return
            note_edit = re.fullmatch(rf"/api/notes/({ID_RE})", path)
            if note_edit:
                send_json(self, 200, self.store.update_note(note_edit.group(1), payload))
                return
            drill_edit = re.fullmatch(rf"/api/players/({ID_RE})/drills/({ID_RE})", path)
            if drill_edit:
                send_json(self, 200, self.store.update_drill(drill_edit.group(1), drill_edit.group(2), payload))
                return
            if self._handle_goals_write("PUT", path, payload, session):
                return
            if path == "/api/branding":
                send_json(self, 200, self.store.update_branding(payload, self._actor(session)))
                return
            saved_match = re.fullmatch(rf"/api/reports/saved/({ID_RE})", path)
            if saved_match:
                send_json(self, 200, self.store.update_saved_report(saved_match.group(1), payload, self.store.team_scope(session)))
                return
            schedule_match = re.fullmatch(rf"/api/reports/schedules/({ID_RE})", path)
            if schedule_match:
                send_json(self, 200, self.store.update_report_schedule(schedule_match.group(1), payload, self.store.team_scope(session)))
                return
            edit_match = re.fullmatch(rf"/api/messages/({ID_RE})", path)
            if edit_match:
                send_json(self, 200, self.store.edit_message(
                    edit_match.group(1), payload, self.store.team_scope(session), self._actor(session), self._viewer_key(session)))
                return
            chan_edit = re.fullmatch(rf"/api/channel/posts/({ID_RE})", path)
            if chan_edit:
                send_json(self, 200, self.store.edit_channel_post(session, chan_edit.group(1), payload))
                return
            pin_match = re.fullmatch(rf"/api/messages/({ID_RE})/pin", path)
            if pin_match:
                send_json(self, 200, self.store.set_message_pinned(pin_match.group(1), payload.get("pinned")))
                return
            archive_match = re.fullmatch(rf"/api/messages/({ID_RE})/archive", path)
            if archive_match:
                send_json(self, 200, self.store.set_message_archived(archive_match.group(1), payload.get("archived")))
                return
            contact_login = re.fullmatch(rf"/api/contacts/({ID_RE})/login", path)
            if contact_login:
                send_json(
                    self,
                    200,
                    self.store.set_contact_login(contact_login.group(1), payload.get("username"), payload.get("password")),
                )
                return
            contact_match = re.fullmatch(rf"/api/contacts/({ID_RE})", path)
            if contact_match:
                send_json(
                    self,
                    200,
                    self.store.update_contact(
                        contact_match.group(1),
                        payload,
                        self._actor(session),
                        session_is_admin(session),
                        self.store.team_scope(session),
                    ),
                )
                return
            family_match = re.fullmatch(rf"/api/family/({ID_RE})", path)
            if family_match:
                send_json(
                    self,
                    200,
                    self.store.update_family_contact(self._family_player(session), family_match.group(1), payload),
                )
                return
            skills_match = re.fullmatch(rf"/api/players/({ID_RE})/skills", path)
            if skills_match:
                send_json(self, 200, self.store.set_player_skills(skills_match.group(1), payload))
                return
            stats_match = re.fullmatch(r"/api/players/([a-zA-Z0-9_-]{8,64})/stats", path)
            if stats_match:
                send_json(self, 200, self.store.update_stats(stats_match.group(1), payload))
                return
            login_match = re.fullmatch(r"/api/players/([a-zA-Z0-9_-]{8,64})/login", path)
            if login_match:
                member = self.store.set_player_login(
                    login_match.group(1),
                    payload.get("username"),
                    payload.get("password"),
                )
                send_json(self, 200, member)
                return
            player_match = re.fullmatch(r"/api/players/([a-zA-Z0-9_-]{8,64})", path)
            if player_match:
                send_json(self, 200, self.store.update_player(player_match.group(1), payload, self._actor(session)))
                return
            staff_pw_match = re.fullmatch(
                r"/api/staff/([a-zA-Z0-9_-]{8,64})/password", path
            )
            if staff_pw_match:
                self._require_site_admin_for_staff(session, staff_pw_match.group(1))
                member = self.store.set_staff_password(
                    staff_pw_match.group(1), payload.get("password")
                )
                send_json(self, 200, member)
                return
            staff_match = re.fullmatch(r"/api/staff/([a-zA-Z0-9_-]{8,64})", path)
            if staff_match:
                was = self.store.staff_site_admin(staff_match.group(1))
                member = self.store.update_staff(staff_match.group(1), payload, by_site_admin=session_is_site_admin(session))
                self.session_manager.set_staff_access(member["id"], member.get("access_level", ""), member["site_admin"])
                if member["site_admin"] != was:
                    action = "Gave the Site admin role" if member["site_admin"] else "Removed the Site admin role"
                    self.store.support.activity(*self._support_who(session), action, member.get("name", ""))
                send_json(self, 200, member)
                return
            if path == "/api/team":
                send_json(self, 200, {"team": self.store.set_team(payload)})
                return
            type_match = re.fullmatch(rf"/api/measurement-types/({ID_RE})", path)
            if type_match:
                send_json(self, 200, self.store.update_metric_type(type_match.group(1), payload))
                return
            avg_match = re.fullmatch(rf"/api/teams/({ID_RE})/measurement-settings", path)
            if avg_match:
                send_json(self, 200, self.store.set_metric_avg_visibility(avg_match.group(1), payload, self.store.team_scope(session)))
                return
            edit_measure = re.fullmatch(rf"/api/players/({ID_RE})/measurements/({ID_RE})", path)
            if edit_measure:
                send_json(self, 200, self.store.update_measurement(edit_measure.group(1), edit_measure.group(2), payload, self.store.team_scope(session)))
                return
            team_match = re.fullmatch(rf"/api/teams/({ID_RE})", path)
            if team_match:
                send_json(self, 200, self.store.update_team(team_match.group(1), payload))
                return
            cal_match = re.fullmatch(rf"/api/teams/({ID_RE})/calendar", path)
            if cal_match:
                send_json(self, 200, self.store.set_team_calendar(cal_match.group(1), payload))
                return
            feed_match = re.fullmatch(rf"/api/calendars/({ID_RE})", path)
            if feed_match:
                send_json(self, 200, self.store.update_calendar(feed_match.group(1), payload))
                return
            if path == "/api/calendar-sync":
                send_json(self, 200, self.store.update_calendar_settings(payload))
                return
            if path == "/api/ai":
                send_json(self, 200, self.store.update_ai_settings(payload))
                return
            if path == "/api/cards":
                send_json(self, 200, self.store.update_card_settings(payload))
                return
            if path == "/api/cards/canva":
                send_json(self, 200, self.store.save_canva_app(payload))
                return
            if path == "/api/delivery":
                send_json(self, 200, self.store.update_delivery_settings(payload))
                return
            if path == "/api/backups":
                send_json(self, 200, self.store.update_backup_settings(payload))
                return
            summary_save = re.fullmatch(rf"/api/players/({ID_RE})/report-summary", path)
            if summary_save:
                send_json(
                    self, 200,
                    self.store.save_report_summary(summary_save.group(1), payload, self.store.team_scope(session), self._actor(session)),
                )
                return
            account_match = re.fullmatch(rf"/api/social/accounts/({ID_RE})", path)
            if account_match:
                send_json(self, 200, self.store.update_social_account(account_match.group(1), payload, self.store.team_scope(session)))
                return
            social_match = re.fullmatch(rf"/api/social/({ID_RE})", path)
            if social_match:
                send_json(self, 200, self.store.update_social_post(social_match.group(1), payload, self.store.team_scope(session)))
                return
            shop_match = re.fullmatch(rf"/api/store/({ID_RE})", path)
            if shop_match:
                send_json(
                    self, 200,
                    self.store.update_store_entry(shop_match.group(1), payload, self.store.team_scope(session), self._actor(session)),
                )
                return
            cat_match = re.fullmatch(rf"/api/resources/categories/({CATEGORY_ID_RE})", path)
            if cat_match:
                result = self.store.rename_resource_category(cat_match.group(1), payload)
                self._log_subject = f"{result['old_label']} → {result['category']['label']}"
                send_json(self, 200, result)
                return
            res_match = re.fullmatch(rf"/api/resources/({ID_RE})", path)
            if res_match:
                send_json(
                    self, 200,
                    self.store.update_resource(res_match.group(1), payload, self.store.team_scope(session)),
                )
                return
            prog_match = re.fullmatch(rf"/api/programs/({ID_RE})", path)
            if prog_match:
                send_json(self, 200, self.store.update_program(prog_match.group(1), payload, self.store.team_scope(session)))
                return
            plan_put = re.fullmatch(rf"/api/practice-plans/({ID_RE})(/review)?", path)
            if plan_put:
                scope = self.store.team_scope(session)
                if plan_put.group(2):
                    send_json(self, 200, self.store.review_practice_plan(plan_put.group(1), payload, scope, self._actor(session)))
                else:
                    send_json(self, 200, self.store.update_practice_plan(plan_put.group(1), payload, scope))
                return
            event_match = re.fullmatch(rf"/api/events/({ID_RE})", path)
            if event_match:
                send_json(
                    self,
                    200,
                    self.store.update_event(event_match.group(1), payload, self.store.team_scope(session)),
                )
                return
            send_json(self, 404, {"error": "Not found"})
        except PermissionError as exc:
            send_json(self, 403, {"error": str(exc)})
        except KeyError as exc:
            send_json(self, 404, {"error": str(exc)})
        except ValueError as exc:
            send_json(self, 400, {"error": str(exc)})

    def do_DELETE(self) -> None:
        session, perm, ok = self._guard()
        if not ok:
            return
        if not self._require_csrf(session, perm):
            return
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            if path == "/api/fees" or path.startswith("/api/fees/"):
                self._handle_fees_write("DELETE", path, {}, session)
                return
            if self._handle_tryouts_write("DELETE", path, {}, session):
                return
            if self._handle_tryout_templates_write("DELETE", path, {}, session):
                return
            if self._handle_goals_write("DELETE", path, {}, session):
                return
            if path == "/api/branding":
                send_json(self, 200, self.store.reset_branding(self._actor(session)))
                return
            saved_match = re.fullmatch(rf"/api/reports/saved/({ID_RE})", path)
            if saved_match:
                self.store.delete_saved_report(saved_match.group(1), self.store.team_scope(session))
                send_json(self, 200, {"ok": True})
                return
            schedule_match = re.fullmatch(rf"/api/reports/schedules/({ID_RE})", path)
            if schedule_match:
                self.store.delete_report_schedule(schedule_match.group(1), self.store.team_scope(session))
                send_json(self, 200, {"ok": True})
                return
            feed_match = re.fullmatch(rf"/api/calendars/({ID_RE})", path)
            if feed_match:
                games = parse_qs(parsed.query).get("games", [""])[0]
                send_json(self, 200, self.store.delete_calendar(feed_match.group(1), delete_games=games == "delete"))
                return
            backup_location = re.fullmatch(rf"/api/backups/locations/({ID_RE})", path)
            if backup_location:
                send_json(self, 200, self.store.remove_backup_location(backup_location.group(1)))
                return
            brand_image = re.fullmatch(r"/api/branding/(logo|logo_light|icon)", path)
            if brand_image:
                send_json(self, 200, self.store.remove_brand_image(brand_image.group(1), self._actor(session)))
                return
            contact_login = re.fullmatch(rf"/api/contacts/({ID_RE})/login", path)
            if contact_login:
                send_json(self, 200, self.store.clear_contact_login(contact_login.group(1)))
                return
            contact_match = re.fullmatch(rf"/api/contacts/({ID_RE})", path)
            if contact_match:
                self.store.delete_contact(
                    contact_match.group(1), session_is_admin(session), self.store.team_scope(session)
                )
                send_json(self, 200, {"ok": True})
                return
            family_match = re.fullmatch(rf"/api/family/({ID_RE})", path)
            if family_match:
                self.store.remove_family_contact(self._family_player(session), family_match.group(1))
                send_json(self, 200, {"ok": True})
                return
            login_match = re.fullmatch(
                r"/api/players/([a-zA-Z0-9_-]{8,64})/login", path
            )
            if login_match:
                send_json(self, 200, self.store.clear_player_login(login_match.group(1)))
                return
            player_match = re.fullmatch(r"/api/players/([a-zA-Z0-9_-]{8,64})", path)
            if player_match:
                self.store.delete_player(player_match.group(1))
                send_json(self, 200, {"ok": True})
                return
            note_match = re.fullmatch(r"/api/notes/([a-zA-Z0-9_-]{8,64})", path)
            if note_match:
                self.store.delete_note(note_match.group(1))
                send_json(self, 200, {"ok": True})
                return
            drill_match = re.fullmatch(
                r"/api/players/([a-zA-Z0-9_-]{8,64})/drills/([a-zA-Z0-9_-]{8,64})",
                path,
            )
            if drill_match:
                self.store.delete_drill(drill_match.group(1), drill_match.group(2))
                send_json(self, 200, {"ok": True})
                return
            staff_pw_match = re.fullmatch(
                r"/api/staff/([a-zA-Z0-9_-]{8,64})/password", path
            )
            if staff_pw_match:
                self._require_site_admin_for_staff(session, staff_pw_match.group(1))
                member = self.store.clear_staff_password(staff_pw_match.group(1))
                self.session_manager.destroy_account("staff", member["id"])
                send_json(self, 200, member)
                return
            staff_match = re.fullmatch(r"/api/staff/([a-zA-Z0-9_-]{8,64})", path)
            if staff_match:
                self._require_site_admin_for_staff(session, staff_match.group(1))
                self.store.delete_staff(staff_match.group(1))
                self.session_manager.destroy_account("staff", staff_match.group(1))
                send_json(self, 200, {"ok": True})
                return
            alarm_match = re.fullmatch(r"/api/alarms/([a-zA-Z0-9_-]{8,64})", path)
            if alarm_match:
                self.store.delete_alarm(alarm_match.group(1), self.store.team_scope(session))
                send_json(self, 200, {"ok": True})
                return
            chan_delete = re.fullmatch(rf"/api/channel/posts/({ID_RE})", path)
            if chan_delete:
                result = self.store.delete_channel_post(session, chan_delete.group(1))
                self._log_subject = result["subject"]
                send_json(self, 200, {"ok": True})
                return
            message_match = re.fullmatch(r"/api/messages/([a-zA-Z0-9_-]{8,64})", path)
            if message_match:
                self.store.delete_message(message_match.group(1))
                send_json(self, 200, {"ok": True})
                return
            drop_type = re.fullmatch(rf"/api/measurement-types/({ID_RE})", path)
            if drop_type:
                send_json(self, 200, self.store.delete_metric_type(drop_type.group(1)))
                return
            drop_measure = re.fullmatch(rf"/api/players/({ID_RE})/measurements/({ID_RE})", path)
            if drop_measure:
                send_json(self, 200, self.store.delete_measurement(drop_measure.group(1), drop_measure.group(2), self.store.team_scope(session)))
                return
            team_match = re.fullmatch(rf"/api/teams/({ID_RE})", path)
            if team_match:
                self.store.delete_team(team_match.group(1))
                send_json(self, 200, {"ok": True})
                return
            event_match = re.fullmatch(rf"/api/events/({ID_RE})", path)
            if event_match:
                self.store.delete_event(event_match.group(1), self.store.team_scope(session))
                send_json(self, 200, {"ok": True})
                return
            if path == "/api/resources/deleted":
                library = parse_library(parse_qs(parsed.query).get("library", [""])[0])
                send_json(
                    self, 200, {"removed": self.store.empty_deleted_resources(self.store.team_scope(session), library)}
                )
                return
            prog_match = re.fullmatch(rf"/api/programs/({ID_RE})", path)
            if prog_match:
                self.store.delete_program(prog_match.group(1), self.store.team_scope(session))
                send_json(self, 200, {"ok": True})
                return
            plan_del = re.fullmatch(rf"/api/practice-plans/({ID_RE})", path)
            if plan_del:
                self.store.delete_practice_plan(plan_del.group(1), self.store.team_scope(session))
                send_json(self, 200, {"ok": True})
                return
            notice_match = re.fullmatch(rf"/api/store/({ID_RE})/notify", path)
            if notice_match:
                send_json(self, 200, self.store.cancel_store_notice(notice_match.group(1), self.store.team_scope(session)))
                return
            if path == "/api/cards/canva":
                send_json(self, 200, self.store.canva_disconnect())
                return
            saved_match = re.fullmatch(rf"/api/cards/saved/({ID_RE})", path)
            if saved_match:
                send_json(self, 200, self.store.remove_saved_card(self._photo_player_id(session, saved_match.group(1))))
                return
            card_tpl = re.fullmatch(rf"/api/cards/templates/({ID_RE})", path)
            if card_tpl:
                send_json(self, 200, self.store.remove_card_template(card_tpl.group(1)))
                return
            photo_match = re.fullmatch(rf"/api/players/({ID_RE})/photo", path)
            if photo_match:
                send_json(self, 200, self.store.remove_player_photo(self._photo_player_id(session, photo_match.group(1))))
                return
            image_match = re.fullmatch(rf"/api/store/({ID_RE})/image", path)
            if image_match:
                send_json(self, 200, self.store.remove_store_image(image_match.group(1), self.store.team_scope(session)))
                return
            social_image = re.fullmatch(rf"/api/social/({ID_RE})/image", path)
            if social_image:
                send_json(self, 200, self.store.remove_social_image(social_image.group(1), self.store.team_scope(session)))
                return
            account_match = re.fullmatch(rf"/api/social/accounts/({ID_RE})", path)
            if account_match:
                self.store.delete_social_account(account_match.group(1), self.store.team_scope(session))
                send_json(self, 200, {"ok": True})
                return
            social_match = re.fullmatch(rf"/api/social/({ID_RE})", path)
            if social_match:
                self.store.delete_social_post(social_match.group(1), self.store.team_scope(session))
                send_json(self, 200, {"ok": True})
                return
            shop_match = re.fullmatch(rf"/api/store/({ID_RE})", path)
            if shop_match:
                self.store.delete_store_entry(shop_match.group(1), self.store.team_scope(session))
                send_json(self, 200, {"ok": True})
                return
            purge_match = re.fullmatch(rf"/api/resources/({ID_RE})/permanent", path)
            if purge_match:
                self.store.purge_resource(purge_match.group(1), self.store.team_scope(session))
                send_json(self, 200, {"ok": True})
                return
            res_match = re.fullmatch(rf"/api/resources/({ID_RE})", path)
            if res_match:
                send_json(
                    self, 200,
                    self.store.delete_resource(res_match.group(1), self.store.team_scope(session), self._actor(session)),
                )
                return
            send_json(self, 404, {"error": "Not found"})
        except PermissionError as exc:
            send_json(self, 403, {"error": str(exc)})
        except KeyError as exc:
            send_json(self, 404, {"error": str(exc)})
        except ValueError as exc:
            send_json(self, 400, {"error": str(exc)})


def _with_support_log(method):
    """Record unhandled errors in Site Admin → Support (and answer with a
    plain 500 instead of dropping the connection), and log successful
    changes as activity."""

    @functools.wraps(method)
    def run(self: IdevHandler) -> None:
        self._status = 0
        self._log_session = None
        try:
            method(self)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            raise
        except Exception as exc:
            path = urlparse(self.path).path
            self.store.support.error("Server", f"{self.command} {path}: {type(exc).__name__}: {exc}", traceback.format_exc())
            if not self._status:
                try:
                    send_json(self, 500, {"error": "Something went wrong. It was recorded in Site Admin → Support."})
                except OSError:
                    pass
            self.close_connection = True
            return
        try:
            self._log_change()
        except Exception as exc:  # the log must never break a request that worked
            print(f"Could not log activity: {exc}", flush=True)

    return run


for _name in ("do_GET", "do_POST", "do_PUT", "do_DELETE"):
    setattr(IdevHandler, _name, _with_support_log(getattr(IdevHandler, _name)))


def start_backup_scheduler(store: Store, seconds: float = BACKUP_SCHEDULER_SECONDS) -> threading.Thread:
    """Run Site Admin → Backups on its schedule. A run missed while the
    computer was off happens the next time idev starts."""

    def loop() -> None:
        while True:
            try:
                store.run_due_backup()
            except Exception as exc:  # keep the loop alive; the next pass retries
                store.support.error("Backups", f"Scheduled backup: {exc}", traceback.format_exc())
            time.sleep(seconds)

    thread = threading.Thread(target=loop, name="backup-scheduler", daemon=True)
    thread.start()
    return thread


class IdevServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address) -> None:
        # Phones and browsers open spare connections and drop them unused;
        # that isn't a fault, so only print real errors.
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError, ConnectionAbortedError, TimeoutError)):
            return
        super().handle_error(request, client_address)


def lan_addresses() -> list[str]:
    """This computer's addresses on the local network (Wi-Fi or Ethernet),
    best guess first."""
    found = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("10.254.254.254", 1))  # picks the outgoing interface; sends nothing
            found.append(probe.getsockname()[0])
    except OSError:
        pass
    try:
        found += [info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    except OSError:
        pass
    out: list[str] = []
    for address in found:
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            continue
        if ip.is_loopback or ip.is_link_local or ip.is_unspecified or address in out:
            continue
        out.append(address)
    return out[:4]


def public_link_origin(tunnel: public_tunnel.Tunnel | None) -> str:
    if PUBLIC_URL_ENV:
        return PUBLIC_URL_ENV
    return tunnel.public_url() if tunnel is not None else ""


def qr_rows(url: str) -> list[str]:
    return ["".join("1" if d else "0" for d in row) for row in qr_code.qr_matrix(url)]


def phone_view(port: int, admin_default: bool, tunnel: public_tunnel.Tunnel | None = None) -> dict:
    """Addresses a phone on the same network can open, each with its QR code,
    and the public link when a tunnel is running."""
    scheme = "https" if COOKIE_SECURE else "http"
    local_only = HOST in ("127.0.0.1", "localhost", "::1")
    addresses = []
    for address in [] if local_only else lan_addresses():
        url = f"{scheme}://{address}:{port}"
        addresses.append({"address": address, "url": url, "qr": qr_rows(url)})
    public = {"available": tunnel is not None, "fixed_url": PUBLIC_URL_ENV, "status": "off", "url": "", "error": "", "installed": False}
    if tunnel is not None:
        public.update(tunnel.view())
    link = PUBLIC_URL_ENV or public["url"]
    public["qr"] = qr_rows(link) if link else []
    return {"port": port, "local_only": local_only, "default_password": admin_default, "addresses": addresses, "public": public}


def make_server(
    store: Store,
    host: str = HOST,
    port: int = PORT,
    session_manager: SessionManager | None = None,
    rate_limiter: LoginRateLimiter | None = None,
    tunnel: public_tunnel.Tunnel | None = None,
) -> ThreadingHTTPServer:
    IdevHandler.store = store
    IdevHandler.tunnel = tunnel
    store.link_origin = lambda: public_link_origin(tunnel)
    IdevHandler.session_manager = session_manager or SessionManager()
    IdevHandler.rate_limiter = rate_limiter or LoginRateLimiter()
    IdevHandler.protocol_version = "HTTP/1.1"
    return IdevServer((host, port), IdevHandler)


def start_report_scheduler(store: Store, seconds: float = REPORT_SCHEDULER_SECONDS) -> threading.Thread:
    """Send scheduled progress reports. A send missed while the computer was
    off goes out the next time idev starts."""

    def loop() -> None:
        while True:
            try:
                store.run_due_report_schedules()
            except Exception as exc:  # keep the loop alive; the next pass retries
                store.support.error("Reports", f"Scheduled progress reports: {exc}", traceback.format_exc())
            time.sleep(seconds)

    thread = threading.Thread(target=loop, name="report-scheduler", daemon=True)
    thread.start()
    return thread


def start_calendar_sync(store: Store, seconds: float = CALENDAR_SCHEDULER_SECONDS) -> threading.Thread:
    """Refresh every linked GameChanger calendar as often as Site Admin →
    Calendar sync says (every few hours by default)."""

    def loop() -> None:
        while True:
            try:
                store.run_due_calendar_sync()
            except Exception as exc:  # keep the loop alive; the next pass retries
                store.support.error("GameChanger", f"Scheduled sync: {exc}", traceback.format_exc())
            time.sleep(seconds)

    thread = threading.Thread(target=loop, name="calendar-sync", daemon=True)
    thread.start()
    return thread


def start_bounce_checker(store: Store, seconds: float = BOUNCE_SCHEDULER_SECONDS) -> threading.Thread:
    """Read bounce reports from the sending mailbox once an hour."""

    def loop() -> None:
        while True:
            try:
                store.run_due_bounce_check()
            except Exception as exc:  # keep the loop alive; the next pass retries
                store.support.error("Email", f"Bounce check: {exc}", traceback.format_exc())
            time.sleep(seconds)

    thread = threading.Thread(target=loop, name="bounce-checker", daemon=True)
    thread.start()
    return thread


def start_store_scheduler(store: Store, seconds: float = STORE_SCHEDULER_SECONDS) -> threading.Thread:
    """Send scheduled Team store notices and reminders when they come due."""

    def loop() -> None:
        while True:
            try:
                store.deliver_due_store_notices()
            except Exception as exc:  # keep the loop alive; the next pass retries
                store.support.error("Team store", f"Scheduled notices: {exc}", traceback.format_exc())
            try:
                store.deliver_due_alarms()
            except Exception as exc:
                store.support.error("Reminders", f"Scheduled reminders: {exc}", traceback.format_exc())
            try:
                store.deliver_fee_reminders()
            except Exception as exc:
                store.support.error("Fees", f"Fee reminders: {exc}", traceback.format_exc())
            try:
                store.deliver_checkin_prompts()
                store.check_goals_reached()
            except Exception as exc:
                store.support.error("Check-ins", f"Scheduled check-ins: {exc}", traceback.format_exc())
            time.sleep(seconds)

    thread = threading.Thread(target=loop, name="store-scheduler", daemon=True)
    thread.start()
    return thread


def main() -> None:
    if not DATA_FROM_ENV and migrate_legacy_data(DATA_PATH):
        print(f"Moved your data to {DATA_PATH.parent}", flush=True)
    elif not DATA_FROM_ENV and LEGACY_DATA_PATH.is_file():
        print(
            f"Note: ignoring {LEGACY_DATA_PATH} because your data is already in {DATA_PATH.parent}",
            flush=True,
        )
    data_lock = instance_config.lock_data_folder(DATA_PATH.parent)
    if data_lock is None:
        raise SystemExit(
            f"Another copy of {APP_NAME} is already using {DATA_PATH.parent}. "
            "Give each organization its own data_folder in instance.json."
        )
    store = Store(DATA_PATH)
    store.seed_demo_if_empty()
    store.seed_starter_resources()
    store.seed_drill_library()
    store.purge_expired_resources()
    generated_password = store.ensure_admin_password(ADMIN_PASSWORD_ENV)
    tunnel = public_tunnel.Tunnel(DATA_PATH.parent / "tools", PORT)
    server = make_server(store, HOST, PORT, tunnel=tunnel)
    start_calendar_sync(store)
    start_store_scheduler(store)
    start_backup_scheduler(store)
    start_report_scheduler(store)
    start_bounce_checker(store)
    running = f"{APP_NAME} for {INSTANCE_NAME}" if INSTANCE_NAME else APP_NAME
    print(f"{running} is running at http://127.0.0.1:{PORT}", flush=True)
    print(f"Your data is saved in {DATA_PATH}", flush=True)
    if generated_password:
        print("", flush=True)
        print("First-time setup. Sign in with this one-time password:", flush=True)
        print(f"    username: {ADMIN_USERNAME}", flush=True)
        print(f"    password: {generated_password}", flush=True)
        print("You'll choose your own password right after. Until you do,", flush=True)
        print(f"a new one-time password is printed each time {APP_NAME} starts.", flush=True)
        print("", flush=True)
    elif store.admin_setup_needed():
        print("", flush=True)
        print(f"The coach password is still the old default. Sign in as {ADMIN_USERNAME}", flush=True)
        print("and you'll be asked to choose a new one.", flush=True)
        print("", flush=True)
    print("Press Ctrl+C to stop.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print(f"\nStopping {APP_NAME}.", flush=True)
    finally:
        tunnel.stop()
        server.server_close()
        data_lock.close()


if __name__ == "__main__":
    main()
