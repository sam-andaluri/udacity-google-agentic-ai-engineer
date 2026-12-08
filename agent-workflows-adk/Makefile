BOOTSTRAP_PYTHON ?= python3
PYTHON ?= ./.venv/bin/python
PIP ?= ./.venv/bin/pip
QUERY ?= How does retrieval-augmented generation reduce hallucinations in enterprise search systems?
REPORT_FILE ?= research_report.md
SUBMISSION_ZIP ?= agent-workflows-adk_submission.zip
SCREENSHOTS_DIR ?= screenshots
SUBMISSION_FILES = \
	agents/researcher.py \
	agents/source_gatherer.py \
	agents/router.py \
	agents/orchestrator.py \
	main.py \
	README.md \
	$(REPORT_FILE) \
	$(SCREENSHOTS_DIR)

.PHONY: help install run run-custom submission clean

help:
	@printf "Targets:\n"
	@printf "  make install      Create .venv and install dependencies\n"
	@printf "  make run          Run the research assistant with the default query\n"
	@printf "  make run-custom   Run with QUERY=... as the submission topic\n"
	@printf "  make submission   Zip the required deliverables for submission\n"
	@printf "  make clean        Remove the generated submission zip\n"

install:
	$(BOOTSTRAP_PYTHON) -m venv .venv
	$(PIP) install -r requirements.txt

run:
	$(PYTHON) main.py

run-custom:
	RESEARCH_QUERY="$(QUERY)" $(PYTHON) main.py

submission:
	@test -f $(REPORT_FILE) || (echo "Missing $(REPORT_FILE). Run 'make run-custom' first."; exit 1)
	@mkdir -p $(SCREENSHOTS_DIR)
	zip -r $(SUBMISSION_ZIP) $(SUBMISSION_FILES)

clean:
	rm -f $(SUBMISSION_ZIP)
