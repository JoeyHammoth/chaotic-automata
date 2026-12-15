"""M6 Compiler, phase 1: the cyclic tag system interpreter and its reference trace.

A cyclic tag system (CTS) has a cyclic list of binary productions and a binary dataword.
Each step reads the first symbol of the dataword and deletes it. A read of ``1`` appends the
production under the cursor; a read of ``0`` appends nothing. The production cursor advances
every step, read or skipped, and wraps at the end of the list. The system halts when the
dataword is empty. A run that reaches its step cap with a non-empty dataword is undecided,
never reported as halting.

The trace produced here is the reference for the M6 decoder: later phases annotate and
decode a Rule 110 spacetime diagram against it.

Cook's construction (Matthew Cook, "Universality in Elementary Cellular Automata", Complex
Systems 15(1), 2004) embeds a CTS in Rule 110 through gliders on an ether background; this
module does not model Rule 110 yet.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CyclicTagSystem:
    """A cyclic tag system: productions in cyclic order and the initial binary dataword."""

    productions: tuple[str, ...]
    initial: str

    def __post_init__(self) -> None:
        if not self.productions:
            raise ValueError("a cyclic tag system needs at least one production")
        for index, production in enumerate(self.productions):
            if any(symbol not in "01" for symbol in production):
                raise ValueError(f"production {index} must be a binary string")
        if any(symbol not in "01" for symbol in self.initial):
            raise ValueError("initial dataword must be a binary string")


@dataclass(frozen=True)
class TagStep:
    """One CTS step: what was read, which production was under the cursor, and the word after."""

    step: int
    word_before: str
    read: str
    production: int
    appended: str
    word_after: str


@dataclass(frozen=True)
class TagTrace:
    """A finite CTS trace, with ``stop_reason`` either ``halted`` or ``cap``."""

    system: CyclicTagSystem
    max_steps: int
    steps: tuple[TagStep, ...]
    stop_reason: str

    @property
    def halted(self) -> bool:
        return self.stop_reason == "halted"

    @property
    def undecided(self) -> bool:
        return self.stop_reason == "cap"

    @property
    def word(self) -> str:
        return self.system.initial if not self.steps else self.steps[-1].word_after

    @property
    def cursor(self) -> int:
        return len(self.steps) % len(self.system.productions)


def run(system: CyclicTagSystem, max_steps: int) -> TagTrace:
    """Run ``system`` for at most ``max_steps`` steps.

    Halting is the empty dataword. Reaching the cap with a non-empty dataword returns
    ``undecided = True`` and ``halted = False``.
    """
    if max_steps < 1:
        raise ValueError("max_steps must be at least 1")
    word = system.initial
    if not word:
        return TagTrace(system, max_steps, (), "halted")
    steps: list[TagStep] = []
    cursor = 0
    for index in range(max_steps):
        read = word[0]
        appended = system.productions[cursor] if read == "1" else ""
        after = word[1:] + appended
        steps.append(TagStep(index, word, read, cursor, appended, after))
        word = after
        cursor = (cursor + 1) % len(system.productions)
        if not word:
            return TagTrace(system, max_steps, tuple(steps), "halted")
    return TagTrace(system, max_steps, tuple(steps), "cap")


def parse_program(text: str) -> CyclicTagSystem:
    """Parse a two-line CTS program: the initial dataword, then the productions.

    Blank lines and lines starting with ``#`` are ignored. The production line lists
    productions separated by whitespace or commas. An empty production is allowed by the
    dataclass but cannot be written in this text form.
    """
    lines = [line.strip() for line in text.splitlines()]
    program = [line for line in lines if line and not line.startswith("#")]
    if len(program) != 2:
        raise ValueError("a program needs two lines: the dataword and the productions")
    initial, production_line = program
    productions = tuple(production_line.replace(",", " ").split())
    if not productions:
        raise ValueError("a program needs at least one production")
    return CyclicTagSystem(productions=productions, initial=initial)
