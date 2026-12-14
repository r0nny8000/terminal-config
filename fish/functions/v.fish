function v --description 'Neovim shortcut'
    if test (count $argv) -eq 0
        set -l file (fzf)
        or return
        nvim $file
        return
    end
    nvim $argv
end
