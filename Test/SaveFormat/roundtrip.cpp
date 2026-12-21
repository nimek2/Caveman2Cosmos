// test.py inserts the DLL methods at the named markers.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <map>
#include <string>
#include <vector>
#include "SaveLoadDefaults.h"

@constants@
using std::vector;
using uint = unsigned;
enum { VIEWPORT_ACTION_STATE_SAVING, MB_OK, SAVE_VALUE_TYPE_INT_ARRAY,
       REMAPPED_CLASS_TYPE_NONE=-1, ROW=0, COL, REMAPPED_CLASS_TYPE_COMBATINFOS,
       REMAPPED_CLASS_TYPE_PROPERTIES, NO_PROPERTY=-1, NO_UNITCOMBAT=-1 };
using RemappedClassType = int;
using UnitCombatTypes = int;
using PropertyTypes = int;
struct CvString : std::string {
    static CvString format(const char*, ...) { return {}; }
};
void MessageBox(void*, const char*, const char*, int) {}
struct Globals {
    int turn = 0;
    int getGameTurn() { return turn; }
    bool mp = false, tagged = false;
    Globals& getGame() { return *this; }
    bool isGameMultiPlayer() { return mp; }
    bool getDefineINT(const char*) { return tagged; }
    void clearSigns() {}
    void processGreatWall(bool) {}
    Globals* getCurrentViewport() { return this; }
    void setActionState(int) {}
} GC;
bool diagnosticRequested=false;
int setting = -1;
bool getBugOptionBOOL(const char* id, bool fallback) {
    if(!strcmp(id,"AutoSave__DiagnosticSaves"))return diagnosticRequested;
    assert(!strcmp(id,"AutoSave__UseBackgroundSaves") && fallback);
    return setting < 0 ? fallback : setting;
}
namespace BackgroundAutoSave {
@policy@
}
@autosave@

struct Stream {
    uint flags = 0;
    vector<int> data;
    void Write(uint value) { flags = value; }
    void Read(int* length) { *length = int(data.size()); }
    void Read(int length, int* values) {
        assert(length == int(data.size()));
        std::copy(data.begin(), data.end(), values);
    }
};
struct CvTaggedSaveFormatWrapper {
    bool m_useTaggedFormat = false, m_requestUseTaggedFormat = false, m_defaultPlayerTables = false;
    int m_saveVersion = 0, m_unitCombatModifierDefaults[7] = {}, m_sparseDefaults[3] = {};
    int scalar = 0, arrays = 0;
    int rows = 0, columns = 0;
    vector<int> remap[2];
    Stream* m_stream;
    @flags@
    void reset(bool tagged) {
        m_useTaggedFormat = tagged;
        arrays = 0;
        m_saveVersion = 0;
        m_defaultPlayerTables = false;
    }
    void AttachToStream(Stream* s) { m_stream = s; }
    bool Expect(const char*, int) { return !m_stream->data.empty(); }
    void HandleIncompatibleSave(const char* name) { throw std::invalid_argument(name); }
    int getNumClassEnumValues(int type) { return type == COL ? columns : rows; }
    int getNewClassEnumValue(int type, int index, bool) {
        return type < 2 && !remap[type].empty() ? remap[type].at(index) : index;
    }
    void Write(const char*, int&, int&, int n, const int* p) { m_stream->data.assign(p,p+n); }
    void ReadClassArray(const char*, int, int n, int* p) { m_stream->Read(n,p); }
    void WriteClassArray(const char* k,int& a,int& b,int,int n,const int* p) { Write(k,a,b,n,p); }
    @codec@
};
#define WRAPPER_WRITE_OBJECT_START(w) ((void)0)
#define WRAPPER_WRITE_DECORATED(w,c,v,n) (w).scalar = (v)
#define WRAPPER_READ_DECORATED(w,c,v,n) *(v) = (w).scalar;
#define WRAPPER_WRITE_ARRAY_DECORATED(w,c,k,v,n) ++(w).arrays
#define WRAPPER_READ_ARRAY_DECORATED(w,c,k,v,n) ++(w).arrays
struct CvUnit { static void getCombatModifierSaveDefaults(int*) {} };
void writeHeader(CvTaggedSaveFormatWrapper& wrapper, Stream* pStream) {
    @write@
}
void readHeader(CvTaggedSaveFormatWrapper& wrapper, uint uiSaveFlag) {
    wrapper.reset(uiSaveFlag & GAME_SAVE_UI_FLAG_VALUE_TAGGED_FORMAT);
    @read@
}
#undef WRAPPER_WRITE_ARRAY_DECORATED
#define WRAPPER_WRITE_ARRAY_DECORATED(w,c,k,v,n) (w).m_stream->data.assign(v,(v)+(k))
@rows@
struct CvProperties {
    struct PropertyValue {
        int prop, value;
        PropertyValue(int p, int v) : prop(p), value(v) {}
    };
    using PropertyValueVector = vector<PropertyValue>;
    using prop_value_const_iterator = PropertyValueVector::const_iterator;
    PropertyValueVector m_aiProperty, m_aiPropertyChange;
    void writePackedWrapper(CvTaggedSaveFormatWrapper&) const;
    void readPackedWrapper(CvTaggedSaveFormatWrapper&);
};
@properties@
@keyed@
@members@
UnitCombatSaveEntries loaded;
UnitCombatKeyedInfo* findOrCreateUnitCombatKeyedInfo(int key) { return &loaded[key]; }
void writeCombat(CvTaggedSaveFormatWrapper& wrapper, const UnitCombatSaveEntries& entries) {
    const auto combatBegin = entries.begin(), combatEnd = entries.end();
    @combat_write@
}
void readCombat(CvTaggedSaveFormatWrapper& wrapper) {
    loaded.clear();
    @combat_read@
}

