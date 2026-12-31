mock_provider "port" {}

run "the_table_shows_only_real_properties" {
  command = plan

  assert {
    condition = alltrue([
      for column in local.table_columns : contains(concat(
        ["$title"],
        keys(port_blueprint.repository.properties.string_props),
        keys(port_blueprint.repository.properties.number_props),
        keys(port_blueprint.repository.properties.array_props),
      ), column)
    ])
    error_message = "A column in table_columns isn't a property of the blueprint."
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
