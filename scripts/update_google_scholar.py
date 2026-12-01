"""Update the Google Scholar section of the GitHub profile README."""

import json
import os
import re
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen


AUTHOR_ID = "OyrGUV4AAAAJ"
PUBLICATIONS_SHOWN = 10
START = "<!-- GOOGLE_SCHOLAR:START -->"
END = "<!-- GOOGLE_SCHOLAR:END -->"
README = Path(__file__).resolve().parents[1] / "README.md"
SCHOLAR = "https://scholar.google.com"
TABLE_ESCAPES = str.maketrans(
    {character: f"&#{ord(character)};" for character in "&<>[]()|`*_~\\@"}
)


def fetch_profile(api_key):
    params = urlencode(
        {
            "engine": "google_scholar_author",
            "author_id": AUTHOR_ID,
            "hl": "en",
            "sort": "pubdate",
            "num": PUBLICATIONS_SHOWN,
            "api_key": api_key,
        }
    )
    try:
        with urlopen(f"https://serpapi.com/search.json?{params}", timeout=25) as response:
            data = json.load(response)
    except HTTPError as error:
        raise SystemExit(
            f"SerpApi returned HTTP {error.code}. Check the key, quota, and Scholar profile."
        ) from None
    except (OSError, ValueError):
        raise SystemExit("Could not read the SerpApi response. Retry the workflow.") from None

    if not isinstance(data, dict) or data.get("error"):
        raise SystemExit("SerpApi did not return a profile. Check that the Scholar profile is public.")
    return data


def format_count(value):
    if type(value) is not int or value < 0:
        raise ValueError("Expected a nonnegative citation count.")
    return f"{value:,}"


def render_article(article):
    title = " ".join(article["title"].split()).translate(TABLE_ESCAPES)
    if not title:
        raise ValueError("Missing publication title.")

    citation_id = article.get("citation_id") or ""
    if re.fullmatch(rf"{AUTHOR_ID}:[A-Za-z0-9_-]+", citation_id):
        params = urlencode(
            {"view_op": "view_citation", "hl": "en", "user": AUTHOR_ID, "citation_for_view": citation_id}
        )
        title = f"[{title}]({SCHOLAR}/citations?{params})"

    year = str(article.get("year", ""))
    if not re.fullmatch(r"[0-9]{4}", year):
        year = "—"

    cited_by = article.get("cited_by") or {}
    count = cited_by.get("value")
    citations = "—" if count is None else format_count(count)
    cites_id = cited_by.get("cites_id") or ""
    if count and re.fullmatch(r"[0-9]+(?:,[0-9]+)*", cites_id):
        params = urlencode({"hl": "en", "cites": cites_id})
        citations = f"[{citations}]({SCHOLAR}/scholar?{params})"
    return f"| {title} | {year} | {citations} |"


def render_profile(data):
    if data["search_parameters"]["author_id"] != AUTHOR_ID:
        raise ValueError("The response is for a different Scholar profile.")

    metrics = {
        name: result["all"]
        for row in data["cited_by"]["table"]
        for name, result in row.items()
    }
    citations = format_count(metrics["citations"])
    h_index = format_count(metrics["h_index"])
    i10_index = format_count(metrics["i10_index"])
    section = [
        "| Total citations | h-index | i10-index |",
        "| :---: | :---: | :---: |",
        f"| {citations} | {h_index} | {i10_index} |",
        "",
        "### Recent Publications",
        "",
    ]

    articles = data["articles"]
    if not isinstance(articles, list):
        raise ValueError("Expected a list of publications.")
    if articles:
        section.extend(["| Publication | Year | Citations |", "| --- | :---: | ---: |"])
        section.extend(render_article(article) for article in articles[:PUBLICATIONS_SHOWN])
    else:
        section.append("No publications are currently listed on Google Scholar.")
    return "\n".join(section)


def update_readme(section):
    original = README.read_bytes().decode("utf-8")
    if original.count(START) != 1 or original.count(END) != 1:
        raise SystemExit("Expected one Google Scholar section in README.md.")
    before, _, marked = original.partition(START)
    _, end_marker, after = marked.partition(END)
    if not end_marker:
        raise SystemExit("The Google Scholar section markers are out of order.")

    newline = "\r\n" if "\r\n" in original else "\n"
    block = f"{START}\n\n{section}\n\n{END}".replace("\n", newline)
    updated = before + block + after
    if updated != original:
        README.write_bytes(updated.encode("utf-8"))


def main():
    api_key = os.environ.get("SERPAPI_KEY", "").strip()
    if not api_key:
        raise SystemExit("Set the SERPAPI_KEY repository secret before running this workflow.")
    data = fetch_profile(api_key)
    try:
        section = render_profile(data)
    except (AttributeError, KeyError, TypeError, ValueError):
        raise SystemExit("SerpApi returned incomplete or unexpected Google Scholar data.") from None
    update_readme(section)


if __name__ == "__main__":
    main()
