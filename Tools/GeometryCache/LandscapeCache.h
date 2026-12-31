#pragma once

// These three BtS arrays are also read outside of Draw (picking, fog updates,
// river carving). Let Windows fault file pages in at their original addresses.
// The terrain ring decides which pages to keep when trimming the working set.
namespace LandscapeCache {
    enum Layer { Heights, Corners, Fog, Layers };
    constexpr UINT pageBytes=4096; // x86
    static SRWLOCK lock=SRWLOCK_INIT;
    static bool installed=false;
    static float plotSize;
    static UINT width,height;

    // The engine indexes the three native arrays directly, including during
    // loads and picking. Place each in a fitting hole without splitting a
    // larger one. A concurrent allocation may win the race, so retry with
    // the normal OS allocator if the preferred address is unavailable.
    static BYTE* mapSurface(HANDLE section,UINT size) {
        ULONG_PTR address=0,best=0;
        UINT64 waste=UINT64(-1);
        const UINT granularity=65536; // Win32 file view alignment
        MEMORY_BASIC_INFORMATION m;
        while (VirtualQuery(reinterpret_cast<void*>(address),&m,sizeof(m))) {
            const UINT64 end=UINT64(ULONG_PTR(m.BaseAddress))+m.RegionSize;
            if (m.State==MEM_FREE) {
                const UINT64 first=(UINT64(address)+granularity-1)&~UINT64(granularity-1);
                if (first && end>=first+size && end-first-size<waste) {
                    best=ULONG_PTR(first);
                    waste=end-first-size;
                    if (waste<granularity) break;
                }
            }
            if (end<=address || end>MAXDWORD) break;
            address=ULONG_PTR(end);
        }
        if (best) {
            void* view=MapViewOfFileEx(section,FILE_MAP_WRITE,0,0,size,reinterpret_cast<void*>(best));
            if (view) return static_cast<BYTE*>(view);
        }
        return static_cast<BYTE*>(MapViewOfFile(section,FILE_MAP_WRITE,0,0,size));
    }

    struct Surface {
        BYTE* data=nullptr;
        BYTE* keep=nullptr;
        UINT bytes=0,pages=0;

        bool open(UINT size) {
            if (data || !size) return false;
            HANDLE file=TerrainStore::temporary(this);
            if (file==INVALID_HANDLE_VALUE) return false;
            HANDLE section=CreateFileMappingW(file,nullptr,PAGE_READWRITE,0,size,nullptr);
            CloseHandle(file);
            if (!section) return false;
            BYTE* view=mapSurface(section,size);
            CloseHandle(section);
            if (!view) return false;
            UINT count=1+(size-1)/pageBytes;
            keep=new(std::nothrow) BYTE[count]();
            if (!keep) { UnmapViewOfFile(view); return false; }
            data=view;
            bytes=size;
            pages=count;
            return true;
        }
        void close() {
            UnmapViewOfFile(data);
            delete[] keep;
            *this=Surface();
        }
        void retain(UINT stride,UINT x,UINT y,UINT length,UINT rows) {
            if (!data || UINT64(y+rows-1)*stride+x+length>bytes) return;
            UINT offset=y*stride+x;
            for (UINT i=0;i<rows;++i,offset+=stride) {
                UINT first=offset/pageBytes,last=(offset+length-1)/pageBytes;
                memset(keep+first,1,last-first+1);
            }
        }
        void trim() {
            // We never lock these pages. VirtualUnlock on unlocked pages
            // removes them from the working set and reports ERROR_NOT_LOCKED.
            // The section remains writable even if the trim has no effect.
            for (UINT i=0;i<pages;) {
                if (keep[i]) { ++i; continue; }
                UINT start=i;
                do { ++i; } while (i<pages && !keep[i]);
                VirtualUnlock(data+start*pageBytes,(i-start)*pageBytes);
            }
        }
    };
    static Surface surfaces[Layers];

    static constexpr UINT nativeNew=0x8f4345,nativeDelete=0x8f46b0;
#include "LandscapeMeshes.h"
    namespace Grid {
        // Ownership survives a failed GPU build. Only active grids can draw.
        static bool exclusive=false;
        static bool active=false;
        static BYTE* scene=nullptr;
        static void clear() {
            scene=nullptr;
            active=false;
        }
    }

    // Scene + 4 owns the height field, which must survive for picking.
    // The optional patch and render-object slots start null. Do not
    // populate or register them in the spatial index in AMR scenes.
    static bool __fastcall skipPatches(const void* land) {
        if (!Grid::scene || *reinterpret_cast<void**>(Grid::scene+4)!=land) return false;
        *reinterpret_cast<BYTE*>(0xc87560)=0;
        return true;
    }

    __declspec(naked) static void updateScene() {
        __asm {
            mov ecx,esi
            call skipPatches
            test al,al
            jnz done
            mov eax,0x4b8320
            jmp eax
        done:
            ret
        }
    }

    // Mixed mode draws alongside BtS. For a renderer-owned world the
    // dispatcher already drew all copies, so skip secondary queues.
    static bool __fastcall drawCamera(BYTE* manager,const BYTE* camera);
    __declspec(naked) static void renderCamera() {
        __asm {
            push eax
            mov ecx,eax
            mov edx,[esp+8]
            call drawCamera
            test al,al
            pop eax
            jnz handled
            mov edx,0x45d530
            jmp edx
        handled:
            // Skip the native world-object queue, including on a missed draw.
            ret 16
        }
    }

