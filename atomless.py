#!/usr/bin/env python3
"""Interpreter for Atomless set computation (esolangs.org/wiki/Atomless_set_computation).

Usage: python3 atomless.py program.asc [--max-steps N]

A region is a tuple of half-open intervals (lo, hi) inside [0, 1) with exact
rational endpoints, sorted, disjoint and non-adjacent.

Choices where the page is silent: '#' starts a comment; statements outside any
proc run first, in order; reading an unassigned variable is an error.
"""
import argparse
import re
import sys
from fractions import Fraction

ZERO = ()
ONE = ((Fraction(0), Fraction(1)),)


class AtomlessError(Exception):
    pass


# ---------- region algebra ----------
def normalize(intervals):
    out = []
    for lo, hi in sorted(intervals):
        if out and lo <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], hi))
        else:
            out.append((lo, hi))
    return tuple(out)


def join(a, b):
    return normalize(a + b)


def complement(a):
    out, prev = [], Fraction(0)
    for lo, hi in a:
        if prev < lo:
            out.append((prev, lo))
        prev = hi
    if prev < 1:
        out.append((prev, Fraction(1)))
    return tuple(out)


def meet(a, b):
    return complement(join(complement(a), complement(b)))


def difference(a, b):
    return meet(a, complement(b))


def xor(a, b):
    return join(difference(a, b), difference(b, a))


def split(x):
    """Halve the first interval: one piece is that half, the other is the rest."""
    if not x:
        raise AtomlessError("cannot split or refine the zero region")
    lo, hi = x[0]
    first = ((lo, (lo + hi) / 2),)
    return first, difference(x, first)


def truth(p):
    return ONE if p else ZERO


def show(r):
    return " | ".join(f"[{lo}, {hi})" for lo, hi in r) or "0"


# ---------- parser ----------
# name: (number of inputs, number of outputs, function returning the outputs)
OPS = {
    "zero": (1, 1, lambda x: [truth(not x)]),
    "nonzero": (1, 1, lambda x: [truth(x)]),
    "subset": (2, 1, lambda a, b: [truth(not difference(a, b))]),
    "equal": (2, 1, lambda a, b: [truth(a == b)]),
    "disjoint": (2, 1, lambda a, b: [truth(not meet(a, b))]),
    "meet": (2, 1, lambda a, b: [meet(a, b)]),
    "join": (2, 1, lambda a, b: [join(a, b)]),
    "complement": (1, 1, lambda a: [complement(a)]),
    "difference": (2, 1, lambda a, b: [difference(a, b)]),
    "xor": (2, 1, lambda a, b: [xor(a, b)]),
    "split": (1, 2, lambda x: list(split(x))),
    "refine": (1, 1, lambda x: [split(x)[0]]),
}
KEYWORDS = set(OPS) | {"proc", "when", "otherwise", "emit"}
TOKEN = re.compile(r"(\s+|#[^\n]*)|(->|[(){},]|[A-Za-z0-9_]+)|(.)")


class Parser:
    def __init__(self, src):
        self.toks = []
        for m in TOKEN.finditer(src):
            line = src.count("\n", 0, m.start()) + 1
            if m.group(3):
                raise AtomlessError(f"line {line}: unexpected character {m.group(3)!r}")
            if m.group(2):
                self.toks.append((m.group(2), line))
        self.i = 0
        self.procs = {}

    def peek(self):
        return self.toks[self.i][0] if self.i < len(self.toks) else None

    def fail(self, msg):
        line = self.toks[min(self.i, len(self.toks) - 1)][1] if self.toks else 1
        raise AtomlessError(f"line {line}: {msg}")

    def take(self, expected=None):
        tok = self.peek()
        if tok is None or (expected and tok != expected):
            self.fail(f"expected {expected or 'more input'}, got {tok or 'end of file'}")
        self.i += 1
        return tok

    def var(self):
        if not re.fullmatch(r"[A-Z][A-Za-z0-9]*", self.peek() or ""):
            self.fail(f"expected a variable, got {self.peek()}")
        return self.take()

    def value(self):
        return self.take() if self.peek() in ("0", "1") else self.var()

    def items(self, item):
        self.take("(")
        out = []
        while self.peek() != ")":
            if out:
                self.take(",")
            out.append(item())
        self.take(")")
        return out

    def program(self):
        main = []
        while self.peek() is not None:
            if self.peek() == "proc":
                self.take()
                name = self.take()
                if name in KEYWORDS or not re.fullmatch(r"[A-Za-z_]\w*", name):
                    self.fail(f"bad procedure name {name}")
                if name in self.procs:
                    self.fail(f"procedure {name} defined twice")
                params = self.items(self.var)
                self.procs[name] = (params, self.block())
            else:
                main.append(self.statement())
        return main

    def block(self):
        self.take("{")
        body = []
        while self.peek() != "}":
            body.append(self.statement())
        self.take("}")
        return body

    def statement(self):
        word = self.peek()
        if word == "when":
            self.take()
            cond, then = self.value(), self.block()
            other = []
            if self.peek() == "otherwise":
                self.take()
                other = self.block()
            return ("when", cond, then, other)
        if word == "emit":
            self.take()
            return ("emit", self.value())
        if word in OPS:
            self.take()
            n_in, n_out, _ = OPS[word]
            args = [self.value() for _ in range(n_in)]
            self.take("->")
            return ("op", word, args, [self.var() for _ in range(n_out)])
        if word in KEYWORDS or not re.fullmatch(r"[A-Za-z_]\w*", word or ""):
            self.fail(f"unexpected {word}")
        self.take()
        return ("call", word, self.items(self.value))


# ---------- execution ----------
def run(src, max_steps=10000, out=print):
    """Run a program. Uses an explicit stack, so recursion depth is not limited by Python."""
    parser = Parser(src)
    main = parser.program()
    procs = parser.procs

    def get(env, name):
        if name == "0":
            return ZERO
        if name == "1":
            return ONE
        if name not in env:
            raise AtomlessError(f"variable {name} used before assignment")
        return env[name]

    env = {}
    stack = [(s, env) for s in reversed(main)]
    steps = 0
    while stack:
        if steps >= max_steps:
            out(f"# stopped after {max_steps} steps")
            return False
        steps += 1
        stmt, env = stack.pop()
        kind = stmt[0]
        if kind == "emit":
            out(show(get(env, stmt[1])))
        elif kind == "op":
            _, name, args, targets = stmt
            results = OPS[name][2](*[get(env, a) for a in args])
            env.update(zip(targets, results))
        elif kind == "when":
            body = stmt[2] if get(env, stmt[1]) else stmt[3]
            stack.extend((s, env) for s in reversed(body))
        else:
            _, name, args = stmt
            if name not in procs:
                raise AtomlessError(f"unknown procedure {name}")
            params, body = procs[name]
            if len(params) != len(args):
                raise AtomlessError(f"{name} takes {len(params)} arguments, got {len(args)}")
            local = dict(zip(params, [get(env, a) for a in args]))
            stack.extend((s, local) for s in reversed(body))
    return True


def main():
    ap = argparse.ArgumentParser(description="Atomless set computation interpreter")
    ap.add_argument("file")
    ap.add_argument("--max-steps", type=int, default=10000)
    opts = ap.parse_args()
    try:
        with open(opts.file, encoding="utf-8") as f:
            run(f.read(), opts.max_steps)
    except (AtomlessError, OSError) as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
