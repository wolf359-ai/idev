"""Premade drills, practice plans, workouts and multi-week programs for the
Drills & Plans page. Each document is rendered to a small PDF the first time
an install starts; app.py remembers what it already added in data["seeded"]."""

from __future__ import annotations

DRILL_CATEGORIES = (
    "hitting", "pitching", "fielding", "throwing", "baserunning", "catching",
    "conditioning", "practice", "workout", "program", "other",
)
DRILL_CATEGORY_LABELS = {
    "hitting": "Hitting drill",
    "pitching": "Pitching drill",
    "fielding": "Fielding drill",
    "throwing": "Throwing drill",
    "baserunning": "Baserunning drill",
    "catching": "Catching drill",
    "conditioning": "Conditioning drill",
    "practice": "Practice plan",
    "workout": "Workout plan",
    "program": "Program session",
    "other": "Drill or plan",
}

# -- PDF writer -------------------------------------------------------------

_HELVETICA = [
    278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
    556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
    1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
    333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
    556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584,
]
_ORANGE = (0.95, 0.42, 0.11)
_INK = (0.12, 0.13, 0.16)
_MUTED = (0.42, 0.44, 0.5)
_PAGE_W, _PAGE_H, _MARGIN = 612, 792, 54


def _width(text: str, size: float, bold: bool = False) -> float:
    total = 0
    for ch in text:
        code = ord(ch)
        total += _HELVETICA[code - 32] if 32 <= code < 127 else 556
    return total * size / 1000 * (1.07 if bold else 1)


def _wrap(text: str, size: float, width: float, bold: bool = False) -> list[str]:
    lines: list[str] = []
    for para in str(text).split("\n"):
        line = ""
        for word in para.split():
            trial = f"{line} {word}" if line else word
            if line and _width(trial, size, bold) > width:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
    return lines


def _esc(text: str) -> str:
    raw = text.encode("cp1252", "replace").decode("latin-1")
    return raw.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class _Doc:
    def __init__(self, title: str, kicker: str, subtitle: str):
        self.title = title
        self.pages: list[list[str]] = []
        self.ops: list[str] = []
        self.y = 0.0
        self._new_page(first=True, kicker=kicker, subtitle=subtitle)

    def _text(self, x: float, y: float, text: str, size: float, bold=False, color=_INK) -> None:
        r, g, b = color
        font = "F2" if bold else "F1"
        self.ops.append(f"BT /{font} {size:g} Tf {r:g} {g:g} {b:g} rg {x:.1f} {y:.1f} Td ({_esc(text)}) Tj ET")

    def _rule(self, y: float, color=(0.85, 0.86, 0.89), width=0.75) -> None:
        r, g, b = color
        self.ops.append(f"{r:g} {g:g} {b:g} RG {width:g} w {_MARGIN} {y:.1f} m {_PAGE_W - _MARGIN} {y:.1f} l S")

    def _new_page(self, first=False, kicker="", subtitle="") -> None:
        self.ops = []
        self.pages.append(self.ops)
        r, g, b = _ORANGE
        self.ops.append(f"{r:g} {g:g} {b:g} rg 0 {_PAGE_H - 10} {_PAGE_W} 10 re f")
        top = _PAGE_H - _MARGIN
        if first:
            self._text(_MARGIN, top, kicker.upper(), 9, True, _ORANGE)
            y = top - 26
            for line in _wrap(self.title, 22, _PAGE_W - 2 * _MARGIN, True):
                self._text(_MARGIN, y, line, 22, True)
                y -= 26
            for line in _wrap(subtitle, 11, _PAGE_W - 2 * _MARGIN):
                if line:
                    self._text(_MARGIN, y + 4, line, 11, False, _MUTED)
                    y -= 15
            self._rule(y - 2, _ORANGE, 1.5)
            self.y = y - 22
        else:
            self._text(_MARGIN, top + 8, self.title, 9, True, _MUTED)
            self._rule(top, width=0.5)
            self.y = top - 22

    def _room(self, height: float) -> None:
        if self.y - height < _MARGIN + 24:
            self._new_page()

    def heading(self, text: str) -> None:
        self.y -= 6
        self._room(40)
        self._text(_MARGIN, self.y, text, 12.5, True, _ORANGE)
        self.y -= 18

    def paragraph(self, text: str, indent: float = 0, size: float = 10.5, color=_INK) -> None:
        for line in _wrap(text, size, _PAGE_W - 2 * _MARGIN - indent):
            self._room(15)
            self._text(_MARGIN + indent, self.y, line, size, False, color)
            self.y -= 14.5
        self.y -= 4

    def bullet(self, text: str, mark: str = "\u2022") -> None:
        lines = _wrap(text, 10.5, _PAGE_W - 2 * _MARGIN - 16)
        self._room(15 * min(len(lines), 2))
        for i, line in enumerate(lines):
            self._room(15)
            if i == 0:
                if mark == "box":
                    r, g, b = _MUTED
                    self.ops.append(f"{r:g} {g:g} {b:g} RG 0.8 w {_MARGIN + 1} {self.y - 1:.1f} 8 8 re S")
                else:
                    self._text(_MARGIN + 2, self.y, mark, 10.5, True, _ORANGE)
            self._text(_MARGIN + 16, self.y, line, 10.5)
            self.y -= 14.5
        self.y -= 2

    def row(self, left: str, title: str, detail: str = "") -> None:
        col = 86
        width = _PAGE_W - 2 * _MARGIN - col
        lines = _wrap(detail, 10, width) if detail else []
        self._room(16 + 14 * min(len(lines), 2))
        self._text(_MARGIN, self.y, left, 10.5, True, _ORANGE)
        self._text(_MARGIN + col, self.y, title, 10.5, True)
        self.y -= 14
        for line in lines:
            self._room(14)
            self._text(_MARGIN + col, self.y, line, 10, False, _MUTED)
            self.y -= 13.5
        self.y -= 5

    def build(self) -> bytes:
        objects: list[bytes] = [b"", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
                                b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
        kids = []
        total = len(self.pages)
        for number, ops in enumerate(self.pages, start=1):
            footer = [
                f"0.85 0.86 0.89 RG 0.5 w {_MARGIN} {_MARGIN - 4} m {_PAGE_W - _MARGIN} {_MARGIN - 4} l S",
                f"BT /F1 8 Tf {_MUTED[0]:g} {_MUTED[1]:g} {_MUTED[2]:g} rg {_MARGIN} {_MARGIN - 16} Td "
                f"({_esc('Alpha Softball  |  Drills & Plans')}) Tj ET",
            ]
            label = f"Page {number} of {total}"
            footer.append(
                f"BT /F1 8 Tf {_MUTED[0]:g} {_MUTED[1]:g} {_MUTED[2]:g} rg "
                f"{_PAGE_W - _MARGIN - _width(label, 8):.1f} {_MARGIN - 16} Td ({label}) Tj ET"
            )
            stream = "\n".join(ops + footer).encode("latin-1")
            objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
            content_ref = len(objects)
            objects.append(
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_PAGE_W} {_PAGE_H}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content_ref} 0 R >>".encode()
            )
            kids.append(f"{len(objects)} 0 R")
        objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
        objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {total} >>".encode()
        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = []
        for index, body in enumerate(objects, start=1):
            offsets.append(len(out))
            out += f"{index} 0 obj\n".encode() + body + b"\nendobj\n"
        xref = len(out)
        out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
        for offset in offsets:
            out += f"{offset:010d} 00000 n \n".encode()
        out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
        return bytes(out)