    // One local 9x9 grid per splat, up to 16 per buffer. The shader's
    // translation is available at draw time, not necessarily at stream bind.
    struct Footprint {
        float left,right,bottom,top;
        BYTE cell[16]={};
        bool known=false;
        void measure(const BYTE* data,UINT bytes) {
            known=false;
            left=bottom=1.e7f;
            right=top=-1.e7f;
            for (UINT offset=0;offset<bytes;offset+=gridBytes) {
                // The splat centre selects one of the sixteen corner grids
                // in this 4x4 patch. Only the cell number survives the lock.
                float center[2];
                memcpy(center,data+offset+40*7*sizeof(float),sizeof(center));
                BYTE& id=cell[offset/gridBytes];
                id=255;
                if (plotSize>0 && center[0]>=0 && center[0]<4*plotSize
                    && center[1]<=0 && center[1]>-4*plotSize)
                    id=BYTE(UINT(center[0]/plotSize)+4*UINT(-center[1]/plotSize));
                for (UINT corner : {0u,8u,72u,80u}) {
                    float xy[2];
                    memcpy(xy,data+offset+corner*7*sizeof(float),sizeof(xy));
                    if (!(fabsf(xy[0])<1.e6f && fabsf(xy[1])<1.e6f)) {
                        left=right=0;
                        return;
                    }
                    left=(std::min)(left,xy[0]); right=(std::max)(right,xy[0]);
                    bottom=(std::min)(bottom,xy[1]); top=(std::max)(top,xy[1]);
                }
            }
        }
        bool pending() const { return !known && left<right && bottom<top; }
        void locate(IDirect3DDevice9* device) {
            float m[12];
            if (SUCCEEDED(device->GetVertexShaderConstantF(4,m,3))) translate(m);
        }
        void translate(const float* m) {
            if (!pending() || m[0]!=1 || m[5]!=1 || m[10]!=1 || m[1]!=0 || m[4]!=0 ||
                !(fabsf(m[3])<1.e6f && fabsf(m[7])<1.e6f)) {
                left=right=0;
                return;
            }
            left+=m[3]; right+=m[3]; bottom+=m[7]; top+=m[7];
            known=true;
        }
        void retain() const {
            if (!known) return;
            const int x=int(floorf(left/plotSize+width*.5f));
            const int y=int(floorf(height*.5f-top/plotSize));
            const int w=int(ceilf(right/plotSize+width*.5f))-x;
            const int h=int(ceilf(height*.5f-bottom/plotSize))-y;
            if (w<=0 || h<=0 || w>8 || h>8) return;
            // Wrapped copies of a patch can be drawn one world away.
            const UINT u=(x%int(width)+int(width))%int(width);
            const UINT v=(y%int(height)+int(height))%int(height);
            for (UINT j=0;j<UINT(h);) {
                UINT row=(v+j)%height,ny=(std::min)(height-row,UINT(h)-j);
                for (UINT i=0;i<UINT(w);) {
                    UINT col=(u+i)%width,nx=(std::min)(width-col,UINT(w)-i);
                    // Corner records are 48 bytes. Height patches overlap
                    // at a sample. Fog has 4x4 records of 16 bytes per plot.
                    surfaces[Corners].retain((width+1)*48,col*48,row,48*(nx+1),ny+1);
                    surfaces[Heights].retain((width+1)*16+1,col*16,row*16,(nx+1)*16+1,(ny+1)*16+1);
                    surfaces[Fog].retain(width*4*16,col*4*16,row*4,nx*4*16,ny*4);
                    Mesh::retain(col,row,nx,ny);
                    i+=nx;
                }
                j+=ny;
            }
        }
    };

    // A surface backed by a native allocation must always use native delete[].
    static void* __cdecl allocate(Layer layer,UINT size) {
        AcquireSRWLockExclusive(&lock);
        Surface& s=surfaces[layer];
        void* view=nullptr;
        // The renderer also consumes the original height and corner arrays
        // when paging is off. Keep their native allocation and lifetime.
        if (enabled && !paging && layer!=Fog && !s.data) {
            view=reinterpret_cast<void* (__cdecl*)(UINT)>(nativeNew)(size);
            s.data=static_cast<BYTE*>(view);
            s.bytes=size;
        } else if (paging && s.open(size)) view=s.data;
        if (view) {
            if (layer==Heights) {
                // BtS publishes both corner counts immediately before grid init.
                const UINT cols=*reinterpret_cast<UINT*>(0xbe25cc);
                const UINT rows=*reinterpret_cast<UINT*>(0xbe25c8);
                if (cols>1 && rows>1 && cols<=65536 && rows<=65536 &&
                    UINT64(cols*16+1)*(rows*16+1)==size) {
                    width=cols-1;
                    height=rows-1;
                }
            }
        }
        ReleaseSRWLockExclusive(&lock);
        return view ? view : reinterpret_cast<void* (__cdecl*)(UINT)>(nativeNew)(size);
    }
    static void* __cdecl heightGrid(UINT size) { return allocate(Heights,size); }
    static void* __cdecl materials(UINT size) { return allocate(Corners,size); }
    static void* __cdecl visibility(UINT size) { return allocate(Fog,size); }
    static void __cdecl release(void* ptr) {
        if (!ptr) return;
        AcquireSRWLockExclusive(&lock);
        for (Surface& s:surfaces) {
            if (ptr!=s.data) continue;
            const bool terrain=&s==&surfaces[Heights];
            if (terrain) width=height=0;
            const bool native=!s.keep;
            if (native) s=Surface();
            else s.close();
            ReleaseSRWLockExclusive(&lock);
            if (terrain) Grid::clear();
            if (native) reinterpret_cast<void (__cdecl*)(void*)>(nativeDelete)(ptr);
            return;
        }
        ReleaseSRWLockExclusive(&lock);
        reinterpret_cast<void (__cdecl*)(void*)>(nativeDelete)(ptr);
    }

