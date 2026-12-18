"""Seed a fictional club (Riverbend Fastpitch) through the real API.

Every name, number and address is made up. Dates are relative to TODAY so the
schedule always shows a busy week."""
import datetime as dt
import json

TODAY = dt.date.today()


def day(n):
    return (TODAY + dt.timedelta(days=n)).isoformat()


def logo_png(page, label="RIVERBEND"):
    svg = f"""<svg xmlns='http://www.w3.org/2000/svg' width='480' height='140' viewBox='0 0 480 140'>
<g fill='none' stroke='#22d3ee' stroke-width='9' stroke-linecap='round'><path d='M14 96c22-34 44 34 66 0s44 34 66 0'/><path d='M14 62c22-34 44 34 66 0s44 34 66 0' stroke='#38bdf8' opacity='.7'/></g>
<text x='170' y='84' font-family='Arial Black,Arial,sans-serif' font-weight='900' font-size='54' fill='#ffffff'>{label}</text>
<text x='172' y='116' font-family='Arial,sans-serif' font-size='23' letter-spacing='9' fill='#94a3b8'>FASTPITCH</text></svg>"""
    page.set_content(f"<body style='margin:0;background:transparent'>{svg}</body>")
    return page.locator("svg").screenshot(omit_background=True)


def placeholder_images(page):
    """A made-up "Your Team" logo and icon, so screens of a brand-new site
    don't show any real club's name or logo."""
    mark = ("<path d='M{x} {y}h{w}v{h1}l-{half} {h2}l-{half} -{h2}z' fill='#1e293b' stroke='#60a5fa' stroke-width='{s}' stroke-linejoin='round'/>"
            "<path d='M{cx} {sy}l{a} {b}h{c}l-{d} {e}l{f} {g}l-{h} -{i}l-{h} {i}l{f} -{g}l-{d} -{e}h{c}z' fill='#93c5fd'/>")
    def shield(x, y, w, s):
        half, h1, h2 = w / 2, w * 0.62, w * 0.42
        cx, sy, k = x + half, y + w * 0.16, w / 100
        return mark.format(x=x, y=y, w=w, h1=h1, h2=h2, half=half, s=s, cx=cx, sy=sy,
                           a=7.5 * k, b=15 * k, c=16.5 * k, d=13.5 * k, e=10 * k, f=5 * k, g=16 * k, h=13.5 * k, i=9.5 * k)
    logo = f"""<svg xmlns='http://www.w3.org/2000/svg' width='420' height='300' viewBox='0 0 420 300'>{shield(150, 10, 120, 8)}
<text x='210' y='236' text-anchor='middle' font-family='Arial Black,Arial,sans-serif' font-weight='900' font-size='58' fill='#ffffff'>YOUR TEAM</text>
<text x='210' y='278' text-anchor='middle' font-family='Arial,sans-serif' font-size='24' letter-spacing='9' fill='#94a3b8'>SPORTS CLUB</text></svg>"""
    icon = f"""<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160' viewBox='0 0 160 160'><rect width='160' height='160' rx='34' fill='#1d4ed8'/>{shield(30, 22, 100, 8)}</svg>"""
    images = []
    for svg in (logo, icon):
        page.set_content(f"<body style='margin:0;background:transparent'>{svg}</body>")
        images.append(page.locator("svg").screenshot(omit_background=True))
    return images


def placeholder_brand(store, logo, icon):
    """Give a new data file the "Your Team" name, logo and a plain blue sign-in page."""
    store.set_brand_image("logo", logo)
    store.set_brand_image("icon", icon)
    store.update_branding({
        "club_name": "Your Team", "primary": "#3b82f6", "secondary": "#34d399", "accent": "#7dd3fc", "mode": "dark",
        "login": {"bg": "#050b1a", "panel": "#0b1530", "text": "#eaf2ff", "start": "#7dd3fc", "mid": "#3b82f6",
                  "end": "#6366f1", "embers": "calm", "logo_anim": "fade"},
    })


