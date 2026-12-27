"""Collect job postings, remove duplicates and write a ranked Excel or CSV list."""
import argparse
import json
import sys
from pathlib import Path

from . import dedupe, export, scoring, sources
from .models import Job

ROOT = Path(__file__).resolve().parent.parent


def rank(jobs, profile):
    """The whole pipeline after fetching: de-duplicate, score, sort."""
    unique, dropped = dedupe.dedupe(jobs)
    for job in unique:
        scoring.score(job, profile)
    return sorted(unique, key=lambda j: -j.score), dropped


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="job_radar", description=__doc__)
    parser.add_argument("--demo", action="store_true", help="use fictional postings, no network")
    parser.add_argument("--profile", type=Path, default=ROOT / "config" / "profile.example.json",
                        help="JSON file with your skills, cities and feeds (default: the example profile)")
    parser.add_argument("--out", type=Path, default=Path("jobs.xlsx"),
                        help="Excel or CSV file to write (default: jobs.xlsx)")
    args = parser.parse_args(argv)

    if not args.profile.is_file():
        parser.error(f"profile not found: {args.profile} (copy config/profile.example.json to start)")
    profile = json.loads(args.profile.read_text(encoding="utf-8"))
    if args.demo:
        raw = json.loads((ROOT / "demo" / "jobs.json").read_text(encoding="utf-8"))
        jobs = [Job(**item) for item in raw]
    else:
        jobs = sources.collect(profile)

    ranked, dropped = rank(jobs, profile)
    print(f"{len(jobs)} postings, {dropped} duplicates removed, {len(ranked)} ranked\n")
    for job in ranked[:15]:
        print(f"{job.score:>3}  {job.company[:22]:<22}  {job.title[:46]:<46}  {', '.join(job.flags)}")
    if args.out.suffix.lower() == ".csv":
        export.write_csv(ranked, args.out)
    else:
        export.write_xlsx(ranked, args.out)
    print(f"\nSaved {args.out}")
    return 0
