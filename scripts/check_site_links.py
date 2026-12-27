"""Check internal HTML links and asset references against the static site."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://atilivsironworks.com"
SITE_HOSTS = {"atilivsironworks.com", "www.atilivsironworks.com"}
URL_ATTRIBUTES = {
    "a": ("href",),
    "audio": ("src",),
    "iframe": ("src",),
    "img": ("src",),
    "link": ("href",),
    "script": ("src",),
    "source": ("src",),
    "video": ("src", "poster"),
}


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.anchors = set()
        self.references = []
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if attrs.get("id"):
            self.anchors.add(attrs["id"])
        if tag == "a" and attrs.get("name"):
            self.anchors.add(attrs["name"])

        urls = [attrs.get(name) for name in URL_ATTRIBUTES.get(tag, ())]
        srcset = attrs.get("srcset", "")
        # The site's srcsets use separate file URLs, with width or density descriptors.
        if tag in {"img", "source"} and srcset and "data:" not in srcset:
            urls.extend(candidate.split()[0] for candidate in srcset.split(",") if candidate.strip())
        if tag == "meta" and attrs.get("property") in {"og:image", "og:url"}:
            urls.append(attrs.get("content"))
        self.references.extend((self.getpos()[0], url.strip()) for url in urls if url and url.strip())


def resolve_file(url_path):
    path = ROOT / unquote(url_path).lstrip("/")
    if url_path.endswith("/") or path.is_dir():
        return path / "index.html"
    if not path.is_file() and not path.suffix:
        return path.with_suffix(".html")
    return path


def main():
    pages = {path: Page(path) for path in sorted(ROOT.rglob("*.html")) if ".git" not in path.parts}
    errors = []
    checked = 0
    for path, page in pages.items():
        relative = path.relative_to(ROOT).as_posix()
        base = ORIGIN + "/" + relative.removesuffix("index.html") if path.name == "index.html" else ORIGIN + "/" + relative
        for line, reference in page.references:
            url = urlsplit(urljoin(base, reference))
            if url.scheme not in {"http", "https"} or url.hostname not in SITE_HOSTS:
                continue
            checked += 1
            target = resolve_file(url.path or "/").resolve()
            if not target.is_relative_to(ROOT) or not target.is_file():
                errors.append(f"{relative}:{line}: missing target {reference}")
            elif target in pages and url.fragment:
                fragment = unquote(url.fragment).split(":~:", 1)[0]
                if fragment and fragment.lower() != "top" and fragment not in pages[target].anchors:
                    errors.append(f"{relative}:{line}: missing anchor {reference}")

    if errors:
        print("\n".join(errors))
        raise SystemExit(f"{len(errors)} broken references.")
    print(f"Checked {checked} local references across {len(pages)} HTML files.")


if __name__ == "__main__":
    main()
