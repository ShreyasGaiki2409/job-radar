"""Offline tests. Run: python -m unittest"""
import contextlib
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

from job_radar import cli, dedupe, export, gates, scoring, sources
from job_radar.models import Job

HERE = Path(__file__).parent
PROFILE = json.loads((HERE.parent / "config" / "profile.example.json").read_text(encoding="utf-8"))
FEED = {"company": "Example", "slug": "example"}


class Dedupe(unittest.TestCase):
    def test_url_ignores_tracking_order_slash_and_fragment(self):
        self.assertEqual(dedupe.canonicalize_url("HTTPS://X.example/Job/?b=2&utm_source=q&a=1#top"),
                         dedupe.canonicalize_url("https://x.example/Job?a=1&b=2"))

    def test_url_keeps_meaningful_parameters(self):
        self.assertNotEqual(dedupe.canonicalize_url("https://x.example/?id=1"),
                            dedupe.canonicalize_url("https://x.example/?id=2"))

    def test_same_job_across_boards(self):
        self.assertTrue(dedupe.same_job("Acme GmbH", "Werkstudent Embedded Software (m/w/d)",
                                        "Acme", "Working Student Embedded Software"))

    def test_different_jobs_stay_apart(self):
        self.assertFalse(dedupe.same_job("Acme", "Embedded Software", "Acme", "Embedded Hardware"))
        self.assertFalse(dedupe.same_job("Acme", "Embedded Software", "Other", "Embedded Software"))

    def test_c_and_cpp_are_different_titles(self):
        self.assertNotEqual(dedupe.fingerprint("A", "C Developer"), dedupe.fingerprint("A", "C++ Developer"))

    def test_jobs_without_url_are_kept(self):
        jobs = [Job("t", "A", "Firmware Tester", ""), Job("t", "B", "Backend Developer", "")]
        self.assertEqual(len(dedupe.dedupe(jobs)[0]), 2)


class Gates(unittest.TestCase):
    def test_german(self):
        for text in ("Sehr gute Deutschkenntnisse", "Fließende Deutschkenntnisse", "Fluent German",
                     "Deutschkenntnisse auf Niveau C1"):
            self.assertTrue(gates.german_required(text), text)

    def test_english_german_fluency_and_level(self):
        self.assertTrue(gates.german_required("You speak German fluently."))
        self.assertTrue(gates.german_required("German language skills at C1 level."))
        self.assertFalse(gates.german_required("German language skills at C1 level are a plus."))
        self.assertFalse(gates.german_required("German language skills at B1 level."))

    def test_german_as_a_plus_is_fine(self):
        self.assertFalse(gates.german_required("Sehr gute Deutschkenntnisse von Vorteil"))
        self.assertFalse(gates.german_required("German is not required"))

    def test_german_compound_language_requirement(self):
        self.assertTrue(gates.german_required("Sehr gute Deutsch- und Englischkenntnisse."))
        self.assertTrue(gates.german_required("Python von Vorteil. Sehr gute Deutsch- und Englischkenntnisse."))
        self.assertFalse(gates.german_required("Sehr gute Englischkenntnisse."))

    def test_german_compound_language_as_a_plus_is_fine(self):
        self.assertFalse(gates.german_required("Sehr gute Deutsch- und Englischkenntnisse sind von Vorteil."))

    def test_a_plus_elsewhere_does_not_cancel_a_demand(self):
        self.assertTrue(gates.german_required("Python von Vorteil. Verhandlungssicheres Deutsch."))

    def test_degree(self):
        self.assertTrue(gates.degree_required("Abgeschlossenes Hochschulstudium"))
        self.assertFalse(gates.degree_required("Abgeschlossenes Bachelorstudium, currently enrolled in a Master"))

    def test_full_time(self):
        self.assertTrue(gates.full_time_only("Full-time position"))
        self.assertFalse(gates.full_time_only("Full-time or part-time"))


class Scoring(unittest.TestCase):
    def score(self, title, text=""):
        return scoring.score(Job("t", "A", title, "u", description=text), PROFILE)

    def test_whole_words_only(self):
        self.assertEqual(self.score("Philosophy scanner").score, 0)  # not 'can'
        self.assertEqual(self.score("Developer", "C++").score, 12)   # not also 'c'

    def test_senior_is_blocked_but_leading_is_not(self):
        self.assertEqual(self.score("Senior C Developer").flags, ["blocked_title"])
        self.assertNotIn("blocked_title", self.score("Werkstudent at a leading firm").flags)

    def test_penalty_lowers_score(self):
        self.assertEqual(self.score("Werkstudent", "C").score - self.score("Werkstudent", "C. Fluent German").score, 40)

    def test_bounds(self):
        self.assertEqual(self.score("Werkstudent", " ".join(PROFILE["skills"])).score, 100)
        self.assertEqual(self.score("Clerk", "Fluent German").score, 0)


