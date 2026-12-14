# runs language from https://esolangs.org/wiki/Qrain
# textfile indicates whether the string is a textfile
# starting_input indicates what the starting input should be, in case it shouldn't be taken from the text

from collections import defaultdict, deque

def run_qrain(code: str, textfile=False, starting_input='') -> None:
    pointer = 0  # for instructions
    location = 0  # for tape
    tape = defaultdict(deque)  # queues of bits, unbounded in both directions
    output = deque()  # output bitstream
    input_bytes = starting_input.encode()  # allows multiple inputs to happen easily

    if textfile:
        with open(code, 'r') as file:
            code = file.read()
    corresponding_bracket = {}  # dictionary where the values are the corresponding bracket positions of the keys
    bracket_stack = []  # acts as a stack for the last bracket

    for num, char in enumerate(code):
        if char == '[':
            bracket_stack.append(num)
        elif char == ']':
            if len(bracket_stack) <= 0:
                raise ValueError('unmatched ]')
            corresponding_bracket[num] = bracket_stack[-1]
            corresponding_bracket[bracket_stack[-1]] = num
            bracket_stack.pop()
    if len(bracket_stack) != 0:
        raise ValueError('unmatched [')

    def peek(queue):
        return queue[0] if queue else 0  # an empty queue peeks as 0

    def dequeue(queue):
        if not queue:
            raise ValueError(f'dequeue from empty queue at instruction {pointer}')
        return queue.popleft()

    while pointer < len(code):
        if code[pointer] == '>':
            location += 1
        elif code[pointer] == '<':
            location -= 1
        elif code[pointer] == '+':
            tape[location].append(1 if peek(tape[location]) == peek(output) else 0)
        elif code[pointer] == '-':
            dequeue(tape[location])
        elif code[pointer] == '.':
            # move up to 8 bits, in order, with no padding
            for _ in range(min(8, len(tape[location]))):
                output.append(tape[location].popleft())
            if len(output) >= 8:
                byte = sum(output.popleft() << i for i in range(8))  # first bit is least significant
                print(chr(byte), end='')
        elif code[pointer] == ',':
            if not input_bytes:
                try:
                    input_bytes = input(">>").encode()
                except EOFError:
                    pass  # end of input: do nothing
            if input_bytes:
                tape[location].extend((input_bytes[0] >> i) & 1 for i in range(8))
                input_bytes = input_bytes[1:]
        elif code[pointer] == '[':
            if peek(tape[location]) == 0:
                pointer = corresponding_bracket[pointer]
        elif code[pointer] == ']':
            if peek(tape[location]) == 1:
                pointer = corresponding_bracket[pointer]
        pointer += 1
