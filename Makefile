VENV = .venv
MAP ?= maps/easy/01_linear_path.txt
FLAGS ?=
PYTHON = $(VENV)/bin/python3

.PHONY: venv help install run debug clean lint lint-strict

FLAKE8_EXCLUDE = .venv,venv,__pycache__,.mypy_cache
MYPY_EXCLUDE = (.venv|venv|__pycache__|.mypy_cache)/
MYPY_FLAG = --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs


help:
	@echo "Available targets:"
	@echo " install: create a virtual environement and install dependencies"
	@echo " run: run the pipeline"
	@echo " debug: run under pdb"
	@echo " lint: run flake8 and mypy"
	@echo " lint-strict: run flake8 and mypy --strict"
	@echo " clean: remove caches and venv"

$(VENV):
	@python3 -m venv $(VENV)

venv: $(VENV)

install: $(VENV)
	@if command -v uv >/dev/null 2>&1; then \
		uv pip install -r requirements.txt; \
	else \
		$(VENV)/bin/pip install -r requirements.txt; \
	fi
	@echo "Venv created and dependencies installed."

run: install
	@echo "Run the routing"
	@$(PYTHON) main.py --map $(MAP) --pygame $(FLAGS)

debug: install
	@PYTHONPATH=. $(PYTHON) -m pdb main.py --map $(MAP) $(FLAGS)

clean:
	@find . -type d -name "__pycache__" -prune -exec rm -rf {} +
	@find . -type d -name ".mypy_cache" -prune -exec rm -rf {} +
	@rm -rf $(VENV)
	@echo "Caches and virtual environnement removed"

lint:
	@flake8 . --exclude=$(FLAKE8_EXCLUDE)
	@mypy . $(MYPY_FLAG) --exclude $(MYPY_EXCLUDE)
	@echo "Lint passed"

lint-strict:
	@flake8 . --exclude=$(FLAKE8_EXCLUDE)
	@mypy . --strict --exclude=$(MYPY_EXCLUDE)
	@echo "Strict lint passed"
