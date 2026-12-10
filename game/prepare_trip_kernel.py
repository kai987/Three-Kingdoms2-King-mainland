"""Stage the standalone Pyodide build and derive the numerical loop from the reference."""
import argparse
import ast
from pathlib import Path
from shutil import copyfile
from textwrap import dedent, indent


def stage(root):
    here=Path(__file__).resolve().parent
    root.mkdir(parents=True, exist_ok=True)
    package=root/'remake'
    package.mkdir(exist_ok=True)
    copyfile(here/'trip_kernel.pyx',package/'_trip_kernel.pyx')
    source=(here.parent/'source/remake/winter_forecast.py').read_text()
    functions={node.name:node for node in ast.parse(source).body if isinstance(node,ast.FunctionDef)}
    projection=ast.get_source_segment(source,functions['_project']).replace('def _project(', 'def project(',1)
    summary=functions['_estimate_uncached']
    begin=next(node.lineno for node in summary.body if isinstance(node,ast.Assign)
               and isinstance(node.targets[0],ast.Name) and node.targets[0].id=='delay')
    tail=dedent('\n'.join(source.splitlines()[begin-1:summary.end_lineno]))
    (package/'trip_physics.pxi').write_text(projection+'\n\ndef physical_facts(result,base,base_food,blocked):\n'+indent(tail,'    ')+'\n')
    from_file=here.parent/'docs/benchmarks/observer-cython-pilot/pyproject.toml'
    copyfile(from_file,root/'pyproject.toml')
    (root/'setup.py').write_text("from Cython.Build import cythonize\nfrom setuptools import Extension,setup\n"
        "setup(name='tk2-connected-trip',version='0.1.0',packages=[],ext_modules=cythonize(["
        "Extension('remake._trip_kernel',['remake/_trip_kernel.pyx'])]))\n")


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    stage(parser.parse_args().directory)
