mock_provider "port" {}

run "the_table_shows_only_real_properties" {
  command = plan

  assert {
    condition = alltrue([
      for column in concat(local.table_columns, local.needs_me_columns) : contains(concat(
        ["$title"],
        keys(port_blueprint.repository.properties.string_props),
        keys(port_blueprint.repository.properties.number_props),
        keys(port_blueprint.repository.properties.array_props),
        keys(port_blueprint.repository.properties.boolean_props),
      ), column)
    ])
    error_message = "A column of a table isn't a property of the blueprint."
  }
}

run "a_repository_depends_on_repositories" {
  command = plan

  assert {
    condition     = port_blueprint_relation.depends_on.target == port_blueprint.repository.identifier && port_blueprint_relation.depends_on.many
    error_message = "depends_on should point at many of the same blueprint."
  }
}

run "one_catalogue_page" {
  command = plan

  assert {
    condition     = port_blueprint.repository.create_catalog_page == false
    error_message = "Port would add a second page beside port_page.repositories."
  }
}

run "each_rule_of_the_standard_is_checked_by_its_own_name" {
  command = plan

  assert {
    condition = {
      for rule in port_scorecard.standard.rules :
      rule.identifier => jsondecode(rule.query.conditions[0]).value
    } == { for id in keys(local.standard_rules) : id => "[${id}]" }
    error_message = "Every rule should look for its own name, in brackets, among the failing ones."
  }
}

run "a_repository_that_was_not_checked_gets_no_scorecard" {
  command = plan

  assert {
    condition     = jsondecode(port_scorecard.standard.filter.conditions[0]) == { property = "standard_checked", operator = "=", value = true }
    error_message = "Without the filter, a skipped repository would pass every rule."
  }
}

run "the_needs_me_page_shows_only_what_needs_the_owner" {
  command = plan

  assert {
    condition     = jsondecode(port_page.needs_me.widgets[0]).dataset.rules == [{ property = "needs_me", operator = "=", value = true }]
    error_message = "Without the filter, the page would list every repository."
  }

  assert {
    condition     = port_page.repositories.after == port_page.needs_me.identifier
    error_message = "Needs me should come first in the sidebar."
  }
}
