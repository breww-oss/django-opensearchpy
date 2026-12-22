# Changelog

This changelog covers the Breww fork. For releases up to 9.0, see upstream's [HISTORY.rst](HISTORY.rst).

<!-- version list -->

## v10.0.1 (2026-12-22)

### Bug Fixes

- Look up related documents from the database the row was written to
  ([`a8caecc`](https://github.com/breww-oss/django-opensearchpy/commit/a8caeccffa28871a750867e44a0abf7c3902bd94))

### Continuous Integration

- Build the docs on pull requests and publish them from main
  ([`913e255`](https://github.com/breww-oss/django-opensearchpy/commit/913e2553fc398952ff7dc3b2a8b2cdb0457c193e))

### Documentation

- Correct claims the review found too strong
  ([`a549b16`](https://github.com/breww-oss/django-opensearchpy/commit/a549b16c7554eeeb87bcd4397430147318916397))

- Record the documentation site in the fork record
  ([`e52bbdc`](https://github.com/breww-oss/django-opensearchpy/commit/e52bbdc322f7c4453ec26ba27e9bda11469e6c05))

- Rewrite the documentation and build it with Zensical
  ([`e410051`](https://github.com/breww-oss/django-opensearchpy/commit/e41005139316c1ef9a34cf98b8a44e843fa4e826))


## v10.0.0 (2026-12-21)

### Bug Fixes

- Close the gaps a second audit found in the signal processors, rebuilds and shared indices
  ([`b725387`](https://github.com/breww-oss/django-opensearchpy/commit/b72538722f14e55f5149b233081dcb54bac9106a))

- Delete the document of a row deleted while it was being indexed
  ([`2745055`](https://github.com/breww-oss/django-opensearchpy/commit/27450556ffc86c2259347ba5bce0ee9fdc2eb1cf))

- Give post_index receivers the actions that were sent, not a spent generator
  ([`c05d008`](https://github.com/breww-oss/django-opensearchpy/commit/c05d008c92635f43afd399e7fd927c9bc691ffb4))

- Keep a document's index settings, share one index per name, report a missing Django class
  ([`d26e1b1`](https://github.com/breww-oss/django-opensearchpy/commit/d26e1b12253eeb63b2f70c642c7f499fed2d1300))

- Let the indexing queryset use prefetch_related on Django 5.0+
  ([`0fa24a3`](https://github.com/breww-oss/django-opensearchpy/commit/0fa24a37ab36f94a5b4d001e3a86d90dce8f7423))

- Make rebuilds safe on aliased and live indices, and refresh once per populate
  ([`4b1c2fd`](https://github.com/breww-oss/django-opensearchpy/commit/4b1c2fd4bd43f5e0e061be5f4c8497b5f298a161))

- Read a ListField once, keeping its value to ignore, and match --models app labels in any case
  ([`b569b73`](https://github.com/breww-oss/django-opensearchpy/commit/b569b7356d185f9397faf1df3d8f75747e49c766))

### Build System

- Require Django 5.2+ and Python 3.12+, and drop six and mock
  ([`f9e719a`](https://github.com/breww-oss/django-opensearchpy/commit/f9e719a679d62022056e3fc0e736aa69453b221d))

### Chores

- Add the breww-review lenses and skill
  ([`02f3456`](https://github.com/breww-oss/django-opensearchpy/commit/02f3456b2cb27b5d07c7fa19703be270ff3d2336))

- Point workflows and release config at main
  ([`ae636ea`](https://github.com/breww-oss/django-opensearchpy/commit/ae636eaf57b7240ed656515d76a90d2aa5f541d1))

### Continuous Integration

- Install the locked dependencies, and test Django 6.0 on Python 3.14
  ([`946d68b`](https://github.com/breww-oss/django-opensearchpy/commit/946d68b912b29e3e76c66dc46aa9583db6c905aa))

- Open the upstream-watch issue in this repository, not upstream's
  ([`b2f844b`](https://github.com/breww-oss/django-opensearchpy/commit/b2f844bdbaff5c7d3f733ed3a16df779676be904))

### Documentation

- Describe the read-back database, robust hooks, testing with on_commit and the deploy order
  ([`34bc39d`](https://github.com/breww-oss/django-opensearchpy/commit/34bc39d35517f6fb7f6a5fa4fed9599497e29a88))

- Record the audit fixes in the readme and fork record
  ([`6e2a78b`](https://github.com/breww-oss/django-opensearchpy/commit/6e2a78b443e436219b8196fea87d1e4b2afa4cda))

- Record the second audit's fixes in the fork record
  ([`8bd2554`](https://github.com/breww-oss/django-opensearchpy/commit/8bd2554a57d5a5480bd5041a03625a54026307bd))

- Repair the quickstart and Sphinx config, and drop the example project and Read the Docs config
  ([`cb365aa`](https://github.com/breww-oss/django-opensearchpy/commit/cb365aad06d1cf30c38c053b7130f3342f664992))

- Use the django-opensearchpy logo in the readme
  ([`cfbfd87`](https://github.com/breww-oss/django-opensearchpy/commit/cfbfd87292df27f8a3599fa2ed5fab94f16bb902))

### Features

- A get_id_field() hook, so to_queryset() works for documents that override generate_id()
  ([`4528677`](https://github.com/breww-oss/django-opensearchpy/commit/4528677da5a4dc40c86c25c602d53f64f869f666))

- Keep the index in line with the database on every path
  ([`db407f5`](https://github.com/breww-oss/django-opensearchpy/commit/db407f574cfce995e4fa041b8e37e43995c966b6))

### Refactoring

- Name the base exception and test helpers for OpenSearch, keeping the old names as aliases
  ([`3ff7bf7`](https://github.com/breww-oss/django-opensearchpy/commit/3ff7bf760d21bb6fa90860b6fb79a5c3053a4ff9))

### Testing

- Restore the settings and document options tests change
  ([`ab867bc`](https://github.com/breww-oss/django-opensearchpy/commit/ab867bccf6047636ab362d153a861c1a2a3551a5))

### Breaking Changes

- A signal processor's failure after the commit is now logged rather than raised; documents sharing
  an index that set one setting two ways raise ImproperlyConfigured; post_index can be sent more
  than once per update. Upgrading the celery processor from 9.x, deploy the workers before the code
  that queues tasks: a 9.x worker rejects related bulk tasks and tasks naming a non-default
  database.

- Django 4.2, 5.0 and 5.1 and Python 3.10 and 3.11 are no longer supported.


## v9.1.0 (2026-12-21)

### Bug Fixes

- Honour a document's select_related in the celery update task
  ([`4d7a0ac`](https://github.com/breww-oss/django-opensearchpy/commit/4d7a0ac5a41a052de458085b8a67485dbdebca4a))

- Let a document without a django model search
  ([`31ac4fe`](https://github.com/breww-oss/django-opensearchpy/commit/31ac4fef575e91890c71c760d7df9918a7301de0))

- Let celery bulk deletes succeed when the document is already gone
  ([`84f1133`](https://github.com/breww-oss/django-opensearchpy/commit/84f1133ae58957d5691306719be4ea65025de263))

- Process celery deletes after the commit, without writing back the deleted row
  ([`12a5af5`](https://github.com/breww-oss/django-opensearchpy/commit/12a5af5ec866c10b11bd576aba1dda19b5c8331e))

- Queue celery save tasks only for models the registry indexes
  ([`b832e66`](https://github.com/breww-oss/django-opensearchpy/commit/b832e66e5f34e7fe419197bc9098df47ccacf8bf))

- Send the celery save tasks once the transaction commits
  ([`24952f1`](https://github.com/breww-oss/django-opensearchpy/commit/24952f1dd11933f7455c4afaebf57bbe244ebc48))

### Build System

- Continue upstream's version line at 9.1.0
  ([`45853e8`](https://github.com/breww-oss/django-opensearchpy/commit/45853e8268ca7fec2c3b1f4a0d95fc9f1561769d))

- Lint and format with ruff
  ([`cf6e4b4`](https://github.com/breww-oss/django-opensearchpy/commit/cf6e4b44985b4744f3fcfcb026ef1edd593c77e0))

- Move the packaging metadata into pyproject.toml
  ([`7c2dee4`](https://github.com/breww-oss/django-opensearchpy/commit/7c2dee42053588d221787b9355f6ad5b844ea5e4))

- Publish as django-opensearchpy
  ([`00c3970`](https://github.com/breww-oss/django-opensearchpy/commit/00c3970220f6a11de2249a81542e41cc922eb7c3))

### Code Style

- Format the tree with ruff format
  ([`fc3179d`](https://github.com/breww-oss/django-opensearchpy/commit/fc3179d951230aed4b224718280af636827233ee))

### Continuous Integration

- Keep dependencies current with renovate
  ([`e11ec8e`](https://github.com/breww-oss/django-opensearchpy/commit/e11ec8ea66c33a182283df3feda5f588123d66c4))

- Open an issue when upstream moves ahead
  ([`d615b2a`](https://github.com/breww-oss/django-opensearchpy/commit/d615b2af354bd38beb5b4031443b5127c7842352))

- Publish to pypi via trusted publishing
  ([`9497122`](https://github.com/breww-oss/django-opensearchpy/commit/94971220e9a70ef6481a32119c32ababc6ce978c))

- Run the suite against opensearch 3.x
  ([`f466c82`](https://github.com/breww-oss/django-opensearchpy/commit/f466c82027f0ad3488100cc35fc1b0d1cb4a8999))

- Run the tests on github actions
  ([`e83c1e6`](https://github.com/breww-oss/django-opensearchpy/commit/e83c1e634edce667f735993b6f9ce2baa19a682c))

### Documentation

- Add security, contributing and pull request templates
  ([`eec5b88`](https://github.com/breww-oss/django-opensearchpy/commit/eec5b8801544aa2eac9f3e58afe198e5241fb6ea))

- Add the Breww fork header to the readme
  ([`f650f55`](https://github.com/breww-oss/django-opensearchpy/commit/f650f552cb0315d353f8778424e16d10a5926fba))

- Add the fork record
  ([`6842b6f`](https://github.com/breww-oss/django-opensearchpy/commit/6842b6f7c3830b3a117d253f69fbf762871e62d6))

- Convert the readme to markdown
  ([`ef41025`](https://github.com/breww-oss/django-opensearchpy/commit/ef41025ec2744695ef556b66425ccdb1dbb1d756))

- Describe opensearch rather than elasticsearch
  ([`f21f213`](https://github.com/breww-oss/django-opensearchpy/commit/f21f21308f2f4f56a9d4508215df0878782f95fc))

- Describe the port and list our fixes over upstream
  ([`68d6bcb`](https://github.com/breww-oss/django-opensearchpy/commit/68d6bcb972099be24a16cc5b68b2e5a2a834e5e4))

- Record our modifications in NOTICE
  ([`36ce56b`](https://github.com/breww-oss/django-opensearchpy/commit/36ce56bd20c973a698beb2101f6a15c53983b9e0))

- Repair links to files the adoption removed
  ([`a03982b`](https://github.com/breww-oss/django-opensearchpy/commit/a03982bddcc2db3b44c47cf5a4dbc669ed3c82af))

- Start the changelog at the fork point
  ([`a8b89cc`](https://github.com/breww-oss/django-opensearchpy/commit/a8b89ccaef677a353d73f46aadc29523a9a9d8ba))

### Features

- A bulk reindex task and a queue_bulk_reindex helper
  ([`9162fa5`](https://github.com/breww-oss/django-opensearchpy/commit/9162fa5ede8e00b6b0cf474604f930f784aeb7a1))

- A public registry method listing an instance's related documents
  ([`58e3ab4`](https://github.com/breww-oss/django-opensearchpy/commit/58e3ab4400c2e2bb94114ce809e222c413dc9329))

- A setting naming the celery queue the processor uses
  ([`679f207`](https://github.com/breww-oss/django-opensearchpy/commit/679f207dbcfae32e341d8c55d99271b48ca647c4))

- Rename the management command to opensearch_index
  ([`bd73448`](https://github.com/breww-oss/django-opensearchpy/commit/bd73448d492e73781b7f430d81b85f752ec5e811))

- Rename the settings to OPENSEARCH_DSL
  ([`9a75785`](https://github.com/breww-oss/django-opensearchpy/commit/9a75785695861b75f1597663418af073207a1131))

- Run on opensearch-py instead of elasticsearch-py
  ([`23d5a6c`](https://github.com/breww-oss/django-opensearchpy/commit/23d5a6cc0928950270cd4859c522c413e7f525db))

### Testing

- Standardise the suite on pytest
  ([`543e529`](https://github.com/breww-oss/django-opensearchpy/commit/543e529ea6812afeb29f9f61545e5ddede0c2859))


## v9.0.0 (2026-12-21) - fork point

django-opensearchpy forks [django-elasticsearch-dsl](https://github.com/django-es/django-elasticsearch-dsl) 9.0 (`49cea31`), to run on OpenSearch through opensearch-py. Version 9.0.0 here is upstream's 9.0 code, never published under this name; our releases continue upstream's line from it.