template<class F> void rejects(F f) {
    try { f(); } catch (const std::invalid_argument&) { return; }
    assert(false);
}
int main() {
    BackgroundAutoSave::testRequests();
    Stream stream;
    CvTaggedSaveFormatWrapper w;
    for (int mode : {-1,0,1,0,1}) for (bool mp : {false,true}) for (bool tagged : {false,true}) {
        setting = mode;
        GC.mp = mp;
        GC.tagged = tagged;
        const bool v5 = mode != 0 && !mp;
        writeHeader(w, &stream);
        assert(BackgroundAutoSave::diagnosticFormat() == v5);
        assert(w.scalar == (v5 ? 5 : 4) && w.arrays == 2*v5);
        assert(stream.flags == unsigned(64 | ((tagged || v5) ? 2 : 0) | (v5 ? 0x300 : 0)));
        setting = !mode;
        readHeader(w, stream.flags);
        assert(w.usesDefaultPlayerTables() == v5 && w.usesSparseArrays() == v5 && w.arrays == 2*v5);
    }
    w.scalar = 5;
    for (int flags : {0,2,256,512}) rejects([&] { readHeader(w,flags); });
    readHeader(w,258);
    assert(w.usesPackedSaveRecords() && !w.usesDefaultPlayerTables());
    w.scalar = 15;
    readHeader(w,2);
    assert(w.usesPackedOptionalSaveRecords());
    w.scalar = 6;
    rejects([&] { readHeader(w,258); });
    for (int mask=0; mask<64; ++mask) SaveLoadDefaults::validateMask(mask);
    for (int mask : {-1,64,127}) rejects([&] { SaveLoadDefaults::validateMask(mask); });

    int id=0, seq=0;
    w.rows = 1024;
    size_t words[2] = {};
    for (int packed=0; packed<2; ++packed) {
        w.reset(true);
        w.setPackedSaveFormat(packed);
        for (int sample=0; sample<4096; ++sample) {
            int original[1024] = {}, copy[1024];
            std::fill(copy,copy+1024,-1);
            for (int i=0; i<sample%17; ++i) original[(i*37+sample)%1024] = 2*i-19;
            stream.data.clear();
            w.WriteModifierArray("v4","v5",id,seq,original,ROW,1024);
            words[packed] += stream.data.size();
            w.ReadModifierArray("v4","v5",copy,ROW,1024);
            assert(!memcmp(original,copy,sizeof copy));
        }
    }
    assert(words[1] < words[0]);
    printf("PASS 4096 modifier tables, V4 %zu and V5 %zu payload bytes before compression\n",4*words[0],4*words[1]);
    int a[] = {0,7,-2}, b[] = {3,0,0}, c[] = {0,0,0};
    int* rows[] = {a,b,c};
    w.rows = w.columns = 3;
    assert(!SaveLoadDefaults::allZero(rows,3,3));
    w.WriteSparseArray("row",id,seq,rows,3,3,nullptr);
    assert(stream.data == vector<int>({1,7,2,-2,3,3}));
    w.remap[ROW] = {2,-1,0};
    w.remap[COL] = {0,2,1};
    w.ReadSparseArray("row",rows,ROW,3,COL,3,nullptr);
    assert(SaveLoadDefaults::allZero(rows,2,3) && c[1]==-2 && c[2]==7);
    for (auto bad : {vector<int>{1}, {0,5,0,7}, {9,2}, {-1,1}}) {
        stream.data = bad;
        rejects([&] { w.ReadSparseArray("row",rows,ROW,3,COL,3,nullptr); });
    }
    for (int i=0; i<51; ++i) {
        short data[51] = {}, *copy = nullptr;
        data[i] = -17;
        uint8_t buf[128], *end = buf;
        packSparsePlotRow(data,51,short(0),end);
        const uint8_t* pos = buf;
        unpackSparsePlotRow(true,copy,51,short(0),pos,end);
        assert(pos == end && !memcmp(data,copy,sizeof data));
        delete[] copy;
        pos = buf;
        rejects([&] { unpackSparsePlotRow(true,copy,51,short(0),pos,end-1); });
        delete[] copy;
    }
    w.rows = 51;
    CvProperties props;
    props.m_aiProperty.emplace_back(4,39);
    props.m_aiPropertyChange.emplace_back(10,-5);
    props.writePackedWrapper(w);
    assert(stream.data == vector<int>({1,4,39,10,-5}));
    props.readPackedWrapper(w);
    assert(props.m_aiProperty[0].value == 39 && props.m_aiPropertyChange[0].value == -5);
    stream.data[0] = 3;
    rejects([&] { props.readPackedWrapper(w); });
    UnitCombatSaveEntries combat;
    combat[0].m_bHasUnitCombat = true;
    combat[2].m_iExtraUnitCombatModifier = -11;
    combat[2].m_iExtraTrapTriggerUnitCombatType = 8;
    writeCombat(w,combat);
    assert(stream.data == vector<int>({0,PackedCombatHasClass,2,1|(1<<(PackedCombatValueCount-1)),-11,8}));
    readCombat(w);
    assert(loaded[0].m_bHasUnitCombat && loaded[2].m_iExtraUnitCombatModifier == -11);
    assert(loaded[2].m_iExtraTrapTriggerUnitCombatType == 8);
    stream.data.pop_back();
    rejects([&] { readCombat(w); });
    --w.scalar;
    rejects([&] { readCombat(w); });
    puts("PASS autosave scheduling, retention, fallback, V4/V5 flags, overrides, multiplayer, XML remapping, sparse rows, properties, combat and malformed records");
}
