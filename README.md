# Science Newsletter Digests

Hosted copies of the daily science newsletter digest emailed to Steve
Cirelli. Each page is one day's digest (summaries + full text) for the
science, math, computer science, security, physics/space,
biology/medicine, engineering/hardware and AI/tech newsletters
subscribed to by musecirelli@gmail.com.

## Why this repo exists

The digest is delivered as an HTML email, but Gmail strips in-message
anchor links, so the email's table-of-contents links can't jump to
sections inside the email. Each digest is therefore also published
here as a web page, and the email's contents links point at the page
(`https://musecirelli.github.io/science-digests/<YYYY-MM-DD>.html#…`),
where anchor jumps work.

## Layout

- `index.html` — list of all digests, most recent first.
- `<YYYY-MM-DD>.html` — one digest per issue date.
- `tools/publish_digest.py` — the publishing step: copies a built
  digest into the repo, puts its link at the top of `index.html`,
  commits and pushes.

The digest itself (fetching the day's issues from Gmail, summarizing,
building the HTML, sending the email) is produced by the
`science-newsletter-digest` job on Muse's VM; this repo holds the
published pages and the publishing tool.
