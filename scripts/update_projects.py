#!/usr/bin/env python3
"""
Auto update _tabs/projects.md with:
- Current Projects: 5 most recently updated public repos (with exclusions)
- All Projects: All public repos (with exclusions), with sorting

Uses the placeholder comments in _tabs/projects.md to identify where to insert the content.
<!-- CURRENT_PROJECTS_START -->
<!-- CURRENT_PROJECTS_END -->
<!-- ALL_PROJECTS_START -->
<!-- ALL_PROJECTS_END -->
"""

import os
import re
import sys
import json
import urllib.request

# ------------- Configuration -------------
USERNAME = "sjtwc"
PROJECTS_FILE = "_tabs/projects.md"
RECENT_COUNT = 5

# Repos to exclude from the list
EXCLUDED_REPOS = {
    f"{USERNAME}.github.io",
    "sjtwc",
}
EXCLUDED_SUBSTRINGS = []


# ------------- GITHUB API -------------
def fetch_repos(token: str) -> list[dict]:
    """Fetch all public repos for USERNAME, handling pagination and exclusions."""
    repos = []
    page = 1
    per_page = 100  # Max per GitHub API

    while True:
        url = (
            f"https://api.github.com/users/{USERNAME}/repos"
            f"?per_page={per_page}&page={page}"
            f"&sort=updated&direction=desc&type=public"
        )
        req = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github.v3+json",
                "User-Agent": f"{USERNAME}-repo-fetcher",
            },
        )
        with urllib.request.urlopen(req) as response:
            data = json.loads(response.read().decode())
            if not data:
                break
            repos.extend(data)
            if len(data) < per_page:
                break
            page += 1

    return repos


# ------------- FILTERING -------------
def is_excluded(repo_name: str) -> bool:
    """Check if a repo should be excluded based on name and substrings."""
    name = repo_name.lower()
    if name in {n.lower() for n in EXCLUDED_REPOS}:
        return True
    for substring in EXCLUDED_SUBSTRINGS:
        if substring in name:
            return True
    return False


def filter_repos(repos: list[dict]) -> list[dict]:
    """Filter out excluded repos and return a sorted list of remaining repos."""
    result = []
    for r in repos:
        if r.get("private"):
            continue
        if r.get("archived"):
            continue
        if r.get("fork"):
            continue
        if not is_excluded(r["name"]):
            result.append(r)
    return result


# ------------- MARKDOWN GENERATION -------------
def md_escape(text: str) -> str:
    """Escape markdown special characters in text."""
    if not text:
        return ""
    text = re.sub(r"\s+", " ", text).strip()
    return text.replace("|", "\\|")


def render_repo(repo: dict) -> str:
    """Render one repo as a Markdown bullet: - [name](url) — description"""
    name = repo["name"]
    url = repo["html_url"]
    desc = md_escape(repo.get("description") or "No description provided.")
    lang = repo.get("language")
    extra = f" `{lang}`" if lang else ""
    return f"- **[{name}]({url})**{extra} — {desc}\n"


def build_section(repos: list[dict]) -> str:
    if not repos:
        return "_Nothing here yet._\n"
    return "".join(render_repo(r) for r in repos)


# ---------------------- FILE REPLACEMENT --------------------------
def replace_between(
    text: str, start_marker: str, end_marker: str, new_body: str
) -> str:
    pattern = re.compile(
        re.escape(start_marker) + r"(.*?)" + re.escape(end_marker),
        re.DOTALL,
    )
    replacement = f"{start_marker}\n{new_body}\n{end_marker}"
    new_text, count = pattern.subn(replacement, text)
    if count == 0:
        print(f"WARNING: markers {start_marker}/{end_marker} not found in file.")
    return new_text


def main() -> None:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("ERROR: GITHUB_TOKEN env var not set", file=sys.stderr)
        sys.exit(1)

    repos = fetch_repos(token)
    repos = filter_repos(repos)

    # Most recent 5 (already sorted by updated desc from API, but re-sort to be safe)
    recent = sorted(
        repos,
        key=lambda r: r.get("updated_at", ""),
        reverse=True,
    )[:RECENT_COUNT]

    # All projects sorted by name (case-insensitive)
    all_sorted = sorted(repos, key=lambda r: r["name"].lower())

    recent_md = build_section(recent)
    all_md = build_section(all_sorted)

    # Read existing file
    with open(PROJECTS_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    content = replace_between(
        content,
        "<!-- CURRENT_PROJECTS_START -->",
        "<!-- CURRENT_PROJECTS_END -->",
        recent_md,
    )
    content = replace_between(
        content,
        "<!-- ALL_PROJECTS_START -->",
        "<!-- ALL_PROJECTS_END -->",
        all_md,
    )

    with open(PROJECTS_FILE, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"Updated {PROJECTS_FILE}: {len(recent)} recent, {len(all_sorted)} total.")


if __name__ == "__main__":
    main()
