# data/etl/setup.py
from setuptools import setup, Extension
from Cython.Build import cythonize
import numpy as np

ext = Extension(
    name="cy_overlap",                # módulo a importar
    sources=["cy_overlap.pyx"],       # OJO: nombre simple, mismo dir que setup.py
    include_dirs=[np.get_include()],
)

setup(
    name="cy_overlap",
    ext_modules=cythonize([ext], language_level=3),
)
