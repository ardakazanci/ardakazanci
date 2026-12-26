"""Add newly merged pull requests to the contributions table in README.md.

Existing rows are never rewritten, so descriptions can be edited by hand.
A pull request is added only if its link is not in the table yet.
"""
import json
import os
import re
import urllib.parse
import urllib.request

USER = "ardakazanci"
SINCE = "2026-07-01"  # Older pull requests are not added.
IGNORE = set()  # Pull requests to leave out, for example {"owner/repo#12"}.
NAMES = {"androidx/androidx": "AndroidX", "chrisbanes/haze": "Haze"}

README = "README.md"
START = "<!-- CONTRIBUTIONS:START -->"
END = "<!-- CONTRIBUTIONS:END -->"


def get(path):
    request = urllib.request.Request(
        "https://api.github.com" + path,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def closed_pull_requests():
    query = urllib.parse.quote(
        f"author:{USER} is:pr is:closed is:public -user:{USER} closed:>={SINCE}"
    )
    items, page = [], 1
    while True:
        result = get(f"/search/issues?q={query}&per_page=100&page={page}")
        if result["incomplete_results"]:
            raise SystemExit("GitHub returned incomplete results. Try again later.")
        items += result["items"]
        if not result["items"] or len(items) >= result["total_count"]:
            return sorted(items, key=lambda item: item["closed_at"])
        page += 1


def was_accepted(item, repo):
    if item["pull_request"].get("merged_at"):
        return True
    # AndroidX lands changes through a bot. The pull request then shows as
    # closed, not merged, but its "closed" event points to the landed commit.
    events = get(f"/repos/{repo}/issues/{item['number']}/events?per_page=100")
    closed = [event for event in events if event["event"] == "closed"]
    return bool(closed and closed[-1]["commit_id"])


def clean(title):
    title = re.sub(r"\s*\(#\d+\)\s*$", "", " ".join(title.split()))
    title = title.replace("&", "&amp;").replace("<", "&lt;").replace("@", "&#64;")
    return re.sub(r"([\\|\[\]*_`])", r"\\\1", title)


def add(table, repo, item):
    entry = f"{clean(item['title'])} ([#{item['number']}]({item['html_url']}))"
    lines = table.strip().split("\n")
    for index, line in enumerate(lines):
        if f"](https://github.com/{repo}) |" in line:
            lines[index] = f"{line.rstrip().removesuffix('|').rstrip()}; {entry} |"
            break
    else:
        name = NAMES.get(repo, repo.split("/")[1])
        lines.append(f"| [{name}](https://github.com/{repo}) | {entry} |")
    return "\n".join(lines)


def main():
    with open(README, encoding="utf-8") as file:
        readme = file.read()
    before, rest = readme.split(START)
    table, after = rest.split(END)

    for item in closed_pull_requests():
        repo = item["repository_url"].split("/repos/")[1]
        key = f"{repo}#{item['number']}"
        if key in IGNORE or f"({item['html_url']})" in table:
            continue
        if was_accepted(item, repo):
            table = add(table, repo, item)
            print("Added", key)

    updated = f"{before}{START}\n{table.strip()}\n{END}{after}"
    if updated != readme:
        with open(README, "w", encoding="utf-8") as file:
            file.write(updated)


if __name__ == "__main__":
    main()
