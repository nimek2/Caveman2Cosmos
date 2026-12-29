#pragma once

// Included in LandscapeCache. BtS 3.19 builds a list of splats and then
// converts each material group to a NiTriShape. AMR has a single carrier.
// Keep a lightweight shape per scene node for culling, material and transform.
// All shapes of a given extent share one immutable NiTriShapeData and VB/IB.
namespace Grid {
    struct Patch {
        UINT type;
        void* node;
        const UINT* landscape;
        UINT list[4];
        UINT nx,ny,side,samplesX,samplesY,x,y,cols,rows;
    };
    static_assert(sizeof(Patch)==0x40);
    struct Layout {
        UINT nx,ny,edges;
        UINT* data;
    };
    // First, interior, last along each axis (possibly a single short patch).
    static Layout layouts[9];
    static bool active=false;
    static void clear() {
        active=false;
        for (auto& l:layouts) if (UINT* data=l.data) {
            l.data=nullptr;
            // The cache owns one NiRefObject reference in addition to the
            // shapes. Release it outside the landscape lock (array destructors).
            if (!InterlockedDecrement(reinterpret_cast<LONG*>(data+1)))
                reinterpret_cast<void (__thiscall*)(void*,int)>(*reinterpret_cast<UINT*>(*data))(data,1);
        }
    }

    static UINT* create(UINT nx,UINT ny,UINT edges) {
        const UINT count=nx*ny*81,faces=nx*ny*128;
        auto array=reinterpret_cast<void* (__cdecl*)(UINT)>(nativeNew);
        auto object=reinterpret_cast<void* (__cdecl*)(UINT)>(0x8f4320);
        float* points=static_cast<float*>(array(count*12));
        float* uv=static_cast<float*>(array(count*16));
        WORD* triangles=static_cast<WORD*>(array(faces*6));
        void* storage=object(0x58);
        if (!points || !uv || !triangles || !storage) {
            Mesh::nativeFree(points); Mesh::nativeFree(uv);
            Mesh::nativeFree(triangles); Mesh::nativeFree(storage);
            return nullptr;
        }
        // Clamp the outside half of the first and last corner exactly as
        // BtS does. Texture detail coordinates span the entire unclipped patch.
        UINT n=0;
        WORD* out=triangles;
        for (UINT j=0;j<ny;++j) for (UINT i=0;i<nx;++i)
        for (UINT u=0;u<=8;++u) for (UINT v=0;v<=8;++v,++n) {
            UINT x=i*8+u,y=j*8+v;
            uv[n*2]=uv[n*2+1]=0;
            uv[(count+n)*2]=float(x)/(nx*8);
            uv[(count+n)*2+1]=float(y)/(ny*8);
            if ((edges&1) && x<4) x=4;
            if ((edges&2) && x>nx*8-4) x=nx*8-4;
            if ((edges&4) && y<4) y=4;
            if ((edges&8) && y>ny*8-4) y=ny*8-4;
            points[n*3]=x*(plotSize/8);
            points[n*3+1]=-float(y)*(plotSize/8);
            // Conservative bounds for any possible height byte. The vertex
            // shader replaces Z with the exact sample, including after edits.
            points[n*3+2]=(n&1) ? 255.f : 0.f;
            if (u<8 && v<8) {
                *out++=WORD(n); *out++=WORD(n+1); *out++=WORD(n+10);
                *out++=WORD(n); *out++=WORD(n+10); *out++=WORD(n+9);
            }
        }
        using Init=UINT* (__thiscall*)(void*,UINT,float*,void*,void*,float*,UINT,UINT,UINT,WORD*);
        UINT* data=reinterpret_cast<Init>(0x915df0)(storage,count,points,nullptr,nullptr,uv,2,0,faces,triangles);
        WORD& flags=reinterpret_cast<WORD*>(data)[0x32/2];
        flags=(flags&0xfff)|0x4000;
        InterlockedIncrement(reinterpret_cast<LONG*>(data+1));
        return data;
    }

    static bool attach(Patch& p,UINT** materials) {
        const UINT* map=p.landscape;
        // 16 sample intervals per corner, step 2, one world unit per height byte.
        void* renderer=*reinterpret_cast<void**>(0xbca6f0);
        if (p.type!=0xae8e98 || !map || !p.node || !materials || !p.nx || p.nx>4 || !p.ny || p.ny>4 ||
            p.samplesX!=17 || p.samplesY!=17 || p.cols!=16*p.nx+1 || p.rows!=16*p.ny+1 ||
            *reinterpret_cast<const UINT*>(0xbe25c4)!=2 || map[20]!=(width+1)*16+1 ||
            map[21]!=(height+1)*16+1 || map[22]!=UINT(surfaces[Heights].data) ||
            map[19]!=0x3f800000 || !surfaces[Corners].data || !surfaces[Heights].data ||
            !renderer) return false;
        const BYTE* carrier=surfaces[Corners].data;
        if (!carrier[6] || carrier[7] || carrier[42] || !materials[carrier[0]]) return false;
        UINT** textures=reinterpret_cast<UINT**>(materials[carrier[0]][8]);
        if (!textures || !textures[2]) return false;
        const UINT edges=(!p.x ? 1 : 0) | (p.x+p.cols==map[20] ? 2 : 0) |
            (!p.y ? 4 : 0) | (p.y+p.rows==map[21] ? 8 : 0);
        for (auto& l:layouts) {
            const bool first=!l.data;
            if (!first && (l.nx!=p.nx || l.ny!=p.ny || l.edges!=edges)) continue;
            // NiTriShape(NiTriShapeData*), then the original BtS material
            // binder and NiNode::AttachChild. Upload once per layout.
            void* storage=reinterpret_cast<void* (__cdecl*)(UINT)>(0x8f4320)(0xc0);
            if (!storage) return false;
            if (first) {
                l={p.nx,p.ny,edges,create(p.nx,p.ny,edges)};
                if (!l.data) { Mesh::nativeFree(storage); return false; }
            }
            void* shape=reinterpret_cast<void* (__thiscall*)(void*,UINT*)>(0x8fa4f0)(storage,l.data);
            if (first) {
                using Upload=void (__thiscall*)(void*,void*,int,int);
                reinterpret_cast<Upload>((*static_cast<UINT**>(renderer))[0x98/4])(renderer,shape,0,0);
                reinterpret_cast<void (__thiscall*)(void*)>(0x9a11d0)(renderer);
            }
            using Bind=void (__stdcall*)(void*,UINT,UINT,UINT);
            reinterpret_cast<Bind>(0x4bad00)(shape,textures[0]?textures[0][3]:0,textures[2][3],0);
            using Attach=void (__thiscall*)(void*,void*,int);
            reinterpret_cast<Attach>((*static_cast<UINT**>(p.node))[0x78/4])(p.node,shape,1);
            return true;
        }
        return false;
    }
}

// Defer the first step until both the patch and the material table are
// available. Preserve both original calls together for non-AMR landscapes.
static void __stdcall buildGrids(Grid::Patch*) {}
static void __stdcall attachGrids(Grid::Patch* p,UINT** materials) {
    if (enabled && Grid::active && Grid::attach(*p,materials)) return;
    reinterpret_cast<void (__stdcall*)(Grid::Patch*)>(0x4ba7a0)(p);
    reinterpret_cast<void (__stdcall*)(Grid::Patch*,UINT**)>(0x4bac70)(p,materials);
}
