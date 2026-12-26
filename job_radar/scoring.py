"""Turn a posting into a 0-100 score that can be explained line by line."""
import re

from . import gates


def _contains(term, text):
    """Whole-term match, so 'hil' does not match 'philosophy' and 'c' does not match 'c++'."""
    return re.search(rf"(?<![\w+#]){re.escape(term.lower())}(?![\w+#])", text) is not None


def score(job, profile):
    """Set job.score and job.flags from the profile, then return the job."""
    title, text = job.title.lower(), f"{job.title}\n{job.description}".lower()
    job.flags = []
    if any(_contains(t, title) for t in profile["blocked_title_terms"]):
        job.score, job.flags = 0, ["blocked_title"]
        return job
    skills = [s for s in profile["skills"] if _contains(s, text)]
    points = min(len(skills) * profile["points_per_skill"], profile["max_skill_points"])
    if any(term in title for term in profile["role_terms"]):
        points += profile["role_points"]
    job.flags = gates.check(job.title, job.description)
    points -= sum(profile["penalties"].get(flag, 0) for flag in job.flags)
    job.score = max(0, min(100, points))
    return job
