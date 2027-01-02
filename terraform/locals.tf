locals {
  # The keys must match CLOUDS in sync/src/catalogue/entities.py.
  cloud_colors = {
    "Azure"        = "blue"
    "Google Cloud" = "green"
    "AWS"          = "orange"
    "Cloudflare"   = "yellow"
  }

  # The issue labels jay-withers/workflows opens. Must match WAITING_LABELS in
  # sync/src/catalogue/github.py.
  waiting_colors = {
    "terraform-pending" = "yellow"
    "deploy-pending"    = "yellow"
    "drift"             = "yellow"
    "deploy-failed"     = "red"
    "build-failed"      = "red"
  }

  # Rule name in factory's standard check => title. The sync reads the same file.
  standard_rules = jsondecode(file("${path.module}/standard-rules.json"))

  table_columns = [
    "$title", "description", "cloud", "waiting", "standard_findings", "open_prs", "live_url",
    "docs_url", "github_url", "release", "last_synced",
  ]

  needs_me_columns = [
    "$title", "waiting", "waiting_urls", "open_prs", "standard_findings", "github_url", "last_synced",
  ]
}
