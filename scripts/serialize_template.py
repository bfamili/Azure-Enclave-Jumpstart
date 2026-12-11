"""Serialize nested ARM deployments, proving all other content is unchanged."""

import argparse
import copy
from graphlib import TopologicalSorter
import hashlib
import json
from pathlib import Path


def serialize(template):
    result = copy.deepcopy(template)
    changes = 0

    def visit(node):
        nonlocal changes
        if not isinstance(node, dict):
            return
        resources = node.get("resources")
        if isinstance(resources, dict):
            modules = {
                key: value for key, value in resources.items()
                if value.get("type", "").lower() == "microsoft.resources/deployments"
            }
            dependencies = {key: set(value.get("dependsOn", [])) for key, value in resources.items()}
            if any(dependency not in resources for values in dependencies.values() for dependency in values):
                raise ValueError("Unrecognized symbolic dependency; cannot safely sequence this template")
            previous = None
            for key in TopologicalSorter(dependencies).static_order():
                if key not in modules:
                    continue
                if previous is not None and previous not in modules[key].get("dependsOn", []):
                    modules[key].setdefault("dependsOn", []).append(previous)
                    changes += 1
                previous = key
            for resource in modules.values():
                visit(resource.get("properties", {}).get("template"))
        elif isinstance(resources, list):
            for resource in resources:
                visit(resource.get("properties", {}).get("template"))

    visit(result)

    def normalize(derived, original):
        if isinstance(original, dict):
            if str(original.get("type", "")).lower() == "microsoft.resources/deployments":
                if "dependsOn" in original:
                    derived["dependsOn"] = copy.deepcopy(original["dependsOn"])
                else:
                    derived.pop("dependsOn", None)
            for key, value in original.items():
                if key != "dependsOn":
                    normalize(derived[key], value)
        elif isinstance(original, list):
            for left, right in zip(derived, original):
                normalize(left, right)

    normalized = copy.deepcopy(result)
    normalize(normalized, template)
    if normalized != template:
        raise ValueError("Derivation changed more than deployment dependencies")
    return result, changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    original = args.source.read_bytes()
    derived, count = serialize(json.loads(original.decode("utf-8-sig")))
    args.destination.write_text(json.dumps(derived, indent=2), encoding="utf-8")
    proof = {
        "sourceSha256": hashlib.sha256(original).hexdigest(),
        "derivedSha256": hashlib.sha256(args.destination.read_bytes()).hexdigest(),
        "addedDependencies": count,
        "onlyDeploymentDependenciesChanged": True,
        "limitation": "Symbolic nested deployment modules are sequenced; this is not a reduction in resources or cost.",
    }
    args.destination.with_suffix(".proof.json").write_text(json.dumps(proof, indent=2), encoding="utf-8")
    print(json.dumps(proof, indent=2))


if __name__ == "__main__":
    main()
