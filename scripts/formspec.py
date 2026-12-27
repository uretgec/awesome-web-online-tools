"""Single source of truth for the "Add a tool" issue form.
build.py renders .github/ISSUE_TEMPLATE/add-tool.yml from this (categories included),
submission.py parses the issue body that GitHub produces from it."""
import yaml
import settings

L = {
    "name": "Tool name",
    "url": "URL",
    "category": "Category",
    "new_category": "New category suggestion",
    "pricing": "Pricing",
    "description": "Description",
    "repo": "Open source repository",
    "client_side": "Processes data in the browser only?",
    "relation": "Your relation to the tool",
    "checks": "Checklist",
}
OTHER = "Other (suggest a new category below)"
PRICING = {"Free": "free", "Freemium (core features free, extras paid)": "freemium"}
CLIENT = {"Yes": True, "No": False}
CLIENT_OPTIONS = ["Yes", "No", "Not sure"]
RELATION = ["I am the maker or owner of this tool",
            "I host a copy or fork of someone else's tool",
            "I am a user, not affiliated with it"]
FORK_RELATION = RELATION[1]   # an honest answer for re-hosters; such submissions are refused automatically
CHECKS = [
    "The core features work without paying and without creating an account",
    "The site works over HTTPS and does not force a download or install",
    "The site has no adult, gambling or other illegal content",
    "I searched the list and this tool is not already in it",
]
INTRO = ("Thanks for contributing! Your submission is checked automatically (site reachable, HTTPS, security "
         "reputation) and then reviewed by a maintainer. Nothing is merged automatically. "
         "We list the specific tools you like and use, one entry per tool: please do not submit collections of tools. "
         "Crypto, trading, gambling and adult sites are out of scope.")


def _input(id_, key, desc, placeholder, required=True):
    return {"type": "input", "id": id_,
            "attributes": {"label": L[key], "description": desc, "placeholder": placeholder},
            "validations": {"required": required}}


def form(category_names):
    body = [
        {"type": "markdown", "attributes": {"value": INTRO + f" One website can have at most {settings.load()['max_per_host']} tools in the list: "
                                                             "please submit only your best ones, further ones are closed automatically."}},
        _input("name", "name", "The name of the one specific tool you use, not of a collection of tools.", "TinyPNG"),
        _input("url", "url", "Link directly to the tool's own page (not a homepage with many tools, a post on another platform, or a short link). Must start with https://", "https://example.com/tool"),
        {"type": "dropdown", "id": "category",
         "attributes": {"label": L["category"], "options": sorted(category_names, key=str.casefold) + [OTHER]},
         "validations": {"required": True}},
        _input("new_category", "new_category", "Only if no listed category fits. A general kind of tool that several tools could share (for example: Color Picker), not the name of your tool.",
               "Color Picker", False),
        {"type": "dropdown", "id": "pricing",
         "attributes": {"label": L["pricing"], "options": list(PRICING)}, "validations": {"required": True}},
        _input("description", "description", "One sentence in English, max 160 characters, no links.",
               "Compress PNG and JPEG images without visible quality loss."),
        _input("repo", "repo", "Link to the source code (GitHub, GitLab, Codeberg or Bitbucket). Required if the site runs on shared hosting such as github.io, vercel.app, pages.dev or railway.app.",
               "https://github.com/owner/repo", False),
        {"type": "dropdown", "id": "client_side",
         "attributes": {"label": L["client_side"], "description": "Does your input stay in your browser?",
                        "options": CLIENT_OPTIONS}, "validations": {"required": False}},
        {"type": "dropdown", "id": "relation",
         "attributes": {"label": L["relation"], "description": "Makers and users are equally welcome. Please answer honestly.",
                        "options": RELATION}, "validations": {"required": True}},
        {"type": "checkboxes", "id": "checks",
         "attributes": {"label": L["checks"], "options": [{"label": c, "required": True} for c in CHECKS]}},
    ]
    return {"name": "Add a tool", "description": "Suggest a free online tool for the list",
            "title": "[Add tool] ", "labels": ["submission"], "body": body}


def render(category_names):
    head = "# GENERATED FILE. Do not edit by hand. Edit scripts/formspec.py or data/categories.yml, then run: python scripts/build.py\n"
    return head + yaml.safe_dump(form(category_names), sort_keys=False, allow_unicode=True, width=1000)