    // Match the live executable layout, as in FpkRamStore. Check every range
    // before reading instructions or redirecting any call.
    constexpr DWORD codeAccess=PAGE_EXECUTE_READ|PAGE_EXECUTE_READWRITE|PAGE_EXECUTE_WRITECOPY;
    constexpr DWORD dataWrite=PAGE_READWRITE|PAGE_WRITECOPY;
    constexpr DWORD dataRead=PAGE_READONLY|dataWrite;
    static bool imageRange(const BYTE* image,const void* address,SIZE_T length,DWORD access) {
        MEMORY_BASIC_INFORMATION region;
        if (!VirtualQuery(address,&region,sizeof(region)) || region.AllocationBase!=image ||
            region.Type!=MEM_IMAGE || region.State!=MEM_COMMIT ||
            (region.Protect&PAGE_GUARD) || !(region.Protect&access)) return false;
        const SIZE_T offset=UINT(address)-UINT(region.BaseAddress);
        return length<=region.RegionSize-offset;
    }

    template<size_t N>
    static bool matchesCode(const BYTE* image,UINT address,const char (&code)[N]) {
        const void* p=reinterpret_cast<const void*>(address);
        return imageRange(image,p,N-1,codeAccess) && !memcmp(p,code,N-1);
    }

    struct Site {
        UINT address,target;
        const char* before;
        const char* after;
        UINT replacement;
        void redirect(UINT destination) const {
            const DWORD offset=destination-address-5;
            memcpy(reinterpret_cast<BYTE*>(address)+1,&offset,sizeof(offset));
        }
        bool matches(const BYTE* image) const {
            const BYTE* p=reinterpret_cast<const BYTE*>(address);
            if (!imageRange(image,p-6,6+5+7,codeAccess) ||
                !imageRange(image,reinterpret_cast<const void*>(target),1,codeAccess)) return false;
            DWORD offset;
            memcpy(&offset,p+1,sizeof(offset));
            return p[0]==0xe8 && address+5+offset==target &&
                !memcmp(p-6,before,6) && !memcmp(p+5,after,7);
        }
    };
    // The four native material requests share one builder. Only replace
    // them when a matching mod DLL has registered its terrain provider.
    static constexpr UINT composeTerrain=0x479210;
    static bool prepareGround(BYTE* scene);
    static void __stdcall buildTerrain(BYTE* scene) {
        Grid::active=enabled && prepareGround(scene);
        Grid::scene=Grid::active || Grid::exclusive ? scene : nullptr;
        if (Grid::active) return;
        if (Grid::exclusive) {
            OutputDebugStringA("C2C: FastGPU terrain unavailable, skipping map geometry.\n");
            return;
        }
        reinterpret_cast<void (__stdcall*)(BYTE*)>(composeTerrain)(scene);
    }
    // This tile-art query is private to the native crest builder. Never
    // change isWater for terrain, resources, the simulation or picking.
    static bool coastReady();
    static int __stdcall coastMask(int x,int y) {
        if (Grid::exclusive || coastReady()) return 0;
        return reinterpret_cast<int (__stdcall*)(int,int)>(0x477ec0)(x,y);
    }
    static bool waterReleaseCompatible(const BYTE* image) {
        return matchesCode(image,0x477127,
                "\x8b\x73\x10\x57\x33\xff\x3b\xf7\x74\x12\x56\xe8\x89\x5e\x05\x00\x56\xe8\x79\xd5\x47\x00\x83\xc4\x04\x89\x7b\x10") &&
            matchesCode(image,0x4ccfc0,"\x64\xa1\x00\x00\x00\x00\x6a\xff") &&
            matchesCode(image,0x8f46b6,"\xff\x25\x08\xc4\xa9\x00") &&
            imageRange(image,reinterpret_cast<const void*>(0xa9c408),sizeof(void*),dataRead);
    }
    static bool waterEnabled() {
        // Check the release sequence and the live RENDER_WATER lookup before
        // using either. Leave the rest of AMR available on a mismatch.
        const BYTE* image=reinterpret_cast<const BYTE*>(GetModuleHandleW(nullptr));
        if (!imageRange(image,reinterpret_cast<const void*>(0xbc195c),sizeof(void*),dataRead) ||
            !imageRange(image,reinterpret_cast<const void*>(0xbc1aac),sizeof(void*),dataRead) ||
            !waterReleaseCompatible(image) ||
            !matchesCode(image,0x4cd077,
                "\x68\x7c\xce\xc9\x00\xff\x15\x5c\x19\xbc\x00\x8b\xc8\xff\x15\xac\x1a\xbc\x00")) return false;
        using Globals=void* (__cdecl*)();
        using Define=int (__thiscall*)(void*,const char*);
        auto globals=*reinterpret_cast<Globals*>(0xbc195c);
        auto define=*reinterpret_cast<Define*>(0xbc1aac);
        return define(globals(),"RENDER_WATER")!=0;
    }

