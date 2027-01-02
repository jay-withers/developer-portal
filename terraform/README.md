# terraform

What a repository looks like in Port, and the page that lists them. `make validate` and
`make test` need no credentials. cd-terraform applies it on merge.

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.9 |
| <a name="requirement_port"></a> [port](#requirement\_port) | ~> 2.46 |

## Providers

| Name | Version |
| ---- | ------- |
| <a name="provider_port"></a> [port](#provider\_port) | ~> 2.46 |

## Modules

No modules.

## Resources

| Name | Type |
| ---- | ---- |
| [port_blueprint.repository](https://registry.terraform.io/providers/port-labs/port-labs/latest/docs/resources/blueprint) | resource |
| [port_blueprint_relation.depends_on](https://registry.terraform.io/providers/port-labs/port-labs/latest/docs/resources/blueprint_relation) | resource |
| [port_page.needs_me](https://registry.terraform.io/providers/port-labs/port-labs/latest/docs/resources/page) | resource |
| [port_page.repositories](https://registry.terraform.io/providers/port-labs/port-labs/latest/docs/resources/page) | resource |
| [port_scorecard.standard](https://registry.terraform.io/providers/port-labs/port-labs/latest/docs/resources/scorecard) | resource |

## Inputs

No inputs.

## Outputs

No outputs.
<!-- END_TF_DOCS -->
