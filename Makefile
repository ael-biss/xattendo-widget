# ==============================================================================
# Xattendo Desktop Widget
# Standalone GTK3 widget — zero website, zero GNOME Shell extension
# ==============================================================================

BIN_DIR          := $(HOME)/.local/bin
INSTALL_BIN      := $(BIN_DIR)/xattendo-widget
DATA_DIR         := $(HOME)/.local/share/xattendo-widget
AUTOSTART_DIR    := $(HOME)/.config/autostart
AUTOSTART_FILE   := $(AUTOSTART_DIR)/xattendo-desktop-widget.desktop
APPLICATIONS_DIR := $(HOME)/.local/share/applications
DESKTOP_FILE     := $(APPLICATIONS_DIR)/xattendo-desktop-widget.desktop
ICON_PATH        := $(DATA_DIR)/assets/xattendo.svg
BUNDLE           := dist/xattendo-widget.pyz

.PHONY: all build install uninstall run stop autostart disable-autostart check test clear-cookies test-nobrowser sim-active sim-locked sim-done sim-unlinked sim-update sim-idle help

all: run

# Build single-file bytecode-only executable bundle (no source code inside)
build:
	@python3 scripts/build_bundle.py

# Install standalone executable to ~/.local/bin/xattendo-widget + autostart + app launcher (survives deleting source repo)
install: build
	@mkdir -p "$(BIN_DIR)" "$(AUTOSTART_DIR)" "$(APPLICATIONS_DIR)" "$(DATA_DIR)/assets"
	@cp -f "$(BUNDLE)" "$(INSTALL_BIN)"
	@chmod +x "$(INSTALL_BIN)"
	@cp -f assets/xattendo.svg "$(ICON_PATH)"
	@printf '[Desktop Entry]\nType=Application\nName=Xattendo Desktop Widget\nComment=Standalone 42 Logtime & Attendo Widget\nExec=%s\nTerminal=false\nX-GNOME-Autostart-enabled=true\n' "$(INSTALL_BIN)" > "$(AUTOSTART_FILE)"
	@python3 -c 'import sys; from xattendo_widget.services.desktop_entry import ensure_desktop_entry, quote_desktop_exec_arg; ensure_desktop_entry(desktop_file=sys.argv[1], exec_cmd=quote_desktop_exec_arg(sys.argv[2]), icon_path=sys.argv[3])' "$(DESKTOP_FILE)" "$(INSTALL_BIN)" "$(ICON_PATH)"
	@pkill -f "xattendo-widget/[r]un.py" 2>/dev/null || true
	@pkill -f "\.local/bin/[x]attendo-widget" 2>/dev/null || true
	@nohup "$(INSTALL_BIN)" >/dev/null 2>&1 </dev/null &
	@echo "✔ Installed standalone app to $(INSTALL_BIN)"
	@echo "✔ Autostart enabled at $(AUTOSTART_FILE)"
	@echo "✔ App launcher added at $(DESKTOP_FILE)"
	@echo "✔ Safe to delete source folder — app runs independently!"

uninstall:
	@pkill -f "\.local/bin/[x]attendo-widget" 2>/dev/null || true
	@pkill -f "xattendo-widget/[r]un.py" 2>/dev/null || true
	@rm -f "$(INSTALL_BIN)" "$(AUTOSTART_FILE)" "$(DESKTOP_FILE)"
	@rm -rf "$(DATA_DIR)"
	@if [ -d "$(APPLICATIONS_DIR)" ] && command -v update-desktop-database >/dev/null 2>&1; then update-desktop-database "$(APPLICATIONS_DIR)" >/dev/null 2>&1 || true; fi
	@echo "✔ Uninstalled Xattendo Desktop Widget."

run:
	@pkill -f "xattendo-widget/[r]un.py" 2>/dev/null || true
	@pkill -f "\.local/bin/[x]attendo-widget" 2>/dev/null || true
	@nohup env XATTENDO_UPDATE_URL="" XATTENDO_UPDATE_SSE_URL="" python3 "$(CURDIR)/run.py" >/dev/null 2>&1 </dev/null &
	@echo "✔ Xattendo Desktop Widget started from source! (dev logging on, self-updates disabled)"

stop:
	@pkill -f "xattendo-widget/[r]un.py" 2>/dev/null || true
	@pkill -f "\.local/bin/[x]attendo-widget" 2>/dev/null || true
	@echo "✔ Widget stopped."

autostart: install

disable-autostart:
	@rm -f "$(AUTOSTART_FILE)"
	@echo "✔ Autostart disabled."

check:
	@python3 -m compileall -q run.py xattendo_widget scripts/build_bundle.py scripts/check_line_limits.py
	@python3 scripts/check_line_limits.py --strict
	@echo "✔ Syntax & 400-line limit checks passed."

test: check
	@python3 -m unittest discover -s tests -v

