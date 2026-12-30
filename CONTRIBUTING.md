# Contributing

## Adding a tool
Use the **Add a tool** issue form. It checks your submission automatically (site reachable, HTTPS, security reputation) and a maintainer reviews it. Nothing is merged automatically.

A tool is accepted when it:
- is in scope: web tools for developers and designers (marketing, business and social media tools are off-topic),
- has an interface that is available in English,
- is online and works in the browser, with the core features free (freemium is fine and is labelled),
- works over HTTPS and does not force a download or install,
- has no adult, gambling or other illegal content and no aggressive pop-up ads, and is not about crypto, blockchain or trading,
- is one specific tool you like and use, not a collection or "all-in-one" site (link its own page and pick its category; submit several tools one by one),
- if it runs on shared hosting (github.io, vercel.app, pages.dev, railway.app...), links its source code repository,
- is the original, not a copy or fork of someone else's tool,
- is not already in the list.

One website can have only a few tools in the list, and we prefer domains that are not brand new. The form shows the current numbers.

Need a new category? Choose **Other** in the form and suggest a name; the maintainer confirms it in the pull request.

Please use the form rather than a pull request: `README.md` is generated from `data/`, so pull requests that edit it cannot be merged.

By submitting a tool you agree that your entry (name, link and description) is published under [CC0 1.0](data/LICENSE), like the rest of the list. Code is under the [MIT License](LICENSE).

## Broken or unsafe tools
Use the **Report a broken or unsafe tool** issue form. The list is also re-checked automatically every week.

## How the list is built
`README.md` and the website are generated from `data/` by `python scripts/build.py`. Do not edit `README.md` by hand.
- `data/tools/<id>.yml`: one file per tool
- `data/categories.yml`: categories

## For maintainers
- To decline a submission add one of the labels `declined`, `declined: collection`, `declined: unsafe`, `declined: policy`, `declined: duplicate`, `declined: off-topic` or `declined: no reply` to its issue: the submitter gets a friendly explanation and the issue is closed as not planned. To approve, add `approved`. The labels are created automatically.
- The numbers used by the checks (young domain age, how many weeks until "probably dead", suite blocking, entries per website...) are in `data/settings.yml`.
- Tool pull requests only contain `data/tools/<id>.yml`. After merging, a **Sync README** pull request regenerates `README.md` (and the form) from master. It never conflicts; merge it when convenient. If a submission issue was not checked (no `submission` label), run **Check submission** manually with the issue number.
- Every Monday the whole list is re-checked. Findings land in **one** issue labelled `health`; it is updated in place and closes itself when everything is fine. It also lists submissions labelled `waiting: domain age` whose date has come: comment `/recheck` on them. Issues labelled `question` are listed too, once the submitter replied or has been silent for `question_wait_days`. Results are kept on the `health-data` branch, together with one row of totals per run (`history.json`). The numbers (submissions per person and website, decline reasons) are at the top of the run summary under Actions.
- Nothing is removed automatically. To drop a tool run `python scripts/maintain.py archive <id> "reason"` (it edits the tool file and rebuilds README and site), then commit.
- A warning you reviewed and accept can be silenced per tool: `python scripts/maintain.py accept <id> <check>` (for example `reachable` for a site that blocks bots). Failures cannot be accepted.
- Tool sites that block GitHub's network (HTTP 403, timeouts) are cross-checked through VirusTotal's own visit when the `VT_API_KEY` secret is set.
