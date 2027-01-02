# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

The README says what this is and how to use it. The plan behind it, including the steps not
built yet, is in jay-withers/factory, under its plans.

## Traps

- **The blueprint and the sync must agree.** Port refuses a value that isn't in an enum, so
  `cloud_colors` matches `CLOUDS`, `waiting_colors` matches `WAITING_LABELS`, and each
  property in `terraform/main.tf` has a value in `entities.build`.
  `sync/tests/test_blueprint.py` checks all three.
- **An incomplete answer from GitHub must fail the sync.** It deletes whatever GitHub doesn't
  list, so `github.parse` refuses errors, an empty list and a second page.
- **Everything the sync reads is sent to a third party.** Keep `privacy: PUBLIC` in the query,
  and keep personal details out of `sync/estate.toml`.
- **The sync has no runtime dependencies**, so no third-party code runs beside Port's
  credentials. `schedule-catalogue` runs it with plain Python for the same reason.
- **The scorecard's rules are `terraform/standard-rules.json`**, read by Terraform and the
  sync. Each key is a rule name in factory's standard check script, up to any colon.
  A finding under a name not listed would show as a pass, so the sync fails and names it.
- **A failed standard check is not a pass.** The sync then marks every repository as not
  checked, which takes away its scorecard, and fails after updating the rest. It also puts
  this repository on the "Needs me" page, which would otherwise look clear.
- **The sync runs that script from factory's `main`, beside Port's credentials.** They aren't
  in its environment, but it could still reach them, so factory's `main` is trusted as much
  as this repo's.
- **`depends_on` is its own Terraform resource**: Port wants a relation's target to exist
  first, and this one points at its own blueprint. Declaring it inline too makes the two
  fight, and removing it deletes its values.
- **The blueprint is `estate_repository`**, not `repository`, to stay clear of the blueprints
  Port's own GitHub app and sample data make.

## Auth

- **Port:** `PORT_CLIENT_ID` and `PORT_CLIENT_SECRET` are secrets of the main-only `apply`
  environment. They can change the portal, so pull requests get no plan, and drift runs in
  `apply` too. Every call to `terraform-deploy.yml` needs `secrets: inherit` and
  `github-environment: apply`.
- **State:** the `developer-portal` container in `sttfsharedjw2`, through a state-only identity
  from github-repos' `state_consumers`.
- **GitHub:** the workflow's own token, which reads any public repository.

## Terraform layout

Enforced by `scripts/check-tf-standards.sh`, a verbatim copy of
`template-repo-terraform-root`'s: re-copy it, never edit it. There is one environment, `dev`.

## Commit messages

[Conventional Commits](https://www.conventionalcommits.org/), enforced by commitlint.

## Decisions not to re-litigate

Changes considered and declined, one line each: what, why not, and what
would change the answer. Reviews read this first, so they don't propose
them again.

- Port's own GitHub app for the catalogue: it asks for write access to Actions and pull
  requests. The sync needs only public reads.
- Make targets for a local init and plan: a plan needs Port's credentials, which can change
  everything in the portal, on a laptop. Revisit if Port offers a read-only pair.
