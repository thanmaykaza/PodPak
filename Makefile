.PHONY: install test eval build serve docker
install: ; python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
test:    ; .venv/bin/python -m pytest -q
eval:    ; .venv/bin/python eval/run_eval.py
build:   ; .venv/bin/python -m podpak.cli build
serve:   ; .venv/bin/python -m podpak.cli serve
docker:  ; docker compose up --build