def seed(p, base):
    api = p.api
    out = {}

    def ok(label, r):
        if isinstance(r, dict) and r.get("error"):
            print("SEED FAIL", label, r)
        return r

    listing = api('GET', '/api/players')
    for sample in (listing if isinstance(listing, list) else listing.get('players', [])):
        api('DELETE', f"/api/players/{sample['id']}")
    csrf = p.request.get(base + "/api/session").json().get("csrf", "")
    pg = p.context.browser.new_page()
    png = logo_png(pg)
    pg.set_content("<body style='margin:0;background:transparent'><svg xmlns='http://www.w3.org/2000/svg' width='160' height='160' viewBox='0 0 160 160'><rect width='160' height='160' rx='34' fill='#0e7490'/><g fill='none' stroke='#fff' stroke-width='13' stroke-linecap='round'><path d='M26 104c18-30 36 30 54 0s36 30 54 0'/><path d='M26 62c18-30 36 30 54 0s36 30 54 0' opacity='.75'/></g></svg></body>")
    icon = pg.locator("svg").screenshot(omit_background=True)
    pg.close()
    for kind, data in (("logo", png), ("icon", icon)):
        r = p.request.post(base + f"/api/branding/{kind}", data=data, headers={"X-CSRF-Token": csrf, "Content-Type": "image/png"})
        if not r.ok:
            print("SEED FAIL logo", kind, r.status, r.text()[:100])
    ok("brand", api("PUT", "/api/branding", '{"club_name":"Riverbend Fastpitch","primary":"#0e7490","secondary":"#f59e0b","accent":"#22d3ee","mode":"dark"}'))
    teams = ok("teams", api("GET", "/api/teams"))
    first = teams[0] if isinstance(teams, list) else teams["teams"][0]
    ok("team1", api("PUT", f"/api/teams/{first['id']}", json.dumps({"name": "Riverbend 12U", "sport": "Softball", "season": "Spring", "year": 2027, "age_bracket": "12u"})))
    t2 = ok("team2", api("POST", "/api/teams", json.dumps({"name": "Riverbend 14U", "sport": "Softball", "season": "Spring", "year": 2027, "age_bracket": "14u"})))
    out["team1"], out["team2"] = first["id"], t2.get("id")

    names12 = [("Maya Torres", "Pitcher", 7), ("Ella Brooks", "Shortstop", 2), ("Nora Patel", "Catcher", 12), ("Ivy Chen", "Center Field", 21),
               ("Zoe Mitchell", "First Base", 9), ("Lila Okafor", "Second Base", 4), ("Ruby Nguyen", "Third Base", 15), ("Hazel Dunn", "Left Field", 30)]
    names14 = [("Avery Collins", "Pitcher", 11), ("Sienna Ruiz", "Shortstop", 3), ("Piper Walsh", "Catcher", 22), ("Quinn Foster", "Center Field", 8)]
    players = []
    for team, rows in ((first["id"], names12), (t2["id"], names14)):
        for name, pos, num in rows:
            r = ok(name, api("POST", "/api/players", json.dumps({"name": name, "position": pos, "number": num, "team_id": team})))
            players.append(r)
    out["players"] = players

    skills = ok("skills", api("GET", "/api/skills"))
    skills = skills if isinstance(skills, list) else skills.get("skills", [])
    out["skills"] = skills
    for i, pl in enumerate(players):
        for si, sk in enumerate(skills[:8]):
            base_score = 2 + ((i * 3 + si * 5) % 3)
            ok("rating", api("POST", f"/api/players/{pl['id']}/ratings", json.dumps({"skill_id": sk["id"], "score": min(5, base_score + (1 if (i + si) % 4 == 0 else 0))})))
    return out


