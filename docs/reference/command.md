<!-- Modified by Breww, 2026. -->

# The `opensearch_index` command

```sh
python manage.py opensearch_index ACTION [options]
```

[Managing indices](../guides/indices.md) explains which action to use and how rebuilding with an alias works.

## Actions

Give exactly one.

| Action | What it does |
|---|---|
| `--create` | Create the indices with their mappings. Fails if an index already exists. |
| `--populate` | Index every row. The indices should already exist, or OpenSearch creates them with guessed mappings. |
| `--rebuild` | Delete, recreate and populate the indices. With `--use-alias`, build new ones and switch over. |
| `--delete` | Delete the indices. |

## Options

| Option | Applies to | What it does |
|---|---|---|
| `--models app[.model] ...` | All | Only the indices for these apps or models. Case doesn't matter. |
| `-f` | `--delete`, `--rebuild` | Don't ask for confirmation. |
| `--use-alias` | `--rebuild` | Build new indices, then point an alias at them. Never asks for confirmation. |
| `--use-alias` | `--delete` | Delete the indices an alias points at. |
| `--use-alias-keep-index` | `--rebuild --use-alias` | Keep the indices the alias pointed at before. An ordinary index with the alias's name is still deleted. |
| `--no-catch-up` | `--rebuild --use-alias` | Skip the second pass that applies writes made during the rebuild. |
| `--parallel`, `--no-parallel` | `--populate`, `--rebuild` | Send data from several threads, or not. Overrides [`OPENSEARCH_DSL_PARALLEL`](settings.md#opensearch_dsl_parallel). |
| `--refresh` | `--populate`, `--rebuild` | Refresh each index at the end, even where the document's `auto_refresh` is off. |
| `--no-count` | `--populate`, `--rebuild` | Don't count rows for the progress message. |

## Examples

Rebuild everything without a prompt, for example in a development setup script:

```sh
python manage.py opensearch_index --rebuild -f
```

Rebuild one model's index while it is in use:

```sh
python manage.py opensearch_index --rebuild --use-alias --models cars.Car
```

Delete the indices behind one app's aliases:

```sh
python manage.py opensearch_index --delete --use-alias --models cars
```
