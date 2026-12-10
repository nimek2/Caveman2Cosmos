"""Check full-width research persistence using production CvTeam and wrapper functions."""
import json, subprocess, sys

import NativeRegression as nr

root = nr.ROOT
team = (root / 'Sources/CvTeam.cpp').read_text('latin1')
wrapper = (root / 'Sources/CvTaggedSaveFormatWrapper.cpp').read_text('latin1')
header = (root / 'Sources/CvTaggedSaveFormatWrapper.h').read_text('latin1')
read_start = team.index('\tWRAPPER_READ_CLASS_ARRAY_DECORATED(wrapper, "CvTeam", REMAPPED_CLASS_TYPE_TECHS, GC.getNumTechInfos(), reinterpret_cast<uint64_t*>(m_paiResearchProgress), "m_paiResearchProgress");')
read = team[read_start:team.index('\n\tWRAPPER_READ_CLASS_ARRAY(wrapper, "CvTeam", REMAPPED_CLASS_TYPE_TECHS, GC.getNumTechInfos(), m_paiTechCount);', read_start)]
negative = '--negative-control' in sys.argv
if negative:
    read = read.replace('"m_paiResearchProgress"', '"deliberately_wrong_tag"', 1)
write_start = team.index('\tWRAPPER_WRITE_CLASS_ARRAY_DECORATED(wrapper, "CvTeam", REMAPPED_CLASS_TYPE_TECHS, GC.getNumTechInfos(), reinterpret_cast<uint64_t*>(m_paiResearchProgress), "m_paiResearchProgress");')
write = team[write_start:team.index('\n\tWRAPPER_WRITE_CLASS_ARRAY(wrapper, "CvTeam", REMAPPED_CLASS_TYPE_TECHS, GC.getNumTechInfos(), m_paiTechCount);', write_start)]
macros = '\n'.join(line for line in header.splitlines() if line.startswith((
    '#define WRAPPER_READ_CLASS_ARRAY_DECORATED(', '#define WRAPPER_WRITE_CLASS_ARRAY_DECORATED(', '#define WRAPPER_WRITE_CLASS_ARRAY(')))
expect = nr.function(wrapper, 'bool\nCvTaggedSaveFormatWrapper::Expect(')
reader = nr.function(wrapper, 'void CvTaggedSaveFormatWrapper::ReadClassArray(const char* name, RemappedClassType classType, int count, int values[]')
reader += '\n' + nr.function(wrapper, 'void CvTaggedSaveFormatWrapper::ReadClassArray(const char* name, RemappedClassType classType, int count, uint64_t values[]')
code = r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
#undef assert
#define assert(x) do { if (!(x)) { puts("CHECK FAILED: " #x); exit(1); } } while(0)
#define PROFILE_FUNC()
#define DEBUG_TRACE4(...)
#define FAssert(x) assert(x)
#define MAX_INT INT_MAX
#define MIN_INT INT_MIN
namespace bst { template<class T> using scoped_array = std::unique_ptr<T[]>; }
typedef int RemappedClassType;
typedef int SaveValueType;
enum { REMAPPED_CLASS_TYPE_TECHS, SAVE_VALUE_TYPE_CLASS_INT_ARRAY=10,
 SAVE_VALUE_TYPE_INT_ARRAY=11, SAVE_VALUE_ANY=12, SAVE_VALUE_TYPE_UNSIGNED_LONG_LONG_ARRAY=13, SAVE_ELEMENT_ID_DICTIONARY_ENTRY=-1,
 SAVE_ELEMENT_ID_OBJECT_DELIMITER=-2, SAVE_ELEMENT_ID_CLASS_MAP=-3 };
