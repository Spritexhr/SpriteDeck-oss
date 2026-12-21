.PHONY: all start stop restart status dev logs help

all: start

help:
	@./dev.sh help

start:
	@./dev.sh start

stop:
	@./dev.sh stop

restart:
	@./dev.sh restart

status:
	@./dev.sh status

dev:
	@./dev.sh dev

logs:
	@./dev.sh logs

logs-be:
	@./dev.sh logs be

logs-fe:
	@./dev.sh logs fe
