.PHONY: test lint format samples

test:
	pytest

lint:
	ruff check .
	ruff format --check .
	mypy

format:
	ruff check --fix .
	ruff format .

samples:
	python scripts/build_sample_files.py
