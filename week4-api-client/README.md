# Week 4: GitHub REST API client

Search GitHub for repositories, save what comes back into a local SQLite file,
then query that file with no network at all.

```text
$ python github_repos.py fetch "topic:cli language:python" --limit 5
Saved 5 repositories. The database holds 5.

$ python github_repos.py list --min-stars 10000 --limit 2
 1. yt-dlp/yt-dlp (212,641 stars, Python)
    A feature-rich command-line audio/video downloader
    https://github.com/yt-dlp/yt-dlp
 2. sherlock-project/sherlock (120,740 stars, Python)
    Hunt down social media accounts by username across social networks
    https://github.com/sherlock-project/sherlock
```

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

No API key and no account. GitHub allows 10 searches a minute without a token,
which is plenty for this.

## Commands

| Command | What it does |
| --- | --- |
| `fetch "QUERY" --limit N` | Calls GitHub, saves the repos. `N` is 1 to 100. |
| `list --language python --min-stars 1000 --order stars --limit 20` | Queries the local file. All flags optional. |
| `clear` | Empties the database. |

`--order` accepts `stars`, `updated` or `name`.

Queries use GitHub's own search syntax: `"topic:cli language:python"`,
`"stars:>5000 user:torvalds"`, `"pushed:>2026-11-01"`.

## Where the four requirements live

| Requirement | In the code | What it means |
| --- | --- | --- |
| Hit the API | `GitHubClient.search()` | `requests.Session.get()` with a 10 second timeout, against `/search/repositories`. |
| Parse the response | `Repo.from_api()` | GitHub's JSON is untrusted: fields can be `null`, so each one is read and defaulted. |
| Store locally | `RepoStore.save()` | `sqlite3`, in the standard library. No install, and the file `repos.db` is a real database you can open. |
| Query them | `RepoStore.query()` | Builds one parameterised `SELECT` with optional `--language` and `--min-stars`. |

## The four ideas worth explaining

1. **Three layers, three jobs.** `GitHubClient` knows HTTP. `RepoStore` knows SQL.
   `Repo` is a plain container both share. Because HTTP can be replaced with a
   fake object, all 12 tests run offline.
2. **Untrusted input, checked once.** Every value from GitHub goes through
   `Repo.from_api()`. `stargazers_count` might be `null`, `language` might be
   `null`. `int(x or 0)` and `str(x or "")` turn both into something SQLite accepts.
3. **Parameters, not string joins.** `query()` puts values in `?` placeholders and
   passes a list. The one thing that cannot be a placeholder is the `ORDER BY`
   column, so `ORDER_BY` is a whitelist of three known strings. That is how you
   keep SQL injection out of a filter builder.
4. **Upsert instead of duplicates.** `ON CONFLICT (full_name) DO UPDATE` means
   fetching the same repo twice refreshes its star count rather than storing two
   rows. `full_name` is the primary key.

## Errors you can expect

| Message | Cause |
| --- | --- |
| `Could not reach GitHub: ...` | No network, or DNS, or a timeout after 10 seconds |
| `GitHub refused the search (403)` | Rate limited, 10 searches a minute |
| `GitHub answered with status 422.` | The query string is not valid search syntax |
| `--limit must be between 1 and 100` | GitHub caps the page size at 100 |

Errors go to stderr and the exit code is 1, so a script calling this can tell it
failed.

## Check it

```bash
python -m unittest -v
```

12 tests: parsing (including nulls), each error path, and the store (filters,
ordering, limit, upsert, clear). None of them touch the network.
