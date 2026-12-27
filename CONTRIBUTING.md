# Contributing

Thanks for looking. Small pull requests are welcome, also if it's your first one.

## Set up

Needs Python 3.10 or newer.

```
git clone https://github.com/<your-name>/job-radar
cd job-radar
pip install -r requirements.txt
python -m unittest
python -m job_radar --demo
```

The tests and the demo run without a network connection.

## Pick something

Look at the [open issues](https://github.com/ShreyasGaiki2409/job-radar/issues). Leave a comment before you start, so two people don't do the same work. For an idea of your own, open an issue first if it's more than a small fix.

## Add a job board

Most boards with a public feed need two changes in `job_radar/sources.py`:

1. **A parser.** It takes the response and the feed settings, and returns a list of `Job`. It must not use the network. `parse_ashby` is a short example.
2. **One line in `FEEDS`:** the address, the parser, and whether the feed is JSON.

Then add a test in `tests/test_job_radar.py` with a small made-up response, and the new type in the README.

Only use feeds that are public and meant for reading. No scraping behind a login, and no way around a rate limit or a CAPTCHA.

## Change a requirement check

The checks in `job_radar/gates.py` are regular expressions. Add two tests: a sentence that must be flagged, and a similar one that must not. "German is a plus" is not a demand.

## Pull requests

- One topic per pull request.
- Add a test that fails without your change.
- Use made-up companies and people in tests. Never real applications or contact data.
- If an AI assistant helped, say so. You should be able to explain every line.
