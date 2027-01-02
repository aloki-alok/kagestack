import re

COMMAND_BREAK = re.compile(r'[;&|(){}`\n]')

PREFIXES = (
    r'[ \t]*((if|elif|then|else|do|while|until|!|sudo|time|env|exec|command|nohup'
    r'|nice([ \t]+-n[ \t]*\d+)?|timeout[ \t]+\S+|\w+=\S*'
    r'|(/\S*/)?(lockf|flock)([ \t]+-[\w-]+([ \t=]+\d+(\.\d+)?)?)*[ \t]+\S+)[ \t]+)*'
)

SHELL_STRING = re.compile(
    r'\b(?:ba|z|da)?sh[ \t]+-[a-z]*c[ \t]+(?:\'((?:[^\']|\'\\\'\')*)\'|"((?:[^"\\]|\\.)*)")'
)

HEREDOC_START = re.compile(r'<<-?[ \t]*([\'"]?)([A-Za-z_]\w*)\1')

QUOTED = '\0'

COMMENT_MAY_START_AFTER = ' \t\n;&|('

QUOTED_OR_COMMENT = re.compile(
    r'("(?:\\.|[^"\\])*"|\'[^\']*\'|\\.)|(?:^|(?<=[\s;&|(]))#[^\n]*', re.S
)


def shell_scripts(command):
    return [
        double or single.replace("'\\''", "'")
        for single, double in SHELL_STRING.findall(command)
    ]


def without_comments(command):
    return QUOTED_OR_COMMENT.sub(lambda found: found[1] or '', command)


def without_heredoc_bodies(command):
    kept, closing, lines = [], None, command.split('\n')
    for number, line in enumerate(lines, 1):
        if closing:
            closing = None if line.strip() == closing else closing
            continue
        kept.append(line)
        opened = HEREDOC_START.search(line.replace('<<<', ' '))
        ends = [later.strip() for later in lines[number:]] if opened else []
        closing = opened.group(2) if opened and opened.group(2) in ends else None
    return '\n'.join(kept)


def code_only(command):
    kept, open_quote, escaped = [], None, False
    for char in command:
        if escaped:
            escaped = False
        elif open_quote == '#':
            if char == '\n':
                open_quote = None
                kept.append(char)
        elif open_quote:
            escaped = char == '\\' and open_quote == '"'
            open_quote = None if char == open_quote else open_quote
        elif char == '\\':
            escaped = True
        elif char in '\'"' or (
            char == '#' and (not kept or kept[-1] in COMMENT_MAY_START_AFTER)
        ):
            open_quote = char
            kept.append(' ' if char == '#' else QUOTED)
        else:
            kept.append(char)
    return ''.join(kept)
