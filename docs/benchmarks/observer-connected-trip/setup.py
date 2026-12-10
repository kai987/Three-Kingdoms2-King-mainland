from Cython.Build import cythonize
from setuptools import Extension, setup
setup(name='tk2-trip-probe',version='0.1.0',packages=[],
      ext_modules=cythonize([Extension('trip_probe',['trip_probe.pyx'])],
                            compiler_directives=dict(language_level=3, infer_types=False,
                                                     annotation_typing=False, binding=True, cdivision=False)))