struct CvString : std::string {
 CvString(const char* x):std::string(x){}
 static CvString format(const char*, const char*) { return CvString("missing class"); }
};
struct Globals {
 int count;
 int getNumTechInfos()const{return count;}
 int getInfoTypeForString(const std::string&,bool){throw std::runtime_error("unexpected lookup");}
} GC;
struct Stream {
 std::vector<uint8_t> bytes; size_t pos=0;
 template<class T> void append(T value) {
  const uint8_t* p=reinterpret_cast<const uint8_t*>(&value);
  bytes.insert(bytes.end(),p,p+sizeof(T));
 }
 template<class T> void appendArray(const std::vector<T>& data) {for(size_t i=0;i<data.size();++i)append(data[i]);}
 void Read(int* p){Read(sizeof(int),reinterpret_cast<uint8_t*>(p));}
 void Read(uint64_t* p){Read(sizeof(uint64_t),reinterpret_cast<uint8_t*>(p));}
 void Read(int n,uint8_t* p){assert(pos+n<=bytes.size());if(!n)return;memcpy(p,&bytes[pos],n);pos+=n;}
 void Read(int n,int* p){Read(n*sizeof(int),reinterpret_cast<uint8_t*>(p));}
};
struct DictionaryEntry {std::string m_name;int m_type;};
struct EnumInfo {int m_id;bool m_lookedUp;std::string m_szType;};
struct value_entry_class_int_array {RemappedClassType classType;int numInts;};
struct value_entry_class_unsigned_long_long_array {RemappedClassType classType;int numLongLongs;};
struct CvTaggedSaveFormatWrapper {
 Stream* m_stream; bool m_useTaggedFormat;
 bool m_bReadNextElementHeader=false,m_delimiterIsStart=false;
 int m_iNextElementNameId=0,m_iNextElementType=0,m_streamNestingDepth=0,m_nestingDepth=0;
 std::vector<DictionaryEntry> m_idDictionary;
 std::vector<EnumInfo> m_enumMaps[1];
 std::string writtenName;std::vector<uint64_t> written;
 CvTaggedSaveFormatWrapper(Stream& s,bool tagged,const std::vector<int>& mapping):m_stream(&s),m_useTaggedFormat(tagged){
  for(size_t i=0;i<mapping.size();++i){EnumInfo e={mapping[i],true,"fixture"};m_enumMaps[0].push_back(e);}
 }
 bool isUsingTaggedFormat()const{return m_useTaggedFormat;}
 void ReadDictionaryElement(){throw std::runtime_error("unexpected dictionary");}
 void ReadClassMap(){throw std::runtime_error("unexpected map");}
 void ReadObjectDelimiter(){throw std::runtime_error("unexpected delimiter");}
 char* NormalizeName(const char* s){return const_cast<char*>(s);}
 void HandleRecoverableIncompatibleSave(const char*){throw std::runtime_error("incompatible");}
 void HandleIncompatibleSave(const char*){throw std::runtime_error("incompatible");}
 bool Expect(const char*,SaveValueType);
 void ReadClassArray(const char*,RemappedClassType,int,int[],bool=false,bool=false);
 void ReadClassArray(const char*,RemappedClassType,int,uint64_t[]);
 void WriteClassArray(const char* name,int&,int&,RemappedClassType,int n,const uint64_t* data){writtenName=name;written.assign(data,data+n);}
 void field(const char* name,const std::vector<uint64_t>& data,int type=SAVE_VALUE_TYPE_UNSIGNED_LONG_LONG_ARRAY){
  DictionaryEntry e={name,type};int id=(int)m_idDictionary.size();m_idDictionary.push_back(e);
  m_stream->append(id);
  m_stream->append(int(REMAPPED_CLASS_TYPE_TECHS));
  m_stream->append((int)data.size());m_stream->appendArray(data);
 }
};
''' + expect + '\n' + reader + '\n' + macros + r'''
struct Team {
 std::vector<int64_t> memory;int64_t* m_paiResearchProgress;
 Team(int n):memory(n,0),m_paiResearchProgress(n?&memory[0]:nullptr){GC.count=n;}
 void read(CvTaggedSaveFormatWrapper& wrapper){
''' + read + r'''
 }
 void write(CvTaggedSaveFormatWrapper& wrapper){
''' + write + r'''
 }
};
int cases=0;
void check(const char* name,const std::vector<uint64_t>& values,const std::vector<int>& map,
 const std::vector<int64_t>& expected){
 Team t((int)expected.size());Stream s;CvTaggedSaveFormatWrapper w(s,true,map);
 if(name)w.field(name,values);
 w.field("next",std::vector<uint64_t>(map.size(),17));
 t.read(w);assert(t.memory==expected);
 std::vector<uint64_t> next(expected.size(),0);
 w.ReadClassArray("next",0,(int)next.size(),next.data());
 for(size_t i=0;i<map.size();++i)if(map[i]>=0)assert(next[map[i]]==17);
 assert(s.pos==s.bytes.size());++cases;
}
int main(){
 check("CvTeam::m_paiResearchProgress",{123,uint64_t(INT_MAX)+123456},{0,1},{123,int64_t(INT_MAX)+123456});
 check("CvTeam::m_paiResearchProgress",{0,(uint64_t(1)<<48)+789},{0,1},{0,(int64_t(1)<<48)+789});
 check(nullptr,{}, {0,1}, {0,0});
 check("CvTeam::m_paiResearchProgress",{(uint64_t(1)<<48)+123,456},{2,0},{456,0,(int64_t(1)<<48)+123,0});
 check("CvTeam::m_paiResearchProgress",{0,88},{-1,0},{88,0});
 {Team t(2);Stream s;s.append(uint64_t(111));s.append(uint64_t(INT_MAX)+222);s.append(uint64_t(333));
  CvTaggedSaveFormatWrapper w(s,false,{});t.read(w);
  assert(t.memory==std::vector<int64_t>({111,int64_t(INT_MAX)+222}));uint64_t next=0;s.Read(&next);assert(next==333);++cases;}
 {Team t(3);t.memory={0,INT_MAX,int64_t(INT_MAX)+123456};t.m_paiResearchProgress=t.memory.data();
  Stream s;CvTaggedSaveFormatWrapper w(s,true,{0,1,2});t.write(w);
  assert(w.writtenName=="CvTeam::m_paiResearchProgress");
  assert(w.written==std::vector<uint64_t>({0,INT_MAX,uint64_t(INT_MAX)+123456}));
  w.field(w.writtenName.c_str(),w.written);w.field("next",{9,9,9});
  Team reloaded(3);reloaded.read(w);assert(reloaded.memory==std::vector<int64_t>({0,INT_MAX,int64_t(INT_MAX)+123456}));++cases;}
 {Team t(0);Stream s;CvTaggedSaveFormatWrapper w(s,false,{});t.read(w);assert(s.pos==0);++cases;}
 assert(cases==8);
 puts("PASS: 8 full-width cases; actual wrapper Expect/ReadClassArray and production CvTeam blocks, x86");
}
'''
try:
    nr.compile_and_run(code, 'ResearchSaveMigrationNegative' if negative else 'ResearchSaveMigration', architecture='x86')
except subprocess.CalledProcessError as error:
    if not negative or error.returncode != 1 or len(error.cmd) != 1:
        raise
    print('PASS: negative control rejected a deliberately wrong historical tag.')
    sys.exit(0)
if negative:
    raise AssertionError('Negative control unexpectedly passed')
(root / 'Build/NativeAIRegression/research-migration-test.json').write_text(json.dumps({
    'status': 'pass', 'cases': 8, 'architecture': 'x86',
    'scope': 'Actual production Expect/ReadClassArray and decorated macros; production CvTeam read/write blocks. In-memory stream with representative tagged/untagged field sequences, not a full game save.',
    'writerCompatibility': 'Full-width uint64_t array under the historical tag, matching the master 2026-12 savebreak.',
    'retainedLimit': 'Pre-savebreak 32-bit research fields are outside this updated format contract.'}, indent=2))