class Sources(unittest.TestCase):
    def test_ba_v6_skips_rows_without_reference(self):
        jobs = sources.parse_ba(json.loads((HERE / "fixtures" / "ba_v6.json").read_text(encoding="utf-8")))
        self.assertEqual([(j.company, j.location) for j in jobs], [("Example GmbH", "Berlin")])

    def test_ba_v4(self):
        data = {"stellenangebote": [{"refnr": "1", "titel": "T", "arbeitgeber": "A", "arbeitsort": {"ort": "Bonn"}}]}
        self.assertEqual(sources.parse_ba(data)[0].location, "Bonn")

    def test_ba_description_under_both_names(self):
        self.assertEqual(sources.parse_ba_detail({"stellenangebotsBeschreibung": "new"}), "new")
        self.assertEqual(sources.parse_ba_detail({"stellenbeschreibung": "old"}), "old")
        self.assertEqual(sources.parse_ba_detail({}), "")

    def test_personio(self):
        xml = b"<r><position><id>7</id><name>Intern</name><office>Bonn</office></position></r>"
        self.assertTrue(sources.parse_personio(xml, FEED)[0].url.endswith("/job/7"))

    def test_json_feeds(self):
        self.assertEqual(sources.parse_greenhouse(
            {"jobs": [{"title": "T", "content": "&lt;p&gt;C &amp;amp; CAN&lt;/p&gt;"}]}, FEED)[0].description, "C & CAN")
        self.assertEqual(sources.parse_lever([{"text": "T", "categories": {"location": "Bonn"}}], FEED)[0].location, "Bonn")
        self.assertEqual(sources.parse_recruitee({"offers": [{"title": "T", "city": "Bonn"}]}, FEED)[0].location, "Bonn")

    def test_ashby_skips_unlisted_jobs(self):
        shown = {"title": "T", "location": "Bonn", "jobUrl": "https://jobs.example.com/1", "isListed": True}
        jobs = sources.parse_ashby({"jobs": [shown, {"title": "Hidden", "isListed": False}]}, FEED)
        self.assertEqual([(j.title, j.location, j.url) for j in jobs], [("T", "Bonn", shown["jobUrl"])])

    def test_one_broken_source_does_not_stop_the_run(self):
        logs = []
        profile = {"searches": [], "feeds": [{"company": "Bad", "type": "nonsense", "slug": "x"}]}
        self.assertEqual(sources.collect(profile, session=object(), log=logs.append), [])
        self.assertIn("Bad", logs[0])


class EndToEnd(unittest.TestCase):
    def test_demo_csv(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            out = Path(folder) / "jobs.csv"
            self.assertEqual(cli.main(["--demo", "--out", str(out)]), 0)
            with out.open(encoding="utf-8", newline="") as stream:
                rows = list(csv.reader(stream))
        self.assertEqual(rows[0], export.COLUMNS)
        self.assertEqual(len(rows), 6)
        self.assertEqual(rows[1][1], "Example Motors GmbH")
        self.assertEqual(rows[-1][0], "0")

    def test_csv_quotes_and_neutralises_postings(self):
        job = Job("demo", "=1+1", 'Engineer, "QA"\nRemote', "url", flags=["A", "B"])
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "jobs.csv"
            export.write_csv([job], out)
            with out.open(encoding="utf-8", newline="") as stream:
                rows = list(csv.reader(stream))
        self.assertEqual(rows[1], ["0", "'=1+1", job.title, "", "demo", "A, B", "url"])

    def test_demo(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as printed:
            out = Path(folder) / "jobs.xlsx"
            self.assertEqual(cli.main(["--demo", "--out", str(out)]), 0)
            book = load_workbook(out)
            rows = list(book.active.iter_rows(values_only=True))
            book.close()
        self.assertIn("7 postings, 2 duplicates removed, 5 ranked", printed.getvalue())
        self.assertEqual(rows[1][1], "Example Motors GmbH")
        self.assertEqual(rows[-1][0], 0)

    def test_missing_profile_is_explained(self):
        with contextlib.redirect_stderr(io.StringIO()) as printed, self.assertRaises(SystemExit):
            cli.main(["--profile", "no-such-file.json"])
        self.assertIn("profile not found", printed.getvalue())

    def test_formula_text_is_neutralised(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "x.xlsx"
            export.write_xlsx([Job("t", "=1+1", "T", "u")], out)
            book = load_workbook(out)
            self.assertEqual(book.active["B2"].value, "'=1+1")
            book.close()


if __name__ == "__main__":
    unittest.main()
