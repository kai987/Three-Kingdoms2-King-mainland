"""Install the excluded regional decision prototype into an isolated loopback export for screening."""
import argparse
import ast
import json
from pathlib import Path

HERE = Path(__file__).parent


class Untimed(ast.NodeTransformer):
    """Remove diagnostic timestamps and receipts from the two experimental packet classes."""
    def visit_ClassDef(self, node):
        if node.name in ("Decision", "Packet"):
            for method in node.body:
                if isinstance(method, ast.FunctionDef):
                    method.body = [x for st in method.body if (x := self.visit(st)) is not None]
        return node

    def visit_Assign(self, node):
        if ast.unparse(node.value) == "_clock()":
            return None
        return node

    def visit_AugAssign(self, node):
        if ast.unparse(node.target).startswith("_totals["):
            return None
        return node

    def visit_Expr(self, node):
        if ast.unparse(node.value).startswith(("_batches.append(", "_decision_sizes.append(")):
            return None
        return node


def main(export):
    if not (export/"runtime/engine-manifest.json").is_file() or not (export/"runtime/python.zip").is_file():
        raise ValueError("Expected an exported game directory")
    worker = export / "browser-engine-worker.js"
    text = worker.read_text()
    marker = "booting=false;self.postMessage({type:'ready'"
    if text.count(marker) != 1 or "self.priceProcurementBatch =" in text:
        raise ValueError("Expected a fresh worker export")
    source = (HERE/"supply-boundary-hooks.py").read_text()
    tree = ast.parse(source)
    strip = Untimed()
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            strip.visit_ClassDef(node)
    code = "_boundary_mode='supply-boundary-batch-screen'\n" + ast.unparse(tree)
    snippet = (HERE/"supply-price-batch.js").read_text() + "\npy.runPython(" + json.dumps(code) + ");"
    worker.write_text(text.replace(marker, snippet+marker))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("export", type=Path)
    main(ap.parse_args().export)
