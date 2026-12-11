# Contributing

## Adding a tool
Use the **Add a tool** issue form. It checks your submission automatically (site reachable, HTTPS, security reputation) and a maintainer reviews it. Nothing is merged automatically.

A tool is accepted when it:
- is online and works in the browser, with the core features free (freemium is fine and is labelled),
- works over HTTPS and does not force a download or install,
- has no adult, gambling or other illegal content and no aggressive pop-up ads,
- is not already in the list.

Need a new category? Choose **Other** in the form and suggest a name; the maintainer confirms it in the pull request.

Pull requests that edit `README.md` (or anything except `data/tools/<id>.yml`) are closed automatically with a pointer to the form, because the README is generated.

## Broken or unsafe tools
Use the **Report a broken or unsafe tool** issue form. The list is also re-checked automatically every week.

## How the list is built
`README.md` and the website are generated from `data/` by `python scripts/build.py`. Do not edit `README.md` by hand.
- `data/tools/<id>.yml`: one file per tool
- `data/categories.yml`: categories

## For maintainers
- Tool pull requests only contain `data/tools/<id>.yml`. After merging, a **Sync README** pull request regenerates `README.md` (and the form) from master. It never conflicts; merge it when convenient. If a submission issue was not checked (no `submission` label), run **Check submission** manually with the issue number.
- Every Monday the whole list is re-checked. Findings land in **one** issue labelled `health`; it is updated in place and closes itself when everything is fine. Results are kept on the `health-data` branch.
- Nothing is removed automatically. To drop a tool run `python scripts/maintain.py archive <id> "reason"` (it edits the tool file and rebuilds README and site), then commit.
- A warning you reviewed and accept can be silenced per tool: `python scripts/maintain.py accept <id> <check>` (for example `reachable` for a site that blocks bots). Failures cannot be accepted.
- Tool sites that block GitHub's network (HTTP 403, timeouts) are cross-checked through VirusTotal's own visit when the `VT_API_KEY` secret is set.