    // The scene owns an optional water node at +0x10. Both the animation
    // tick and the shader parameter provider already accept an empty slot.
    // On a rebuild dispose of an existing node exactly as the scene does.
    static bool __fastcall replaceWater(BYTE* scene) {
        if (!(Grid::exclusive && scene==Grid::scene) && !coastReady()) return false;
        void*& node=*reinterpret_cast<void**>(scene+0x10);
        if (node) {
            reinterpret_cast<void (__stdcall*)(void*)>(0x4ccfc0)(node);
            reinterpret_cast<void (__cdecl*)(void*)>(0x8f46b6)(node);
            node=nullptr;
        }
        return true;
    }
    // Both scene initialization and full terrain rebuild pass the scene
    // in EBX. Forward that same register on the original renderer path.
    __declspec(naked) static void buildWater() {
        __asm {
            mov ecx,ebx
            call replaceWater
            test al,al
            jnz done
            mov eax,0x477110
            jmp eax
        done:
            ret
        }
    }
    static const Site cameraSites[]={
        {0x45d15a,0x45d530,"\x46\x50\x50\x51\x8b\xc6","\x83\xc7\x01\xe9\xa9\xfe\xff",UINT(renderCamera)},
        {0x4692a3,0x45d530,"\x24\xa0\x00\x00\x00\x52","\xa1\x3c\x8a\xbe\x00\x8b\x0d",UINT(renderCamera)},
        {0x46a072,0x45d530,"\x50\xa1\x3c\x73\xc8\x00","\xc6\x84\x24\x3c\x02\x00\x00",UINT(renderCamera)},
        {0x48c1f5,0x45d530,"\x24\x8c\x00\x00\x00\x51","\x8b\x44\x24\x4c\x8b\x6c\x24",UINT(renderCamera)},
        {0x48c59c,0x45d530,"\x95\x80\xfe\xff\xff\x52","\x8b\x45\xe8\x8b\x4d\xe4\x8b",UINT(renderCamera)},
        {0x4d3f9c,0x45d530,"\x8d\x4c\x24\x20\x51\x56","\x8b\x44\x24\x20\x8b\x5c\x24",UINT(renderCamera)},
    };
    static const Site groundSites[]={
        {0x476f1d,0x477110,"\x75\x31\x00\x00\x8b\xdf","\xe8\x69\x02\x00\x00\xff\x15",UINT(buildWater)},
        {0x4776aa,0x477110,"\xe8\x29\x00\x00\x8b\xdd","\x8b\x6d\x08\x33\xf6\x39\x75",UINT(buildWater)},
        {0x4be239,0x477ec0,"\xb9\xfa\xff\xff\x55\x53","\xf7\xd0\x83\xe0\x0f\x74\x39",UINT(coastMask)},
        {0x468798,0x4b8320,"\x00\x00\x00\x8b\x77\x04","\x8b\x77\x1c\x6a\x01\x6a\x00",UINT(updateScene)},
        {0x468cc3,0x4b8320,"\x00\x00\x00\x8b\x77\x04","\x8b\x77\x1c\x6a\x02\x6a\x00",UINT(updateScene)},
        {0x4776e5,0x4b8320,"\xcc\x53\x56\x8b\x77\x04","\x8b\x44\x24\x10\x8b\x5c\x24",UINT(updateScene)},
        {0x4d3eed,0x4b8320,"\x00\x00\x00\x8b\x73\x04","\x8b\x73\x1c\x6a\x01\x55\xe8",UINT(updateScene)},
        {0x4d4016,0x4b8320,"\x00\x00\x00\x8b\x77\x04","\x8b\x77\x1c\x6a\x02\x55\xe8",UINT(updateScene)},
        {0x476cd4,composeTerrain,"\x8b\xe8\x53\x83\xc5\x01","\xe8\xb2\xef\x04\x00\x8b\x80",UINT(buildTerrain)},
        {0x4772e1,composeTerrain,"\x10\x56\x57\x74\x06\x55","\xff\x15\x5c\x19\xbc\x00\x8b",UINT(buildTerrain)},
        {0x4774aa,composeTerrain,"\x24\x18\x00\x74\x06\x50","\x53\x55\x56\x8b\x74\x24\x18",UINT(buildTerrain)},
        {0x4775e7,composeTerrain,"\x00\x00\x53\x56\x57\x55","\xff\x15\x5c\x19\xbc\x00\x8b",UINT(buildTerrain)},
    };

    // Install every release path before changing any allocation.
    static const Site sites[]={
        // Shared NiTriShapeData arrays, position pool, overlay writes and construction.
        {0x907304,Mesh::destroy,"\xeb\x27\x8b\x46\x20\x50","\x8b\x4e\x24\x51\xe8\xa4\xd3",UINT(Mesh::releasePosition)},
        {0x90730d,Mesh::destroy,"\xfe\xff\x8b\x4e\x24\x51","\x8b\x56\x28\x52\xe8\x9b\xd3",UINT(Mesh::releaseArray)},
        {0x907316,Mesh::destroy,"\xfe\xff\x8b\x56\x28\x52","\x8b\x46\x2c\x50\xe8\x92\xd3",UINT(Mesh::releaseArray)},
        {0x90731f,Mesh::destroy,"\xfe\xff\x8b\x46\x2c\x50","\x83\xc4\x10\x8b\x7e\x38\x85",UINT(Mesh::releaseArray)},
        {0x91607e,Mesh::destroy,"\xc7\x06\xd8\xda\xac\x00","\x8b\x7e\x54\x83\xc4\x04\x85",UINT(Mesh::releaseArray)},
        {0x49a8eb,0x9061c0,"\xb4\x00\x00\x00\x6a\x00","\x8b\xd0\x8b\x47\x78\x8b\xc8",UINT(Mesh::writableUV)},
        {0x49a983,0x931d50,"\x8d\x34\xd0\x55\x8b\xce","\x84\xc0\x75\x70\x8b\xcd\x8b",UINT(Mesh::colorCall)},
        {0x49b0b6,Mesh::build,"\x8b\x0c\x81\x52\x55\x53","\x8b\x44\x24\x0c\x8b\x7c\x24",UINT(Mesh::createCall)},
        {0x460c99,nativeDelete,"\xc0\x5e\x5b\x74\x0f\x50","\x83\xc4\x04\xc7\x07\x00\x00",UINT(release)},
        {0x47700b,nativeDelete,"\xff\x3b\xc7\x74\x0c\x50","\x83\xc4\x04\x89\x7e\x40\x8b",UINT(release)},
        {0x47701e,nativeDelete,"\x40\x3b\xc7\x74\x0c\x50","\x83\xc4\x04\x89\x7e\x40\x53",UINT(release)},
        {0x477218,nativeDelete,"\x40\x85\xc0\x74\x10\x50","\x83\xc4\x04\xc7\x43\x40\x00",UINT(release)},
        {0x4b7aaf,nativeDelete,"\xed\x3b\xc5\x74\x0c\x50","\x83\xc4\x04\x89\x6e\x58\x8b",UINT(release)},
        {0x460bab,nativeNew,"\xaf\xe8\xc1\xe5\x08\x55","\x83\xc4\x04\x89\x03\xff\x15",UINT(visibility)},
        {0x477265,nativeNew,"\x04\x76\xc1\xe0\x04\x50","\x83\xc4\x04\x5f\x89\x43\x40",UINT(materials)},
        {0x4b7c5e,nativeNew,"\xeb\x2a\x0f\xaf\xcb\x51","\x8b\x4e\x54\x8b\xf8\x8b\x46",UINT(heightGrid)}
    };
    static bool compatible(const BYTE* image) {
        const auto* dos=reinterpret_cast<const IMAGE_DOS_HEADER*>(image);
        if (!dos || dos->e_magic!=IMAGE_DOS_SIGNATURE || DWORD(dos->e_lfanew)>0x1000) return false;
        const auto* nt=reinterpret_cast<const IMAGE_NT_HEADERS*>(image+dos->e_lfanew);
        if (nt->Signature!=IMAGE_NT_SIGNATURE || nt->FileHeader.Machine!=IMAGE_FILE_MACHINE_I386 ||
            !imageRange(image,reinterpret_cast<const void*>(0xbe25c8),2*sizeof(UINT),dataWrite) ||
            !matchesCode(image,0x476d11,"\x89\x15\xcc\x25\xbe\x00\x8b\x54\x24\x20\x89\x2d\xc8\x25\xbe\x00")) return false;
        return true;
    }

