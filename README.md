# Thomas's Dotfiles

This is my main dotfiles configuration repository, managed with [chezmoi](https://chezmoi.io).

## Quick Setup
```bash
# Install chezmoi and apply configs
chezmoi init thomaskgb/dotfiles
chezmoi apply
```

## Included Configurations

### Core Development Tools
- **Neovim** - Modern LazyVim setup with plugins
- **Tmux** - Terminal multiplexer with themes and plugins  
- **Zsh** - Shell with Oh-My-Zsh and Powerlevel10k theme
- **Git** - Version control with global gitignore patterns
- **FZF** - Fuzzy finder with custom configurations
- **GitHub CLI** - GitHub integration and workflows

### System Tools
- **Ranger** - Terminal file manager
- **LazyGit** - Terminal UI for git operations

### macOS-Specific
- **Hammerspoon** - macOS automation and window management
- **AeroSpace** - Tiling window manager
- **Karabiner** - Advanced keyboard customization
- **Calendr** - Menu bar calendar, preferences pinned via a run_once script

## Features

- **Cross-platform**: Works on macOS and Linux servers
- **Secure**: no secrets or personal data in the repo, see "Personal data" below
- **Modern**: Uses latest tooling (LazyVim, chezmoi, etc.)
- **Organized**: Follows XDG Base Directory specification

## Personal data

This repo is public, so it holds logic and never personal data. Anything personal (account and customer numbers, addresses, folder layouts, client names, task and page IDs) lives in Google Drive under `My Drive/mission-control/_config/`, and the public file reads it at runtime: `drive-tidy` loads `drive-tidy/rules.toml` (data only, never executed; see `docs/drive-tidy-rules.example.toml`), `ice-update` loads `ice-update/config.toml` (paths only; see `docs/ice-update.md`), and skills read `claude/<skill>.local.md`. Those tools only run where Drive is mounted anyway, so a new machine needs no key, token or extra setup: once Drive syncs, they work. If you add something personal, put it there and reference it, rather than committing it here.

## Deployment

### New Machine Setup
```bash
# macOS
brew install chezmoi
chezmoi init thomaskgb/dotfiles
chezmoi apply

# Linux
curl -sfL https://get.chezmoi.io | sh
./bin/chezmoi init thomaskgb/dotfiles
./bin/chezmoi apply
```

### Update Existing Setup
```bash
chezmoi update  # Pull latest changes and apply
```

## Background

This configuration replaces my previously created Ansible setup using Jinja2 templates. Chezmoi makes it easier to manage dotfiles across multiple machines while handling machine-specific differences through templating.

The migration prioritized working `~/.config` versions over Ansible templates, ensuring all configurations are battle-tested and currently in use.