"""Build a loop whose continuation test reads a constant in a surrounding If.

See README.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/optional/onnx_loop/README.md
"""
from onnx import TensorProto as T, helper as h, shape_inference


def make_loop():
    """Return a fresh model with shape inference run before renaming."""
    def scalar(name, kind=T.FLOAT):
        return h.make_tensor_value_info(name, kind, [])

    # Each iteration produces both the next condition and the doubled state.
    # Even the iteration that returns False contributes a doubling.
    body = h.make_graph(
        [h.make_node("Less", ["i", "p_N"], ["again"]),
         h.make_node("Add", ["state", "state"], ["next"])],
        "body",
        [scalar("i", T.INT64), scalar("keep", T.BOOL), scalar("state")],
        [scalar("again", T.BOOL), scalar("next")],
    )
    limit = h.make_node("Constant", [], ["p_N"], value_int=2)
    # The empty first port omits the trip count. C is the initial condition.
    loop = h.make_node("Loop", ["", "C", "X"], ["Q"], body=body)
    yes = h.make_graph([limit, loop], "yes", [], [scalar("Q")])
    no = h.make_graph([h.make_node("Identity", ["X"], ["E"])], "no", [], [scalar("E")])
    choose = h.make_node("If", ["C"], ["Y"], then_branch=yes, else_branch=no)
    graph = h.make_graph(
        [choose], "main",
        [scalar("C", T.BOOL), scalar("X"), scalar("N", T.INT64)], [scalar("Y")],
    )
    raw = h.make_model(graph, ir_version=9, opset_imports=[h.make_opsetid("", 18)])
    return shape_inference.infer_shapes(raw)


def loop_nodes(model):
    """Locate the two nodes at either end of the reference we want to follow."""
    branch = h.get_node_attr_value(model.graph.node[0], "then_branch")
    limit, loop = branch.node
    less = h.get_node_attr_value(loop, "body").node[0]
    if (limit.op_type, loop.op_type, less.op_type) != ("Constant", "Loop", "Less"):
        raise ValueError("Expected a Constant and a Loop with a Less test")
    return limit, less