def render(spec: dict) -> bytes:
    """Draw one document spec (title, kicker, subtitle, blocks) as a PDF."""
    doc = _Doc(spec["title"], spec.get("kicker", ""), spec.get("subtitle", ""))
    for block in spec.get("blocks", []):
        kind = block[0]
        if kind == "h":
            doc.heading(block[1])
        elif kind == "p":
            doc.paragraph(block[1])
        elif kind == "li":
            doc.bullet(block[1])
        elif kind == "step":
            doc.bullet(block[2], block[1])
        elif kind == "check":
            doc.bullet(block[1], "box")
        elif kind == "row":
            doc.row(block[1], block[2], block[3] if len(block) > 3 else "")
    return doc.build()


# -- drills -----------------------------------------------------------------

def _drill(seed, title, category, summary, time, equipment, purpose, steps, points, progression):
    blocks = [("row", "Time", time), ("row", "Equipment", equipment), ("h", "Purpose"), ("p", purpose),
              ("h", "How to run it")]
    blocks += [("step", f"{i}.", s) for i, s in enumerate(steps, start=1)]
    blocks += [("h", "Coaching points")] + [("li", p) for p in points]
    blocks += [("h", "Make it harder")] + [("li", p) for p in progression]
    return {
        "seed": seed, "title": title, "category": category, "notes": summary,
        "doc": {"title": title, "kicker": f"Drill  |  {DRILL_CATEGORY_LABELS[category].split()[0]}",
                "subtitle": summary, "blocks": blocks},
    }


