#pragma once
#include <unordered_map>

// The DLL, both Python variants and the EXE's own highlight/founding
// commands meet here. Keep the two scene-owned lists as the interchange
// with the terrain mesh cache. Nothing needs replay on a renderer switch.
namespace HighlightLayers {
    struct Color { float r,g,b,a; };
    struct Plot { int x,y,layer,style; Color color; };
    struct Corner { int x,y; Color color; UINT mask; int layer; };
    static_assert(sizeof(Plot)==32 && sizeof(Corner)==32);
    template<class T> struct List {
        void* allocator;
        T **first,**last,**limit;
        UINT count() const { return first ? UINT(last-first) : 0; }
    };
    struct Bank {
        UINT header[5];
        void** patches;
        UINT padding[3];
        int sizeX,sizeY,cols,rows;
        List<Plot> symbols;
    };
    struct Areas {
        void* shape;
        List<Corner> corners;
        bool dirty;
    };
    static_assert(offsetof(Bank,symbols)==0x34 && offsetof(Areas,dirty)==0x14);

    // The scene owns both the records and the VC71 pointer vector.
    // Retain its allocator and growth routine across map/device changes.
    __declspec(noinline) static void append(void* list,void* item) {
        __asm {
            mov eax,list
            lea esi,item
            mov edx,0x46e640
            call edx
        }
    }
    template<class T> static T* add(List<T>& list,const T& value) {
        auto p=static_cast<T*>(reinterpret_cast<void* (__cdecl*)(UINT)>(0x8f4320)(sizeof(T)));
        *p=value;
        if (list.last!=list.limit) *list.last++=p;
        else append(&list,p);
        return p;
    }
    static void __fastcall symbol(const Color* color,void*,Bank* bank,int x,int y,int style,int layer) {
        auto& list=bank->symbols;
        Plot* p=add(list,{x,y,layer,style,*color});
        // Stable within a layer, including multiple marks on one plot.
        Plot** slot=list.last-1;
        while (slot!=list.first && slot[-1]->layer>layer) {
            *slot=slot[-1];
            --slot;
        }
        *slot=p;
    }

    // Reset only the edited slot. The same two terrain setters detach
    // the shared LandscapeMeshes templates when the value changes.
    __declspec(noinline) static void eraseSymbol(Bank* bank,const Plot* p) {
        const int col=p->x/bank->sizeX,row=p->y/bank->sizeY;
        const int index=col>=0 && col<bank->cols && row>=0 && row<bank->rows ? row*bank->cols+col : 0;
        void* patch=bank->patches[index];
        const Color empty={1,1,1,0};
        __asm {
            mov edi,patch
            mov ebx,p
            lea eax,empty
            push eax
            mov ecx,[ebx]
            mov edx,[ebx+4]
            mov eax,[ebx+8]
            mov esi,0x49a960
            call esi
            push -1
            push dword ptr [ebx+4]
            mov ecx,[ebx]
            xor edx,edx
            mov eax,[ebx+8]
            mov esi,0x49a890
            call esi
        }
    }
    static void __fastcall erasePlots(Bank* bank,void*,int layer) {
        auto& list=bank->symbols;
        Plot** out=list.first;
        for (auto i=list.first;i!=list.last;++i) {
            Plot* p=*i;
            if (layer!=-1 && p->layer!=layer) *out++=p;
            else {
                eraseSymbol(bank,p);
                LandscapeCache::Mesh::nativeFree(p);
            }
        }
        list.last=out;
    }

