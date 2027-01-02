"""Rules that spot requirements a student applicant cannot meet.

A gate only flags clear wording. It is better to show a borderline posting to a
human than to hide a good one, so gates lower the score instead of deleting.
"""
import re

GERMAN_REQUIRED = [
    r"\bspeak\s+german\s+fluently\b",
    r"\bgerman\s+language\s+skills\s+at\s+c[12]\s+level\b",
    r"verhandlungssichere?[ns]?\s+deutsch",
    r"flie(ß|ss)ende?[ns]?\s+deutsch",
    r"sehr\s+gute[nr]?\s+deutsch(?:-\s+und\s+englisch)?kenntnisse",
    r"deutsch\s+als\s+muttersprache",
    r"deutschkenntnisse\s+(mindestens\s+)?(auf\s+)?(niveau\s+)?c[12]\b",
    r"native\s+german\s+speaker",
    r"fluent\s+(in\s+)?german",
    r"german\s+(is\s+)?(mandatory|required|a\s+must)",
]
OPTIONAL = r"von vorteil|ein plus|wünschenswert|idealerweise|nice to have|an advantage|a plus|not required"
DEGREE_REQUIRED = [
    r"abgeschlossenes\s+(hochschul|bachelor|master)?-?studium",
    r"completed\s+(bachelor'?s?|master'?s?)?\s*degree",
]
ENROLLED = r"immatrikuliert|eingeschrieben|laufendes\s+studium|currently\s+enrolled|enrolled\s+student"
FULL_TIME = [r"\bvollzeit\b", r"\bfull[\s-]?time\b", r"unbefristete\s+festanstellung"]
PART_TIME = r"werkstudent|working student|hilfskraft|teilzeit|part[\s-]?time|praktik|intern(ship)?\b"


def _sentences(text):
    return re.split(r"[.!?;\n•]+", (text or "").lower())


def german_required(text):
    """Judge sentence by sentence, so 'a plus' elsewhere does not cancel a real demand."""
    return any(
        any(re.search(p, s) for p in GERMAN_REQUIRED) and not re.search(OPTIONAL, s)
        for s in _sentences(text)
    )


def degree_required(text):
    low = (text or "").lower()
    return not re.search(ENROLLED, low) and any(re.search(p, low) for p in DEGREE_REQUIRED)


def full_time_only(text):
    low = (text or "").lower()
    return not re.search(PART_TIME, low) and any(re.search(p, low) for p in FULL_TIME)


GATES = {
    "german_required": german_required,
    "degree_required": degree_required,
    "full_time_only": full_time_only,
}


def check(title, description):
    text = f"{title}\n{description}"
    return [name for name, gate in GATES.items() if gate(text)]
