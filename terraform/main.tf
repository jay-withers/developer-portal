# The sync writes the entities, so a property here needs its value in
# sync/src/catalogue/entities.py.
resource "port_blueprint" "repository" {
  identifier  = "estate_repository"
  title       = "Repository"
  description = "Every active repository. Filled in daily by jay-withers/developer-portal."
  icon        = "Microservice"

  # The page below replaces the one Port would make.
  create_catalog_page = false

  properties = {
    string_props = {
      description = {
        title = "Description"
      }
      cloud = {
        title       = "Cloud"
        description = "Where it mainly runs, from its topics"
        enum        = keys(local.cloud_colors)
        enum_colors = local.cloud_colors
      }
      github_url = {
        title  = "GitHub"
        format = "url"
      }
      live_url = {
        title  = "Live address"
        format = "url"
      }
      docs_url = {
        title       = "Docs"
        description = "The docs folder, or the README where there isn't one"
        format      = "url"
      }
      release = {
        title = "Latest release"
      }
      last_pushed = {
        title  = "Last pushed"
        format = "date-time"
      }
      standard_failing = {
        title       = "Failing rules"
        description = "What the scorecard reads. \"To fix for the standard\" says more"
      }
      last_synced = {
        title       = "Last synced"
        description = "When this entry was last checked against GitHub. More than a day or two old means the sync is failing"
        format      = "date-time"
      }
    }

    boolean_props = {
      standard_checked = {
        title       = "Checked against the standard"
        description = "No for a repository the standard skips on purpose"
      }
      needs_me = {
        title       = "Needs me"
        description = "Something is waiting or failing, a pull request is open, or there is something to fix for the standard. Always no for a parked repository"
      }
    }

    number_props = {
      open_prs = {
        title = "Open pull requests"
      }
    }

    array_props = {
      standard_findings = {
        title        = "To fix for the standard"
        string_items = {}
      }
      topics = {
        title        = "Topics"
        string_items = {}
      }
      waiting = {
        title       = "Waiting or failing"
        description = "Open issues for a held or failed deploy, Terraform run or build, or drift"
        string_items = {
          enum        = keys(local.waiting_colors)
          enum_colors = local.waiting_colors
        }
      }
      waiting_urls = {
        title        = "Issues to look at"
        string_items = { format = "url" }
      }
    }
  }
}

# Separate because Port wants a relation's target to exist first, and this one
# points at its own blueprint.
resource "port_blueprint_relation" "depends_on" {
  blueprint   = port_blueprint.repository.identifier
  identifier  = "depends_on"
  title       = "Depends on"
  description = "Repositories this one builds on or deploys to"
  target      = port_blueprint.repository.identifier
  many        = true
}

resource "port_scorecard" "standard" {
  identifier = "repo_standard"
  title      = "Repo standard"
  blueprint  = port_blueprint.repository.identifier

  # A skipped repository has no failing rules, so it would pass them all.
  filter = {
    combinator = "and"
    conditions = [jsonencode({
      property = "standard_checked"
      operator = "="
      value    = true
    })]
  }

  levels = [
    { title = "Below standard", color = "red" },
    { title = "Meets standard", color = "green" },
  ]

  rules = [for id, title in local.standard_rules : {
    identifier = id
    title      = title
    level      = "Meets standard"
    query = {
      combinator = "and"
      conditions = [jsonencode({
        property = "standard_failing"
        operator = "doesNotContains"
        value    = "[${id}]"
      })]
    }
  }]
}

resource "port_page" "needs_me" {
  identifier  = "estate_needs_me"
  title       = "Needs me"
  description = "Repositories with something waiting, failing, open or to fix, as of this morning. Empty is good."
  icon        = "Alert"
  type        = "blueprint-entities"
  blueprint   = port_blueprint.repository.identifier

  widgets = [
    jsonencode({
      id        = "estateNeedsMeTable"
      type      = "table-entities-explorer"
      blueprint = port_blueprint.repository.identifier
      dataset = {
        combinator = "and"
        rules      = [{ property = "needs_me", operator = "=", value = true }]
      }
      blueprintConfig = {
        (port_blueprint.repository.identifier) = {
          sortSettings = {
            sortBy = [{ property = "$title", order = "asc" }]
          }
          propertiesSettings = {
            order = local.needs_me_columns
            shown = local.needs_me_columns
          }
        }
      }
    })
  ]
}

resource "port_page" "repositories" {
  identifier  = "estate_repositories"
  title       = "Repositories"
  description = "Every active repository, refreshed daily."
  icon        = "Microservice"
  type        = "blueprint-entities"
  blueprint   = port_blueprint.repository.identifier
  after       = port_page.needs_me.identifier

  widgets = [
    jsonencode({
      id        = "estateRepositoriesTable"
      type      = "table-entities-explorer"
      blueprint = port_blueprint.repository.identifier
      dataset = {
        combinator = "and"
        rules      = []
      }
      blueprintConfig = {
        (port_blueprint.repository.identifier) = {
          sortSettings = {
            sortBy = [{ property = "$title", order = "asc" }]
          }
          propertiesSettings = {
            order = local.table_columns
            shown = local.table_columns
          }
        }
      }
    })
  ]

  depends_on = [port_blueprint_relation.depends_on]
}
