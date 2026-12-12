import {resolve} from 'node:path';
const root = resolve(process.argv[2],'vendor/pyodide');
const {loadPyodide}=await import(root+'/pyodide.mjs');
const runtime=await loadPyodide({indexURL:root+'/'});
const m=runtime._module;
console.log(m.UTF8ToString(m.__PyMem_GetCurrentAllocatorName()),m.HEAPU8.byteLength);
console.log(runtime.runPython(`import sys,sysconfig,os,hashlib,ctypes,sqlite3,decimal,xml.parsers.expat
(sys.version,sysconfig.get_config_var('WITH_PYMALLOC'),sysconfig.get_config_var('WITH_MIMALLOC'),os.getenv('PYTHONMALLOC'))`).toJs());
