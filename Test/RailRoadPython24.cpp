#include <Python.h>
#include <cstdio>
#include <string>
#include <algorithm>
int main(int argc,char** argv)
{
    Py_Initialize();
    for(int i=1;i<argc;++i)
    {
        FILE* file=fopen(argv[i],"rb");if(!file)return 2;
        std::string source;char buffer[4096];size_t n;
        while((n=fread(buffer,1,sizeof(buffer),file))>0)source.append(buffer,n);
        fclose(file);source.erase(std::remove(source.begin(),source.end(),'\r'),source.end());
        PyObject* code=Py_CompileString(source.c_str(),argv[i],Py_file_input);
        if(!code){PyErr_Print();return 1;}Py_DECREF(code);
        printf("PASS Python 2.4 compile: %s\n",argv[i]);
    }
    Py_Finalize();return 0;
}
