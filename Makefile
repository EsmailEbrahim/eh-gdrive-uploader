.PHONY: help install setup clean check run dev-install

PYTHON := python
VENV := venv

# Detect OS
ifeq ($(OS),Windows_NT)
    VENV_PYTHON := $(VENV)/Scripts/python.exe
    VENV_PIP := $(VENV)/Scripts/pip.exe
    RM := rmdir /s /q
else
    VENV_PYTHON := $(VENV)/bin/python
    VENV_PIP := $(VENV)/bin/pip
    RM := rm -rf
endif

help:
	@echo Available commands:
	@echo   make install      - Create venv and install package
	@echo   make dev-install  - Install in editable mode (development)
	@echo   make setup        - Run setup wizard
	@echo   make clean        - Remove venv and cache files
	@echo   make check        - Check code style
	@echo   make run          - Run with example file

install:
	$(PYTHON) -m venv $(VENV)
	$(VENV_PIP) install --upgrade pip
	$(VENV_PIP) install -r requirements.txt
	@echo ✅ Dependencies installed. Run: make dev-install

dev-install:
	$(VENV_PIP) install -e .
	@echo ✅ Package installed. Use: eh-gdrive-uploader --version

setup:
	$(VENV_PYTHON) -m eh_gdrive_uploader.gdrive_upload --setup

clean:
ifeq ($(OS),Windows_NT)
	if exist $(VENV) $(RM) $(VENV) 2>nul || exit 0
	if exist dist $(RM) dist 2>nul || exit 0
	if exist build $(RM) build 2>nul || exit 0
	if exist *.egg-info $(RM) *.egg-info 2>nul || exit 0
else
	$(RM) $(VENV) dist build *.egg-info .pytest_cache
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
endif
	@echo 🧹 Cleaned

check:
	$(VENV_PYTHON) -m flake8 eh_gdrive_uploader --max-line-length=100

run:
	@echo Usage: eh-gdrive-uploader ^<file.zip^>
	@echo Or: $(VENV_PYTHON) -m eh_gdrive_uploader.gdrive_upload ^<file.zip^>
