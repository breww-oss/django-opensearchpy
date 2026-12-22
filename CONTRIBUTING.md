# Contributing

Thanks for considering it. Issues and pull requests are both welcome. To report a security problem, follow [SECURITY.md](SECURITY.md) instead of opening an issue.

## Before a large change

Open an issue first. We would rather talk about the approach than have you
write something we then ask you to restructure.

## Development setup

You need [uv](https://docs.astral.sh/uv/) and, for the integration tests, a search server.

```sh
git clone https://github.com/breww-oss/django-opensearchpy.git
cd django-opensearchpy
uv sync
```

### Running the tests

Most of the unit tests need no server:

```sh
uv run pytest
```

The integration tests, and the eight `SearchIndexTestCase` command tests, need an OpenSearch server. Start a throwaway
single-node one with security off, then point the suite at it with `--opensearch`:

```sh
docker run -d --name dosp-search -p 127.0.0.1:19200:9200 \
  -e discovery.type=single-node -e DISABLE_SECURITY_PLUGIN=true -e DISABLE_INSTALL_DEMO_CONFIG=true \
  opensearchproject/opensearch:3.10.1
OPENSEARCH_URL=http://127.0.0.1:19200 uv run pytest --opensearch
```

Add `--signal-processor celery` to run the suite with the Celery signal processor; CI runs both.

### Linting and formatting

```sh
uv run ruff check .
uv run ruff format .
```

CI runs `ruff format --check`, so commit the formatted result.

### Documentation

The documentation is Markdown in `docs/`, built with [Zensical](https://zensical.org). Preview it while you edit:

```sh
uv run --group docs zensical serve
```

The API reference comes from docstrings. CI fails on broken links, so check before you push:

```sh
uv run --group docs zensical build --clean --strict
```

Merging to `main` publishes the site. It describes the latest release, so document a change in the pull request that
makes it, and add a "Changed in" note where behaviour differs between versions.

## Commit messages

This repository uses [conventional commits](https://www.conventionalcommits.org)
and **CI checks every commit in a pull request**, so a commit like
`fixed the bug` will fail the build.

    fix(signals): dispatch deletes after the transaction commits
    feat: add a bulk reindex task
    docs: explain the queue setting

Types: `build`, `ci`, `docs`, `feat`, `fix`, `perf`, `refactor`, `revert`,
`style`, `test`, `chore`. A `feat` or `fix` triggers a release; the rest do
not. Breaking changes carry a `BREAKING CHANGE:` footer.

Run `pre-commit install --hook-type pre-commit --hook-type commit-msg` and the check runs locally
before it runs in CI.

## Pull requests

- One concern per pull request.
- Add a test. If the change is genuinely untestable, say why in the
  description.
- `uv run ruff check .` and `uv run pytest --opensearch` (see [Running the tests](#running-the-tests)) should both pass.

## What we will and will not take

We will take bug fixes, documentation, and features that fit what this
package is for, plus anything that reduces our divergence from
upstream ([django-es/django-elasticsearch-dsl](https://github.com/django-es/django-elasticsearch-dsl)).
A fix that applies to upstream too is worth offering there as well.

We will probably decline changes that widen the supported version range,
add a dependency, or change the public API without an issue discussing it
first — not because they are unwelcome, but because they are decisions with
consequences for everyone already installing this.
