"""Fixed categories and tools for the tests. The tests must not depend on the live data/ folder: a maintainer is free to
rename a category, add tools or archive them without breaking the test run."""

CATS = [
    {"id": "image-optimizer", "name": "Image Optimizer", "group": "services"},
    {"id": "regexp", "name": "Regexp", "group": "tools"},
    {"id": "json-viewer", "name": "Json Viewer", "group": "tools"},
    {"id": "crontab", "name": "Crontab", "group": "tools"},
    {"id": "network-tools", "name": "Network Tools", "group": "tools"},
]


def _tool(id_, url, status="active", **extra):
    t = {"id": id_, "name": id_, "url": url, "category": "regexp", "description": "A fixture tool for the tests.",
         "pricing": "free", "status": status}
    t.update(extra)
    return t


TOOLS = [
    _tool("tinypng-com", "https://tinypng.com/"),
    _tool("crontab-guru", "https://crontab.guru/"),
    _tool("regex101-com", "https://regex101.com/"),
    _tool("xip-io", "http://xip.io/", status="archived", archived_reason="domain no longer resolves"),
]
