'''
runs language from https://esolangs.org/wiki/Morshu
'''

import re

SENTENCE_END = r'[.!]'
NAME = r'([^,.!?]+?)'
# known commands are matched as whole patterns, only at the start of a sentence
COMMANDS = [
    ('select', re.compile(rf"Sorry, {NAME}{SENTENCE_END}")),
    ('decrement', re.compile(rf"It's yours, {NAME}, as long as you have enough rubies{SENTENCE_END}")),
    ('increment', re.compile(rf"It's yours, {NAME}{SENTENCE_END}")),
    ('print', re.compile(r"You want it\?")),
    ('come_back', re.compile(r"Come back when you're a little\.\.\.\s*(m*)\.\.\.\s*richer!")),
    ('input', re.compile(rf"I can't give credit{SENTENCE_END}")),
]
# anything else is a comment sentence; an ellipsis does not end it
COMMENT = re.compile(r".*?(?:(?<!\.)\.(?!\.)|[!?]|$)")


def parse_line(line: str) -> list:
    """Split a line into (command, argument, sentence_text) tuples."""
    sentences = []
    position = 0
    while position < len(line):
        for command, pattern in COMMANDS:
            match = pattern.match(line, position)
            if match:
                argument = match.group(1).strip() if pattern.groups else None
                break
        else:
            command, argument = 'comment', None
            match = COMMENT.match(line, position)
        sentences.append((command, argument, match.group(0)))
        position = match.end()
        while position < len(line) and line[position].isspace():
            position += 1
    return sentences


# runs language from https://esolangs.org/wiki/Morshu
# textfile indicates whether the string is a textfile
# starting_input holds input lines (separated by newlines) to use before asking the user
# max_steps stops programs that loop forever (None means no limit)
def run_morshu(code: str, textfile=False, starting_input='', max_steps=None) -> dict:
    if textfile:
        with open(code, 'r', encoding='utf-8') as file:
            code = file.read()
    code = code.replace('’', "'").replace('…', '...')
    lines = [line.strip() for line in code.splitlines() if line.strip()]  # blank lines don't count
    program = [parse_line(line) for line in lines]
    input_lines = starting_input.splitlines()
    variables = {}

    # every "Come back" is active from the start: (variable, value) -> lines to jump to
    watchers = {}
    for number, sentences in enumerate(program):
        name = None
        for command, argument, _ in sentences:
            if command in ('select', 'increment', 'decrement'):
                name = argument
            elif command == 'come_back' and name is not None:
                watchers.setdefault((name, len(argument)), []).append(number + 1)

    def change(name, value):
        """Set a variable and return the lines that any watchers send the thread to."""
        old = variables.get(name, 0)
        variables[name] = value
        return watchers.get((name, value), []) if value != old else []

    def run_line(number):
        """Run one line and return the lines where its thread goes next."""
        sentences = program[number]
        step = sentences[0][2].count(',') + 1  # commas in the first sentence, plus one
        name = None  # last variable named earlier in this line
        for index, (command, argument, _) in enumerate(sentences):
            jumps = []
            if command == 'select':
                name = argument
                variables.setdefault(name, 0)  # creation alone never triggers a watcher
            elif command in ('increment', 'decrement'):
                name = argument
                sign = 1 if command == 'increment' else -1
                jumps = change(name, variables.get(name, 0) + sign * step)
            elif command == 'print':
                if index > 0 and sentences[index - 1][0] in ('select', 'increment', 'decrement'):
                    print(variables[name])
                elif index > 0:
                    print(sentences[index - 1][2].count(',') + 1)
                else:
                    print((lines[number - 1].count(',') if number > 0 else 0) + 1)
            elif command == 'input' and name is not None:
                if input_lines:
                    text = input_lines.pop(0)
                else:
                    try:
                        text = input(">>")
                    except EOFError:
                        continue  # end of input: do nothing
                try:
                    value = int(text)
                except ValueError:
                    value = sum(ord(char) for char in text)
                jumps = change(name, value)
            if jumps:
                return jumps  # the thread moves at once, skipping the rest of the line
        return [number + 1]

    threads = {0}  # a set, so threads on the same line merge
    steps = 0
    while threads and (max_steps is None or steps < max_steps):
        next_threads = set()
        for number in sorted(threads):  # earliest line runs first
            if number < len(program):
                next_threads.update(run_line(number))
        threads = {number for number in next_threads if number < len(program)}
        steps += 1
    return variables
