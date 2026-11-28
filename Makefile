.PHONY: up down restart ps logs build validate auto-config healthcheck clean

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
	docker build -t terrykozte/myminicloud-web:latest ./web
	docker build -t terrykozte/myminicloud-app:latest ./app

validate:
	python3 -m py_compile app/app.py storage/seed/init_minio.py
	bash -n scripts/auto-configure.sh scripts/healthcheck.sh
	python3 -c "import json, glob; [json.load(open(f, encoding='utf-8')) for f in ['app/students.json', 'grafana/dashboards/system-health.json'] + glob.glob('auth/*.json')]; print('JSON validation passed')"
	$(COMPOSE) config -q && echo "Docker Compose config valid"

auto-config:
	chmod +x scripts/auto-configure.sh
	./scripts/auto-configure.sh

healthcheck:
	chmod +x scripts/healthcheck.sh
	./scripts/healthcheck.sh

clean:
	$(COMPOSE) down -v --remove-orphans
