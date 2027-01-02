"""Check the ONNX demonstration, its one-operand repair and the adapter's limits.

See README.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/optional/onnx_loop/README.md
"""
from copy import deepcopy
from doctest import DocTestParser
from importlib.util import find_spec
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
AVAILABLE = find_spec("onnx") is not None and find_spec("numpy") is not None

if AVAILABLE:
    try:
        from onnx import TensorProto, checker, compose, helper
    except ImportError as error:
        if __name__ != "__main__":
            raise
        raise SystemExit(
            f"Could not import ONNX for the optional model tests. {error}\n"
            "In the test environment run python -m pip install onnx==1.24.0 numpy\n"
            "For the standalone lesson run python -m examples loop beside pyproject.toml."
        ) from None

    with patch.object(sys, "path", [str(ROOT / "src"), str(ROOT), *sys.path]):
        from nominal_sets import alpha_eq, open_prefix, support
        from optional.onnx_loop.loop_check import loop_nodes, make_loop
        from optional.onnx_loop.nominal_onnx import assert_same_bindings, bindings
        from optional.onnx_loop.with_onnx import make_models, results


class Launch(unittest.TestCase):
    def launch_without_packages(self, *args):
        return subprocess.run(
            [sys.executable, "-I", "-S", HERE / "with_onnx.py", *args],
            cwd=HERE, capture_output=True, text=True,
        )

    def test_help_before_installation(self):
        for option in ("-h", "--help"):
            with self.subTest(option=option):
                result = self.launch_without_packages(option)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertIn("optional/onnx_loop/README.md", result.stdout)
                self.assertIn("ONNX 1.24.0", result.stdout)
                self.assertIn("-m examples loop --shell", result.stdout)

    def test_unexpected_arguments_report_usage_before_imports(self):
        for argument in ("--hel", "--shell", "model.onnx"):
            with self.subTest(argument=argument):
                result = self.launch_without_packages(argument)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(argument, result.stderr)
                self.assertIn("with_onnx.py", result.stderr)
                self.assertNotIn("pip install", result.stderr)
                self.assertEqual(result.stdout, "")

    def test_missing_packages_or_a_stale_startup_import_give_instructions(self):
        result = self.launch_without_packages()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("pip install onnx", result.stderr)
        self.assertIn("-m examples loop", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

        # Simulate a startup import before the script selects this checkout.
        script = ("import runpy, sys, types\n"
                  "sys.modules['nominal_sets'] = types.ModuleType('nominal_sets')\n"
                  "runpy.run_path(sys.argv.pop(), run_name='__main__')\n")
        result = subprocess.run(
            [sys.executable, "-I", "-S", "-c", script, HERE / "with_onnx.py"],
            cwd=HERE, capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("already loaded another copy", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


@unittest.skipUnless(AVAILABLE, "Install the optional onnx and numpy packages to run the model checks")
class LoopBindings(unittest.TestCase):
    def test_demonstration_prints_the_report_and_results_from_the_guide(self):
        # Testing the imported helpers alone can miss a broken script, a
        # missing report or a swapped column. Try the actual command.
        result = subprocess.run(
            [sys.executable, "-X", "utf8", HERE / "with_onnx.py"],
            cwd=HERE, capture_output=True, encoding="utf-8", timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        guide = (HERE / "README.md").read_text(encoding="utf-8")
        report = guide.split("```text\n", 1)[1].split("```", 1)[0]
        self.assertIn("Less[0].input[1]", report)
        self.assertIn(report, result.stdout)
        table = guide.split("| N | Original | Renamed | Captured |\n", 1)[1].split("\n\n", 1)[0]
        rows = [[v.strip() for v in line.strip("|").split("|")] for line in table.splitlines()[1:]]
        self.assertEqual(len(rows), 4)
        self.assertEqual([line.split() for line in result.stdout.splitlines()[-5:]],
                         [["N", "original", "renamed", "captured"], *rows])

    def test_repair_at_a_fresh_prompt(self):
        # An empty doctest would silently succeed if the prompts disappeared.
        guide = (HERE / "README.md").read_text(encoding="utf-8")
        examples = [e.source.strip() for e in DocTestParser().get_examples(guide)]
        self.assertIn("assert_same_bindings(before, captured)", examples)
        self.assertIn("assert_same_bindings(before, candidate)", examples)
        self.assertIn("alpha_eq(bindings(before), bindings(bypassed))", examples)
        # The guide sets up its own import path in a separate interpreter.
        result = subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "doctest", HERE / "README.md"],
            cwd=ROOT, capture_output=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_open_main_graph_and_follow_the_third_input(self):
        for model, expected in zip(make_models(), (False, False, True)):
            declarations, graph = open_prefix(bindings(model))
            inputs, _, _, nodes, outputs, _ = graph
            self.assertEqual(declarations, inputs + outputs)
            self.assertEqual(len(inputs), 3)
            used = support(nodes)
            self.assertEqual([name in used for name in inputs], [True, True, expected])

    def check_prefixed_names(self, model):
        # A skipped or doubled prefix can preserve all bindings. Each
        # definition here is a graph input, output or annotated constant.
        main = model.graph
        yes = helper.get_node_attr_value(main.node[0], "then_branch")
        no = helper.get_node_attr_value(main.node[0], "else_branch")
        body = helper.get_node_attr_value(yes.node[1], "body")
        for graph, inputs, outputs in (
            (main, ["p_C", "p_X", "p_N"], ["p_Y"]),
            (yes, [], ["p_Q"]),
            (no, [], ["p_E"]),
            (body, ["p_i", "p_keep", "p_state"], ["p_again", "p_next"]),
        ):
            self.assertEqual([v.name for v in graph.input], inputs, graph.name)
            self.assertEqual([v.name for v in graph.output], outputs, graph.name)
        self.assertEqual(loop_nodes(model)[0].output[0], "p_p_N")

    def test_inferred_limit_and_selective_prefix_without_an_injected_edit(self):
        # This is the historical flag combination. A regression in the
        # installed ONNX will fail this test even if the teaching edit works.
        before = make_loop()
        source = deepcopy(before)
        after = compose.add_prefix(source, "p_", rename_edges=False)
        self.assertEqual(source, before, "The prefix operation mutated the original model")
        for model in (before, after):
            limit, less = loop_nodes(model)
            branch = helper.get_node_attr_value(model.graph.node[0], "then_branch")
            metadata = {v.name: v.type.tensor_type.elem_type for v in branch.value_info}
            self.assertEqual(metadata.get(limit.output[0]), TensorProto.INT64)
            self.assertEqual(less.input[1], limit.output[0])
        self.check_prefixed_names(after)
        assert_same_bindings(before, after)

    def test_edge_flag_changes_a_spelling_but_preserves_the_connection(self):
        # In the original graph all top-level names are inputs or outputs.
        # Add an intermediate value without an annotation or public name.
        before = make_loop()
        before.graph.node[0].output[0] = "bridge"
        before.graph.node.append(helper.make_node("Identity", ["bridge"], ["Y"]))
        checker.check_model(before, full_check=True)
        for flag, expected in ((False, "bridge"), (True, "p_bridge")):
            with self.subTest(rename_edges=flag):
                source = deepcopy(before)
                after = compose.add_prefix(source, "p_", rename_edges=flag)
                self.assertEqual(source, before)
                producer, reader = after.graph.node
                self.assertEqual(producer.output[0], expected)
                self.assertEqual(reader.input[0], expected)
                self.check_prefixed_names(after)
                assert_same_bindings(before, after)

    def test_capture_and_one_operand_repair(self):
        before, renamed, captured = make_models()
        self.check_prefixed_names(renamed)
        term = bindings(before)
        self.assertTrue(alpha_eq(term, bindings(renamed)))
        self.assertFalse(alpha_eq(term, bindings(captured)))
        assert_same_bindings(before, renamed)
        with self.assertRaises(AssertionError) as change:
            assert_same_bindings(before, captured)
        report = str(change.exception)
        self.assertIn("main/If[0].then_branch/Loop[1].body/Less[0].input[1]", report)
        self.assertIn("'p_N' from main/If[0].then_branch/Constant[0].output[0]", report)
        self.assertIn("'p_N' from main/input[2]", report)

        constant, less = loop_nodes(captured)
        less.input[1] = constant.output[0]
        self.assertEqual(captured, renamed)
        assert_same_bindings(before, captured)

    def test_full_check_and_reference_outputs(self):
        models = make_models()
        for model in models:
            checker.check_model(model, full_check=True)
            self.assertEqual(results(model, enabled=False), [2, 2, 2, 2])
        self.assertEqual([results(m) for m in models], [[16, 16, 16, 16], [16, 16, 16, 16], [16, 32, 8, 4]])

    def test_an_annotation_can_move_even_when_the_computation_does_not(self):
        before, renamed, _ = make_models()
        branch = helper.get_node_attr_value(renamed.graph.node[0], "then_branch")
        annotation, = (v for v in branch.value_info if v.name == "p_p_N")
        annotation.name = renamed.graph.input[2].name
        path = "main/If[0].then_branch"
        self.check_rewire(before, renamed, f"{path}/value_info[0]",
                          f"'p_N' from {path}/Constant[0].output[0]", "'p_N' from main/input[2]")
        self.assertEqual(results(renamed), results(before))

    def test_graph_output_can_silently_bypass_the_loop(self):
        before, renamed, _ = make_models()
        renamed.graph.output[0].name = renamed.graph.input[1].name
        self.check_rewire(before, renamed, "main/output[0]",
                          "'Y' from main/If[0].output[0]", "'p_X' from main/input[1]")
        self.assertEqual(results(renamed), [2, 2, 2, 2])

    def check_rewire(self, before, after, site, old, new):
        # The low-level terms and the diagnostic should tell the same story.
        checker.check_model(after, full_check=True)
        self.assertFalse(alpha_eq(bindings(before), bindings(after)))
        for left, right, first, second in ((before, after, old, new), (after, before, new, old)):
            with self.assertRaises(AssertionError) as change:
                assert_same_bindings(left, right)
            self.assertEqual(str(change.exception), f"{site}\n  {first} -> {second}")

    def test_body_outputs_can_bypass_the_doubling_or_the_stop_test(self):
        # A graph output is a use too. No operator input has to change.
        before, renamed, _ = make_models()
        path = "main/If[0].then_branch/Loop[1].body"
        for index, op, argument in ((1, "Add[1]", 2), (0, "Less[0]", 1)):
            with self.subTest(output=index):
                after = deepcopy(renamed)
                branch = helper.get_node_attr_value(after.graph.node[0], "then_branch")
                body = helper.get_node_attr_value(branch.node[1], "body")
                body.output[index].name = body.input[argument].name
                original = ("again", "next")[index]
                self.check_rewire(before, after, f"{path}/output[{index}]",
                                  f"{original!r} from {path}/{op}.output[0]",
                                  f"{body.input[argument].name!r} from {path}/input[{argument}]")
                # Never run the other variant. It returns the incoming True
                # condition forever and this loop has no fixed trip count.
                if index == 1:
                    self.assertEqual(results(after), [2, 2, 2, 2])

    def test_results_stops_before_executing_a_runaway_edit(self):
        # Keep the evaluator disconnected even if the guard regresses.
        for model in make_models():
            for edit in ("condition", "both fixed", "large limit"):
                with self.subTest(edit=edit, input=model.graph.input[2].name):
                    changed = deepcopy(model)
                    limit, less = loop_nodes(changed)
                    branch = helper.get_node_attr_value(changed.graph.node[0], "then_branch")
                    body = helper.get_node_attr_value(branch.node[1], "body")
                    if edit == "condition":
                        body.output[0].name = body.input[1].name
                        reason = r"body.output\[0\]"
                    elif edit == "both fixed":
                        # False for N = 2, then true forever for N = 3.
                        less.input[:] = [limit.output[0], changed.graph.input[2].name]
                        reason = "N = 3"
                    else:
                        limit.attribute[0].i = 10**10
                        less.input[1] = limit.output[0]
                        reason = "four passes"
                    checker.check_model(changed, full_check=True)
                    original = deepcopy(changed)
                    with patch("optional.onnx_loop.with_onnx.ReferenceEvaluator") as evaluator:
                        with self.assertRaisesRegex(ValueError, reason):
                            results(changed)
                        evaluator.assert_not_called()
                    self.assertEqual(changed, original)

    def test_only_the_checked_loop_can_reach_the_evaluator(self):
        # A redundant copy can still run. Intercept the evaluator even if
        # a future regression lets one of the unbounded loops through.
        for model in make_models():
            for location in ("then_branch", "else_branch"):
                with self.subTest(branch=location):
                    changed = deepcopy(model)
                    choose = changed.graph.node[0]
                    constant, loop = helper.get_node_attr_value(choose, "then_branch").node
                    extra = deepcopy(loop)
                    extra.output[0] += "_unused"
                    body = helper.get_node_attr_value(extra, "body")
                    body.output[0].name = body.input[1].name
                    target = helper.get_node_attr_value(choose, location)
                    if location == "else_branch":
                        target.node.append(constant)
                    target.node.append(extra)
                    checker.check_model(changed, full_check=True)
                    with patch("optional.onnx_loop.with_onnx.ReferenceEvaluator") as evaluator:
                        with self.assertRaisesRegex(ValueError, "single Loop"):
                            results(changed, enabled=(location == "then_branch"))
                        evaluator.assert_not_called()

    def test_results_requires_the_inputs_it_claims_to_supply(self):
        model = make_loop()
        with patch("optional.onnx_loop.with_onnx.ReferenceEvaluator") as evaluator:
            for value in ("False", "0", None, 1):
                with self.subTest(enabled=value), self.assertRaisesRegex(TypeError, "enabled=False"):
                    results(model, enabled=value)

            for i, j in ((0, 1), (0, 2), (1, 2)):
                changed = deepcopy(model)
                ports = changed.graph.input
                ports[i].CopyFrom(model.graph.input[j])
                ports[j].CopyFrom(model.graph.input[i])
                checker.check_model(changed, full_check=True)
                with self.subTest(exchange=(i, j)), self.assertRaisesRegex(ValueError, "scalar inputs"):
                    results(changed)

            # All three alterations can pass ONNX checking. We need the
            # empty trip count, a condition and one carried value.
            for port, spelling in ((0, "N"), (1, ""), (2, "")):
                changed = deepcopy(model)
                yes = helper.get_node_attr_value(changed.graph.node[0], "then_branch")
                yes.node[1].input[port] = spelling
                checker.check_model(changed, full_check=True)
                with self.subTest(port=port), self.assertRaisesRegex(ValueError, "Loop input 0"):
                    results(changed)

            changed = deepcopy(model)
            changed.graph.input[2].type.tensor_type.shape.dim.add().dim_value = 1
            with self.assertRaisesRegex(ValueError, "scalar inputs"):
                results(changed)
            evaluator.assert_not_called()

    def test_results_never_converts_a_condition_or_counter_to_a_float(self):
        import numpy as np

        for argument in (0, 1):
            with self.subTest(argument=argument):
                model = make_loop()
                branch = helper.get_node_attr_value(model.graph.node[0], "then_branch")
                body = helper.get_node_attr_value(branch.node[1], "body")
                body.output[1].name = body.input[argument].name
                # Depending on ONNX, checking may reject the mismatch first.
                # Otherwise the counter 2 or Boolean True would look like 2.0 or 1.0.
                with self.assertRaisesRegex(ValueError, "ONNX checking failed|float32 scalar"):
                    results(model)
        for wrong in (np.array(True), np.array(2), np.array([2], dtype=np.float32)):
            with self.subTest(result=wrong), patch("optional.onnx_loop.with_onnx.ReferenceEvaluator") as ref:
                ref.return_value.run.return_value = [wrong]
                with self.assertRaisesRegex(ValueError, "float32 scalar"):
                    results(make_loop())

    def test_either_branch_can_return_a_different_local_value(self):
        for attr, producer, name in (("then_branch", "Loop[1]", "Q"),
                                      ("else_branch", "Identity[0]", "E")):
            with self.subTest(branch=attr):
                before = make_loop()
                branch = helper.get_node_attr_value(before.graph.node[0], attr)
                extra = len(branch.node)
                branch.node.append(helper.make_node("Identity", ["X"], ["another"]))
                after = deepcopy(before)
                helper.get_node_attr_value(after.graph.node[0], attr).output[0].name = "another"
                path = f"main/If[0].{attr}"
                self.check_rewire(before, after, f"{path}/output[0]",
                                  f"{name!r} from {path}/{producer}.output[0]",
                                  f"'another' from {path}/Identity[{extra}].output[0]")
                # Both Identity nodes in the false branch return X.
                enabled = attr == "then_branch"
                self.assertEqual(results(before, enabled=enabled), [16 if enabled else 2] * 4)
                self.assertEqual(results(after, enabled=enabled), [2] * 4)

    def test_the_other_body_inputs_also_select_producers(self):
        before, renamed, _ = make_models()
        body = "main/If[0].then_branch/Loop[1].body"
        # The two reads of state are separate uses. Changing either one
        # changes doubling into adding the original X on every pass.
        for op, port, replacement, answer in (("Add", 0, "p_X", 8),
                                               ("Add", 1, "p_X", 8),
                                               ("Less", 0, "p_p_N", 4)):
            with self.subTest(op=op, port=port):
                after = deepcopy(renamed)
                yes = helper.get_node_attr_value(after.graph.node[0], "then_branch")
                less, add = helper.get_node_attr_value(yes.node[1], "body").node
                if op == "Add":
                    add.input[port] = replacement
                    self.check_rewire(before, after, f"{body}/Add[1].input[{port}]",
                                      f"'state' from {body}/input[2]", "'p_X' from main/input[1]")
                else:
                    less.input[port] = replacement
                    self.check_rewire(before, after, f"{body}/Less[0].input[0]",
                                      f"'i' from {body}/input[0]",
                                      "'p_p_N' from main/If[0].then_branch/Constant[0].output[0]")
                self.assertEqual(results(after), [answer] * 4)

        # Changing both uses at once must give the reader two repair
        # sites, even though the old and new producers are the same pair.
        after = deepcopy(renamed)
        yes = helper.get_node_attr_value(after.graph.node[0], "then_branch")
        add = helper.get_node_attr_value(yes.node[1], "body").node[1]
        add.input[:] = ["p_X", "p_X"]
        with self.assertRaises(AssertionError) as change:
            assert_same_bindings(before, after)
        expected = [f"{body}/Add[1].input[{i}]\n  'state' from {body}/input[2] -> 'p_X' from main/input[1]"
                    for i in (0, 1)]
        self.assertEqual(str(change.exception), "\n".join(expected))

    def test_outer_inputs_can_change_despite_matching_numerical_results(self):
        before = make_loop()
        before.graph.initializer.extend([
            helper.make_tensor("enabled", TensorProto.BOOL, [], [True]),
            helper.make_tensor("two", TensorProto.FLOAT, [], [2.0]),
        ])
        for site, port, replacement in (("If[0]", 0, "enabled"),
                                         ("then_branch/Loop[1]", 1, "enabled"),
                                         ("then_branch/Loop[1]", 2, "two"),
                                         ("else_branch/Identity[0]", 0, "two")):
            with self.subTest(node=site, port=port):
                after = deepcopy(before)
                choose = after.graph.node[0]
                nodes = {
                    "If[0]": choose,
                    "then_branch/Loop[1]": helper.get_node_attr_value(choose, "then_branch").node[1],
                    "else_branch/Identity[0]": helper.get_node_attr_value(choose, "else_branch").node[0],
                }
                nodes[site].input[port] = replacement
                path = "main/If[0]" if site == "If[0]" else f"main/If[0].{site}"
                i = 0 if replacement == "enabled" else 1
                self.check_rewire(before, after, f"{path}.input[{port}]",
                                  f"{before.graph.input[i].name!r} from main/input[{i}]",
                                  f"{replacement!r} from main/initializer[{i}]")
                for enabled in (True, False):
                    self.assertEqual(results(after, enabled=enabled), results(before, enabled=enabled))

    def test_moving_a_default_between_two_inputs_changes_its_binding(self):
        for sparse in (False, True):
            with self.subTest(sparse=sparse):
                before = make_loop()
                info = helper.make_sparse_tensor_value_info if sparse else helper.make_tensor_value_info
                before.graph.input.extend(info(name, TensorProto.FLOAT, [1]) for name in ("A", "B"))
                values = helper.make_tensor("A", TensorProto.FLOAT, [1], [5.0])
                if sparse:
                    indices = helper.make_tensor("indices", TensorProto.INT64, [1], [0])
                    before.graph.sparse_initializer.append(helper.make_sparse_tensor(values, indices, [1]))
                else:
                    before.graph.initializer.append(values)
                after = deepcopy(before)
                if sparse:
                    after.graph.sparse_initializer[0].values.name = "B"
                else:
                    after.graph.initializer[0].name = "B"
                site = "main/sparse_default[0]" if sparse else "main/default[0]"
                self.check_rewire(before, after, site, "'A' from main/input[3]", "'B' from main/input[4]")

    def test_adding_an_explicit_trip_count_changes_structure(self):
        before, renamed, _ = make_models()
        branch = helper.get_node_attr_value(renamed.graph.node[0], "then_branch")
        loop = branch.node[1]
        self.assertEqual(loop.input[0], "")
        loop.input[0] = renamed.graph.input[2].name
        checker.check_model(renamed, full_check=True)
        with self.assertRaisesRegex(ValueError, "omitted ports"):
            assert_same_bindings(before, renamed)

    def test_sibling_branches_can_reuse_a_local_spelling(self):
        before, renamed, _ = make_models()
        choose = renamed.graph.node[0]
        yes = helper.get_node_attr_value(choose, "then_branch")
        no = helper.get_node_attr_value(choose, "else_branch")
        no.node[0].output[0] = no.output[0].name = yes.output[0].name
        checker.check_model(renamed, full_check=True)
        assert_same_bindings(before, renamed)

    def test_adapter_declines_a_formal_that_hides_an_enclosing_input(self):
        before = make_loop()
        after = deepcopy(before)
        branch = helper.get_node_attr_value(after.graph.node[0], "then_branch")
        body = helper.get_node_attr_value(branch.node[1], "body")
        body.input[1].name = after.graph.input[2].name
        with self.assertRaisesRegex(ValueError, "Collision on 'N'|ONNX checking failed"):
            assert_same_bindings(before, after)
        with patch("optional.onnx_loop.with_onnx.ReferenceEvaluator") as evaluator:
            with self.assertRaisesRegex(ValueError, "Collision on 'N'|ONNX checking failed"):
                results(after)
            evaluator.assert_not_called()

    def test_structure_and_binding_are_separate_checks(self):
        before = make_loop()
        after = deepcopy(before)
        assert_same_bindings(before, after)  # An unchanged copy also passes.
        constant, _ = loop_nodes(after)
        constant.attribute[0].i = 3
        self.assertTrue(alpha_eq(bindings(before), bindings(after)))
        with self.assertRaisesRegex(ValueError, "Non-name"):
            assert_same_bindings(before, after)
        with self.assertRaisesRegex(ValueError, "distinct models"):
            assert_same_bindings(before, before)

        # Changing the unused N input from scalar to length-one vector
        # preserves the computation and the wiring, but changes the API.
        after = deepcopy(before)
        after.graph.input[2].type.tensor_type.shape.dim.add().dim_value = 1
        self.assertTrue(alpha_eq(bindings(before), bindings(after)))
        with self.assertRaisesRegex(ValueError, "Non-name"):
            assert_same_bindings(before, after)

    def test_full_check_is_required_on_both_sides_and_for_the_term(self):
        good = make_loop()
        bad = deepcopy(good)
        bad.graph.output[0].type.tensor_type.elem_type = TensorProto.INT64
        checker.check_model(bad)  # Only shape inference sees that Y is a float.
        with self.assertRaisesRegex(ValueError, "ONNX checking failed for model"):
            bindings(bad)
        for left, right, side in ((bad, good, "before"), (good, bad, "after")):
            with self.subTest(side=side):
                with self.assertRaisesRegex(ValueError, f"ONNX checking failed for {side}"):
                    assert_same_bindings(left, right)

    def test_an_initializer_can_become_an_input_default(self):
        before = make_loop()
        before.graph.initializer.append(helper.make_tensor("A", TensorProto.INT64, [], [2]))
        after = deepcopy(before)
        after.graph.initializer[0].name = "N"
        with self.assertRaisesRegex(AssertionError, r"main/default\[0\].*main/input\[2\]"):
            assert_same_bindings(before, after)

    def test_unsupported_domain_and_unresolved_operand(self):
        before = make_loop()
        after = deepcopy(before)
        _, less = loop_nodes(after)
        less.domain = "example.custom"
        with self.assertRaisesRegex(ValueError, "Unsupported operator domain"):
            assert_same_bindings(before, after)
        less.domain = ""
        less.input[1] = "missing"
        with self.assertRaisesRegex(ValueError, "ONNX checking failed"):
            assert_same_bindings(before, after)


if __name__ == "__main__":
    unittest.main()