    template<size_t S,size_t P>
    static bool redirectSites(const BYTE* image,const Site (&group)[S],const UINT (&pages)[P]) {
        for (const Site& s:group) {
            if (!s.matches(image)) return false;
            // A rel32 can straddle two pages. Never leave a partially
            // redirected group if the page list omits either one.
            for (UINT byte:{s.address+1,s.address+4}) {
                bool covered=false;
                for (UINT page:pages) if (byte-page<pageBytes) covered=true;
                if (!covered) return false;
            }
        }
        DWORD previous[_countof(pages)];
        UINT n=0;
        for (;n<_countof(pages);++n) {
            if (!VirtualProtect(reinterpret_cast<void*>(pages[n]),pageBytes,PAGE_EXECUTE_READWRITE,&previous[n])) break;
        }
        bool ok=n==_countof(pages);
        if (ok) {
            for (const Site& s:group) s.redirect(s.replacement);
            if (!FlushInstructionCache(GetCurrentProcess(),nullptr,0)) {
                for (const Site& s:group) s.redirect(s.target);
                FlushInstructionCache(GetCurrentProcess(),nullptr,0);
                ok=false;
            }
        }
        while (n) {
            DWORD ignored;
            --n;
            VirtualProtect(reinterpret_cast<void*>(pages[n]),pageBytes,previous[n],&ignored);
        }
        return ok;
    }

    // Called at BUG startup, before the engine builds its landscape.
    static bool install(const BYTE* image,float scale) {
        if (UINT(image)!=0x400000 || !(scale>=1 && scale<=100000) || !compatible(image)) return false;
        constexpr UINT pages[]={0x460000,0x477000,0x4b7000,0x49a000,0x49b000,0x907000,0x916000};
        if (!redirectSites(image,sites,pages)) return false;
        plotSize=scale;
        return true;
    }

    // Unit flags only need the camera hook with native terrain.
    static bool installCamera() {
        const BYTE* image=reinterpret_cast<const BYTE*>(GetModuleHandleW(nullptr));
        if (UINT(image)!=0x400000 || !compatible(image) ||
            !imageRange(image,reinterpret_cast<const void*>(0xc87340),sizeof(DWORD),dataRead) ||
            !matchesCode(image,0x45d530,"\x83\xec\x10\x8b\x88\xcc\x00\x00\x00\x8b\x44\x24\x1c")) return false;
        constexpr UINT pages[]={0x45d000,0x469000,0x46a000,0x48c000,0x4d3000};
        static const bool hooked=redirectSites(image,cameraSites,pages);
        return hooked;
    }

    // The six world camera passes collect objects before submitting the
    // corresponding queue. Skip only these queries on the owned scene tree.
    // Other users of the spatial index (including picking) are untouched.
    template<UINT target>
    static void __fastcall collectVisible(void* tree,void*,void* planes,void* list,void* mask,void* filter) {
        if (Grid::exclusive && Grid::scene) {
            const BYTE* manager=*reinterpret_cast<BYTE**>(0xc8733c);
            if (manager && *reinterpret_cast<BYTE* const*>(manager+0x8c)==Grid::scene) {
                auto root=*reinterpret_cast<void** const*>(manager+0x3c);
                if (root && *root==tree) return;
            }
        }
        using Collect=void (__thiscall*)(void*,void*,void*,void*,void*);
        reinterpret_cast<Collect>(target)(tree,planes,list,mask,filter);
    }

