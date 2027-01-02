#pragma once

// Included in HighlightLayers. The terrain shader uses every second
// LandscapeCache sample. Plot corners and centres are exact grid points,
// so CPU-side scene packets need neither interpolation nor GPU readback.
struct Point { float x,y,z; };
struct UV { float u,v; };
struct CachedTerrain {
    const BYTE* data=nullptr;
    UINT w,h,stride;
    float sea;
    CachedTerrain() {
        using namespace LandscapeCache;
        AcquireSRWLockShared(&lock);
        const auto d=surfaceDevice;
        const auto& field=surfaces[LandscapeCache::Heights];
        w=width;
        h=height;
        stride=(w+1)*16+1;
        if (enabled && d && d->highlights.vs && d->highlights.ps && !d->terrain.lost && !d->terrain.disabled &&
            Grid::active && Grid::scene && d->ground.active && d->ground.w==w && d->ground.h==h &&
            field.data && field.bytes==UINT64(stride)*((h+1)*16+1)) {
            data=field.data;
            sea=*reinterpret_cast<const float*>(Grid::scene+0x2c);
        }
    }
    ~CachedTerrain() { ReleaseSRWLockShared(&LandscapeCache::lock); }
    float at(UINT col,UINT row) const {
        return (std::max)(sea,float(data[row*stride+col]));
    }
};

// The position pool already contains the shared XY layout. Refresh a
// 5x5 height grid once per dirty patch, including its outer edges.
static bool __fastcall fitSymbols(UINT* patch,const int* rect) {
    using namespace LandscapeCache;
    CachedTerrain field;
    if (!field.data || !patch) return false;
    const UINT x=patch[32],y=patch[33],nx=patch[34],ny=patch[35];
    if (patch[30]!=4 || patch[31]!=3 || nx!=Mesh::patchSide || ny!=Mesh::patchSide ||
        x+nx>field.w || y+ny>field.h) return false;
    if (rect && (rect[1]<int(x)-1 || rect[0]>int(x+nx) || rect[3]<int(y)-1 || rect[2]>int(y+ny))) return true;
    BYTE** mesh=Mesh::arrays(patch);
    if (!mesh || !mesh[8] || LOWORD(UINT(mesh[3]))!=Mesh::vertices) return false;
    auto v=reinterpret_cast<Point*>(mesh[8]);
    constexpr UINT side=Mesh::patchSide;
    float z[side+1][side+1];
    for (UINT j=0;j<=side;++j)
        for (UINT i=0;i<=side;++i)
            z[j][i]=field.at(16*(x+i)+8,16*(field.h-y-j)+8);
    for (UINT layer=0;layer<3;++layer)
        for (UINT j=0;j<side;++j)
            for (UINT i=0;i<side;++i,v+=4) {
                v[0].z=z[j][i];
                v[1].z=z[j][i+1];
                v[2].z=z[j+1][i+1];
                v[3].z=z[j+1][i];
            }
    reinterpret_cast<BYTE*>(mesh)[0x32]|=1;
    return true;
}

__declspec(naked) static void allSymbols() {
    __asm {
        mov ecx,ebx
        xor edx,edx
        call fitSymbols
        test al,al
        jnz fitted
        mov eax,0x49a5c0
        jmp eax
    fitted:
        ret
    }
}
__declspec(naked) static void someSymbols() {
    __asm {
        mov ecx,edi
        lea edx,[esp+4]
        call fitSymbols
        test al,al
        jnz fittedRect
        mov eax,0x49a690
        jmp eax
    fittedRect:
        ret 16
    }
}

