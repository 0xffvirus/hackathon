# Wafy (وفي): one place for every demo-day command. `make` lists them.
SHELL := bash
.DEFAULT_GOAL := help

# Python with playwright, pypdf, fontTools, pillow for the brand and pitch renders (`make setup` makes it).
VENV_PY := .render/bin/python
PY ?= $(if $(wildcard $(VENV_PY)),$(VENV_PY),python3)
RENDER_DEPS := playwright pypdf fonttools brotli pillow numpy uharfbuzz
export PY

# Extra flags for a script, e.g. make up ARGS=--no-public, make reset ARGS=--keep-answers
ARGS ?=
# make run LIVE=1 uses Claude instead of the offline policy
LIVE ?=
# make video IN=recordings/<file>.mp4 START=3 END=118   (title and end cards default to brand/assets/; TITLE= END_CARD= to skip)
IN ?= $(firstword $(filter-out %-final.mp4,$(shell ls -t recordings/*.mp4 2>/dev/null)))
START ?= 0
END ?=
TITLE ?= brand/assets/video-title-card.png
END_CARD ?= brand/assets/video-end-card.png

.PHONY: help setup check up down reset run voice record video deck brand pack test

help: ## list the targets
	@printf 'Wafy: make <target>   (PY=%s)\n\n' "$(PY)"
	@grep -E '^[a-z]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[1m%-8s\033[0m %s\n", $$1, $$2}'

setup: ## one-time: render venv in .render/ (brand, deck) + Playwright Chromium + demo deps
	uv venv -q .render && uv pip install -q --python .render/bin/python $(RENDER_DEPS)
	@command -v chromium >/dev/null || .render/bin/playwright install chromium
	cd demo && uv sync -q
	@echo "setup: done. Try: make check"

check: ## readiness check, read-only (scripts/preflight.sh)
	@scripts/preflight.sh $(ARGS)

up: ## start n8n, the voice server, tailscale serve and the one-path funnel if not running
	@scripts/up.sh $(ARGS)

down: ## turn off only what `make up` started
	@scripts/down.sh $(ARGS)

reset: ## known-good demo state: plant, run (offline), voice page
	@scripts/reset-demo.sh $(ARGS)

run: ## recon run on the current data (offline unless LIVE=1)
	cd demo && uv run recon run $(if $(LIVE),,--offline)

voice: ## rebuild the voice page from the open questions and print its URL
	cd demo && uv run recon ask
	@host=$$(tailscale status --json 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))' 2>/dev/null); \
	  if [ -n "$$host" ]; then echo "Voice page: https://$$host:$${SERVE_PORT:-9443}/ (tailnet only)"; else echo "Voice page: tailscale is down; run make up"; fi

record: ## record the screen for the 2-minute video (hard stop at 2:00)
	@scripts/record.sh $(ARGS)

video: ## finish a recording: trim, loudness, 1080p H.264, <= 120 s (IN= START= END= TITLE= END_CARD=)
	@test -n "$(IN)" || { echo "No recording found. make video IN=recordings/<file>.mp4"; exit 1; }
	@scripts/finish-video.sh "$(IN)" --start "$(START)" $(if $(END),--end "$(END)") \
	  $(if $(TITLE),--title "$(TITLE)") $(if $(END_CARD),--end-card "$(END_CARD)") $(ARGS)

deck: ## build the pitch deck (pitch/build.py)
	@if [ -f pitch/build.py ]; then "$(PY)" pitch/build.py $(ARGS); else echo "pitch/build.py is not there yet"; exit 1; fi

brand: ## build the brand files (brand/build.py)
	@if [ -f brand/build.py ]; then "$(PY)" brand/build.py $(ARGS); else echo "brand/build.py is not there yet"; exit 1; fi

pack: ## clean zip of the repo in dist/ (never .env, never data/run)
	@scripts/pack-submission.sh $(ARGS)

test: ## the demo's tests (no network, no API key)
	cd demo && uv run pytest -q
