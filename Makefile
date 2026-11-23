VENV = .venv
MAP ?= maps/easy/01_linear_path.txt
FLAGS ?=
PYTHON = $(VENV)/bin/python3

.PHONY: venv help install run debug clean lint lint-strict

FLAKE8_EXCLUDE = .venv,venv,__pycache__,.mypy_cache
MYPY_EXCLUDE = (.venv|venv|__pycache__|.mypy_cache)/
MYPY_FLAG = --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

GREEN = \033[0;32m
RESET = \033[0m

help:
	@echo "Available targets:"
	@echo " install: create a virtual environment and install dependencies"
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
		uv pip install --python $(PYTHON) --link-mode=copy -r requirements.txt; \
	else \
		$(VENV)/bin/pip install -r requirements.txt; \
	fi
	@printf "$(GREEN) Venv created and dependencies installed.$(RESET)\n"

run: install
	@printf "$(GREEN) Run the routing...$(RESET)\n"
	@$(PYTHON) main.py --map $(MAP) $(FLAGS) || true

debug: install
	@printf "$(GREEN) Starting debugger...$(RESET)\n"
	@PYTHONPATH=. $(PYTHON) -m pdb main.py --map $(MAP) $(FLAGS) || true

clean:
	@find . -type d -name "__pycache__" -prune -exec rm -rf {} +
	@find . -type d -name ".mypy_cache" -prune -exec rm -rf {} +
	@rm -rf $(VENV)
	@printf "$(GREEN) Caches and virtual environnement removed.$(RESET)\n"

lint:
	@$(VENV)/bin/flake8 . --exclude="$(FLAKE8_EXCLUDE)"	
	@$(VENV)/bin/mypy . $(MYPY_FLAG) --exclude="$(MYPY_EXCLUDE)"
	@printf "$(GREEN) Lint passed.$(RESET)\n"

lint-strict:
	@$(VENV)/bin/flake8 . --exclude="$(FLAKE8_EXCLUDE)"
	@$(VENV)/bin/mypy . --strict --exclude="$(MYPY_EXCLUDE)"
	@printf "$(GREEN) Strict lint passed.$(RESET)\n"
