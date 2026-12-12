PYODIDE_ROOT := $(abspath .)
include Makefile.envs
override BASH_ENV := /dev/null
override SHELL := /bin/bash
override CPYTHONROOT := $(abspath ../../pyodide-41/static-libraries/..)
override PYTHONINCLUDE := $(abspath ../../pyodide-41/static-libraries/python-3.14.2/include/python3.14)
LIBS := $(abspath ../../pyodide-41/static-libraries/python-3.14.2/lib)
runtime:
	emcc -c src/core/main.c -o ../$(ARM)/main.o $(MAIN_MODULE_CFLAGS) -Isrc/core/
	em++ $(PROFILE_LINK) -o ../$(ARM)/pyodide.asm.mjs -L../$(ARM) -L$(LIBS) -lpyodide ../$(ARM)/main.o $(MAIN_MODULE_LDFLAGS)
ifneq ($(ARM),G)
	sed -i '' -E 's/__Z[A-Za-z0-9_]+=[^;]*;//g' ../$(ARM)/pyodide.asm.mjs
	sed -i '' -E 's/,__Z[A-Za-z0-9_]+//g' ../$(ARM)/pyodide.asm.mjs
endif