// Area quads straddle four plot centres. The list is already ordered
// by layer. Preserve the original half-texel inset and corner winding.
static bool __fastcall fillMesh(UINT* shape,const List<Corner>* list) {
    CachedTerrain field;
    if (!field.data || !shape || !list || !shape[30] || !shape[31] || !shape[32]) return false;
    auto mesh=reinterpret_cast<UINT**>(shape[30])[45];
    const UINT n=list->count();
    if (!mesh || !mesh[8] || !mesh[10] || !mesh[11] || n>LOWORD(mesh[3])/4) return false;
    const UINT axes=surfaceDevice->highlights.wrap;
    if (axes>3) return false;
    for (UINT i=0;i<n;++i) {
        const auto& c=*list->first[i];
        if (UINT(c.x)>field.w || UINT(c.y)>field.h) return false;
    }
    auto v=reinterpret_cast<Point*>(mesh[8]);
    auto color=reinterpret_cast<Color*>(mesh[10]);
    auto uv=reinterpret_cast<UV*>(mesh[11]);
    const float step=LandscapeCache::plotSize,du=.5f/shape[31],dv=.5f/shape[32];
    constexpr BYTE cells[16][2]={{3,3},{0,2},{1,2},{0,0},{3,0},{0,3},{3,1},{1,1},
                                 {2,0},{2,1},{1,3},{0,1},{1,0},{2,2},{3,2},{2,3}};
    for (UINT i=0;i<n;++i,v+=4,uv+=4,color+=4) {
        const auto& c=*list->first[i];
        const float x=(c.x-.5f*field.w)*step,y=(c.y-.5f*field.h)*step;
        const float l=x-.5f*step,r=x+.5f*step,b=y-.5f*step,t=y+.5f*step;
        const UINT col=c.x,row=field.h-c.y;
        const UINT west=col==0 && (axes&1) ? field.w : col;
        const UINT east=col==field.w && (axes&1) ? 1 : col+1;
        const UINT north=row==0 && (axes&2) ? field.h : row;
        const UINT south=row==field.h && (axes&2) ? 1 : row+1;
        auto height=[&](UINT u,UINT v) { return (std::min)(field.sea+20,field.at(16*u,16*v)); };
        v[0]={l,b,height(west,south)};
        v[1]={r,b,height(east,south)};
        v[2]={r,t,height(east,north)};
        v[3]={l,t,height(west,north)};
        const UINT mask=c.mask;
        const auto& cell=cells[((mask>>7)&1)|(mask&2)|((mask>>1)&4)|((mask>>2)&8)];
        const float u=cell[0]*.25f,v0=cell[1]*.25f;
        uv[0]={u+du,v0+.25f-dv};
        uv[1]={u+.25f-du,v0+.25f-dv};
        uv[2]={u+.25f-du,v0+dv};
        uv[3]={u+du,v0+dv};
        color[0]=color[1]=color[2]=color[3]=c.color;
    }
    return true;
}

// Enter after the scene has reserved storage. Resume at the existing
// tail that retires unused slots and publishes the modified shape.
__declspec(naked) static void areaMesh() {
    __asm {
        pushad
        mov ecx,esi
        mov edx,[esp+0x1a8]
        call fillMesh
        test al,al
        popad
        jz nativeQuadLoop
        mov dword ptr [esp],0x5f76ff
        ret
    nativeQuadLoop:
        mov ecx,0x479120
        jmp ecx
    }
}

// Match the scene's culling sphere. Its centre is the midpoint of the
// extrema and its radius is the distance to the furthest used vertex.
struct Bounds { Point center; float radius; };
static Bounds* __fastcall areaBounds(Bounds* out,void*,UINT n,const Point* v) {
    if (!ready() || !n)
        return reinterpret_cast<Bounds* (__thiscall*)(Bounds*,UINT,const Point*)>(0x900410)(out,n,v);
    Point lo=v[0],hi=lo;
    for (UINT i=1;i<n;++i) {
        lo.x=(std::min)(lo.x,v[i].x);
        lo.y=(std::min)(lo.y,v[i].y);
        lo.z=(std::min)(lo.z,v[i].z);
        hi.x=(std::max)(hi.x,v[i].x);
        hi.y=(std::max)(hi.y,v[i].y);
        hi.z=(std::max)(hi.z,v[i].z);
    }
    const Point c={(lo.x+hi.x)*.5f,(lo.y+hi.y)*.5f,(lo.z+hi.z)*.5f};
    float d=0;
    for (UINT i=0;i<n;++i) {
        const float x=v[i].x-c.x,y=v[i].y-c.y,z=v[i].z-c.z;
        d=(std::max)(d,x*x+y*y+z*z);
    }
    *out={c,sqrtf(d)};
    return out;
}
