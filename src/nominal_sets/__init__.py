"""Work with names, binders and substitution in ordinary Python data.

Start with x = Name("x"). Reuse x wherever you mean the same variable.
Calling Name("x") again creates a different variable with the same spelling.

Think of Abs(x, [x, x]) as a template with one parameter used twice.
Calling .instantiate(7) gives [7, 7]. Both uses of x are bound, meaning
they belong to the parameter. Names that refer outside a value are free.
Use support(value) to find them, even inside lists, tuples and the values
of string-keyed dictionaries.

Choose Abs when you want to supply an argument later. Choose Nom to keep
several names private while transforming a value, as with internal links
in a transaction history. Both compare up to renaming bound names.
Use alpha_eq to compare whole structures with free names fixed. Use unify
when free names may also be permuted.

See untyped_lambda for functions represented as trees, functions for
ordinary Python callables, system_f for typed terms and eutxo for histories.

When working under a binder, make decisions from the relationships between
names. Depending on a local name's hint or serial number could give different
answers for two alpha-equivalent inputs.

Nominal Sets is a Python port of Murdoch J. Gabbay's Nominal Haskell
package (nom). It was vibe-coded with OpenAI Codex following prompts
by Murdoch J. Gabbay.
https://github.com/bellissimogiorno/nominal

For support and name abstraction see Murdoch J. Gabbay,
Foundations of nominal techniques (2011), §§2.4 and 3.
https://doi.org/10.2178/bsl/1305810911

Learn the operations in ../../docs/CORE.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/CORE.md
"""

from ._core import (
    Abs, CaptureError, Labelled, Name, Nom, Permutation, abs_to_nom, fuse, nom_to_abs, open_prefix,
    swap, unfuse,
)
from .functions import abs_func_out, closure, equivariant, supported
from ._orbit import OrbitMap, orbit_representatives
from ._tree import (
    alpha_eq, alpha_key, apart, filter_apart, fixed_point, free_counts, fresh_for, freshen,
    orbit_key, point_at, rewrite, substitute, substitute_many, support, unify, unify_prefix,
)

__all__ = [
    "Abs", "CaptureError", "Labelled", "Name", "Nom", "OrbitMap", "Permutation",
    "abs_func_out", "abs_to_nom", "alpha_eq", "alpha_key", "apart", "closure", "equivariant",
    "filter_apart", "fixed_point", "free_counts", "fresh_for", "freshen", "fuse", "nom_to_abs",
    "open_prefix", "orbit_key", "orbit_representatives", "point_at", "rewrite", "substitute",
    "substitute_many", "support", "supported", "swap", "unfuse", "unify", "unify_prefix",
]
