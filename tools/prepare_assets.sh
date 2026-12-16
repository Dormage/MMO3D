#!/bin/sh
# Sourced from the project root before Godot can import LFS pointers as media.
# Check the working tree directly so a complete offline copy needs no Git.
asset_pointer() {
    find assets -type f -size -1024c \( -name '*.glb' -o -name '*.png' -o -name '*.jpg' \
        -o -name '*.wav' -o -name '*.ogg' -o -name '*.mp3' -o -name '*.blend' -o -name '*.zip' \) \
        -exec grep -l '^version https://git-lfs\.github\.com/spec/v1' {} + | head -n 1
}

prepare_assets() {
    pointer=$(asset_pointer)
    [ -n "$pointer" ] || return 0
    echo "$pointer is a Git LFS pointer. The game assets have not been downloaded." >&2
    if ! git lfs version >/dev/null 2>&1; then
        echo "Install Git LFS (Ubuntu: sudo apt install git-lfs), run 'git lfs install' and retry." >&2
        return 1
    fi
    if [ "$(git rev-parse --is-inside-work-tree 2>/dev/null)" != true ]; then
        echo "Use a Git clone with access to the repository, or copy the complete assets directory." >&2
        return 1
    fi
    # Some package managers install git-lfs without configuring its filters.
    # Limit the repair to this clone and leave existing hooks untouched.
    if ! git config --get filter.lfs.clean >/dev/null; then
        git lfs install --local --skip-repo || return 1
    fi
    echo "Downloading runtime assets with Git LFS (up to 1.6 GB on first launch)…"
    if ! git lfs pull --include='assets/**' --exclude='' || [ -n "$(asset_pointer)" ]; then
        echo "Git LFS assets are incomplete. Check repository access and the LFS error above." >&2
        echo "Retry with: git lfs pull --include='assets/**' --exclude=''" >&2
        return 1
    fi
    assets_restored=1
}

assets_restored=0
prepare_assets || exit 1
