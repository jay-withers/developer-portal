TF_DIR := terraform
SYNC := uv run --directory sync --extra dev

.DEFAULT_GOAL := help

.PHONY: help install lint fmt validate test test-sync test-terraform typecheck catalogue

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

install: ## Install mise tools, pre-commit hooks and Python dependencies (run once after cloning)
	mise install
	pre-commit install
	pre-commit install --hook-type commit-msg
	uv sync --directory sync --extra dev

lint: ## Run all pre-commit hooks against every file
	pre-commit run --all-files

fmt: ## terraform fmt -recursive
	terraform -chdir=$(TF_DIR) fmt -recursive

validate: ## terraform init (no backend) + validate
	terraform -chdir=$(TF_DIR) init -backend=false -input=false
	terraform -chdir=$(TF_DIR) validate

test: test-sync test-terraform ## Run both test suites (no credentials, no network)

test-sync: ## The sync's tests
	$(SYNC) pytest

test-terraform: ## terraform test (mocked provider)
	terraform -chdir=$(TF_DIR) init -backend=false -input=false
	terraform -chdir=$(TF_DIR) test

typecheck: ## Type-check the sync with mypy
	$(SYNC) mypy

catalogue: ## Print what the sync would send to Port, without sending it (needs gh auth login)
	@$(SYNC) python -m catalogue --dry-run
