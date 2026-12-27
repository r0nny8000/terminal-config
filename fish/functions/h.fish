function h --description 'Herdr: the app on macOS, full-screen in cage on the Linux console'
    if test (uname) = Darwin
        command open ~/Applications/Herdr.app
        return
    end

    # cage reads the keyboard only from XKB_DEFAULT_*, as in term. compose:lwin
    # is left out because it takes the Super role, Herdr's cmd, from the left
    # Windows key. Empty values are exported too: called inside term, h would
    # otherwise inherit that option.
    if test -r /etc/default/keyboard
        for line in (string match --regex '^XKB[A-Z]+=.*' </etc/default/keyboard)
            set -l key (string replace --regex '^XKB([A-Z]+)=.*' '$1' -- $line)
            set -l value (string replace --regex '^[^=]*=' '' -- $line | string trim --chars '"')
            if test "$key" = OPTIONS
                set value (string split , -- $value | string match --invert compose:lwin | string join ,)
            end
            set --function --export XKB_DEFAULT_$key "$value"
        end
    end

    # cage has no scale option, so it is set from inside, before Herdr starts.
    # Output names are the only lines wlr-randr does not indent.
    cage -- sh -c '
        for output in $(wlr-randr | awk "/^[^ ]/ { print \$1 }"); do
            wlr-randr --output "$output" --scale 2
        done
        exec herdr-app
    '
end
