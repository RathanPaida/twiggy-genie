"""Measure exact dish phrase coverage separately from end-to-end evaluation."""
import ast
import subprocess
from app.demo import parse, translate
from app.seed import catalog_file


def main():
    names = {row["name"].partition(" (")[0].lower() for row in catalog_file("dishes")}
    old = subprocess.check_output(["git", "show", "a5dc9fe:app/demo.py"]).decode("utf8")
    words = next(ast.literal_eval(node.value) for node in ast.parse(old).body
                 if isinstance(node, ast.Assign) and node.targets[0].id == "FOODS")
    matched = {n for n in names if parse(translate("order " + n))[0] == n}
    print(f"Baseline whole names in vocabulary: {len(names.intersection(words))}/{len(names)}")
    print(f"Whole names now parsed: {len(matched)}/{len(names)}")
    if names - matched:
        print(sorted(names - matched))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
