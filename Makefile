.PHONY: help run migrate makemigrations test lint format check shell superuser collectstatic docker-up docker-down docker-build docker-logs

help: ## Show this help
	@findstr /R "^[a-zA-Z_-]*:.*##" Makefile

# ─── Development ──────────────────────────────────────────────

run: ## Start development server
	python manage.py runserver

shell: ## Open Django shell
	python manage.py shell

superuser: ## Create a superuser
	python manage.py createsuperuser

# ─── Database ─────────────────────────────────────────────────

migrate: ## Run migrations
	python manage.py migrate

makemigrations: ## Create new migrations
	python manage.py makemigrations

resetdb: ## Reset SQLite dev database (destructive!)
	del db.sqlite3 2>nul & python manage.py migrate & python manage.py createsuperuser

# ─── Testing ──────────────────────────────────────────────────

test: ## Run all tests
	set DJANGO_ENV=testing & python manage.py test apps -v 2

test-app: ## Run tests for a specific app (usage: make test-app APP=parts)
	set DJANGO_ENV=testing & python manage.py test apps.$(APP) -v 2

# ─── Code Quality ─────────────────────────────────────────────

lint: ## Lint with ruff
	ruff check .

format: ## Format with ruff
	ruff format .

fix: ## Auto-fix lint issues
	ruff check --fix .

typecheck: ## Type check with mypy
	mypy apps/

check: lint typecheck ## Run all checks (lint + typecheck)

# ─── Static Files ─────────────────────────────────────────────

collectstatic: ## Collect static files
	python manage.py collectstatic --noinput

# ─── Docker ───────────────────────────────────────────────────

docker-build: ## Build Docker images
	docker compose build

docker-up: ## Start containers in foreground
	docker compose up

docker-up-d: ## Start containers in background
	docker compose up -d

docker-down: ## Stop containers
	docker compose down

docker-logs: ## Follow container logs
	docker compose logs -f web

docker-migrate: ## Run migrations inside container
	docker compose exec web python manage.py migrate

docker-superuser: ## Create superuser inside container
	docker compose exec web python manage.py createsuperuser
