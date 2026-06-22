"""Signal sources. The repo ships with two so you can run free on day one:

  - SortlistSignals   stub data (no network, no keys) so the loop runs instantly
                      and shows the shape: Sortlist buyer-demand + intent triggers.
  - GreenhouseSignals real, free, no-auth: public Greenhouse job boards. A live
                      example of the free public-signal layer, not just a claim.

In production you wire SortlistSignals to the two places the brain listens:

  - Sortlist -> the "demand" bucket. Buyer-side intent: businesses searching the
    marketplace for an agency in a given category and region. The signal no
    scraper has, because it is the buyer raising a hand, not a proxy for it.
  - intent feeds (max-style signal-led growth) -> funding, job, company, social.

The only contract either way is `fetch() -> list[Signal]`.
"""

import json
import urllib.error
import urllib.request

from brain.models import Signal


class SortlistSignals:
    """Realistic agency signals across the buckets, so the loop runs with no keys.

    The accounts are made up; the shapes are real. A live Sortlist buyer search is
    a "demand" signal; the rest are the intent triggers signal-led growth acts on.
    """

    def fetch(self):
        return [
            Signal(account="apexnorth.agency", bucket="demand",
                   summary="8 businesses searched Sortlist for a B2B paid-media agency "
                           "in their region this month",
                   source="sortlist", contact="Head of New Business"),
            Signal(account="apexnorth.agency", bucket="job",
                   summary="opened a senior performance-marketing role, second delivery "
                           "hire this quarter",
                   contact="Head of New Business"),
            Signal(account="brightfunnel.studio", bucket="demand",
                   summary="buyers requested quotes for web and dev work in their category, "
                           "demand up versus last quarter",
                   source="sortlist", contact="Founder"),
            Signal(account="lumen-collective.com", bucket="company",
                   summary="announced expansion into the DACH region",
                   contact="Managing Partner"),
            Signal(account="quietpitch.io", bucket="social",
                   summary="their founder posted that referral pipeline has slowed"),
        ]


class GreenhouseSignals:
    """A real, free, no-auth signal source: public Greenhouse job boards.

    Many companies post roles on a public Greenhouse board at
    boards-api.greenhouse.io. A relevant open (or reposted) role is a "job"
    signal. No API key, no scraping, just public JSON. This is one concrete piece
    of the free public-signal layer; pair it with HN "Who's Hiring", Lever boards,
    and funding RSS for fuller coverage.

    Swap it into run.py:
        from adapters.signals_stub import GreenhouseSignals as SignalSource
        ...
        signals_in = GreenhouseSignals(["stripe", "ramp"], keywords=["marketing", "growth"])

    Board tokens are the slug in a company's careers URL
    (boards.greenhouse.io/<token>). keywords (optional) keep only roles whose
    title matches, so you watch the hires that mean a budget just got an owner.
    """

    API = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs"

    def __init__(self, board_tokens, keywords=None, timeout=10):
        self.board_tokens = board_tokens
        self.keywords = [k.lower() for k in (keywords or [])]
        self.timeout = timeout

    def fetch(self):
        out = []
        for token in self.board_tokens:
            try:
                req = urllib.request.Request(
                    self.API.format(token=token),
                    headers={"User-Agent": "gtm-brain/1.0"})
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read().decode())
            except (urllib.error.URLError, ValueError, TimeoutError, OSError) as e:
                # no network, unknown board, or rate limit: skip it, never crash the loop
                print(f"  (greenhouse: skipped {token}: {e})")
                continue
            for job in data.get("jobs", []):
                title = job.get("title", "")
                if self.keywords and not any(k in title.lower() for k in self.keywords):
                    continue
                loc = (job.get("location") or {}).get("name", "")
                out.append(Signal(
                    account=token, bucket="job",
                    summary="is hiring: " + title + (f" ({loc})" if loc else ""),
                    source="greenhouse", url=job.get("absolute_url", "")))
        return out