DRILLS = [
    _drill(
        "drill-tee-progression", "Tee Work Progression", "hitting",
        "Five-station tee routine that builds a repeatable swing before live pitching.",
        "15 minutes", "Batting tee, bucket of balls, net or fence",
        "Groove a short, direct path to the ball and a consistent contact point without the timing of a pitch.",
        ["Set the tee at belt height, even with the front hip. Hitter takes 5 swings focusing only on balance.",
         "Move the tee out front for inside pitches (5 swings) and deeper for outside pitches (5 swings).",
         "High tee at the top of the zone (5 swings) - stay on top of the ball, no uppercut.",
         "Low tee at the knees (5 swings) - bend at the knees and hips, keep the barrel above the hands.",
         "Finish with 5 swings at the hitter's choice of location, calling it out before each swing."],
        ["Knob of the bat starts toward the ball; hands stay inside.",
         "Head stays still and eyes finish on the contact point.",
         "Back foot rotates onto the toe - squash the bug.",
         "Hit line drives into the middle of the net, not pop-ups or grounders."],
        ["Two-tee drill: a second tee behind the first forces a level path.",
         "Close eyes on the load, open on the stride to train feel.",
         "Use a heavier training bat for 5 swings, then a game bat."],
    ),
    _drill(
        "drill-front-toss", "Front Toss", "hitting",
        "Short-distance toss behind an L-screen to add timing and pitch location.",
        "15-20 minutes", "L-screen, bucket of balls, helmet",
        "Bridge tee work and live pitching by adding a moving ball and a rhythm to load and stride.",
        ["Tosser sits or kneels behind an L-screen about 15 feet away.",
         "Toss underhand to the strike zone at a steady pace; hitter loads as the arm comes back.",
         "Round 1: middle of the plate. Round 2: inside half. Round 3: outside half.",
         "Round 4: mix locations without telling the hitter.",
         "Rotate hitters every 10 swings; collect balls between rounds."],
        ["Load early - be ready before the ball is released.",
         "Stride soft and on time; land with the front toe closed.",
         "Drive inside pitches to the pull side and outside pitches the other way."],
        ["Add a change-up toss (slower arc) mixed in with normal tosses.",
         "Call a count (0-2, 3-1) before each toss and adjust the approach.",
         "Use colored balls: hitter only swings at the called color."],
    ),
    _drill(
        "drill-kneeling-hitting", "Kneeling Hitting Drill", "hitting",
        "One-knee swings that isolate the upper body, hands and barrel path.",
        "10 minutes", "Tee or soft toss, net, knee pad or towel",
        "Remove the lower half so hitters feel the hands staying inside and the barrel staying in the zone.",
        ["Hitter kneels on the back knee with the front leg out toward the pitcher.",
         "Set a tee at chest height in front of the front knee.",
         "Take 10 swings focusing on a short path and full extension through the ball.",
         "Switch to soft toss from the side for 10 more swings."],
        ["Shoulders stay level; no dipping the back shoulder.",
         "Top hand palm up and bottom hand palm down at contact.",
         "Finish high with both hands on the bat."],
        ["Use a short bat or one-hand bat for 5 swings each hand.",
         "Toss from the front behind a screen for a game-like angle."],
    ),
    _drill(
        "drill-hip-rotation", "Hip Rotation (Trunk Rotation) Drill", "hitting",
        "Bat-behind-the-back rotation that teaches hips leading the hands.",
        "8 minutes", "Bat or PVC pipe, mirror or partner",
        "Build separation: hips start the swing while the hands stay back, creating power from the ground up.",
        ["Hitter holds a bat behind the lower back, hooked in both elbows.",
         "Take a normal stance, load and stride.",
         "Rotate the hips so the bat end points at the pitcher; hold the finish for 2 seconds.",
         "Do 3 sets of 10, then take 10 dry swings with a bat trying to keep the same feel."],
        ["Front leg firms up at contact - brace against it.",
         "Belly button finishes facing the pitcher.",
         "Head stays centered between the feet."],
        ["Add a resistance band around the hips held by a partner.",
         "Pause at toe-touch for one second before rotating."],
    ),
    _drill(
        "drill-wrist-snaps", "Wrist Snaps", "pitching",
        "Close-range snaps that build spin and a strong release.",
        "8 minutes", "Softballs, partner or net, 8-10 feet of space",
        "Train a fast, loose wrist and clean spin at release - the base of every pitch.",
        ["Pitcher stands sideways to the target, glove arm pointing at the partner.",
         "Hold the ball at the hip with the throwing hand, palm facing the target.",
         "Snap the wrist forward and release; follow through with the elbow at the hip.",
         "3 sets of 10 snaps, focusing on tight, even spin."],
        ["Keep the elbow tucked at the side.",
         "The ball should roll off the fingertips, not the palm.",
         "Snap up and through - finish with the hand near the shoulder."],
        ["Back up to 15 feet and add a half-circle arm swing.",
         "Use a spin trainer or striped ball to check spin direction."],
    ),
    _drill(
        "drill-k-position", "K-Position & Walk-Throughs", "pitching",
        "Build the motion in pieces: K-position, then the walk-through into a full pitch.",
        "12 minutes", "Softballs, catcher or net, pitching rubber",
        "Teach a clean arm circle and stride direction before adding full speed.",
        ["K-position: stride foot forward, ball arm straight up, glove pointed at the target. Throw from here - 10 pitches.",
         "Walk-through: start two steps behind the rubber, walk into the stride and throw - 10 pitches.",
         "Full motion from the rubber at 75% effort - 10 pitches.",
         "Finish with 5 full pitches at game effort."],
        ["Arm circle stays close to the ear, like a windmill.",
         "Land on a closed front foot pointing at the catcher.",
         "Drive with the back leg and finish tall."],
        ["Place a stride line or tape on the ground to check landing.",
         "Call a spot (inside / outside) before every pitch."],
    ),
    _drill(
        "drill-changeup", "Changeup Development", "pitching",
        "Grip, arm-speed and location work for a reliable off-speed pitch.",
        "15 minutes", "Softballs, catcher, target or strike-zone mat",
        "Throw a slower pitch with the same arm speed and motion as the fastball.",
        ["Choose a grip: circle change, flip change or knuckle change.",
         "Wrist snaps with the changeup grip at 10 feet - 15 throws.",
         "Half distance with full motion - 15 throws, focus on low location.",
         "Full distance - alternate fastball and changeup, 10 of each.",
         "Track strikes; goal is 6 of 10 changeups for strikes."],
        ["Same arm speed as the fastball - the grip slows it down.",
         "Finish low; changeups that stay up get hit.",
         "Don't slow the body or the stride."],
        ["Throw changeups in hitter's counts (2-0, 3-1) during bullpens.",
         "Have a hitter stand in (no swing) to practice disguise."],
    ),
    _drill(
        "drill-ground-balls", "Ready Position & Ground Balls", "fielding",
        "Footwork and glove work for clean infield ground balls.",
        "15 minutes", "Gloves, balls, cones, a coach with a fungo bat",
        "Field the ball out front, under control, and get rid of it fast.",
        ["Players line up at shortstop. Start in ready position: feet wide, weight on the balls of the feet.",
         "Coach rolls balls straight on: field, funnel to the belly, crow-hop and throw to a partner - 10 reps.",
         "Rolls to the forehand and backhand sides - 5 each.",
         "Fungo ground balls at game speed - 10 reps with a throw to first."],
        ["Glove down early, fingers pointing to the ground.",
         "Field out front of the body, between the feet.",
         "Move feet first, then glove - don't reach."],
        ["Add a timer: field and throw to first in under 3.5 seconds.",
         "Short hops and in-between hops mixed in.",
         "Run the drill from second and third base positions."],
    ),
    _drill(
        "drill-short-hops", "Short Hops", "fielding",
        "Partner drill for soft hands on tough hops.",
        "8 minutes", "Gloves, balls, partner",
        "Teach the glove to work through the ball on short hops instead of stabbing at it.",
        ["Partners kneel 10 feet apart facing each other.",
         "Throw short hops to each other - 15 reps each.",
         "Stand and repeat from 15 feet - 15 reps each.",
         "Mix backhand short hops - 10 reps each."],
        ["Glove starts low and moves forward through the bounce.",
         "Eyes watch the ball into the glove.",
         "Soft hands - give with the ball."],
        ["Go bare-handed or with a flat training glove.",
         "Use tennis balls for faster, livelier hops."],
    ),
    _drill(
        "drill-four-corner", "Four-Corner Throwing", "throwing",
        "Team throwing drill that builds accuracy, footwork and communication.",
        "10 minutes", "Four bases or cones, balls, gloves",
        "Improve catch-and-throw speed and accuracy while players move around the bases.",
        ["Put a player at each base; extra players line up behind home.",
         "Throw the ball around the horn (home - 1st - 2nd - 3rd - home) for 2 minutes.",
         "Reverse direction for 2 minutes.",
         "Add a second ball once the first runs smoothly.",
         "Rotate one spot after each round."],
        ["Give a target with the glove and call for the ball.",
         "Catch with two hands and turn the glove-side shoulder to the target.",
         "Throw to the chest; quick feet, not a hard arm."],
        ["Time each lap; try to beat the team's best time.",
         "Players must tag the base before throwing."],
    ),
    _drill(
        "drill-home-to-first", "Home to First & the Turn", "baserunning",
        "Running out of the box, through the bag, and rounding first on a hit.",
        "10 minutes", "Bases, stopwatch, cones",
        "Build the habit of running hard on every ball and taking an aggressive turn.",
        ["Runner takes a swing at home and runs through first base - 3 reps.",
         "Coach calls 'base hit' - runner takes the banana turn and finds the ball - 3 reps.",
         "Coach calls 'extra bases' - runner rounds first and heads to second - 2 reps.",
         "Time each run home to first and record it."],
        ["First two steps are explosive and low.",
         "Hit the front of the base; don't leap.",
         "On a turn, hit the inside corner of the bag with either foot."],
        ["Add a first base coach giving real signals.",
         "Run on a live hit from front toss."],
    ),
    _drill(
        "drill-catcher-blocking", "Catcher Blocking", "catching",
        "Blocking balls in the dirt to keep runners from advancing.",
        "10 minutes", "Full catcher's gear, softballs or soft training balls",
        "Teach catchers to get the body in front of the ball and keep it close.",
        ["Catcher in the secondary stance; coach kneels 15 feet away.",
         "Coach throws balls in the dirt straight on - catcher drops to the knees and blocks - 10 reps.",
         "Balls to the left and right - catcher kicks out and angles the body toward the plate - 5 each.",
         "Catcher recovers the ball and checks the runner after each block."],
        ["Glove fills the gap between the knees.",
         "Chin tucked, shoulders rounded forward.",
         "Angle the body so the ball bounces toward home plate."],
        ["Mix strikes and dirt balls so the catcher reacts.",
         "Add a runner at third for a live recovery."],
    ),
    _drill(
        "drill-dynamic-warmup", "Dynamic Warm-up", "conditioning",
        "A 10-minute movement routine to start every practice and game.",
        "10 minutes", "Cones set 20 yards apart",
        "Raise body temperature and prepare muscles for sprinting, throwing and swinging.",
        ["Jog down and back.",
         "High knees and butt kicks - one length each.",
         "Walking lunges with a twist - one length.",
         "Frankensteins (straight-leg kicks) - one length.",
         "Side shuffles, both directions - one length each.",
         "Carioca, both directions - one length each.",
         "Two build-up sprints at 75% and 90%."],
        ["Quality over speed - full range of motion.",
         "Stay in lines so coaches can see everyone.",
         "Finish with arm circles and band work before throwing."],
        ["Add A-skips and B-skips.",
         "Finish with a reaction sprint on the coach's call."],
    ),
]