    namespace Grid {
        // Scene + 8 is also used by plot edits and teardown. Leave its
        // constructed, empty bank in place. Both native update loops check
        // the patch count, but the color queue and its consumer index the
        // array directly. Gate those by the bank itself across scene changes.
        __declspec(naked) static void createOverlay() {
            __asm {
                cmp byte ptr [exclusive],0
                jne emptyBank
                mov eax,0x49af10
                jmp eax
            emptyBank:
                ret 8
            }
        }
        __declspec(naked) static void queueOverlay() {
            __asm {
                mov edx,[esp+4]
                cmp dword ptr [edx+18h],0
                je emptyBank
                mov edx,0x49b160
                jmp edx
            emptyBank:
                ret 14h
            }
        }
        static void __stdcall updateOverlay(const UINT* bank,UINT pass) {
            if (!bank[6]) return;
            reinterpret_cast<void (__stdcall*)(const UINT*,UINT)>(0x49b350)(bank,pass);
        }
    }

    // The selection update hook hides an existing ring, but the constructor
    // also loads the NIF and a clone. Take the owner's existing null path
    // before allocation when the GPU already owns selection.
    static void* __cdecl selectionOwner(UINT size) {
        if (Grid::exclusive) return nullptr;
        return reinterpret_cast<void* (__cdecl*)(UINT)>(0x8f4320)(size);
    }

    namespace Grid {
        // BtS allocates a globe even on a flat map. Keep its controller,
        // but skip both the geometry rebuild callback and the initial build
        // of the two hemispheres, polar caps and render targets.
        __declspec(naked) static void registerGlobe() {
            __asm {
                cmp byte ptr [exclusive],0
                jne skip
                mov ecx,0x495890
                jmp ecx
            skip:
                ret
            }
        }
        // The zoom controller still needs the radius at the fader's
        // reference curvature. Derive it from our circumference, without
        // sampling vertices of the native polar mesh.
        static void __fastcall setRadius(BYTE* globe) {
            auto* north=*reinterpret_cast<BYTE**>(globe+0x14);
            const float curvature=*reinterpret_cast<const float*>(0xc87384);
            if (north && width && curvature>0 && curvature<=1)
                *reinterpret_cast<float*>(north+0x14)=width*plotSize/(6.2831853f*curvature);
        }
        __declspec(naked) static void createGlobe() {
            __asm {
                cmp byte ptr [exclusive],0
                jne skip
                mov ecx,0x466200
                jmp ecx
            skip:
                mov ecx,eax
                call setRadius
                xor eax,eax
                ret
            }
        }
    }

