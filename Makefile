.PHONY: lint typecheck test ci run

lint:
	uv run ruff check .

typecheck:
	uv run pyright

test:
	uv run pytest -q

ci: lint typecheck test

run:
	uv run uvicorn main:app --reload