# -- practice plans and workouts ---------------------------------------------

def _plan(seed, title, category, summary, rows, sections):
    blocks = [("h", "Schedule")] + [("row", t, name, detail) for t, name, detail in rows]
    for heading, items in sections:
        blocks.append(("h", heading))
        blocks += [("li", item) for item in items]
    kicker = "Practice plan" if category == "practice" else "Workout plan"
    return {"seed": seed, "title": title, "category": category, "notes": summary,
            "doc": {"title": title, "kicker": kicker, "subtitle": summary, "blocks": blocks}}


PLANS = [
    _plan(
        "plan-90-minute", "90-Minute Practice Plan", "practice",
        "A complete weeknight practice with stations so every player stays busy.",
        [("0:00-0:10", "Dynamic warm-up", "Full team, coach-led. See the Dynamic Warm-up drill."),
         ("0:10-0:20", "Throwing progression", "Wrist flicks, one-knee, and long toss with partners."),
         ("0:20-0:45", "Hitting stations (3 x 8 min)", "Tee Work Progression, Front Toss, Kneeling Hitting. Rotate on the whistle."),
         ("0:45-1:05", "Defense", "Ready Position & Ground Balls for infield; fly balls for outfield. Pitchers and catchers on the side."),
         ("1:05-1:20", "Team situations", "Runners on, coach hits live. Call outs and back-ups."),
         ("1:20-1:30", "Baserunning & wrap-up", "Home to First & the Turn; huddle with goals for next practice.")],
        [("Before practice", ["Set up stations and cones before players arrive.",
                              "Assign one coach to each station.", "Check the weather and field conditions."]),
         ("Notes", ["Keep groups of 3-4 so players get lots of reps.",
                    "Use the last 2 minutes to recognize effort."])],
    ),
    _plan(
        "plan-2-hour", "2-Hour Weekend Practice Plan", "practice",
        "A longer session with extra defense, live at-bats and a scrimmage.",
        [("0:00-0:15", "Warm-up and arm care", "Dynamic Warm-up followed by the Arm Care band routine."),
         ("0:15-0:30", "Throwing", "Four-Corner Throwing, then partner long toss."),
         ("0:30-1:00", "Hitting rotation (4 x 7 min)", "Tee, front toss, short-hop bunting, and a cage with live pitching."),
         ("1:00-1:10", "Water break", ""),
         ("1:10-1:35", "Defensive situations", "Bunt coverage, first-and-third defense, cut-offs and relays."),
         ("1:35-1:55", "Controlled scrimmage", "Start each inning with a set count and runners on base."),
         ("1:55-2:00", "Huddle", "Review what went well and one thing to work on at home.")],
        [("Equipment", ["Two L-screens, tees, four buckets of balls, bunting targets, cones."]),
         ("Notes", ["Pitchers throw no more than 50 pitches in the live cage.",
                    "Catchers rotate every 15 minutes in the scrimmage."])],
    ),
    _plan(
        "plan-pregame", "45-Minute Pre-Game Warm-up", "practice",
        "The routine to run before every game so players are loose and focused at first pitch.",
        [("-45 min", "Team arrives", "Gear in the dugout; quick lineup review."),
         ("-40 min", "Dynamic warm-up", "10 minutes, coach-led."),
         ("-30 min", "Throwing", "Partner throwing building to long toss; pitchers start their warm-up with the catcher."),
         ("-20 min", "Infield / outfield", "Ground balls around the horn and fly balls with throws to the cut-off."),
         ("-10 min", "Hitting", "Quick tee or soft toss rounds near the dugout if space allows."),
         ("-5 min", "Huddle", "Lineup, defensive positions and the game plan.")],
        [("Pitcher warm-up", ["Wrist snaps, K-position and 25-30 full pitches.",
                              "Finish with three pitches at each spot the catcher calls."])],
    ),
    _plan(
        "workout-in-season", "In-Season Strength Workout", "workout",
        "Two 30-minute sessions a week to stay strong without tiring players before games.",
        [("Day 1", "Lower body and core", "Goblet squats 3x10, glute bridges 3x12, lateral lunges 3x8 each side, plank 3x30 sec."),
         ("Day 2", "Upper body and rotation", "Push-ups 3x10, band rows 3x12, med-ball rotational throws 3x8 each side, dead bugs 3x10."),
         ("Both days", "Finish", "Arm Care band routine and 5 minutes of stretching.")],
        [("Guidelines", ["Schedule sessions at least one day before a game.",
                         "Bodyweight or light dumbbells only; good form first.",
                         "Stop any exercise that causes pain and tell a coach."])],
    ),
    _plan(
        "workout-at-home", "At-Home Workout (No Equipment)", "workout",
        "A 20-minute routine players can do at home three times a week.",
        [("Round 1", "Legs", "Squats x15, reverse lunges x10 each leg, wall sit 30 sec."),
         ("Round 2", "Upper body", "Push-ups x10, superman holds x10, arm circles 30 sec each way."),
         ("Round 3", "Core", "Plank 30 sec, side plank 20 sec each side, bicycle crunches x20."),
         ("Round 4", "Speed", "High knees 20 sec, skater hops x10, 5 fast feet sprints in place.")],
        [("How to do it", ["Complete all four rounds, rest 1 minute, then repeat once.",
                           "Track your workouts on the checklist below."]),
         ("This week", ["Monday", "Wednesday", "Friday"])],
    ),
    _plan(
        "workout-arm-care", "Arm Care Band Routine", "workout",
        "A 10-minute band routine for shoulder and elbow health before and after throwing.",
        [("1", "External rotation", "Elbow at the side, rotate out - 2x15 each arm."),
         ("2", "Internal rotation", "Elbow at the side, rotate in - 2x15 each arm."),
         ("3", "Pull-aparts", "Arms straight in front, pull the band to the chest - 2x15."),
         ("4", "Ws and Ys", "Arms in a W then a Y overhead - 2x10 each."),
         ("5", "Forearm and wrist", "Wrist curls and extensions with a light band - 2x15.")],
        [("Notes", ["Use a light band; this is about control, not strength.",
                    "Do it before every practice and after pitching outings."])],
    ),
]


