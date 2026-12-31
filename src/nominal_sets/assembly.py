"""Execute the Assembly1 and Assembly2 examples from Haskell's nom.

Think of a register as a named place for a number. In the program below,
add passes the new register v to a Python function that builds the next
instruction. Using v twice doubles the sum. Ret returns the final result.

An addition binds its result in the rest of the program. A swap exchanges
two register contents. To remove swaps without running the program,
track which register each later instruction should use.

>>> total = add(Lit(2), Lit(5), lambda v: add(v, v, Ret))
>>> evaluate(total)
14

The source distribution includes both of Murdoch J. Gabbay’s original
programs in examples/assembly.py.

Compare the original Haskell code in Murdoch J. Gabbay's nom package.
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Assembly1.hs
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Assembly2.hs

Trace the registers in ../../docs/PROGRAMS.md#assembly
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROGRAMS.md#assembly
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeAlias

from nominal_sets import Abs, Name
from nominal_sets._core import _syntax

__all__ = [
    "Operand", "Lit", "Var", "Program", "Ret", "Add", "Swp", "add",
    "eval_operand", "normalise", "evaluate",
]


@dataclass(frozen=True, slots=True)
class Lit:
    """An integer literal."""

    value: int

    def __post_init__(self) -> None:
        if type(self.value) is not int:
            raise TypeError("a literal must contain an integer")

    def _read(self, registers: dict[Name, int | Name]) -> int:
        return self.value


@dataclass(frozen=True, slots=True)
class Var:
    """Read the register identified by name."""

    name: Name

    def __post_init__(self) -> None:
        if not isinstance(self.name, Name):
            raise TypeError("a register requires a Name")

    def _read(self, registers: dict[Name, int | Name]) -> int:
        value = registers.get(self.name, self.name)
        if isinstance(value, Name):
            raise NameError(f"unbound register {value!r}")
        return value


Operand: TypeAlias = Lit | Var


@dataclass(frozen=True, slots=True)
class Ret:
    """Return the value of one operand and halt."""

    operand: Operand

    def __post_init__(self) -> None:
        if not isinstance(self.operand, Operand):
            raise TypeError("Ret requires a Lit or Var operand")


@_syntax
class Add:
    """Bind the sum in the continuation. Both operands are outside its scope."""

    left: Operand
    right: Operand
    continuation: Abs[Program]

    def __post_init__(self) -> None:
        if not (isinstance(self.left, Operand) and isinstance(self.right, Operand)
                and isinstance(self.continuation, Abs) and isinstance(self.continuation._body, Program)):
            raise TypeError("Add needs two Lit or Var operands and a bound program as its continuation")


@_syntax
class Swp:
    """Exchange two registers for the instructions that follow."""

    left: Var
    right: Var
    rest: Program

    def __post_init__(self) -> None:
        if not isinstance(self.left, Var) or not isinstance(self.right, Var):
            raise TypeError("Swp requires two register operands")
        if self.left.name.sort != self.right.name.sort:
            raise ValueError("cannot swap registers of different sorts")
        if not isinstance(self.rest, Program):
            raise TypeError("Swp must be followed by a program")


Program: TypeAlias = Ret | Add | Swp


def add(left: Operand, right: Operand, then: Callable[[Var], Program],
        *, hint: str = "r") -> Add:
    """Give then a fresh register holding the sum of left and right."""
    return Add(left, right, Abs.fresh(lambda name: then(Var(name)), hint=hint))


def eval_operand(operand: Operand) -> int:
    """Read a literal. A free register has no value in a closed program."""
    if not isinstance(operand, Operand):
        raise TypeError("expected a Lit or Var operand")
    return operand._read({})


def _run(program: Program, registers: dict, on_add: Callable[[Add], None]) -> Ret:
    """Swap names when normalising or values when evaluating.

    An unassigned register keeps its original name, even across swaps.
    """
    while True:
        if isinstance(program, Swp):
            a, b = program.left.name, program.right.name
            registers[a], registers[b] = registers.get(b, b), registers.get(a, a)
            program = program.rest
        elif isinstance(program, Add):
            on_add(program)
            program = program.continuation._body
        elif isinstance(program, Ret):
            return program
        else:
            raise TypeError("expected an assembly program")


def normalise(program: Program) -> Add | Ret:
    """Eliminate swaps by consistently renaming their remaining instructions.

    This operation also works on open programs. A swap can affect the
    operands of later swaps and must rename declarations along with uses
    so that an inner register never captures an outer reference.
    """
    # Normalising an already normal program should take constant space.
    # Look for the first swap before allocating any reconstruction records.
    step = program
    while isinstance(step, Add):
        step = step.continuation._body
    if isinstance(step, Ret):
        return program

    source: dict[Name, Name] = {}
    pending: list[tuple[Add, Operand, Operand, Name]] = []

    def rename(operand: Operand) -> Operand:
        if isinstance(operand, Lit):
            return operand
        name = source.get(operand.name, operand.name)
        return operand if name is operand.name else Var(name)

    def record(step: Add) -> None:
        target = step.continuation._name
        if source:
            pending.append((step, rename(step.left), rename(step.right), source.get(target, target)))
        else:
            pending.append((step, step.left, step.right, target))

    end = _run(program, source, record)
    operand = rename(end.operand)
    result: Add | Ret = end if operand is end.operand else Ret(operand)

    # Pop each step so its temporary record can be freed as the result
    # grows. Reuse the original suffix wherever the operands still agree.
    while pending:
        old, left, right, target = pending.pop()
        binding = old.continuation
        if (result is binding._body and target is binding._name
                and left is old.left and right is old.right):
            result = old
        else:
            result = Add(left, right, Abs(target, result))
    return result


def evaluate(program: Program) -> int:
    """Execute each swap and addition, then read the final operand.

    Reading an unbound register raises NameError. Merely swapping two
    registers does not read them.
    """
    registers: dict[Name, int | Name] = {}

    def execute(step: Add) -> None:
        # Both operands see the previous value of a shadowed register.
        registers[step.continuation._name] = step.left._read(registers) + step.right._read(registers)

    return _run(program, registers, execute).operand._read(registers)
