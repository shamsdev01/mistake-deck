"""Search GitHub repositories, store the results in SQLite, and query them offline.

    python github_repos.py fetch "language:python topic:cli" --limit 20
    python github_repos.py list --language python --min-stars 1000
    python github_repos.py clear
"""

import argparse
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

import requests

API_URL = "https://api.github.com/search/repositories"
DATABASE_FILE = Path("repos.db")
TIMEOUT_SECONDS = 10

# Only these strings may reach an ORDER BY clause. Anything else is a SQL injection risk.
ORDER_BY = {
    "stars": "stars DESC",
    "updated": "updated_at DESC",
    "name": "full_name ASC",
}


class ApiError(Exception):
    """A problem talking to GitHub, worded for a human."""


@dataclass
class Repo:
    """One repository, with only the fields worth storing."""

    full_name: str
    stars: int
    language: str
    description: str
    url: str
    updated_at: str

    @classmethod
    def from_api(cls, item: dict) -> "Repo":
        """Build a card from GitHub's JSON, which leaves some fields null."""
        return cls(
            full_name=str(item["full_name"]),
            stars=int(item.get("stargazers_count") or 0),
            language=str(item.get("language") or "unknown"),
            description=str(item.get("description") or ""),
            url=str(item.get("html_url") or ""),
            updated_at=str(item.get("updated_at") or ""),
        )


class GitHubClient:
    """The only class that knows about HTTP."""

    def __init__(self, session: requests.Session | None = None) -> None:
        # A session is injectable so the tests can answer without a network.
        self.session = session or requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/vnd.github+json",
                "User-Agent": "week4-api-client",
            }
        )

    def search(self, query: str, limit: int) -> list[Repo]:
        """Ask GitHub for repositories and turn them into Repo objects."""
        params = {"q": query, "sort": "stars", "order": "desc", "per_page": limit}
        try:
            response = self.session.get(API_URL, params=params, timeout=TIMEOUT_SECONDS)
        except requests.RequestException as error:
            raise ApiError(f"Could not reach GitHub: {error}") from error

        if response.status_code == 403:
            # The free tier allows 10 searches a minute. Nothing to retry blind.
            raise ApiError(
                "GitHub refused the search (403). You are probably rate limited, "
                "wait a minute and try again."
            )
        if response.status_code != 200:
            raise ApiError(f"GitHub answered with status {response.status_code}.")

        try:
            payload = response.json()
        except ValueError as error:
            raise ApiError("GitHub answered with something that was not JSON.") from error

        items = payload.get("items")
        if not isinstance(items, list):
            # GitHub reports errors as a dict with a "message" key, not a list of results.
            raise ApiError(f"Unexpected reply from GitHub: {payload.get('message', payload)}")

        return [Repo.from_api(item) for item in items]


class RepoStore:
    """SQLite: the local copy you can query without touching the network."""

    def __init__(self, path: Path) -> None:
        self.connection = sqlite3.connect(path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS repos (
                full_name   TEXT PRIMARY KEY,
                stars       INTEGER NOT NULL,
                language    TEXT NOT NULL,
                description TEXT NOT NULL,
                url         TEXT NOT NULL,
                updated_at  TEXT NOT NULL
            )
            """
        )
        self.connection.execute(
            "CREATE INDEX IF NOT EXISTS repos_stars ON repos (stars DESC)"
        )
        self.connection.commit()

    def save(self, repos: list[Repo]) -> int:
        """Insert new repos, refresh the ones already stored. Returns rows written."""
        rows = [
            (
                repo.full_name,
                repo.stars,
                repo.language,
                repo.description,
                repo.url,
                repo.updated_at,
            )
            for repo in repos
        ]
        self.connection.executemany(
            """
            INSERT INTO repos (full_name, stars, language, description, url, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (full_name) DO UPDATE SET
                stars       = excluded.stars,
                language    = excluded.language,
                description = excluded.description,
                url         = excluded.url,
                updated_at  = excluded.updated_at
            """,
            rows,
        )
        self.connection.commit()
        return len(rows)

    def query(
        self,
        language: str | None = None,
        min_stars: int = 0,
        order: str = "stars",
        limit: int = 20,
    ) -> list[Repo]:
        """Filter the stored repos. Language matching ignores case."""
        sql = "SELECT * FROM repos WHERE stars >= ?"
        values: list[object] = [min_stars]
        if language:
            sql += " AND language = ? COLLATE NOCASE"
            values.append(language)
        sql += f" ORDER BY {ORDER_BY[order]} LIMIT ?"
        values.append(limit)

        try:
            rows = self.connection.execute(sql, values).fetchall()
        except sqlite3.Error as error:
            raise ApiError(f"Could not read the database: {error}") from error
        return [Repo(**dict(row)) for row in rows]

    def count(self) -> int:
        return self.connection.execute("SELECT COUNT(*) FROM repos").fetchone()[0]

    def clear(self) -> int:
        """Empty the table. Returns how many repos were removed."""
        removed = self.count()
        self.connection.execute("DELETE FROM repos")
        self.connection.commit()
        return removed

    def close(self) -> None:
        self.connection.close()


def print_repos(repos: list[Repo]) -> None:
    if not repos:
        print("No repositories stored yet. Run fetch first.")
        return
    for number, repo in enumerate(repos, start=1):
        stars = f"{repo.stars:,}"
        print(f"{number:>2}. {repo.full_name} ({stars} stars, {repo.language})")
        if repo.description:
            print(f"    {repo.description}")
        print(f"    {repo.url}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    fetch_command = commands.add_parser("fetch", help="Search GitHub and save the results")
    fetch_command.add_argument("query", help="A GitHub search query, for example 'topic:cli'")
    fetch_command.add_argument("--limit", type=int, default=20, help="How many to fetch (1-100)")

    list_command = commands.add_parser("list", help="Show stored repos")
    list_command.add_argument("--language", help="Only this language, for example python")
    list_command.add_argument("--min-stars", type=int, default=0)
    list_command.add_argument("--order", choices=sorted(ORDER_BY), default="stars")
    list_command.add_argument("--limit", type=int, default=20)
    list_command.add_argument("--db", type=Path, default=DATABASE_FILE)

    commands.add_parser("clear", help="Delete every stored repo").add_argument(
        "--db", type=Path, default=DATABASE_FILE
    )

    args = parser.parse_args(argv)

    try:
        if args.command == "fetch":
            if not 1 <= args.limit <= 100:
                raise ApiError("--limit must be between 1 and 100, GitHub's page size limit.")
            repos = GitHubClient().search(args.query, args.limit)
            store = RepoStore(DATABASE_FILE)
            try:
                store.save(repos)
                print(f"Saved {len(repos)} repositories. The database holds {store.count()}.")
            finally:
                store.close()
        elif args.command == "list":
            store = RepoStore(args.db)
            try:
                print_repos(
                    store.query(
                        language=args.language,
                        min_stars=args.min_stars,
                        order=args.order,
                        limit=args.limit,
                    )
                )
            finally:
                store.close()
        else:
            store = RepoStore(args.db)
            try:
                print(f"Removed {store.clear()} repositories.")
            finally:
                store.close()
    except ApiError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