# -- multi-week programs ------------------------------------------------------

def _week_doc(program, number, total, week):
    title = f"{program['title']} - Week {number}: {week['focus']}"
    blocks = [("h", "Sessions this week")]
    for label, detail in week["sessions"]:
        blocks.append(("row", label, detail[0], detail[1]))
    blocks.append(("h", "Homework"))
    blocks += [("li", item) for item in week["homework"]]
    blocks.append(("h", "Check-off before next week"))
    blocks += [("check", item) for item in week["checks"]]
    return {
        "seed": f"{program['seed']}-w{number}",
        "title": title,
        "category": "program",
        "notes": week["goal"],
        "doc": {"title": f"Week {number}: {week['focus']}", "kicker": f"{program['title']}  |  Week {number} of {total}",
                "subtitle": week["goal"], "blocks": blocks},
    }


def _overview_doc(program):
    title = f"{program['title']} - Overview"
    blocks = [("p", program["description"]), ("h", "Week by week")]
    for number, week in enumerate(program["weeks"], start=1):
        blocks.append(("row", f"Week {number}", week["focus"], week["goal"]))
    blocks.append(("h", "How to use this program"))
    blocks += [("li", item) for item in program["how"]]
    return {
        "seed": f"{program['seed']}-overview",
        "title": title,
        "category": "program",
        "notes": program["description"],
        "doc": {"title": title, "kicker": "Program overview", "subtitle": program["subtitle"], "blocks": blocks},
    }