    static bool installExclusive(const BYTE* image) {
        constexpr UINT visible=0x45db70,overview=0x4d4090;
        static const Site queries[]={
            {0x4661b2,0x495890,"\x46\x00\x89\x5c\x24\x14","\x8b\xc5\xe8\x42\x00\x00\x00",UINT(Grid::registerGlobe)},
            {0x4661b9,0x466200,"\xd9\xf6\x02\x00\x8b\xc5","\x8b\x4c\x24\x18\x5f\x5e\x8b",UINT(Grid::createGlobe)},
            {0x458577,0x8f4320,"\x40\x6a\x04\x89\x7d\x6c","\x83\xc4\x04\x89\x44\x24\x24",UINT(selectionOwner)},
            {0x476bca,0x49af10,"\x52\x8b\xf0\x89\x45\x08","\x8b\x4c\x24\x10\x5f\x5e\x5d",UINT(Grid::createOverlay)},
            {0x4d787b,0x49b160,"\x52\x50\x8b\x44\x24\x20","\xc2\x14\x00\xcc\xcc\xcc\xcc",UINT(Grid::queueOverlay)},
            {0x4e5d99,0x49b160,"\x8b\x44\x24\x18\x51\x52","\xc2\x10\x00\xcc\xcc\xcc\xcc",UINT(Grid::queueOverlay)},
            {0x4e5e3c,0x49b160,"\x08\x51\x8d\x44\x24\x18","\x5e\x83\xc4\x10\xc2\x18\x00",UINT(Grid::queueOverlay)},
            {0x4687b3,0x49b350,"\xc0\x74\x08\x6a\x00\x50","\x8b\x47\x10\x85\xc0\x5f\x74",UINT(Grid::updateOverlay)},
            {0x468cde,0x49b350,"\xc0\x74\x08\x6a\x00\x50","\x8b\x47\x10\x85\xc0\x5f\x74",UINT(Grid::updateOverlay)},
            {0x477705,0x49b350,"\x85\xc0\x74\x07\x53\x50","\x8b\x47\x10\x85\xc0\x74\x06",UINT(Grid::updateOverlay)},
            {0x4d3f06,0x49b350,"\x3b\xc5\x74\x07\x55\x50","\x8b\x43\x10\x3b\xc5\x74\x06",UINT(Grid::updateOverlay)},
            {0x4d402f,0x49b350,"\x3b\xc5\x74\x07\x55\x50","\x8b\x47\x10\x3b\xc5\x74\x06",UINT(Grid::updateOverlay)},
            {0x45d133,visible,"\x50\x8d\x44\x24\x7c\x50","\x8b\x56\x44\x8b\x4e\x48\x8b",UINT(collectVisible<visible>)},
            {0x469237,visible,"\x24\xc8\x01\x00\x00\x52","\xf6\x05\x54\x8a\xbe\x00\x02",UINT(collectVisible<visible>)},
            {0x46a043,visible,"\x24\xc8\x00\x00\x00\x50","\x8d\x4c\x24\x18\x51\x57\xe8",UINT(collectVisible<visible>)},
            {0x48c1d4,visible,"\x24\xb0\x01\x00\x00\x50","\x8b\x4c\x24\x5c\x8b\x54\x24",UINT(collectVisible<visible>)},
            {0x48c57f,visible,"\xfe\xff\xff\x51\x8b\x0e","\x8b\x55\xc8\x8b\x45\xc4\x52",UINT(collectVisible<visible>)},
            {0x4d3f82,overview,"\x4c\x24\x44\x51\x8b\x0f","\x8b\x54\x24\x30\x8b\x44\x24",UINT(collectVisible<overview>)}
        };
        // Validate both collector ABIs, the scene and root lookups and the
        // empty-range return used by renderCamera before switching ownership.
        const char entry[]="\x51\x53\x8b\x5c\x24\x14\x56\x8b\x74\x24\x10\x57\x8b\xf9\x8b\x07";
        const char leave[]="\x5f\x5e\x5b\x59\xc2\x10\x00";
        if (!imageRange(image,reinterpret_cast<const void*>(0xc8733c),sizeof(void*),dataRead) ||
            !matchesCode(image,0x4d7740,"\xa1\x3c\x73\xc8\x00\x8b\x80\x8c\x00\x00\x00\x85\xc0") ||
            !matchesCode(image,0x45d0cc,"\x8b\x46\x3c") ||
            !matchesCode(image,0x45d11a,"\x8b\x4c\x24\x0c\x8b\x09") ||
            !matchesCode(image,visible,entry) || !matchesCode(image,overview,entry) ||
            !matchesCode(image,0x45dc22,leave) || !matchesCode(image,0x4d4146,leave) ||
            !matchesCode(image,0x45d53d,"\x3b\x44\x24\x20\x53\x55\x8b\x6c\x24\x1c\x89\x4c\x24\x1c\x8b\xd8\x0f\x84\xbe\x00\x00\x00") ||
            !matchesCode(image,0x45d611,"\x5d\x5b\x83\xc4\x10\xc2\x10\x00") ||
            !matchesCode(image,0x476ba9,"\x50\xe8\x41\x41\x02\x00\xeb\x02") ||
            !matchesCode(image,0x49ad11,"\x33\xdb\xc7\x07\xd4\x84\xae\x00\x89\x5e") ||
            !matchesCode(image,0x49ad26,"\x89\x5f\x38\x89\x5f\x3c\x89\x5f\x40\xc6\x44\x24\x1c\x01\x89\x5f\x18\x89\x5f\x1c\x89\x5f\x20\x89\x5f\x24\x89\x5f\x28\x89\x5f\x2c\x89\x5f\x30\x89\x5f\x14") ||
            !matchesCode(image,0x49af10,"\x6a\xff\x68\x0b\xfd\xa3\x00\x64\xa1\x00\x00\x00\x00") ||
            !matchesCode(image,0x49af28,"\x8b\x44\x24\x28\x89\x46\x1c") ||
            !matchesCode(image,0x49af52,"\x89\x46\x30\x0f\xaf\xc1\x89\x46\x18") ||
            !matchesCode(image,0x49b11a,"\x83\xc4\x24\xc2\x08\x00") ||
            !matchesCode(image,0x49b120,"\x55\x8b\x6c\x24\x14\x56\x33\xf6\x39\x73\x18\x7e\x27") ||
            !matchesCode(image,0x49b160,"\x55\x8b\x6c\x24\x08\x56\x57\x6a\x20\x8b\xf0\xe8\xb0\x91\x45\x00") ||
            !matchesCode(image,0x49b203,"\xc2\x14\x00") ||
            !matchesCode(image,0x49b210,"\xc2\x14\x00") ||
            !matchesCode(image,0x49b220,"\x83\xec\x24\x8b\x46\x38\x3b\x46\x3c\x89\x44\x24\x04\x0f\x84\x08\x01\x00\x00") ||
            !matchesCode(image,0x49b350,"\x6a\xff\x68\x38\x52\xa4\x00\x64\xa1\x00\x00\x00\x00") ||
            !matchesCode(image,0x49b9d6,"\x83\xc4\x4c\xc2\x08\x00") ||
            !matchesCode(image,0x49ae87,"\x33\xff\x39\x6e\x18\x7e\x21") ||
            !matchesCode(image,0x4583f7,"\x33\xdb") ||
            !matchesCode(image,0x458583,"\x3b\xc3\xc7\x44\x24\x40\x04\x00\x00\x00\x74\x0e\x8b\xd8\xe8\x7a\xf8\x1a\x00\x33\xdb\x83\xce\xff\xeb\x02\x33\xc0\x89\x74\x24\x40\x6a\x14\x89\x45\x7c") ||
            !matchesCode(image,0x607e10,"\x6a\xff\x68\x0b\xfd\xa3\x00\x64\xa1\x00\x00\x00\x00") ||
            !matchesCode(image,0x607e45,"\x56\xe8\x05\x58\xff\xff\xc7\x06\xc4\x6e\xb0\x00\x89\x7e\x74\x89\x7e\x78") ||
            !matchesCode(image,0x607e72,"\x89\x0b\x8b\x01\xff\x50\x18") ||
            !matchesCode(image,0x607ad0,"\x83\xec\x0c\x53\x56\x8b\xf1\xf6\x46\x1c\x01\x57\x0f\x85\x35\x01\x00\x00\x8b\x3d\xf0\x19\xbc\x00\x83\x4e\x1c\x01\x6a\x00\x6a\x01\x6a\x00\x68\xe0\x99\xca\x00\xff\xd7") ||
            !matchesCode(image,0x8f4320,"\x56\x8b\x74\x24\x08\xeb\x11\x56") ||
            !imageRange(image,reinterpret_cast<const void*>(0xb06ec4+0x18),sizeof(UINT),dataRead) ||
            *reinterpret_cast<const UINT*>(0xb06ec4+0x18)!=0x607ad0 ||
            !matchesCode(image,0x46619a,"\xe8\x21\x18\xfe\xff\x83\xc0\x30\x8d\x54\x24\x10\xc7\x44\x24\x10\xb0\x5e\x46\x00\x89\x5c\x24\x14") ||
            !matchesCode(image,0x495890,"\x51\x56\x57\x8b\xf8\x8b\x77\x04\x85\xf6") ||
            !matchesCode(image,0x4958d5,"\x5f\x5e\x59\xc3") ||
            !matchesCode(image,0x4958e8,"\x5b\x5f\x5e\x59\xc3") ||
            !matchesCode(image,0x465eb0,"\x51\xa1\x3c\x73\xc8\x00\x56\x8b\xb0\x98\x00\x00\x00\x8b\x4e\x08") ||
            !matchesCode(image,0x466200,"\x56\x8b\xf0\x57\x8b\xbe\x08\x01\x00\x00\x85\xff\x74\x24") ||
            !matchesCode(image,0x466232,"\x6a\x00\x56\xe8\x36\x00\x00\x00\x56\xe8\xa0\x16\x00\x00") ||
            !matchesCode(image,0x466262,"\x5f\x33\xc0\x09\x32\x5e\xc3") ||
            !matchesCode(image,0x466270,"\x55\x8b\xec\x83\xe4\xf8\x6a\xff\x68\xd0\xe4\xa4\x00") ||
            !matchesCode(image,0x4666bf,"\x57\x89\x37\x89\x47\x04\xc6\x47\x08\x01\xe8\x22\x78\xfe\xff\x8b\xcf\xe8\x0b\x73\xfe\xff\xe8\x46\x74\xfe\xff") ||
            !matchesCode(image,0x4666e0,"\x57\x89\x37\x89\x47\x04\xc6\x47\x08\x00\xe8\x01\x78\xfe\xff\x8b\xcf\xe8\xea\x72\xfe\xff\xe8\x25\x74\xfe\xff") ||
            !matchesCode(image,0x44df16,"\x68\xa0\x80\xc9\x00\xff\x15\xf0\x19\xbc\x00\x8b\xc8") ||
            !matchesCode(image,0x4678e0,"\x64\xa1\x00\x00\x00\x00\x6a\xff\x68\x1c\x01\xa5\x00") ||
            !matchesCode(image,0x465f1a,"\x8b\x6c\x24\x20\x33\xdb\x56\xc7\x45\x00\xf4\x6b\xae\x00") ||
            !matchesCode(image,0x4660c1,"\xe8\x0a\x60\xfe\xff\xeb\x02\x33\xc0\xc6\x44\x24\x20\x0a\x6a\x50\x89\x45\x14") ||
            !matchesCode(image,0x44c0e6,"\x8b\x44\x24\x14\x33\xc9\x89\x08\x89\x48\x04\xc6\x40\x08\x01\x88\x48\x10\xc7\x40\x14\x00\x00\x80\xbf") ||
            !matchesCode(image,0x44e12d,"\x8b\x45\x04\x8b\x0d\x84\x73\xc8\x00\x8b\x50\x18\x51\x89\x54\x24\x20\xe8\x0d\x2a\x00\x00") ||
            !matchesCode(image,0x44e18a,"\xe8\x31\xef\xff\xff\x8b\x44\x24\x1c\x8b\x54\x24\x18\x50\x8b\x45\x04\x89\x55\x14\xe8\xad\x29\x00\x00") ||
            !matchesCode(image,0x429f12,"\x8b\x15\x3c\x73\xc8\x00\x8b\x9a\x98\x00\x00\x00\x8d\x44\x24\x3f\xe8\x69\x16\x04\x00") ||
            !matchesCode(image,0x429f43,"\x8b\x88\x98\x00\x00\x00\xd9\x85\x14\x02\x00\x00\x8b\x51\x14") ||
            !matchesCode(image,0x429f8e,"\xd8\x7a\x14\xe9\x9f\x03\x00\x00") ||
            !imageRange(image,reinterpret_cast<const void*>(0xc87384),sizeof(float),dataRead) ||
            !waterReleaseCompatible(image)) return false;
        constexpr UINT pages[]={0x45d000,0x469000,0x46a000,0x48c000,0x4d3000,
            0x458000,0x466000,0x468000,0x476000,0x477000,0x4d4000,0x4d7000,0x4e5000};
        static const bool hooked=redirectSites(image,queries,pages);
        return hooked;
    }

