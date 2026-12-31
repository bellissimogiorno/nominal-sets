"""Compare ordered ONNX models across a name-only rewrite.

This example resolves ONNX references. Nominal Sets supplies the names,
abstractions and comparison. The adapter ships with this example, outside the library wheel.

See README.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/optional/onnx_loop/README.md
"""
from copy import deepcopy

from onnx import ModelProto, NodeProto, TensorProto, checker

from nominal_sets import Abs, Name, alpha_eq


def _wiring(graph, outer, path, trace):
    # A child sees the definitions available at the enclosing node. Its own
    # definitions stay private, even if a sibling uses the same spelling.
    scope = outer.copy()
    bound = []

    def define(spelling, site):
        if not spelling:
            raise ValueError(f"Empty definition at {path}/{site}")
        if spelling in scope:
            raise ValueError(f"Collision on {spelling!r} at {path}/{site} and {scope[spelling][1]}")
        name = Name(spelling)
        scope[spelling] = name, f"{path}/{site}"
        bound.append(name)
        return name

    def use(spelling, site):
        if spelling not in scope:
            raise ValueError(f"Unresolved {spelling!r} at {path}/{site}")
        name, producer = scope[spelling]
        trace[f"{path}/{site}"] = spelling, producer
        return name

    inputs = tuple(define(v.name, f"input[{i}]") for i, v in enumerate(graph.input))
    formals = {v.name for v in graph.input}

    def initializer(spelling, i, prefix=""):
        # A default for a graph input shares that input's binding.
        if spelling in formals:
            return use(spelling, f"{prefix}default[{i}]")
        return define(spelling, f"{prefix}initializer[{i}]")

    dense = tuple(initializer(t.name, i) for i, t in enumerate(graph.initializer))
    sparse = tuple(initializer(t.values.name, i, "sparse_")
                   for i, t in enumerate(graph.sparse_initializer))
    nodes = []
    for i, node in enumerate(graph.node):
        label = f"{node.op_type}[{i}]"
        # Keep omitted ports in their positions. They introduce no names.
        args = tuple(use(s, f"{label}.input[{j}]") if s else None
                     for j, s in enumerate(node.input))
        children = []
        for attr in node.attribute:
            child_path = f"{path}/{label}.{attr.name}"
            if attr.HasField("g"):
                children.append((attr.name, _wiring(attr.g, scope, child_path, trace)))
            for j, child in enumerate(attr.graphs):
                term = _wiring(child, scope, f"{child_path}[{j}]", trace)
                children.append((attr.name, j, term))
        # The enclosing node's outputs become visible only after its subgraphs.
        results = tuple(define(s, f"{label}.output[{j}]") if s else None
                        for j, s in enumerate(node.output))
        nodes.append((node.domain, node.op_type, args, tuple(children), results))
    outputs = tuple(use(v.name, f"output[{i}]") for i, v in enumerate(graph.output))
    annotations = tuple(use(v.name, f"value_info[{i}]") for i, v in enumerate(graph.value_info))

    term = (inputs, dense, sparse, tuple(nodes), outputs, annotations)
    for name in reversed(bound):
        term = Abs(name, term)
    return term


def _non_name_data(model):
    """Erase renamable labels on a copy, preserving port counts and omissions."""
    def erase(graph):
        for value in (*graph.input, *graph.output, *graph.value_info, *graph.initializer):
            value.ClearField("name")
        for sparse in graph.sparse_initializer:
            sparse.values.ClearField("name")
            sparse.indices.ClearField("name")
        for node in graph.node:
            node.ClearField("name")
            for ports in (node.input, node.output):
                for i, spelling in enumerate(ports):
                    if spelling:
                        ports[i] = "_"
            for attr in node.attribute:
                if attr.HasField("g"):
                    erase(attr.g)
                for child in attr.graphs:
                    erase(child)

    copy = deepcopy(model)
    erase(copy.graph)
    return copy.SerializeToString(deterministic=True)


def _check_scope(message):
    """Decline constructs whose additional binding rules we do not model."""
    if isinstance(message, NodeProto) and message.domain not in ("", "ai.onnx"):
        raise ValueError(f"Unsupported operator domain {message.domain!r} for {message.op_type}")
    if isinstance(message, TensorProto) and message.data_location == TensorProto.EXTERNAL:
        raise ValueError("Unsupported external tensor data")
    for field, value in message.ListFields():
        if field.name in {"external_data", "training_info", "quantization_annotation",
                          "functions", "device_configurations", "configuration"}:
            raise ValueError(f"Unsupported field {field.full_name}")
        if field.message_type:
            for nested in value if field.is_repeated else (value,):
                _check_scope(nested)


def _validate(model, side):
    if not isinstance(model, ModelProto):
        raise TypeError(f"{side} must be an ONNX ModelProto, got {type(model).__name__}")
    _check_scope(model)
    try:
        checker.check_model(model, full_check=True)
    except Exception as error:
        raise ValueError(f"ONNX checking failed for {side}. {error}") from error


def bindings(model):
    """Build the term for alpha_eq. This term omits data such as constant values."""
    _validate(model, "model")
    return _wiring(model.graph, {}, "main", {})


def assert_same_bindings(before, after):
    """Require a name-only rewrite and report any changed producers.

    Supply two distinct ordered ModelProtos. Check requested spellings separately.
    Unsupported fields and structural changes raise ValueError. A change of
    binding raises AssertionError. Neither model is executed or edited.
    """
    if before is after:
        raise ValueError("Use distinct models. Save a deepcopy before an in-place rewrite.")
    _validate(before, "before")
    _validate(after, "after")
    if _non_name_data(before) != _non_name_data(after):
        raise ValueError("Non-name fields, omitted ports or structure differ")

    left, right = {}, {}
    original = _wiring(before.graph, {}, "main", left)
    rewritten = _wiring(after.graph, {}, "main", right)
    if alpha_eq(original, rewritten):
        return

    # Only after the nominal comparison fails do we consult the paths.
    details = []
    for site, (old, producer) in left.items():
        if site not in right:
            details.append(f"{site} lost the reference to {old!r} from {producer}")
        else:
            new, now = right[site]
            if now != producer:
                details.append(f"{site}\n  {old!r} from {producer} -> {new!r} from {now}")
    for site in sorted(right.keys() - left.keys()):
        new, now = right[site]
        details.append(f"{site} gained a reference to {new!r} from {now}")
    raise AssertionError("\n".join(details or ["Bindings differ. Check declarations and defaults."]))
