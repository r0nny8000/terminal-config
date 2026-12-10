function play --description 'Stream a di.fm premium channel with mpv'
    argparse h/help -- $argv
    or return

    if set -q _flag_h
        echo "Usage: play [CHANNEL...]"
        echo "       play [-h | --help]"
        echo ""
        echo "Stream the di.fm channel the words name, or pick one with fzf."
        echo 'Runs: mpv --no-video https://listen.di.fm/premium_high/<slug>.pls?listen_key=$DIFM_LISTEN_KEY'
        echo ""
        echo "Options:"
        echo "  -h, --help  Show this help message and exit"
        return 0
    end

    for tool in mpv fzf
        if not command -q $tool
            echo "play: $tool is not installed" >&2
            return 1
        end
    end

    if test -z "$DIFM_LISTEN_KEY"
        echo "play: DIFM_LISTEN_KEY is not set; add it to ~/.config/fish/config.local.fish" >&2
        return 1
    end

    # Next to this file rather than in $__fish_config_dir, so the tests can
    # source the function straight from the checkout.
    set -l channels (path dirname (functions --details play))/play.channels

    # Slugs are not always the name without spaces (EDM Hits is edm), so the
    # words are compared with both columns.
    set -l wanted (string lower -- "$argv" | string replace -ra '[^a-z0-9]' '')
    set -l slug
    if test -n "$wanted"
        while read -l -d \t key name
            set -l plain (string lower -- $name | string replace -ra '[^a-z0-9]' '')
            if test "$key" = "$wanted" -o "$plain" = "$wanted"
                set slug $key
                break
            end
        end <$channels
    end

    if test -z "$slug"
        set -l line (fzf --delimiter=\t --with-nth=2 --query="$argv" --select-1 <$channels)
        or return
        set slug (string split -f1 \t -- $line)
    end

    mpv --no-video "https://listen.di.fm/premium_high/$slug.pls?listen_key=$DIFM_LISTEN_KEY"
end