clear-cookies:
	@was_bin=0; was_src=0; \
	if pgrep -f "\.local/bin/[x]attendo-widget" >/dev/null 2>&1; then was_bin=1; fi; \
	if pgrep -f "xattendo-widget/[r]un\.py" >/dev/null 2>&1; then was_src=1; fi; \
	pkill -f "xattendo-widget/[r]un\.py" 2>/dev/null || true; \
	pkill -f "\.local/bin/[x]attendo-widget" 2>/dev/null || true; \
	sleep 0.3; \
	python3 -c "import json, os; from xattendo_widget.constants import CONFIG_FILE; from xattendo_widget.services.browser_cookies import clear_embedded_web_cookies; clear_embedded_web_cookies(); p = CONFIG_FILE; data = json.load(open(p, 'r', encoding='utf-8')) if os.path.exists(p) else {}; [data.__setitem__(k, '') for k in ('attendoToken', 'intraCookie', 'cachedPeriodStart', 'cachedPeriodEnd') if k in data]; (open(p, 'w', encoding='utf-8').write(json.dumps(data, indent=2, ensure_ascii=False)), os.chmod(p, 0o600)) if os.path.exists(p) else None"; \
	if [ $$was_bin -eq 1 ] && [ -x "$(INSTALL_BIN)" ]; then \
		nohup "$(INSTALL_BIN)" >/dev/null 2>&1 </dev/null & \
		echo "✔ Cleared embedded cookies & tokens and restarted installed widget to sync."; \
	elif [ $$was_src -eq 1 ]; then \
		nohup env XATTENDO_UPDATE_URL="" XATTENDO_UPDATE_SSE_URL="" python3 "$(CURDIR)/run.py" >/dev/null 2>&1 </dev/null & \
		echo "✔ Cleared embedded cookies & tokens and restarted dev widget to sync."; \
	else \
		echo "✔ Cleared embedded cookies & saved tokens."; \
	fi

test-nobrowser:
	@python3 -c "from unittest.mock import patch; from xattendo_widget.services.config_service import ConfigService; from xattendo_widget.services.account_linker import AccountLinker; cfg = ConfigService().config; s = patch('xattendo_widget.services.browser_cookies._firefox_profiles', return_value=[]); c = patch('xattendo_widget.services.browser_cookies._chromium_cookie_files', return_value=[]); s.start(); c.start(); st = AccountLinker().sync_sync(browser_pref='auto', intra_login=cfg.intra_login, attendo_token=cfg.attendo_token, intra_cookie=cfg.intra_cookie); c.stop(); s.stop(); print(f'attendo_linked={st.attendo_linked} attendo_error={st.attendo_error!r}'); print(f'intra_linked={st.intra_linked} intra_error={st.intra_error!r}'); print(f'login={st.login!r} intra_today_seconds={st.intra_today_seconds}')"

sim-active:
	@pkill -f "xattendo-widget/[r]un.py" 2>/dev/null || true
	@nohup python3 "$(CURDIR)/run.py" --simulate active >/dev/null 2>&1 </dev/null &
	@echo "✔ Simulating active session + linked 42 Intra & Attendo..."

sim-locked:
	@pkill -f "xattendo-widget/[r]un.py" 2>/dev/null || true
	@nohup python3 "$(CURDIR)/run.py" --simulate locked >/dev/null 2>&1 </dev/null &
	@echo "✔ Simulating locked workstation (amber pill)..."

sim-done:
	@pkill -f "xattendo-widget/[r]un.py" 2>/dev/null || true
	@nohup python3 "$(CURDIR)/run.py" --simulate done >/dev/null 2>&1 </dev/null &
	@echo "✔ Simulating period target reached (emerald green pill)..."

sim-unlinked:
	@pkill -f "xattendo-widget/[r]un.py" 2>/dev/null || true
	@nohup python3 "$(CURDIR)/run.py" --simulate unlinked >/dev/null 2>&1 </dev/null &
	@echo "✔ Simulating active local session with unlinked Intra & Attendo..."

sim-update:
	@pkill -f "xattendo-widget/[r]un.py" 2>/dev/null || true
	@nohup python3 "$(CURDIR)/run.py" --simulate update >/dev/null 2>&1 </dev/null &
	@echo "✔ Simulating forced in-home update screen..."

sim-idle:
	@pkill -f "xattendo-widget/[r]un.py" 2>/dev/null || true
	@nohup python3 "$(CURDIR)/run.py" --simulate idle >/dev/null 2>&1 </dev/null &
	@echo "✔ Simulating pre-lock idle flash warning..."

help:
	@echo "Available commands:"
	@echo "  make build             - Build single-file bytecode-only dist/xattendo-widget.pyz"
	@echo "  make install           - Build & install to ~/.local/bin/xattendo-widget + autostart + app launcher"
	@echo "  make uninstall         - Remove installed app, extracted assets, autostart, and app launcher"
	@echo "  make run               - Run directly from source (dev mode)"
	@echo "  make stop              - Stop the running widget"
	@echo "  make test              - Run automated unit tests"
	@echo "  make clear-cookies     - Clear saved tokens + built-in WebKit cookies & restart sync"
	@echo "  make test-nobrowser    - Test live Attendo & 42 Intra sync with external browsers disabled"
	@echo "  make sim-active        - Live test: active session + linked Intra & Attendo"
	@echo "  make sim-locked        - Live test: locked workstation (amber)"
	@echo "  make sim-done          - Live test: period target reached (green)"
	@echo "  make sim-unlinked      - Live test: local session without linked accounts"
	@echo "  make sim-idle          - Live test: pre-lock idle flash warning (red pulse)"
