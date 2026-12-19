up:
	docker compose -f deploy/compose/docker-compose.yml up --build -d
down:
	docker compose -f deploy/compose/docker-compose.yml down
test:
	uv run pytest