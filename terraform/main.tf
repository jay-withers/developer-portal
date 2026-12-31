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
      last_synced = {
        title       = "Last synced"
        description = "When this entry was last checked against GitHub. More than a day or two old means the sync is failing"
        format      = "date-time"
      }
    }

    number_props = {
      open_prs = {
        title = "Open pull requests"
      }
    }

    array_props = {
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

resource "port_page" "repositories" {
  identifier  = "estate_repositories"
  title       = "Repositories"
  description = "Every active repository, refreshed daily."
  icon        = "Microservice"
  type        = "blueprint-entities"
  blueprint   = port_blueprint.repository.identifier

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