def _week(focus, goal, sessions, homework, checks):
    return {"focus": focus, "goal": goal, "sessions": sessions, "homework": homework, "checks": checks}


HITTING_PROGRAM = {
    "seed": "program-hitting-10wk",
    "title": "10-Week Hitting Plan",
    "subtitle": "Three short sessions a week, building from stance to live at-bats.",
    "description": "A ten-week progression that builds the swing one piece at a time: stance and load, "
                   "stride, rotation, bat path, contact, timing, pitch recognition and game situations.",
    "how": ["Share the overview with the team, then share each week as you reach it.",
            "Sessions are 20-30 minutes and fit into practice or at-home work.",
            "Use the check-off list to decide when a player is ready for the next week."],
    "weeks": [
        _week("Stance & Load", "Build a balanced, athletic stance and a consistent load.",
              [("Session 1", ("Stance check", "Mirror work: feet shoulder-width, knees bent, hands at the back shoulder. 10 dry loads.")),
               ("Session 2", ("Tee Work Progression", "Middle tee only, 3 rounds of 10. Pause at the load before each swing.")),
               ("Session 3", ("Front Toss", "Slow tosses, 3 rounds of 8. Focus on loading early."))],
              ["20 dry swings a day in front of a mirror."],
              ["Stance looks the same on every swing.", "Load starts before the ball is tossed."]),
        _week("Stride & Separation", "Add a short, soft stride while the hands stay back.",
              [("Session 1", ("Stride drill", "Stride and freeze, 3 sets of 10. Front toe stays closed.")),
               ("Session 2", ("Tee Work Progression", "Middle and inside tee, 3 rounds of 10.")),
               ("Session 3", ("Front Toss", "3 rounds of 8 with a stride line on the ground."))],
              ["20 dry swings with a stride-and-hold every day."],
              ["Stride is under 6 inches.", "Hands stay back at toe-touch."]),
        _week("Hip Rotation", "Start the swing with the hips and keep the head still.",
              [("Session 1", ("Hip Rotation Drill", "3 sets of 10 with the bat behind the back.")),
               ("Session 2", ("Tee Work Progression", "Full five stations.")),
               ("Session 3", ("Front Toss", "Mix inside and middle; 4 rounds of 8."))],
              ["Hip rotation drill, 2 sets of 10 each day."],
              ["Back foot finishes on the toe.", "Belly button faces the pitcher at contact."]),
        _week("Bat Path", "Short, direct path to the ball with the hands inside.",
              [("Session 1", ("Kneeling Hitting Drill", "3 rounds of 10 off the tee.")),
               ("Session 2", ("Two-tee drill", "Back tee behind the ball, 3 rounds of 10 without touching it.")),
               ("Session 3", ("Front Toss", "4 rounds of 8 - line drives only count."))],
              ["One-hand swings with a short bat, 10 each hand daily."],
              ["Barrel stays above the hands.", "No looping or casting on video."]),
        _week("Contact Point & Extension", "Meet the ball out front and drive through it.",
              [("Session 1", ("Tee Work Progression", "Inside, middle, outside tees - 3 rounds each.")),
               ("Session 2", ("Front Toss", "Call the location; hitter drives it to the matching field.")),
               ("Session 3", ("Live cage", "15 pitches from a pitcher at 75% speed."))],
              ["Tee work at home if available; otherwise dry swings to three contact points."],
              ["Inside pitches pulled, outside pitches driven the other way.", "Full extension after contact."]),
        _week("Timing vs. Speed", "Adjust load and stride timing to different pitch speeds.",
              [("Session 1", ("Front Toss with changeups", "Mix slow and normal tosses, 4 rounds of 8.")),
               ("Session 2", ("Pitching machine", "3 rounds at game speed, 1 round faster.")),
               ("Session 3", ("Live cage", "20 pitches, fastballs and changeups."))],
              ["Watch a game video and time the pitcher's motion with your load."],
              ["On time for a fastball and can stay back on a changeup."]),
        _week("Pitch Recognition", "Swing at strikes and lay off pitches outside the zone.",
              [("Session 1", ("Colored-ball toss", "Swing only at the called color, 4 rounds of 8.")),
               ("Session 2", ("Track drill", "Stand in on a bullpen and call ball or strike - 25 pitches.")),
               ("Session 3", ("Live cage", "Hitter must take any pitch out of the zone."))],
              ["Call balls and strikes during a televised or recorded game for one inning."],
              ["Correctly calls 8 of 10 pitches in the track drill."]),
        _week("Situational Hitting", "Move runners and hit with a plan in every count.",
              [("Session 1", ("Count work", "Front toss with a called count; 2-strike approach shortens up.")),
               ("Session 2", ("Hit behind the runner", "Live cage with a runner at second; drive it the other way.")),
               ("Session 3", ("Sacrifice fly", "Runner at third; hitter tries to lift the ball to the outfield."))],
              ["Write down your plan for 0-0, 2-0 and 0-2 counts."],
              ["Can explain the approach for each count.", "Moves the runner 3 of 5 times."]),
        _week("Bunting & Short Game", "Sacrifice and bunt-for-a-hit technique.",
              [("Session 1", ("Sacrifice bunt", "Square early; 3 rounds of 8 into target zones.")),
               ("Session 2", ("Drag and push bunts", "Show late; 3 rounds of 6.")),
               ("Session 3", ("Bunt and run", "Bunt then run through first - timed."))],
              ["10 bunt catches with a partner tossing (no bat) every day."],
              ["Gets a sacrifice bunt down 4 of 5 times.", "Bunts stay out of the pitcher's reach."]),
        _week("Live At-Bats & Review", "Put it all together against live pitching and review progress.",
              [("Session 1", ("Live at-bats", "Full counts against team pitchers.")),
               ("Session 2", ("Scrimmage", "Track results and quality at-bats.")),
               ("Session 3", ("Review", "Watch video and compare with week 1; set goals for the season."))],
              ["Write down one strength and one thing to keep working on."],
              ["Completed every week of the program.", "Has a personal goal for the season."]),
    ],
}

