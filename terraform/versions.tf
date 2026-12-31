terraform {
  required_version = ">= 1.9"

  # Anything not touching state must init with -backend=false, or this prompts.
  backend "azurerm" {}

  required_providers {
    port = {
      source  = "port-labs/port-labs"
      version = "~> 2.46"
    }
  }
}

# PORT_CLIENT_ID and PORT_CLIENT_SECRET come from the environment.
provider "port" {}
