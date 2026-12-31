"""Demonstrations shipped with the source. The wheel contains only nominal_sets.

Choose a lesson in README.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md
"""
from collections.abc import Sequence


def checked_names(values, role: str) -> tuple:
    """Read an ordered sequence of IDs of one sort, retaining every repeat."""
    # Python imports examples before the launcher has selected the library.
    from nominal_sets import Name

    if not isinstance(values, Sequence) or isinstance(values, (str, bytes, bytearray)):
        raise TypeError(f"Give the {role} IDs in order as a list or tuple of Names.")
    names = tuple(values)
    for i, item in enumerate(names):
        if not isinstance(item, Name):
            raise TypeError(f"The {role} ID at index {i} must be a Name. Reuse it for every repeat.")
        if item.sort != names[0].sort:
            raise ValueError(f"Use one sort of Name for all {role} IDs. "
                             f"Expected {names[0].sort!r} at index {i}, got {item.sort!r}.")
    return names
