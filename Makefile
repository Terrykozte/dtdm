.PHONY: up down restart ps logs build validate clean

COMPOSE := docker compose

up:
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

restart:
	$(COMPOSE) restart

ps:
	$(COMPOSE) ps

logs:
	$(COMPOSE) logs -f --tail=100

build:
	docker build -t myminicloud-web:local ./web
	docker build -t myminicloud-app:local ./app

validate:
	python3 -m py_compile app/app.py
	python3 -c "import json, glob; [json.load(open(f, encoding='utf-8')) for f in ['app/students.json', 'grafana/dashboards/system-health.json'] + glob.glob('auth/*.json')]; print('JSON validation passed')"
	$(COMPOSE) config -q && echo "Docker Compose config valid"

clean:
	$(COMPOSE) down -v --remove-orphans
