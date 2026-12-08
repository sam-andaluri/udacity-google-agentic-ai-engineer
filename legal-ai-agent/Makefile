SHELL := /bin/zsh

SUBMISSION_BASENAME ?= legal-ai-agent-submission
TIMESTAMP := $(shell date +%Y%m%d-%H%M%S)
PACKAGE_NAME ?= $(SUBMISSION_BASENAME)-$(TIMESTAMP)

BUILD_DIR := build
DIST_DIR := dist
STAGING_DIR := $(BUILD_DIR)/$(PACKAGE_NAME)
ARCHIVE_PATH := $(DIST_DIR)/$(PACKAGE_NAME).zip
REPORT_JSON ?= report.json
REPORT_FORMATTED_JSON ?= report_formatted.json
FINAL_REPORT_MD ?= final_report.md

ROOT_FILES := \
	Makefile \
	.env.example \
	$(FINAL_REPORT_MD) \
	main.py \
	requirements.txt \
	test_scenarios.json \
	test_setup.py

OPTIONAL_ROOT_FILES := $(wildcard $(REPORT_JSON) $(REPORT_FORMATTED_JSON))

DIRS_TO_COPY := \
	src \
	tests

RSYNC_EXCLUDES := \
	--exclude '__pycache__' \
	--exclude '*.pyc' \
	--exclude '.DS_Store'

.PHONY: help clean package package-check stage-screenshots test setup-check final-report

help:
	@echo "Available targets:"
	@echo "  make final-report  Generate final_report.md from report.json"
	@echo "  make setup-check   Run the environment validation script"
	@echo "  make test          Run the TODO test suite"
	@echo "  make package-check Show what will be included and warn if screenshots are missing"
	@echo "  make package       Build a submission zip under dist/"
	@echo "  make clean         Remove build/ and dist/"

final-report:
	@if [[ ! -f "$(REPORT_JSON)" ]]; then \
		echo "Missing $(REPORT_JSON). Run the /analyze API and save the response first."; \
		exit 1; \
	fi
	@python -c 'import json; from pathlib import Path; report_path = Path("$(REPORT_JSON)"); output_path = Path("$(FINAL_REPORT_MD)"); report = json.loads(report_path.read_text()); scenario = report["scenario"]; lines = ["# Final Report", "", "Generated from `{}`.".format(report_path.name), "", "## Scenario", "", "- Case name: {}".format(scenario["case_name"]), "- Case type: {}".format(scenario["case_type"]), "- Filing date: {}".format(scenario["filing_date"]), "- Urgency: {}".format(scenario["urgency_level"])]; parties = scenario.get("parties_involved") or []; issues = scenario.get("key_issues") or []; lines.extend(["- Parties: {}".format(", ".join(parties))] if parties else []); lines.extend(["- Key issues: {}".format(", ".join(issues))] if issues else []); lines.extend(["- Additional context: {}".format(scenario["additional_context"])] if scenario.get("additional_context") else []); lines.extend(["", "## Metrics", "", "- Total cost: $${:.6f}".format(report["total_cost"]), "- Total tokens: {}".format(report["total_tokens"]), "- Processing time: {:.2f}s".format(report["processing_time"]), "- Confidence score: {:.4f}".format(report["confidence_score"]), "", "## Executive Summary", "", report["executive_summary"], "", "## Sections", ""]); [lines.extend(["### {}".format(section["title"]), "", "- Type: {}".format(section["type"]), "- Agent: {}".format(section["agent_type"]), "- Quality score: {:.4f}".format(section["quality_score"]), "- Tokens used: {}".format(section["tokens_used"]), "- Cost: $${:.6f}".format(section["cost"]), "", section["content"], ""]) for section in report["sections"]]; metadata = report.get("metadata") or {}; lines.extend(["## Metadata", "", "```json", json.dumps(metadata, indent=2), "```", ""] if metadata else []); output_path.write_text("\n".join(lines)); print("Wrote {}".format(output_path))'

setup-check:
	./.venv/bin/python test_setup.py

test:
	python tests/test_todos.py

package-check:
	@echo "Preparing submission package: $(PACKAGE_NAME)"
	@if [[ -f "$(REPORT_JSON)" ]]; then \
		echo "Report JSON detected: $(REPORT_JSON)"; \
	else \
		echo "WARNING: $(REPORT_JSON) is missing and will not be included in the package."; \
	fi
	@if [[ -f "$(REPORT_FORMATTED_JSON)" ]]; then \
		echo "Formatted report JSON detected: $(REPORT_FORMATTED_JSON)"; \
	else \
		echo "WARNING: $(REPORT_FORMATTED_JSON) is missing and will not be included in the package."; \
	fi
	@if [[ -d screenshots ]] && find screenshots -type f | grep -q .; then \
		echo "Screenshots detected in screenshots/"; \
	else \
		echo "WARNING: screenshots/ is empty. A placeholder note will be packaged until you add screenshots."; \
	fi
	@echo "Included root files:"
	@printf '  - %s\n' $(ROOT_FILES) $(OPTIONAL_ROOT_FILES)
	@echo "Included directories:"
	@printf '  - %s/\n' $(DIRS_TO_COPY)
	@echo "Excluded sensitive/local items: .env, .venv/, service-account-key.json, __pycache__/, *.pyc, build/, dist/"

package: clean package-check
	@mkdir -p "$(STAGING_DIR)" "$(DIST_DIR)"
	@for file in $(ROOT_FILES) $(OPTIONAL_ROOT_FILES); do \
		cp "$$file" "$(STAGING_DIR)/"; \
	done
	@for dir in $(DIRS_TO_COPY); do \
		rsync -a $(RSYNC_EXCLUDES) "$$dir/" "$(STAGING_DIR)/$$dir/"; \
	done
	@mkdir -p "$(STAGING_DIR)/screenshots"
	@if [[ -d screenshots ]] && find screenshots -type f | grep -q .; then \
		rsync -a $(RSYNC_EXCLUDES) screenshots/ "$(STAGING_DIR)/screenshots/"; \
	else \
		printf '%s\n' \
			"Place required submission screenshots in this folder before rebuilding the package." \
			"Suggested files:" \
			"- 01_todos_passed.png" \
			"- 02_api_output.png" \
			> "$(STAGING_DIR)/screenshots/README.txt"; \
	fi
	@cd "$(BUILD_DIR)" && zip -qr "../$(ARCHIVE_PATH)" "$(PACKAGE_NAME)"
	@echo "Created $(ARCHIVE_PATH)"

clean:
	@rm -rf "$(BUILD_DIR)" "$(DIST_DIR)"
