"""Tests for the GitHub search client and the local SQLite store. No network."""

import tempfile
import unittest
from pathlib import Path

from github_repos import ApiError, GitHubClient, Repo, RepoStore


class FakeResponse:
    """Stands in for requests.Response."""

    def __init__(self, status_code: int = 200, payload=None, broken_json: bool = False):
        self.status_code = status_code
        self.payload = payload
        self.broken_json = broken_json

    def json(self):
        if self.broken_json:
            raise ValueError("not json")
        return self.payload


class FakeSession:
    def __init__(self, response: FakeResponse):
        self.response = response
        self.headers = {}
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params, timeout))
        return self.response


def api_item(**overrides):
    item = {
        "full_name": "cli/cli",
        "stargazers_count": 38000,
        "language": "Go",
        "description": "GitHub's official command line tool",
        "html_url": "https://github.com/cli/cli",
        "updated_at": "2026-11-30T10:00:00Z",
    }
    item.update(overrides)
    return item


class SearchTests(unittest.TestCase):
    def test_items_become_repos(self):
        session = FakeSession(FakeResponse(payload={"items": [api_item()]}))
        repos = GitHubClient(session=session).search("topic:cli", 10)

        self.assertEqual(len(repos), 1)
        self.assertEqual(repos[0].full_name, "cli/cli")
        self.assertEqual(repos[0].stars, 38000)
        self.assertEqual(session.calls[0][1]["q"], "topic:cli")
        self.assertEqual(session.calls[0][1]["per_page"], 10)

    def test_null_fields_get_a_safe_default(self):
        item = api_item(language=None, description=None, stargazers_count=None)
        session = FakeSession(FakeResponse(payload={"items": [item]}))
        repo = GitHubClient(session=session).search("x", 1)[0]

        self.assertEqual(repo.language, "unknown")
        self.assertEqual(repo.description, "")
        self.assertEqual(repo.stars, 0)

    def test_rate_limit_gets_a_clear_message(self):
        session = FakeSession(FakeResponse(status_code=403))
        with self.assertRaises(ApiError) as caught:
            GitHubClient(session=session).search("x", 1)
        self.assertIn("rate limited", str(caught.exception))

    def test_other_status_codes_are_errors(self):
        session = FakeSession(FakeResponse(status_code=500))
        with self.assertRaises(ApiError):
            GitHubClient(session=session).search("x", 1)

    def test_non_json_reply_is_an_error(self):
        session = FakeSession(FakeResponse(broken_json=True))
        with self.assertRaises(ApiError):
            GitHubClient(session=session).search("x", 1)

    def test_error_payload_instead_of_items_is_an_error(self):
        session = FakeSession(FakeResponse(payload={"message": "Validation Failed"}))
        with self.assertRaises(ApiError) as caught:
            GitHubClient(session=session).search("x", 1)
        self.assertIn("Validation Failed", str(caught.exception))


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.store = RepoStore(Path(self.folder.name) / "repos.db")
        self.addCleanup(self.store.close)

    def repo(self, name, stars, language="Python"):
        return Repo(name, stars, language, "", f"https://github.com/{name}", "2026-11-30")

    def test_saved_repos_come_back(self):
        self.store.save([self.repo("a/one", 10), self.repo("b/two", 20)])
        self.assertEqual(self.store.count(), 2)
        self.assertEqual([r.full_name for r in self.store.query()], ["b/two", "a/one"])

    def test_saving_the_same_repo_twice_updates_it(self):
        self.store.save([self.repo("a/one", 10)])
        self.store.save([self.repo("a/one", 99)])
        self.assertEqual(self.store.count(), 1)
        self.assertEqual(self.store.query()[0].stars, 99)

    def test_query_filters_by_language_ignoring_case(self):
        self.store.save([self.repo("a/one", 10), self.repo("b/two", 10, "Go")])
        found = self.store.query(language="python")
        self.assertEqual([r.full_name for r in found], ["a/one"])

    def test_query_filters_by_stars_and_orders_by_name(self):
        self.store.save([self.repo("z/last", 5000), self.repo("a/first", 5000)])
        self.store.save([self.repo("m/low", 5)])
        found = self.store.query(min_stars=1000, order="name")
        self.assertEqual([r.full_name for r in found], ["a/first", "z/last"])

    def test_limit_is_honoured(self):
        self.store.save([self.repo(f"a/r{n}", n) for n in range(5)])
        self.assertEqual(len(self.store.query(limit=2)), 2)

    def test_clear_empties_the_table(self):
        self.store.save([self.repo("a/one", 10)])
        self.assertEqual(self.store.clear(), 1)
        self.assertEqual(self.store.count(), 0)


if __name__ == "__main__":
    unittest.main()
