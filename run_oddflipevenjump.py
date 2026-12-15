# runs language from https://esolangs.org/wiki/OddFlipEvenJump
# textfile indicates whether the string is a textfile
# max_steps stops programs that never halt (None means no limit)
# flip_first chooses between the two options the page leaves open:
#   False reads the jump target before the flip, True flips first and then reads the target
# returns the final tape as a string of bits, up to the last 1
def run_oddflipevenjump(code: str, textfile=False, max_steps=None, flip_first=False) -> str:
    if textfile:
        with open(code, 'r') as file:
            code = file.read()
    bits = [char for char in code if char in '01']  # anything else is ignored
    tape = {position for position, bit in enumerate(bits) if bit == '1'}  # positions holding a 1
    pointer = 0  # position of the current bit
    steps = 0

    def scan(start, last):
        """Read pairs of bits from start. Returns (a, b), or None if no (1, 1) pair is found."""
        a_bits = []
        b_bits = []
        position = start
        while position <= last:  # past the last 1 bit the tape is all zeros, so the scan would never end
            pair = (position in tape, position + 1 in tape)
            if pair == (False, False):
                a_bits.append(0)
                b_bits.append(0)
            elif pair == (False, True):
                a_bits.append(1)
            elif pair == (True, False):
                b_bits.append(1)
            else:  # (1, 1) stops the scan
                a = sum(bit << index for index, bit in enumerate(a_bits))  # little-endian
                b = int(''.join(map(str, b_bits)) or '0', 2)  # big-endian
                return a, b
            position += 2
        return None

    while max_steps is None or steps < max_steps:
        last = max(tape, default=-1)
        result = scan(pointer, last)
        if result is None:
            break  # halts when the scan runs off the end of the tape
        a, b = result
        tape ^= {a}  # flip the bit at position a
        if flip_first:
            result = scan(pointer, max(tape, default=-1))
            if result is None:
                break  # the flip removed the (1, 1) the scan relied on
            b = result[1]
        pointer = b  # jump to the bit at position b
        steps += 1

    return ''.join('1' if position in tape else '0' for position in range(max(tape, default=-1) + 1))