    static bool installGround() {
        // Verify the dirty bit, draw flag, texture lookup and camera ABI used
        // by the standalone pass before suppressing any scene registrations.
        const BYTE* image=reinterpret_cast<const BYTE*>(GetModuleHandleW(nullptr));
        if (!imageRange(image,reinterpret_cast<const void*>(0xad7368+0x28),sizeof(UINT),dataRead) ||
            !imageRange(image,reinterpret_cast<const void*>(0xc87560),1,dataWrite) ||
            *reinterpret_cast<const UINT*>(0xad7368+0x28)!=0x9a9410 ||
            !matchesCode(image,0x9a9452,"\x8b\x4f\x68\x3b\x4e\x70") ||
            !matchesCode(image,0x4b8320,"\x80\x3d\x60\x75\xc8\x00\x00\x74\x5d") ||
            !matchesCode(image,0x479a70,"\xa1\x40\x73\xc8\x00\x24\x02") ||
            !matchesCode(image,0x4b8f50,"\xa1\x3c\x73\xc8\x00\x8b\x88\x8c\x00\x00\x00\x8b\x51\x1c\x8b\x42\x04") ||
            !installCamera()) return false;
        constexpr UINT pages[]={0x476000,0x477000,0x4be000,0x468000,0x4d3000,0x4d4000};
        static const bool hooked=redirectSites(image,groundSites,pages);
        return hooked;
    }
}
