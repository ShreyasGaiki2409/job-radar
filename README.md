# job-radar

[![tests](https://github.com/ShreyasGaiki2409/job-radar/actions/workflows/tests.yml/badge.svg)](https://github.com/ShreyasGaiki2409/job-radar/actions/workflows/tests.yml)

Collects job postings, removes duplicates, checks them against my requirements and writes a ranked Excel or CSV list.

Use `python -m job_radar --demo --out jobs.csv` for UTF-8 CSV output. The default is `jobs.xlsx`.

I built it for my own search for a working-student job in Germany. The same job often appears on several boards, and the deal-breaker (fluent German, a finished degree, full-time only) is usually buried in the text.

```mermaid
flowchart LR
    A[Bundesagentur search] --> C[One Job format]
    B[Company career feeds] --> C
    C --> D[Remove duplicates]
    D --> E[Check requirements]
    E --> F[Score 0-100]
    F --> G[Excel or CSV list]
```

## Try it

Needs Python 3.10 or newer. The demo uses made-up postings and no network.

```
pip install -r requirements.txt
python -m job_radar --demo
```

```
7 postings, 2 duplicates removed, 5 ranked

100  Example Motors GmbH     Werkstudent Embedded Software (m/w/d)
 64  Sample Sensors AG       Working Student Test Automation
 36  Demo Robotics           Werkstudent Firmware                            german_required
  0  Placeholder Systems     Senior Firmware Engineer                        blocked_title
  0  Placeholder Systems     Firmware Engineer                               degree_required, full_time_only
```

For a real search, copy `config/profile.example.json` to `config/profile.json` (ignored by Git), put in your own skills, cities and company feeds, then run:

```
python -m job_radar --profile config/profile.json
```

A company feed looks like `{"company": "Name", "type": "personio", "slug": "name"}`. Supported types: `personio`, `greenhouse`, `lever`, `recruitee`, `ashby`.

## How it works

| Step | File | Idea |
|---|---|---|
| Collect | `sources.py` | Each parser is a pure function. A broken source is logged and skipped. |
| Remove duplicates | `dedupe.py` | Cleaned URL first, then exact company and title, then 80% word overlap within one company. |
| Check | `gates.py` | Reads sentence by sentence, so "German is a plus" isn't treated as a demand. |
| Score | `scoring.py` | Points for skills and role type, minus penalties. All numbers are in the profile file. |
| Export | `export.py` | Text that Excel could run as a formula is neutralised. |

## Limits

- The checks are regular expressions, so unusual wording gets through. They lower the score and show a flag instead of hiding the posting.
- Skill matching counts words. It doesn't understand context.
- The Bundesagentur endpoint can change without notice. During the build, its description field turned out to have a new name, which had left every description empty without an error.

## Tests

```
python -m unittest
```

They run offline, here and on every push.

## Contributing

Help is welcome, also as a first contribution. A new job board is usually one small parser and one test. [CONTRIBUTING.md](CONTRIBUTING.md) shows the steps, and the [open issues](https://github.com/ShreyasGaiki2409/job-radar/issues) are a good place to start.

## About this code

This is a cleaned-up public version of a larger private tool. It was built with AI coding assistants. No real applications, contacts or tracker data are included.

MIT licence.
