#!/usr/bin/env bash
# lib/doctor-terminal.sh — T-5637
#
# `fw doctor` line for the Watchtower web terminal setting (TERMINAL_ENABLED,
# lib/config.sh). 0 (default): INFO, the terminal is off. 1: WARN, because
# Watchtower has no access control of its own yet (T-5635). Never blocks.
# Contract (same as lib/doctor-tmux.sh): prints with the caller's colour variables
# and increments the caller's `warnings` counter.

doctor_check_terminal_setting() {
    local val
    val=$(fw_config TERMINAL_ENABLED 0 2>/dev/null)
    case "$(printf '%s' "$val" | tr '[:upper:]' '[:lower:]')" in
        1|true|yes|on)
            echo -e "  ${YELLOW}WARN${NC}  Watchtower terminal enabled (TERMINAL_ENABLED=1): Watchtower has no access control yet (T-5635)"
            echo -e "         Turn it off unless you need it: $(_emit_user_command "config set TERMINAL_ENABLED 0")"
            warnings=$((warnings + 1))
            ;;
        *)
            echo -e "  ${CYAN}INFO${NC}  Watchtower terminal disabled (TERMINAL_ENABLED=0)"
            ;;
    esac
    return 0
}
