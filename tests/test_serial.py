import copy
from graphlib import CycleError
import importlib.util
from pathlib import Path
import unittest


spec = importlib.util.spec_from_file_location("serial", Path(__file__).resolve().parents[1] / "scripts" / "serialize_template.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SerialTemplateTests(unittest.TestCase):
    def test_orders_modules_through_nonmodule_dependencies_without_mutating_input(self):
        source = {"resources": {
            "last": {"type": "Microsoft.Resources/deployments", "dependsOn": ["middle"], "properties": {"mode": "Incremental"}},
            "middle": {"type": "Microsoft.Example/resources", "dependsOn": ["first"]},
            "first": {"type": "Microsoft.Resources/deployments", "properties": {"mode": "Incremental"}},
        }}
        original = copy.deepcopy(source)
        derived, changes = module.serialize(source)
        self.assertEqual(source, original)
        self.assertEqual(derived["resources"]["last"]["dependsOn"], ["middle", "first"])
        self.assertEqual(changes, 1)

    def test_nested_templates_are_serialized_and_existing_dependencies_retained(self):
        source = {"resources": [{"type": "Microsoft.Resources/deployments", "properties": {"template": {
            "resources": {
                "one": {"type": "Microsoft.Resources/deployments"},
                "two": {"type": "Microsoft.Resources/deployments", "dependsOn": ["one"]},
                "three": {"type": "Microsoft.Resources/deployments"},
            }
        }}}]}
        result, changes = module.serialize(source)
        resources = result["resources"][0]["properties"]["template"]["resources"]
        self.assertIn("one", resources["two"]["dependsOn"])
        self.assertGreater(changes, 0)
        self.assertEqual(module.serialize(result)[1], 0)

    def test_unknown_dependency_refuses_instead_of_guessing(self):
        with self.assertRaisesRegex(ValueError, "Unrecognized"):
            module.serialize({"resources": {"one": {"type": "Microsoft.Resources/deployments", "dependsOn": ["missing"]}}})

    def test_cycle_is_not_hidden(self):
        with self.assertRaises(CycleError):
            module.serialize({"resources": {
                "one": {"type": "Microsoft.Resources/deployments", "dependsOn": ["two"]},
                "two": {"type": "Microsoft.Resources/deployments", "dependsOn": ["one"]},
            }})


if __name__ == "__main__":
    unittest.main()
