#include <Python.h>
#include <cstdio>
#include <string>
#include <algorithm>
static std::string read(const char* path) {
    FILE* f=fopen(path,"rb");if(!f)return std::string();
    std::string value;char buf[4096];size_t count;
    while((count=fread(buf,1,sizeof(buf),f))!=0)value.append(buf,count);
    fclose(f);value.erase(std::remove(value.begin(),value.end(),'\r'),value.end());return value;
}
int main(int argc,char**argv) {
    if(argc!=4)return 2;
    Py_NoSiteFlag=1;Py_Initialize();PyObject* globals=PyModule_GetDict(PyImport_AddModule("__main__"));
    PyObject* current=PyString_FromString(argv[2]);PyObject* baseline=PyString_FromString(argv[3]);
    PyDict_SetItemString(globals,"TEST_SOURCE",current);PyDict_SetItemString(globals,"TEST_BASELINE",baseline);
    Py_DECREF(current);Py_DECREF(baseline);
    const std::string text=read(argv[1]);
    PyObject* code=Py_CompileString(text.c_str(),argv[1],Py_file_input);
    PyObject* result=code?PyEval_EvalCode((PyCodeObject*)code,globals,globals):NULL;
    const int status=result?0:1;if(!result)PyErr_Print();
    Py_XDECREF(result);Py_XDECREF(code);Py_Finalize();return status;
}
