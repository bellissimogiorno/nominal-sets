"""Binding Check for the source-only SQL exercise.

See ../../docs/ALIASES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/ALIASES.md
"""
from .core import BindingChange, ExpectationError, Unsupported, as_nominal, declarations
from .sql import assert_sql_bindings, parse_sql
