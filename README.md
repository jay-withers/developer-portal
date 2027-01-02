# developer-portal

The estate's developer portal, on [Port](https://app.port.io). One place to see every
repository: what it is, which cloud it runs on, its live address and docs, what it depends
on, how many pull requests are open, whether a deploy is waiting or has failed, and whether
it meets the [repo standard](https://github.com/jay-withers/factory/blob/main/docs/repo-standard.md).

- `terraform/` defines what a repository looks like in Port, and the page that lists them.
- `sync/` fills it in: a Python script that reads GitHub each morning and sends the result
  to Port.

Only what is already public on GitHub is sent. Nothing depends on Port: if it goes away,
everything it shows is still on GitHub.

## Using it

Open **Needs me** first. It lists only the repositories with something waiting or failing, an
open pull request, or something to fix for the standard. An empty page means nothing needs
you. Parked repositories stay off it. It is as fresh as the last sync, so a pull request
Renovate has since merged can still be counted.

Open **Repositories** in Port's catalogue. Open a repository to see its links and what it
depends on. **Last synced** says how fresh an entry is.

The **Repo standard** scorecard, on each repository's **Scorecards** tab, has one rule for each
thing factory's standard check looks for. **To fix for the standard** says what is wrong
in words. Repositories the standard skips on purpose have no scorecard.

To refresh sooner than the next morning, run **Actions → schedule-catalogue → Run workflow**.

A failed sync opens a `sync-failed` issue here, which closes itself on the next success.

## Changing what it shows

| To change | Edit |
| --- | --- |
| A live address, or a dependency the sync can't find | `sync/estate.toml` |
| Which repositories are parked | `parked` in `sync/estate.toml` |
| Which cloud a repository is under | Its topics, in [github-repos](https://github.com/jay-withers/github-repos) |
| A table's columns | `table_columns` or `needs_me_columns` in `terraform/locals.tf` |
| A rule on the scorecard | `terraform/standard-rules.json`, to match factory's standard check |
| The fields | `terraform/main.tf` and `sync/src/catalogue/entities.py` together |

The sync finds pins of `workflows`, `appkit`, `dev-containers` and `renovate` for itself.
A new or archived repository needs no change here, unless `sync/estate.toml` names it: the
sync then still runs, but fails at the end and says which name to remove.

Merging a change under `terraform/` applies it. One that deletes or replaces anything waits
in a `terraform-pending` issue for **Actions → cd-terraform → Run workflow**.

Saving a view for everyone in Port changes the page Terraform manages, and the next apply
puts it back. Change its columns as above instead.

## First-time setup

1. [github-repos](https://github.com/jay-withers/github-repos) makes the `apply` environment,
   the state container and the identity that reaches it.
2. In Port, open **Credentials** and copy the client ID and secret into this repository's
   `apply` environment as the secrets `PORT_CLIENT_ID` and `PORT_CLIENT_SECRET`. Not as
   repository secrets: only `main` can use `apply`, and these credentials can change
   everything in Port.
3. Run **cd-terraform**, then **schedule-catalogue**.

## Working on it

Set a machine up once with [toolchain](https://github.com/jay-withers/toolchain), then:

```bash
mise trust && make install
make test        # both suites: no credentials, no network
make typecheck
make lint
make catalogue   # print what would be sent to Port, using your own gh login
```
