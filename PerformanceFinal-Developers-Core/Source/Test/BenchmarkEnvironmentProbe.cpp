#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
int main(int argc,char**argv){
 if(argc!=2)return 2;
 FILE*f=fopen(argv[1],"w");if(!f)return 3;
 const char*names[]={"C2C_FAST_AID_AUDIT","C2C_SHIPYARD_TRACE","C2C_AI_DECISION_TRACE","C2C_STACK_SUPPORT_TRACE"};
 for(int i=0;i<4;++i){const char*v=getenv(names[i]);char raw[1024];SetLastError(0);DWORD n=GetEnvironmentVariableA(names[i],raw,sizeof(raw));DWORD e=GetLastError();
  fprintf(f,"%s CRT=%s WIN32_length=%lu WIN32_error=%lu\n",names[i],v?v:"<NULL>",n,e);
 }
 fclose(f);return 0;
}