def seed_more(p, out):
    api = p.api
    def ok(label, r):
        if isinstance(r, dict) and r.get("error"):
            print("SEED FAIL", label, r)
        return r
    t1, t2 = out["team1"], out["team2"]
    ev = [
        ("practice", "Pitching and catching", 1, "17:30", "18:45", "Riverbend Park, Field 2", t1),
        ("game", "vs. Lakeside Lightning", 3, "10:00", "11:30", "Eastside Complex, Field 4", t1),
        ("practice", "Team practice", 2, "18:00", "19:30", "Riverbend Park, Field 1", t2),
        ("tournament", "Winter Classic", 9, "08:00", "17:00", "Valley Sports Park", t1),
        ("scrimmage", "Scrimmage vs. Harbor FC", 5, "09:00", "10:30", "Riverbend Park, Field 1", t2),
        ("training", "Hitting lab", 6, "16:00", "17:00", "Indoor facility", t1),
    ]
    out["events"] = []
    for kind, title, d, s, e, loc, team in ev:
        out["events"].append(ok("event", api("POST", "/api/events", json.dumps({"type": kind, "title": title, "date": day(d), "start_time": s, "end_time": e, "location": loc, "team_id": team}))))
    ok("staff", api("POST", "/api/staff", json.dumps({"name": "Jordan Reyes", "role": "Assistant Coach", "access_level": "Manager", "team_ids": [t1], "email": "jordan@example.com", "phone": "5555550142"})))
    ok("staff2", api("POST", "/api/staff", json.dumps({"name": "Sam Alvarez", "role": "Pitching Coach", "access_level": "Assistant", "team_ids": [t1, t2]})))
    fam = [("Carlos Torres", "Father", "5555550111", "carlos.torres@example.com", 0), ("Dana Brooks", "Mother", "5555550112", "dana.brooks@example.com", 1), ("Priya Patel", "Mother", "5555550113", "priya.patel@example.com", 2)]
    for name, rel, ph, em, idx in fam:
        ok("family", api("POST", "/api/contacts", json.dumps({"kind": "family", "player_ids": [out["players"][idx]["id"]], "first_name": name.split()[0], "last_name": name.split()[1], "relationship": rel, "phone": ph, "email": em, "primary": True, "by_email": True})))
    ok("outside", api("POST", "/api/contacts", json.dumps({"kind": "outside", "name": "Lena Hart", "organization": "Valley Youth Softball League", "category": "League official", "email": "lena@example.com", "team_ids": []})))
    ok("res", api("POST", "/api/resources", json.dumps({"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "title": "Fastpitch hitting fundamentals", "category": "training", "team_id": ""})))
    ok("store", api("POST", "/api/store", json.dumps({"kind": "item", "title": "Spirit wear order", "category": "uniforms", "url": "https://example.com/riverbend-spirit", "price": "$38", "deadline": day(10), "notes": "Hoodies and tees. Order by the deadline.", "all": True})))
    ok("fund", api("POST", "/api/store", json.dumps({"kind": "fundraiser", "title": "Winter donation drive", "goal": "2500", "raised": "900", "starts": day(-5), "ends": day(30), "url": "https://example.com/riverbend-donate", "team_ids": [t1, t2]})))
    ok("tryout", api("POST", "/api/tryouts", json.dumps({"name": "Spring 12U tryouts", "date": day(21), "location": "Riverbend Park, Field 2"})))
    ok("fee", api("POST", "/api/fees", json.dumps({"title": "Spring dues", "kind": "dues", "target": "team", "team_id": t1, "amount": "240", "installments": [{"due": day(14), "amount": "120"}, {"due": day(45), "amount": "120"}]})))
    ok("msg", api("POST", "/api/messages", json.dumps({"audience": "team", "team_id": t1, "body": "Practice moved to Field 2 on Friday. Bring water and your glove. See you there!"})))
    ok("alarm", api("POST", "/api/alarms", json.dumps({"text": "Bring signed waivers to Saturday's game", "target": "team", "team_id": t1})))


def seed_depth(p, out):
    """Make the development screens look lived in: repeat ratings, measurements
    on two dates, game stats, coach notes, team goals and a scored tryout."""
    api = p.api

    def ok(label, r):
        if isinstance(r, dict) and r.get("error"):
            print("SEED FAIL", label, r)
        return r

    players, skills = out["players"], out["skills"][:8]
    for i, pl in enumerate(players):
        for si, sk in enumerate(skills):
            if (i + si) % 3 != 0:
                continue
            step = 1 if (i + si) % 2 == 0 else 0.5
            ok("rerate", api("POST", f"/api/players/{pl['id']}/ratings", json.dumps({"skill_id": sk["id"], "score": min(5, 3 + step + ((i * si) % 2) * 0.5)})))

    types = ok("types", api("GET", "/api/measurement-types"))
    keys = [t["key"] for t in (types if isinstance(types, list) else types.get("types", types.get("measurements", [])))]
    out["metric_keys"] = keys
    pick = keys[:3]
    for team_id, group in ((out["team1"], players[:8]), (out["team2"], players[8:])):
        for when, bump in ((day(-60), 0), (day(-21), 1)):
            rows = []
            for i, pl in enumerate(group):
                rows.append({"player_id": pl["id"], "values": {k: round(base_value(k) + i * 0.8 + bump * 2.5, 1) for k in pick}})
            ok("testing", api("POST", f"/api/teams/{team_id}/testing-day", json.dumps({"date": when, "rows": rows})))

    for i, pl in enumerate(players):
        gp = 14 + i % 3
        ab = 38 + i * 2
        h = 10 + (i * 3) % 9
        ok("stats", api("PUT", f"/api/players/{pl['id']}/stats", json.dumps({
            "gp": gp, "pa": ab + 6, "ab": ab, "h": h, "doubles": 2 + i % 4, "triples": i % 2, "hr": i % 3, "r": 8 + i, "rbi": 6 + i % 7,
            "bb": 4 + i % 5, "so": 6 + i % 6, "sb": 2 + i % 5, "inn": 70 + i * 3, "po": 30 + i * 4, "a": 12 + i % 6, "e": i % 4, "dp": i % 3})))

    notes = [
        ("Maya Torres", "Locked in on the change-up this week. Keep the same arm speed and let the grip do the work."),
        ("Ella Brooks", "Great first-step reads at short. Next goal: quicker transfer on double plays."),
        ("Nora Patel", "Blocking balls in the dirt is much better. Work on framing low strikes."),
    ]
    byname = {p_["name"]: p_ for p_ in players}
    for name, text in notes:
        if name in byname:
            ok("note", api("POST", f"/api/players/{byname[name]['id']}/notes", json.dumps({"text": text})))

    ok("goal-team", api("POST", "/api/goals/team", json.dumps({"team_id": out["team1"], "kind": "metric", "metric_key": pick[0], "target": round(base_value(pick[0]) + 14, 1), "due": day(45)})))
    if skills:
        ok("goal-skill", api("POST", f"/api/players/{players[0]['id']}/goals", json.dumps({"kind": "skill", "skill_id": skills[0]["id"], "target": 4.5, "title": "Reach a 4.5 in " + skills[0].get("name", "hitting"), "due": day(60)})))
        ok("goal-free", api("POST", f"/api/players/{players[1]['id']}/goals", json.dumps({"kind": "free", "title": "Be ready for tryouts", "steps": [{"text": "Throw 50 balls a day"}, {"text": "Do the speed ladder twice a week"}], "due": day(30)})))

    tryouts = ok("tryouts", api("GET", "/api/tryouts"))
    tryouts = tryouts if isinstance(tryouts, list) else tryouts.get("tryouts", [])
    if tryouts:
        t = tryouts[0]
        tid = t["id"]
        sign = [("Harper Quinn", 2014, "SS, P", "Marcus Quinn"), ("Willow James", 2014, "CF", "Elena James"), ("Josie Park", 2013, "C", "Min Park"),
                ("Tessa Moreno", 2014, "1B, LF", "Ana Moreno"), ("Reese Calloway", 2013, "P", "Dre Calloway"), ("Naomi Fisher", 2014, "2B", "Beth Fisher")]
        for name, yr, pos, parent in sign:
            ok("entry", api("POST", f"/api/tryouts/{tid}/entries", json.dumps({"name": name, "birth_year": yr, "positions": pos, "parent_name": parent, "email": parent.split()[0].lower() + "@example.com", "phone": "5555550" + str(150 + len(name))})))
        t = api("GET", f"/api/tryouts/{tid}")
        t = t.get("tryout", t) if isinstance(t, dict) else t
        entries = t.get("entries") or t.get("players") or []
        rubric = t.get("rubric") or []
        out["tryout"] = {"id": tid, "entries": entries, "rubric": rubric}
        for n, e in enumerate(entries):
            ok("checkin", api("PUT", f"/api/tryouts/{tid}/entries/{e['id']}", json.dumps({"checked_in": True})))
            scores = {}
            for k, item in enumerate(rubric):
                if item.get("kind") == "score":
                    scores[item["id"]] = min(5, 2 + ((n + k) % 4) + (1 if n % 3 == 0 else 0))
                else:
                    scores[item["id"]] = round(9.4 + n * 0.25, 2)
            ok("score", api("PUT", f"/api/tryouts/{tid}/entries/{e['id']}/score", json.dumps({"scores": scores, "note": "Quick hands, listens well." if n % 2 == 0 else ""})))


def base_value(key):
    return {"exit_velo": 48.0, "pitch_velo": 38.0, "throw_speed": 42.0, "distance": 130.0, "base_time": 3.3}.get(key, 40.0)


def seed_all(p, base):
    out = seed(p, base)
    seed_more(p, out)
    seed_depth(p, out)
    return out
