#!/bin/sh
# install.sh — Cross-platform skill installation script for job-apply-agent
# POSIX-compatible (works in bash, dash, zsh, ash, etc.)

set -eu

SKILL_NAME="job-apply-agent"
VERSION="1.0.0"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

if [ -t 1 ]; then
    GREEN='\033[0;32m'
    YELLOW='\033[1;33m'
    BLUE='\033[0;34m'
    RED='\033[0;31m'
    BOLD='\033[1m'
    NC='\033[0m'
else
    GREEN='' YELLOW='' BLUE='' RED='' BOLD='' NC=''
fi

info()    { printf "${BLUE}[INFO]${NC}  %s\n" "$1"; }
success() { printf "${GREEN}[OK]${NC}    %s\n" "$1"; }
warn()    { printf "${YELLOW}[WARN]${NC}  %s\n" "$1"; }
error()   { printf "${RED}[ERROR]${NC} %s\n" "$1" >&2; }

PLATFORM=""
DRY_RUN=false
INSTALL_ALL=false
UNINSTALL=false

while [ $# -gt 0 ]; do
    case "$1" in
        --platform)
            [ $# -ge 2 ] || { error "Missing value for --platform"; exit 1; }
            PLATFORM="$2"; shift 2 ;;
        --all)
            INSTALL_ALL=true; shift ;;
        --dry-run)
            DRY_RUN=true; shift ;;
        --uninstall)
            UNINSTALL=true; shift ;;
        -h|--help)
            printf "${BOLD}install.sh${NC} — Install ${BOLD}${SKILL_NAME}${NC} skill\n\n"
            printf "USAGE\n  ./install.sh [OPTIONS]\n\n"
            printf "OPTIONS\n"
            printf "  --platform PLATFORM  claude-code|copilot|cursor|gemini|universal\n"
            printf "  --all                Install to all detected platforms\n"
            printf "  --dry-run            Preview without changes\n"
            printf "  --uninstall          Remove all symlinks\n"
            exit 0 ;;
        *) error "Unknown option: $1"; exit 1 ;;
    esac
done

platform_path() {
    case "$1" in
        claude-code) echo "$HOME/.claude/skills/$SKILL_NAME" ;;
        gemini)      echo "$HOME/.gemini/skills/$SKILL_NAME" ;;
        goose)       echo "$HOME/.config/goose/skills/$SKILL_NAME" ;;
        opencode)    echo "$HOME/.config/opencode/skills/$SKILL_NAME" ;;
        copilot)     echo "$HOME/.copilot/skills/$SKILL_NAME" ;;
        universal)   echo "$HOME/.agents/skills/$SKILL_NAME" ;;
    esac
}

detect_all_platforms() {
    platforms=""
    [ -d "$HOME/.claude" ] && platforms="$platforms claude-code"
    [ -d "$HOME/.gemini" ] && platforms="$platforms gemini"
    [ -d "$HOME/.config/goose" ] && platforms="$platforms goose"
    [ -d "$HOME/.config/opencode" ] && platforms="$platforms opencode"
    [ -d "$HOME/.copilot" ] && platforms="$platforms copilot"
    platforms="$platforms universal"
    echo "$platforms"
}

create_symlink() {
    target="$1"
    link_path="$2"

    if [ "$target" = "$link_path" ]; then return 0; fi

    mkdir -p "$(dirname "$link_path")"

    if [ -e "$link_path" ] || [ -L "$link_path" ]; then
        rm -rf "$link_path"
    fi

    if ln -s "$target" "$link_path" 2>/dev/null; then
        return 0
    else
        cp -R "$target" "$link_path"
    fi
}

main() {
    printf "\n${BOLD}Job Apply Agent — Skill Installer${NC}\n\n"

    if $UNINSTALL; then
        platforms="$(detect_all_platforms)"
        for p in $platforms; do
            dest="$(platform_path "$p")"
            if [ -e "$dest" ] || [ -L "$dest" ]; then
                if $DRY_RUN; then
                    info "Would remove: $dest"
                else
                    rm -rf "$dest"
                    success "Removed: $dest"
                fi
            fi
        done
        printf "\n${BOLD}Uninstall complete.${NC}\n\n"
        exit 0
    fi

    if $INSTALL_ALL || [ -z "$PLATFORM" ]; then
        platforms="$(detect_all_platforms)"
    else
        platforms="$PLATFORM"
    fi

    count=0
    for p in $platforms; do
        dest="$(platform_path "$p")"
        if $DRY_RUN; then
            info "Would install to: $dest"
        else
            create_symlink "$SCRIPT_DIR" "$dest"
            success "Installed for $p -> $dest"
        fi
        count=$((count + 1))
    done

    printf "\n${BOLD}Done!${NC} Installed to $count platform(s).\n\n"
    printf "To use, open your AI agent and type:\n"
    printf "  /job-apply-agent Run the full pipeline\n\n"
    printf "Or run directly:\n"
    printf "  python scripts/pipeline.py setup\n"
    printf "  python scripts/pipeline.py run\n\n"
}

main
