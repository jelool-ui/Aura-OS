# SPDX-License-Identifier: GPL-3.0-or-later
# AURION OS — developer entry points. `make help` lists targets.

.DEFAULT_GOAL := help
AURION_VERSION := $(shell sed -n 's/^AURION_VERSION="\(.*\)"$$/\1/p' aurion.conf)
ISO ?= out/aurion-$(AURION_VERSION)-amd64.iso
.PHONY: help env deps deps-all lint test check packages test-packages iso test-iso test-install

help: ## Show this help
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-14s %s\n", $$1, $$2}'

env: ## Audit the build host (OS, arch, disk, git)
	./scripts/check-env.sh

deps: ## Check core + lint dependencies
	./scripts/check-deps.sh --profile core --profile lint

deps-all: ## Check every dependency profile (packaging, desktop, iso…)
	./scripts/check-deps.sh --profile all

lint: ## Run static checks (shellcheck, yamllint, JSON, config)
	./scripts/lint.sh

test: ## Run the unit and functional test suite
	python3 -m unittest discover -s tests -v

check: env deps lint test ## Everything CI runs

packages: ## Build the aurion-* .deb packages into out/debs (lintian included)
	./scripts/build-packages.sh

test-packages: ## DESTRUCTIVE lifecycle tests, disposable 26.04 system only (root)
	./scripts/test-packages.sh --yes

iso: ## Build the live ISO into out/ (root, Ubuntu 26.04, run `make packages` first)
	./scripts/build-iso.sh

test-iso: ## Boot the ISO (ISO=path) in QEMU (UEFI, Secure Boot, BIOS) and check the live desktop
	for mode in uefi secureboot bios; do \
	    python3 scripts/test-iso.py --iso $(ISO) --mode $$mode || exit 1; \
	done

test-install: ## Install the ISO (ISO=path) on a virtual disk with the real installer, boot it, check it
	for mode in uefi secureboot bios; do \
	    python3 scripts/test-install.py --iso $(ISO) --mode $$mode || exit 1; \
	done
