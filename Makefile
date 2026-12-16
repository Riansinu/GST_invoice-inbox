.PHONY: install run test lint seed

install:
	python -m pip install -e ".[dev]"

run:
	python -m uvicorn app.main:create_app --factory --reload

test:
	python -m pytest -q

lint:
	python -m ruff check .

seed:
	python -m scripts.seed
