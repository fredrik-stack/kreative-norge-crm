"""Network-free provider double for the separate, completion-blocked Editor trial."""
from html import escape

from . import enrichment, research_sources, research_web


def simulate(case):
    """Supply synthetic bytes and a cited response, never pre-validated editor fields.

    This branch has no fallback to the network reader, even if all providers are
    enabled in the same process. The worker rechecks its grant before and after.
    """
    name, site = case["name"], case["site"]
    directories = case["directories"]
    if case["registry"]:
        raise PermissionError()
    pages = {}
    for url in [*directories, *([site] if site else [])]:
        host = enrichment.website_host(url)
        if (not host or not host.endswith(".example.org") or url != research_sources._confirmed_url(url)
                or url in pages):
            raise PermissionError()
        if url == site:
            token = host.split(".")[0]
            pages[url] = (f'<main><a href="https://instagram.com/{token}">'
                          f'{escape(name)}</a></main>')
        else:
            pages[url] = (f'<article><h2>{escape(name)}</h2>'
                          f'<a href="https://facebook.com/knsyntetisk{case["ordinal"]}">'
                          f'{escape(name)}</a></article>')

    def read(url, branch, **scope):
        return "FOUND", research_sources._parse(url, branch, pages[url], **scope)

    options = dict(authorize=lambda: True, name=name, read=read)
    official = research_sources._official(site, **options) if site else {}
    listings = [research_sources._directory(url, **options) for url in directories]
    text = "category | musikk | [source]" if site else "NONE"
    citations = [dict(start_index=text.index("["), end_index=len(text), type="url_citation", url=site)] if site else []
    research = research_web.read(dict(status="completed", output=[
        dict(type="web_search_call", status="completed", action=dict(type="search")),
        dict(type="message", status="completed", role="assistant",
             content=[dict(type="output_text", text=text, annotations=citations)]),
    ]))
    return research, official, listings, None