PITCHING_PROGRAM = {
    "seed": "program-pitching-8wk",
    "title": "Pitching Program",
    "subtitle": "Eight weeks from grip and spin to game-ready bullpens. Track pitch counts every session.",
    "description": "An eight-week pitching progression: mechanics first, then accuracy, a changeup, a movement "
                   "pitch and game-simulation bullpens. Each week includes pitch-count limits and rest days.",
    "how": ["Pitchers throw three days a week with at least one rest day between sessions.",
            "Never go past the pitch count listed for the week.",
            "Pair each pitcher with a catcher who uses the same plan."],
    "weeks": [
        _week("Grip & Spin", "Build a clean fastball grip and tight spin.",
              [("Day 1", ("Wrist Snaps", "3 sets of 10, then 20 half-circle throws. Max 40 pitches.")),
               ("Day 2", ("Spin work", "Striped ball snaps and 20 full-motion pitches at 60%.")),
               ("Day 3", ("Arm Care", "Band routine and 25 easy full pitches."))],
              ["Arm Care Band Routine on non-throwing days."],
              ["Ball spins evenly with the seams visible.", "No arm soreness after sessions."]),
        _week("Mechanics in Pieces", "K-position and walk-throughs to clean up the motion.",
              [("Day 1", ("K-Position & Walk-Throughs", "Full drill. Max 45 pitches.")),
               ("Day 2", ("Stride line work", "Land on the line every pitch - 30 pitches.")),
               ("Day 3", ("Full motion", "40 pitches at 70% effort."))],
              ["Dry motion in a mirror 15 times a day."],
              ["Lands on a closed front foot.", "Arm circle stays close to the ear."]),
        _week("Drive & Power", "Use the legs to add speed without losing control.",
              [("Day 1", ("Drive drill", "Explode off the rubber - 30 pitches.")),
               ("Day 2", ("Long-distance throws", "Pitch from 5 feet behind the rubber - 25 pitches.")),
               ("Day 3", ("Bullpen", "45 pitches at 80%."))],
              ["Wall sits and lunges from the In-Season Strength Workout."],
              ["Stride length is consistent.", "Finishes balanced after each pitch."]),
        _week("Accuracy & Spots", "Hit the catcher's glove inside, outside and low.",
              [("Day 1", ("Spot bullpen", "10 pitches each to three spots. Max 50 pitches.")),
               ("Day 2", ("Target game", "Points for hitting the target mat - 40 pitches.")),
               ("Day 3", ("Rest", "Arm Care only."))],
              ["Track strike percentage in a notebook."],
              ["Hits the called spot 6 of 10 times."]),
        _week("Changeup", "Add a changeup thrown with fastball arm speed.",
              [("Day 1", ("Changeup Development", "Full drill. Max 50 pitches.")),
               ("Day 2", ("Fastball / changeup mix", "Alternate pitches - 40 total.")),
               ("Day 3", ("Bullpen", "50 pitches, 1 in 4 is a changeup."))],
              ["Changeup grip wrist snaps, 20 a day."],
              ["Changeup is at least 8 mph slower.", "6 of 10 changeups are strikes."]),
        _week("Movement Pitch (Drop Ball)", "Introduce a drop ball with a peel or rollover release.",
              [("Day 1", ("Drop ball snaps", "Close-range snaps with the drop grip - 30 throws.")),
               ("Day 2", ("Half distance", "Drop balls at half distance - 30 pitches.")),
               ("Day 3", ("Bullpen", "50 pitches: fastball, changeup and drop."))],
              ["Watch video of your release and compare with the coach's model."],
              ["Drop ball shows downward movement.", "Keeps fastball command while learning it."]),
        _week("Sequencing & Counts", "Plan pitches by count and hitter.",
              [("Day 1", ("Count bullpen", "Catcher calls the count and the pitch - 50 pitches.")),
               ("Day 2", ("Hitter in the box", "Batter stands in without swinging - 40 pitches.")),
               ("Day 3", ("Rest", "Arm Care only."))],
              ["Write a plan for getting ahead 0-1 and finishing 0-2."],
              ["Throws first-pitch strikes 7 of 10 times."]),
        _week("Game Simulation", "Pitch simulated innings with rest between them.",
              [("Day 1", ("Simulated game", "3 innings of 15 pitches with a 5-minute rest between.")),
               ("Day 2", ("Live batting practice", "Pitch to teammates - max 50 pitches.")),
               ("Day 3", ("Review", "Video review, goals and a recovery session."))],
              ["Keep using the Arm Care Band Routine through the season."],
              ["Ready to pitch in games.", "Knows her pitch count limits."]),
    ],
}

