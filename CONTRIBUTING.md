# Contributing

## Adding a tool
Use the **Add a tool** issue form. It checks your submission automatically (site reachable, HTTPS, security reputation) and a maintainer reviews it. Nothing is merged automatically.

A tool is accepted when it:
- is online and works in the browser, with the core features free (freemium is fine and is labelled),
- works over HTTPS and does not force a download or install,
- has no adult, gambling or other illegal content and no aggressive pop-up ads,
- is not already in the list.

Need a new category? Choose **Other** in the form and suggest a name; the maintainer confirms it in the pull request.

## Broken or unsafe tools
Use the **Report a broken or unsafe tool** issue form. The list is also re-checked automatically every week.

## How the list is built
`README.md` and the website are generated from `data/` by `python scripts/build.py`. Do not edit `README.md` by hand.
- `data/tools/<id>.yml`: one file per tool
- `data/categories.yml`: categories