    struct Key {
        int x,y,layer;
        bool operator==(const Key& k) const { return x==k.x && y==k.y && layer==k.layer; }
    };
    struct Hash {
        size_t operator()(const Key& k) const {
            return (UINT(k.layer)*16777619u+UINT(k.y))*16777619u+UINT(k.x);
        }
    };
    // Store indices, never pointers into a previous map. The scene may
    // sort the list between batches. Check a hit against its current slot.
    static std::unordered_map<Key,UINT,Hash> slots;
    static void rebuild(const List<Corner>& list) {
        slots.clear();
        for (UINT i=0;i<list.count();++i) {
            const Corner& c=*list.first[i];
            slots.emplace(Key{c.x,c.y,c.layer},i);
        }
    }
    static int wrap(int v,int size) { return v<0 ? v+size : v%size; }
    static void __fastcall area(Areas* a,const Color* color,int x,int y,int layer) {
        const auto& map=surfaceDevice->ground;
        const UINT axes=surfaceDevice->highlights.wrap;
        auto& list=a->corners;
        if (slots.size()!=list.count()) rebuild(list);
        const int left=axes&1 ? wrap(x,map.w) : x;
        const int right=axes&1 ? wrap(x+1,map.w) : x+1;
        const int bottom=axes&2 ? wrap(y,map.h) : y;
        const int top=axes&2 ? wrap(y+1,map.h) : y+1;
        auto join=[&](int cx,int cy,UINT bit) {
            const Key key{cx,cy,layer};
            auto pos=slots.find(key);
            if (pos!=slots.end()) {
                const Corner& c=*list.first[pos->second];
                if (c.x!=cx || c.y!=cy || c.layer!=layer) {
                    rebuild(list);
                    pos=slots.find(key);
                }
            }
            if (pos==slots.end()) {
                const UINT index=list.count();
                add(list,{cx,cy,*color,bit,layer});
                slots.emplace(key,index);
            } else list.first[pos->second]->mask|=bit;
        };
        // Shared corners keep the first tint in this layer.
        join(left,top,8);
        join(right,top,32);
        join(right,bottom,128);
        join(left,bottom,2);
        a->dirty=true;
    }
    static void __fastcall eraseAreas(Areas* a,void*,int layer) {
        auto& list=a->corners;
        Corner** out=list.first;
        for (auto i=list.first;i!=list.last;++i) {
            if ((*i)->layer==layer) LandscapeCache::Mesh::nativeFree(*i);
            else *out++=*i;
        }
        list.last=out;
        slots.clear();
        a->dirty=true;
    }
    static bool ready() {
        auto d=surfaceDevice;
        const bool active=enabled && d && LandscapeCache::Grid::active && d->ground.active && !d->terrain.disabled &&
            !d->terrain.lost && d->highlights.wrap<=3;
        if (!active && !slots.empty()) slots.clear();
        return active;
    }
    __declspec(naked) static void putPlot() {
        __asm {
            push eax
            call ready
            test al,al
            pop eax
            jz nativePlot
            mov ecx,eax
            jmp symbol
        nativePlot:
            mov edx,0x49b160
            jmp edx
        }
    }
    __declspec(naked) static void clearPlots() {
        __asm {
            push eax
            call ready
            test al,al
            pop eax
            jz nativeErasePlot
            mov ecx,esi
            jmp erasePlots
        nativeErasePlot:
            mov edx,0x49b220
            jmp edx
        }
    }
    __declspec(naked) static void fillArea() {
        __asm {
            push eax
            call ready
            test al,al
            pop eax
            jz nativeArea
            mov ecx,edi
            mov edx,eax
            jmp area
        nativeArea:
            mov edx,0x5f7f30
            jmp edx
        }
    }
    __declspec(naked) static void clearAreas() {
        __asm {
            push eax
            call ready
            test al,al
            pop eax
            jz nativeEraseArea
            mov ecx,ebx
            jmp eraseAreas
        nativeEraseArea:
            mov edx,0x5f7ec0
            jmp edx
        }
    }
    #include "HighlightGeometry.h"
    static bool install() {
        using namespace LandscapeCache;
        static const bool installed=[]() {
            const BYTE* image=reinterpret_cast<const BYTE*>(GetModuleHandleW(nullptr));
            const Site sites[]={
                {0x476da8,0x49a5c0,"\x8b\x4f\x14\x8b\x1c\xb1","\x83\xc6\x01\x3b\x77\x18\x7c",UINT(allSymbols)},
                {0x4776c6,0x49a5c0,"\x8b\x4d\x14\x8b\x1c\xb1","\x83\xc6\x01\x3b\x75\x18\x7c",UINT(allSymbols)},
                {0x49b146,0x49a690,"\x14\x8b\x3c\xb0\x51\x52","\x83\xc6\x01\x3b\x73\x18\x7c",UINT(someSymbols)},
                {0x5f7288,0x479120,"\x24\x18\x89\x4c\x24\x20","\x8b\x08\x8b\x50\x04\x89\x4c",UINT(areaMesh)},
                {0x5f77ce,0x900410,"\x8c\x24\xd4\x00\x00\x00","\x8b\x4e\x78\x8b\x91\xb4\x00",UINT(areaBounds)},
                {0x4d787b,0x49b160,"\x52\x50\x8b\x44\x24\x20","\xc2\x14\x00\xcc\xcc\xcc\xcc",UINT(putPlot)},
                {0x4e5d99,0x49b160,"\x8b\x44\x24\x18\x51\x52","\xc2\x10\x00\xcc\xcc\xcc\xcc",UINT(putPlot)},
                {0x4e5e3c,0x49b160,"\x08\x51\x8d\x44\x24\x18","\x5e\x83\xc4\x10\xc2\x18\x00",UINT(putPlot)},
                {0x4d78a8,0x49b220,"\x04\x56\x8b\x70\x08\x51","\x5e\xc2\x04\x00\xcc\xcc\xcc",UINT(clearPlots)},
                {0x4e5e69,0x49b220,"\x04\x56\x8b\x70\x08\x51","\x5e\xc2\x04\x00\xcc\xcc\xcc",UINT(clearPlots)},
                {0x49ae30,0x49b220,"\x24\x20\x01\x00\x00\x00","\x33\xed\x33\xdb\xff\x15\x5c",UINT(clearPlots)},
                {0x4d78e0,0x5f7f30,"\x52\x50\x8b\x44\x24\x1c","\x5f\xc2\x10\x00\xcc\xcc\xcc",UINT(fillArea)},
                {0x4e5ea1,0x5f7f30,"\x8b\x44\x24\x14\x51\x52","\x5f\xc2\x10\x00\xcc\xcc\xcc",UINT(fillArea)},
                {0x4e5f2a,0x5f7f30,"\x52\x50\x8d\x44\x24\x14","\x5f\x5e\x83\xc4\x10\xc2\x14",UINT(fillArea)},
                {0x5076c9,0x5f7f30,"\x19\xbc\x00\x50\x8b\xc3","\x5f\x5e\x5d\x5b\xc2\x04\x00",UINT(fillArea)},
                {0x5f8126,0x5f7f30,"\x8b\xc7\x8b\x7c\x24\x34","\x8b\x7c\x24\x1c\x8b\x44\x24",UINT(fillArea)},
                {0x4d7902,0x5f7ec0,"\x0a\x8b\x4c\x24\x08\x51","\x5b\xc2\x04\x00\xcc\xcc\xcc",UINT(clearAreas)},
                {0x4e5f55,0x5f7ec0,"\x24\x04\x53\x51\x8b\xd8","\x5b\xc2\x04\x00\xcc\xcc\x56",UINT(clearAreas)},
                {0x50767e,0x5f7ec0,"\x00\x8b\x58\x64\x6a\x05","\x8b\x44\x24\x14\x8b\xb5\xcc",UINT(clearAreas)},
                {0x5f7f7d,0x5f7ec0,"\x1c\x55\x56\x57\x6a\x02","\xff\x15\x5c\x19\xbc\x00\x8b",UINT(clearAreas)},
            };
            constexpr UINT pages[]={0x476000,0x477000,0x49a000,0x49b000,0x4d7000,0x4e5000,0x507000,0x5f7000,0x5f8000};
            return UINT(image)==0x400000 &&
                matchesCode(image,0x49a5c0,"\x8b\x43\x0c\x83\xec\x1c\x85\xc0\x74\x07\x05\x88\x00\x00\x00\xeb\x06\x8b\x43\x70\x83\xc0\x24") &&
                matchesCode(image,0x49a5ea,"\x8b\x81\xb4\x00\x00\x00\x8b\x48\x20\x0f\xb7\x40\x0c") &&
                matchesCode(image,0x49a670,"\x8b\x53\x74\x8b\x82\xb4\x00\x00\x00\x80\x48\x32\x01\x83\xc4\x1c\xc3") &&
                matchesCode(image,0x49a690,"\x8b\x47\x0c\x83\xec\x24\x85\xc0\x74\x07\x05\x88\x00\x00\x00\xeb\x06\x8b\x47\x70\x83\xc0\x24") &&
                matchesCode(image,0x49a6b3,"\x8b\x4f\x74\x89\x54\x24\x10\x8b\x91\xb4\x00\x00\x00\x8b\x4c\x24\x28\x89\x44\x24\x14\x8b\x42\x20") &&
                matchesCode(image,0x49a7a8,"\x8b\x77\x78\x55\x51\x8b\xcf\xe8\xbc\x02\x00\x00") &&
                matchesCode(image,0x49a870,"\x8b\x47\x74\x8b\x80\xb4\x00\x00\x00\x80\x48\x32\x01\x5e\x5b\x83\xc4\x24\xc2\x10\x00") &&
                matchesCode(image,0x49aac8,"\x0f\xaf\x44\x24\x14\x2b\xc6\x03\xc3\x0f\xaf\x81\x88\x00\x00\x00\x2b\xc7\x5f\x5e\x03\xc5\x5d\xc2\x08\x00") &&
                matchesCode(image,0x5f7080,"\x81\xec\x6c\x01\x00\x00\x53\x55\x56\x8b\xb4\x24\x7c\x01\x00\x00\x8b\x46\x78\x8b\x88\xb4\x00\x00\x00\x0f\xb7\x51\x40\x57") &&
                matchesCode(image,0x5f7251,"\x8b\x56\x78\x8d\x0c\x00\x8b\x82\xb4\x00\x00\x00\x8b\x78\x20\x8b\x58\x2c") &&
                matchesCode(image,0x5f75e7,"\x8b\xb4\x24\x80\x01\x00\x00\xdb\x46\x7c\x8b\x7c\x24\x20") &&
                matchesCode(image,0x5f760a,"\xdb\x86\x80\x00\x00\x00") &&
                matchesCode(image,0x5f7781,"\x8b\x48\x04\x85\xc9\x75\x04\x33\xc0\xeb\x08\x8b\x40\x08\x2b\xc1\xc1\xf8\x02\x8b\x4e\x78\x89\x86\x84\x00\x00\x00") &&
                matchesCode(image,0x5f7819,"\x5f\x5e\x5d\x5b\x81\xc4\x6c\x01\x00\x00\xc2\x08\x00") &&
                matchesCode(image,0x49a60f,"\x90\xd9\x44\x24\x0c\x8b\x15\x3c\x73\xc8\x00\xd8\x46\xf8\x8b\x82\x8c\x00\x00\x00\x8b\x48\x2c\x8b\x40\x04") &&
                matchesCode(image,0x49a64c,"\xe8\x2f\xd7\x01\x00") &&
                matchesCode(image,0x49a80c,"\xe8\x6f\xd5\x01\x00") &&
                matchesCode(image,0x4b7d80,"\x83\xec\x0c\x55\x8b\x28\x85\xed\x74\x67") &&
                matchesCode(image,0x5f709e,"\x8b\xbc\x24\x84\x01\x00\x00\x8b\x4f\x04\x33\xed\xd1\xea") &&
                matchesCode(image,0x5f725d,"\x8b\x78\x20\x8b\x58\x2c\x8b\x15\x3c\x73\xc8\x00\x8b\x92\x8c\x00\x00\x00\x89\x8c\x24\xa0\x00\x00\x00") &&
                matchesCode(image,0x5f7276,"\x8b\x48\x28\x8d\x84\x24\x6c\x01\x00\x00\x89\x7c\x24\x18\x89\x4c\x24\x20") &&
                matchesCode(image,0x5f76ff,"\x8b\x84\x24\x84\x01\x00\x00\x8b\x48\x04\x85\xc9\x75\x04\x33\xd2\xeb\x08") &&
                matchesCode(image,0x5f77b0,"\x8b\x4e\x78\x8b\x81\xb4\x00\x00\x00\x8b\x54\x24\x18\x80\x48\x32\x2d\x8b\x44\x24\x50\x52\x50\x8d\x8c\x24\xd4\x00\x00\x00") &&
                matchesCode(image,0x479120,"\x51\x8b\x4a\x04\xdb\x41\x50\x56\x8b\x71\x50") &&
                matchesCode(image,0x900410,"\x83\xec\x24\x53\x8b\x5c\x24\x2c\x85\xdb\x7f\x2a") &&
                matchesCode(image,0x9008ed,"\xc2\x08\x00") &&
                matchesCode(image,0x5f72ce,"\xa1\x3c\x73\xc8\x00\x8b\x88\x8c\x00\x00\x00\x8b\x51\x2c\x89\x54\x24\x44") &&
                matchesCode(image,0x5f72ee,"\x89\x6c\x24\x1c\x83\xc7\x18\xd9\x5c\x24\x54") &&
                matchesCode(image,0x5f75ca,"\x8b\x51\x18\x33\xc0\xb9\x03\x00\x00\x00\x03\xc0\x85\x94\x8c\xdc\x00\x00\x00") &&
                matchesCode(image,0x5f7544,"\xe8\x37\x08\xec\xff\xd9\x44\x24\x40") &&
                matchesCode(image,0x49b160,"\x55\x8b\x6c\x24\x08\x56\x57\x6a\x20\x8b\xf0\xe8\xb0\x91\x45\x00") &&
                matchesCode(image,0x49b17f,"\x89\x08\x8b\x4c\x24\x20\x89\x50\x04\x8b\x54\x24\x1c\x89\x48\x08\x89\x50\x0c") &&
                matchesCode(image,0x49b1b1,"\x53\x8d\x5d\x34\x8d\x74\x24\x14\x8b\xc3\x89\x7c\x24\x14\xe8\x7c\x34\xfd\xff") &&
                matchesCode(image,0x49b220,"\x83\xec\x24\x8b\x46\x38\x3b\x46\x3c") &&
                matchesCode(image,0x49b266,"\x99\xf7\x7e\x28\x89\x4c\x24\x1c\x8b\xf8") &&
                matchesCode(image,0x49b278,"\xf7\x7e\x24\x85\xff") &&
                matchesCode(image,0x49b283,"\x8b\x56\x30\x83\xea\x01\x3b\xfa\x0f\x9e\xc2\x84\xd2\x74\x1e\x85\xc0\x7c\x1a\x8b\x56\x2c") &&
                matchesCode(image,0x49b2b2,"\x8b\x46\x14\x8b\x3c\x90\x8b\x5d\x08") &&
                matchesCode(image,0x49b2e8,"\xe8\x73\xf6\xff\xff\x8b\x44\x24\x1c\x8b\x4c\x24\x18\x6a\xff\x50\x33\xd2\x8b\xc3\xe8\x8f\xf5\xff\xff\x55\xe8\xaf\x93\x45\x00") &&
                matchesCode(image,0x5f7f30,"\x53\x55\x8b\x6c\x24\x14\x56\x8b\xd8\x33\xf6\xeb\x03") &&
                matchesCode(image,0x5f7f4d,"\xe8\x0e\x02\x00\x00\x83\xc6\x01\x83\xfe\x04\x7c\xe6\x5e\x5d\xc6\x47\x14\x01\x5b") &&
                matchesCode(image,0x5f7ec0,"\x51\x8b\x43\x08\x55\x8b\x6c\x24\x0c\x56\x8b\x73\x0c") &&
                matchesCode(image,0x5f7f25,"\xc6\x43\x14\x01\x5d\x59\xc2\x04\x00") &&
                matchesCode(image,0x5f8160,"\x83\xec\x30\x33\xc9\xb8\x01\x00\x00\x00") &&
                matchesCode(image,0x5f816a,"\x89\x44\x24\x14\x89\x44\x24\x18\x89\x44\x24\x1c\x89\x44\x24\x20\x8b\x44\x24\x3c\x89\x4c\x24\x10\x89\x4c\x24\x24\x89\x4c\x24\x28\x89\x4c\x24\x2c") &&
                matchesCode(image,0x5f818e,"\x8b\x4c\xf4\x14\x03\x4c\x24\x38\x50\x8b\x44\xf4\x14\x03\x44\x24\x38\x51\x52") &&
                matchesCode(image,0x5f81a1,"\xc7\x44\x24\x0c\x08\x00\x00\x00\xc7\x44\x24\x10\x20\x00\x00\x00\xc7\x44\x24\x14\x80\x00\x00\x00\xc7\x44\x24\x18\x02\x00\x00\x00\xe8\x1a\x00\x00\x00\x8b\x0c\xb4\x09\x48\x18\x83\xc4\x30") &&
                matchesCode(image,0x5f81e0,"\x55\x8b\x6c\x24\x0c\x56\x57\x8b\xf8") &&
                matchesCode(image,0x5f828f,"\x3b\x38\x75\x12\x3b\x68\x04\x75\x0d\x8b\x6c\x24\x18\x3b\x68\x1c\x74") &&
                matchesCode(image,0x5f82ca,"\x89\x38\x89\x68\x04\x8b\x3b\x8d\x50\x08\x89\x3a") &&
                matchesCode(image,0x5f82e8,"\x8b\x54\x24\x18\x89\x48\x18\x89\x50\x1c\x8b\xf8") &&
                matchesCode(image,0x5f83c4,"\x8b\x47\x0c\x8b\x4f\x08\x8b\xd0\x2b\xd1") &&
                matchesCode(image,0x5f83e6,"\x8d\x47\x04\x50\x51\xe8\x90\xec\xff\xff") &&
                matchesCode(image,0x5f7317,"\x39\x4c\x24\x1c\x0f\x8d\xde\x03\x00\x00") &&
                matchesCode(image,0x46e640,"\x51\x57\x8b\xf8\x8b\x57\x04\x85\xd2\x75\x04") &&
                matchesCode(image,0x46e667,"\x8b\x47\x08\x8b\x0e\x89\x08\x83\xc0\x04\x89\x47\x08\x5f\x59\xc3\x8b\x47\x08\x53\x56\x50\x8d\x5c\x24\x10\xe8\x9a\x34\x24\x00\x5b\x5f\x59") &&
                matchesCode(image,0x6b1b20,"\x8b\x47\x04\x85\xc0\x8b\x4c\x24\x04\x56") &&
                matchesCode(image,0x49a960,"\x53\x55\x8b\x6c\x24\x0c\x56\x50\x51\x8b\xda\x8b\xcf\xe8\xfe\x00\x00\x00") &&
                matchesCode(image,0x49a890,"\x83\xec\x08\x53\x8b\x5c\x24\x10\x55\x8b\x6c\x24\x18\x56\x50\x51\x8b\xcf\x8b\xf2\xe8\xc7\x01\x00\x00") &&
                matchesCode(image,0x49aa70,"\x8b\x44\x24\x08\x85\xc0\x55\x8b\x6c\x24\x08\x56\x57\x7c\x63") &&
                matchesCode(image,0x49a95c,"\xc2\x08\x00") &&
                matchesCode(image,0x49a9ff,"\xc2\x04\x00") &&
                matchesCode(image,0x8f4320,"\x56\x8b\x74\x24\x08\xeb\x11\x56\xe8\x15\x0c\x00\x00") &&
                matchesCode(image,0x8f4338,"\x56\xe8\x50\x04\x00\x00\x85\xc0\x59\x74\xe4\x5e\xc3") &&
                matchesCode(image,0x8f478e,"\xff\x25\xd8\xc4\xa9\x00") &&
                matchesCode(image,0x8f46b6,"\xff\x25\x08\xc4\xa9\x00") &&
                imageRange(image,reinterpret_cast<const void*>(0xa9c408),4,dataRead) &&
                imageRange(image,reinterpret_cast<const void*>(0xa9c4d8),4,dataRead) &&
                redirectSites(image,sites,pages);
        }();
        return installed;
    }
}