CONDITIONING_PROGRAM = {
    "seed": "program-preseason-4wk",
    "title": "4-Week Preseason Conditioning",
    "subtitle": "Get the team in shape for the first practice: speed, strength and arm care.",
    "description": "A four-week preseason block with three workouts a week, building speed, strength and "
                   "endurance before the season starts.",
    "how": ["Share the overview with families before the preseason starts.",
            "Each workout is about 30 minutes and needs no equipment.",
            "Players mark off each workout on the weekly check-off list."],
    "weeks": [
        _week("Foundation", "Learn the movements and build a base.",
              [("Mon", ("Dynamic Warm-up + legs", "Squats, lunges and glute bridges, 2 rounds.")),
               ("Wed", ("Core and arms", "Planks, push-ups and Arm Care, 2 rounds.")),
               ("Fri", ("Running", "6 x 30-yard runs at 70% with walk-back rest."))],
              ["Stretch for 10 minutes on two rest days."],
              ["Completed all three workouts.", "Can hold a plank for 30 seconds."]),
        _week("Build", "Add volume and introduce sprints.",
              [("Mon", ("Strength circuit", "Week 1 exercises, 3 rounds.")),
               ("Wed", ("Speed", "8 x 20-yard sprints and 4 x home-to-first runs.")),
               ("Fri", ("Core and arms", "3 rounds plus band work."))],
              ["Play catch for 10 minutes twice this week."],
              ["Completed all three workouts.", "Recorded a home-to-first time."]),
        _week("Speed & Agility", "Faster feet and quicker first steps.",
              [("Mon", ("Agility ladder or cones", "Quick feet, shuffles and drop steps.")),
               ("Wed", ("Strength circuit", "3 rounds, add jump squats.")),
               ("Fri", ("Baserunning", "Home to First & the Turn, 6 reps."))],
              ["Long toss for 15 minutes twice this week."],
              ["Improved home-to-first time.", "Completed all three workouts."]),
        _week("Game Ready", "Peak and taper into the first practice.",
              [("Mon", ("Full circuit", "All exercises, 3 rounds.")),
               ("Wed", ("Speed", "6 x 30-yard sprints at full speed.")),
               ("Fri", ("Light day", "Dynamic Warm-up, Arm Care and stretching only."))],
              ["Get plenty of sleep before the first practice."],
              ["Completed the program.", "Ready for the first practice."]),
    ],
}

PROGRAMS = [HITTING_PROGRAM, PITCHING_PROGRAM, CONDITIONING_PROGRAM]


def seed_documents() -> list[dict]:
    """Every premade document, in the order they should be added."""
    docs = list(DRILLS) + list(PLANS)
    for program in PROGRAMS:
        docs.append(_overview_doc(program))
        total = len(program["weeks"])
        docs += [_week_doc(program, n, total, w) for n, w in enumerate(program["weeks"], start=1)]
    return docs


def seed_programs() -> list[dict]:
    """Premade bundles: an ordered list of (label, document seed)."""
    out = []
    for program in PROGRAMS:
        items = [("Overview", f"{program['seed']}-overview")]
        items += [(f"Week {n}: {w['focus']}", f"{program['seed']}-w{n}") for n, w in enumerate(program["weeks"], start=1)]
        out.append({"seed": program["seed"], "title": program["title"], "description": program["description"],
                    "items": items})
    out.append({
        "seed": "program-practice-starter",
        "title": "Practice Starter Kit",
        "description": "Everything a new coach needs for the first weeks: practice plans, the pre-game routine "
                       "and the core drills they use.",
        "items": [("90-minute practice", "plan-90-minute"), ("2-hour weekend practice", "plan-2-hour"),
                  ("Pre-game warm-up", "plan-pregame"), ("Dynamic warm-up", "drill-dynamic-warmup"),
                  ("Tee work", "drill-tee-progression"), ("Ground balls", "drill-ground-balls"),
                  ("Four-corner throwing", "drill-four-corner")],
    })
    return out


def plan_outline(seed: str) -> dict | None:
    """The schedule rows and note sections of a premade practice or workout
    plan, so it can be turned into an editable practice plan."""
    plan = next((p for p in PLANS if p["seed"] == seed), None)
    if not plan:
        return None
    rows, sections, heading = [], [], None
    for block in plan["doc"]["blocks"]:
        if block[0] == "row":
            rows.append((block[1], block[2], block[3]))
        elif block[0] == "h":
            heading = None if block[1] == "Schedule" else (block[1], [])
            if heading:
                sections.append(heading)
        elif block[0] == "li" and heading:
            heading[1].append(block[1])
    return {"rows": rows, "sections": sections}
