# Flagdeck Makefile

.PHONY: up down dash clean help

help:
	@echo "Flagdeck Commands:"
	@echo "  make up    - Start Flagsmith, database, seed, and demo app"
	@echo "  make down  - Stop and remove all running containers"
	@echo "  make dash  - Launch interactive terminal dashboard (Textual)"
	@echo "  make clean - Stop containers and delete all persisted volumes"

up:
	@docker compose up -d --build

down:
	@docker compose down

dash:
	@python dashboard/dash.py

clean:
	@docker compose down -v
