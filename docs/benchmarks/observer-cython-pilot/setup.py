"""Build from exact copies of the reviewed modules in a temporary package."""
from Cython.Build import cythonize
from setuptools import Extension, setup

MODULES = ('transport_candidates', 'granary_planning', 'regional_procurement')
extensions = [Extension('remake.' + name, ['remake/' + name + '.py']) for name in MODULES]
setup(name='tk2-supply-pilot', version='0.1.0', packages=[],
      ext_modules=cythonize(extensions, compiler_directives=dict(
          language_level=3, annotation_typing=False, infer_types=False, binding=True,
          boundscheck=True, wraparound=True, cdivision=False)))
