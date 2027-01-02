#pragma once
#include "globeVS.h"
#include "globeGridPS.h"
#include "globeOverlayPS.h"

namespace GlobePass {
    static const BYTE* current=nullptr;

    // The two angular steps run along and across the wrap. BtS accumulates
    // chords, so a partially bent grid is not a sphere of interpolated radius.
    struct Arc {
        float along,radial,sine,cosine;
    };
    struct Point { float x,y,z; };
    struct Grid {
        UINT nx=0,ny=0;
        bool vertical=false;
        float rise=0,curvature=0;
        const BYTE *owner=nullptr,*original=nullptr,*provider=nullptr,*rejected=nullptr;
        std::vector<Arc> columns,rows;
        IDirect3DVertexBuffer9* vertices=nullptr;
        IDirect3DIndexBuffer9* indices=nullptr;
        ~Grid() { clear(); }
        void clear() {
            MapModels::release(vertices);
            MapModels::release(indices);
            owner=original=provider=rejected=nullptr;
        }
        // One rotation per line. The CPU surface remains available to the
        // game for picking, the camera tangent frame and the polar joins.
        void bend(float dx,float dy,float k) {
            const UINT n=vertical ? ny : nx,m=vertical ? nx : ny;
            const float step=vertical ? dy : dx,across=vertical ? dx : dy;
            const float* lens=reinterpret_cast<const float*>(0xc871c8);
            const float turn=6.28318530718f/n*k,tilt=float(lens[0]*3.141592653589793/m*k);
            const float aspect=n*step/(m*across);
            const float fit=std::clamp(lens[3]+(aspect-lens[1])*(lens[4]-lens[3])/(lens[2]-lens[1]),.1f,2.f);
            const unsigned mid=m/2;
            const double h=tilt*.5;
            const double sum=h==0 ? 0 : sin(mid*h)*sin((mid+1)*h)/sin(h);
            const float scale=turn>0 && sum>0 ?
                std::clamp(float(fit*step/(2*sin(turn*.5)*sum*across)),.01f,1.f) : 1.f;

            auto& longitude=vertical ? rows : columns;
            auto& latitude=vertical ? columns : rows;
            longitude.resize(n+1);
            latitude.resize(m+1);
            float x=0,z=0;
            for (UINT i=0;i<=n;++i) {
                const float s=sinf(i*turn),c=cosf(i*turn);
                const float d=i ? i*step-(i-1)*step : 0;
                x+=c*d;
                z-=s*d;
                longitude[i]={x,z,s,c};
            }
            float y=0,r=0;
            for (UINT j=0;j<=m;++j) {
                const float a=j*tilt-mid*tilt,s=sinf(a),c=cosf(a);
                const float d=j ? j*across-(j-1)*across : 0;
                y+=c*d*scale;
                r-=s*d*scale;
                latitude[j]={y,r,s,c};
            }
        }
        std::vector<Point> samples;
        // Use the same full-resolution LandscapeCache as the original
        // globe. Its four taps are five samples apart, including at a seam.
        bool sample(const BYTE* source) {
            using namespace LandscapeCache;
            const UINT type=*reinterpret_cast<const UINT*>(source);
            if (type!=0xae6bfc && type!=0xae6be4) return false;
            const float offset=reinterpret_cast<const float*>(source)[type==0xae6bfc ? 2 : 1];
            if (!std::isfinite(offset)) return false;
            samples.resize((nx+1)*(ny+1));
            if (type==0xae6be4) {
                for (UINT y=0;y<=ny;++y) for (UINT x=0;x<=nx;++x)
                    samples[y*(nx+1)+x]={float(x),float(y),offset};
                return true;
            }
            const BYTE* scene=*reinterpret_cast<const BYTE* const*>(source+12);
            if (!scene || scene!=LandscapeCache::Grid::scene) return false;
            const BYTE* land=*reinterpret_cast<const BYTE* const*>(scene+4);
            if (!land) return false;
            const float gain=*reinterpret_cast<const float*>(land+0x4c)*reinterpret_cast<const float*>(source)[1];
            const UINT stride=*reinterpret_cast<const UINT*>(land+0x50),lines=*reinterpret_cast<const UINT*>(land+0x54);
            const UINT padX=*reinterpret_cast<const UINT*>(scene+0x30),padY=*reinterpret_cast<const UINT*>(scene+0x34);
            if (stride<=padX || lines<=padY || !std::isfinite(gain)) return false;
            const UINT w=stride-padX,h=lines-padY;
            AcquireSRWLockShared(&lock);
            const auto& src=surfaces[Heights];
            const bool ok=src.data && src.bytes==UINT64(stride)*lines &&
                src.data==*reinterpret_cast<BYTE* const*>(land+0x58);
            if (ok) {
                auto z=[&](UINT x,UINT y) {
                    x+=padX/2;
                    y+=padY/2;
                    return (x<stride && y<lines ? src.data[y*stride+x] : 0)*gain+offset;
                };
                for (UINT y=0;y<=ny;++y) {
                    const float v=h-(y ? float(y)/ny : 1.f)*h;
                    const UINT j=UINT(v),b=(std::min)(j+5,h);
                    for (UINT x=0;x<=nx;++x) {
                        const float u=x==nx ? 0 : float(x)/nx*w;
                        const UINT i=UINT(u),a=(i+5)%(w+1);
                        const float lo=z(i,j)+(z(a,j)-z(i,j))*(u-i);
                        const float hi=z(i,b)+(z(a,b)-z(i,b))*(u-i);
                        samples[y*(nx+1)+x]={float(x),float(y),lo+(hi-lo)*(v-j)};
                    }
                }
            }
            ReleaseSRWLockShared(&lock);
            return ok;
        }
        bool upload(IDirect3DDevice9* d) {
            const UINT bytes=UINT(samples.size()*sizeof(Point));
            void* data=nullptr;
            if (FAILED(d->CreateVertexBuffer(bytes,D3DUSAGE_WRITEONLY,D3DFVF_XYZ,D3DPOOL_DEFAULT,&vertices,nullptr)) ||
                FAILED(vertices->Lock(0,0,&data,0))) return false;
            memcpy(data,samples.data(),bytes);
            if (FAILED(vertices->Unlock()) ||
                FAILED(d->CreateIndexBuffer(nx*ny*6*sizeof(WORD),D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&indices,nullptr)) ||
                FAILED(indices->Lock(0,0,&data,0))) return false;
            WORD* dst=static_cast<WORD*>(data);
            for (UINT y=0;y<ny;++y) for (UINT x=0;x<nx;++x) {
                const WORD i=WORD(y*(nx+1)+x);
                *dst++=i; *dst++=i+1; *dst++=WORD(i+nx+2);
                *dst++=i; *dst++=WORD(i+nx+2); *dst++=WORD(i+nx+1);
            }
            return SUCCEEDED(indices->Unlock());
        }
        bool prepare(IDirect3DDevice9* d,const BYTE* grid,bool yWrap) {
            if (!grid || grid==rejected || !*grid) return false;
            const UINT* dims=reinterpret_cast<const UINT*>(grid+8);
            const float* shape=reinterpret_cast<const float*>(grid+16);
            const BYTE* source=*reinterpret_cast<const BYTE* const*>(grid+0x5c);
            const BYTE* mesh=*reinterpret_cast<const BYTE* const*>(grid+0x60);
            const BYTE* geometry=mesh ? *reinterpret_cast<const BYTE* const*>(mesh+0xb4) : nullptr;
            if (!geometry || *reinterpret_cast<const DWORD*>(geometry)!=0xacdad8) return false;
            if (!source || !dims[0] || !dims[1] || dims[0]>224 || dims[1]>65534 ||
                UINT64(dims[0]+1)*(dims[1]+1)>65535 || !(shape[0]>0 && shape[1]>0 &&
                shape[2]>=0 && shape[2]<=1) || !std::isfinite(shape[3])) return false;
            if (grid!=owner || geometry!=original || source!=provider || nx!=dims[0] || ny!=dims[1]) {
                clear();
                nx=dims[0]; ny=dims[1];
                if (!sample(source)) { rejected=grid; return false; }
            } else if (vertical==yWrap && curvature==shape[2] && rise==1+shape[2]*shape[3]) return true;
            vertical=yWrap;
            curvature=shape[2];
            rise=1+shape[2]*shape[3];
            bend(shape[0],shape[1],shape[2]);
            if (!matches(geometry) || (!vertices && !upload(d))) {
                clear();
                rejected=grid;
                return false;
            }
            provider=source;
            original=geometry;
            owner=grid;
            return true;
        }
        Point project(UINT x,UINT y,Point& normal) const {
            const Arc& a=vertical ? rows[y] : columns[x];
            const Arc& b=vertical ? columns[x] : rows[y];
            const float height=samples[y*(nx+1)+x].z*rise;
            normal={a.sine*b.cosine,b.sine,a.cosine*b.cosine};
            Point p={a.along+b.radial*a.sine+height*normal.x,
                     b.along+height*normal.y,
                     a.radial+b.radial*a.cosine+height*normal.z};
            if (vertical) {
                std::swap(normal.x,normal.y);
                std::swap(p.x,p.y);
            }
            return p;
        }
        // The EXE still queries positions outside the draw call. Publish
        // those from the same two profiles; keep its bounds/refit epilogue.
        bool update(BYTE* grid,BYTE* geometry) {
            if (grid!=owner || geometry!=original || *reinterpret_cast<const DWORD*>(geometry)!=0xacdad8 || !vertices || !indices || !*grid ||
                *reinterpret_cast<const BYTE**>(grid+0x5c)!=provider ||
                *reinterpret_cast<const UINT*>(grid+8)!=nx || *reinterpret_cast<const UINT*>(grid+12)!=ny ||
                *reinterpret_cast<const WORD*>(geometry+12)!=samples.size()) return false;
            Point* positions=*reinterpret_cast<Point**>(geometry+0x20);
            Point* normals=*reinterpret_cast<Point**>(geometry+0x24);
            if (!positions || !normals) return false;
            const float* shape=reinterpret_cast<const float*>(grid+16);
            if (!(shape[0]>0 && shape[1]>0 && shape[2]>=0 && shape[2]<=1) || !std::isfinite(shape[3])) return false;
            curvature=shape[2];
            rise=1+shape[3]*curvature;
            bend(shape[0],shape[1],curvature);
            for (UINT y=0;y<=ny;++y) for (UINT x=0;x<=nx;++x) {
                const UINT i=y*(nx+1)+x;
                positions[i]=project(x,y,normals[i]);
            }
            const auto& a=(vertical ? rows : columns).back();
            const auto& b=(vertical ? columns : rows).back();
            const Point end={a.along,0,a.radial},edge={0,b.along,b.radial};
            Point* spans=reinterpret_cast<Point*>(grid+0x20);
            spans[0]=vertical ? Point{b.along,0,b.radial} : end;
            spans[1]=vertical ? Point{0,a.along,a.radial} : edge;
            const float c=a.cosine,s=a.sine;
            const float horizontal[]={c,0,s,0,1,0,-s,0,c};
            const float upright[]={1,0,0,0,c,s,0,-s,c};
            memcpy(grid+0x38,vertical ? upright : horizontal,sizeof(horizontal));
            return true;
        }
        // Before taking over a grid, compare the native vertices with the
        // reconstructed surface. Unsupported layouts keep their original pass.
        bool matches(const BYTE* geometry) const {
            const auto* points=*reinterpret_cast<Point* const*>(geometry+0x20);
            const auto* normals=*reinterpret_cast<Point* const*>(geometry+0x24);
            if (!points || !normals || *reinterpret_cast<const WORD*>(geometry+12)!=samples.size()) return false;
            for (UINT y=0;y<=ny;++y) for (UINT x=0;x<=nx;++x) {
                const UINT i=y*(nx+1)+x;
                Point normal;
                const auto v=project(x,y,normal);
                const auto& p=points[i];
                const auto& n=normals[i];
                if (!(fabsf(p.x-v.x)<.1f && fabsf(p.y-v.y)<.1f && fabsf(p.z-v.z)<.1f &&
                    fabsf(n.x-normal.x)<.0001f && fabsf(n.y-normal.y)<.0001f && fabsf(n.z-normal.z)<.0001f))
                    return false;
            }
            return true;
        }
    };

    // The original call just obtains UV set zero. On success leave its
    // stack argument in place: the bounds/refit epilogue consumes one
    // word after releasing the temporary row used by the original loop.
    static bool __fastcall update(BYTE* grid,BYTE* geometry);
    __declspec(naked) static void horizontalBend() {
        __asm {
            push ecx
            mov edx,ecx
            mov ecx,esi
            call update
            pop ecx
            test al,al
            jz stock
            add esp,4
            mov eax,0x451d78
            jmp eax
        stock:
            mov eax,0x9061c0
            jmp eax
        }
    }
    __declspec(naked) static void verticalBend() {
        __asm {
            push ecx
            mov edx,ecx
            mov ecx,esi
            call update
            pop ecx
            test al,al
            jz stock
            add esp,4
            mov eax,0x451458
            jmp eax
        stock:
            mov eax,0x9061c0
            jmp eax
        }
    }
    static bool install() {
        using namespace LandscapeCache;
        static const bool installed=[]() {
            const BYTE* image=reinterpret_cast<const BYTE*>(GetModuleHandleW(nullptr));
            const Site calls[]={
                {0x45155c,0x9061c0,"\x6a\x00\x89\x4c\x24\x4c","\xdb\x46\x08\x8b\x46\x0c\x8b",UINT(horizontalBend)},
                {0x450c4c,0x9061c0,"\x6a\x00\x89\x4c\x24\x64","\xd9\x05\xc8\x71\xc8\x00\x8b",UINT(verticalBend)}
            };
            constexpr UINT pages[]={0x450000,0x451000};
            return imageRange(image,reinterpret_cast<const void*>(0xacdad8+0x40),4,dataRead) &&
                *reinterpret_cast<const DWORD*>(0xacdad8+0x40)==0x906130 &&
                matchesCode(image,0x9061c0,"\x8b\x41\x2c\x85\xc0\x56\x74\x21\x8a\x51\x30") &&
                matchesCode(image,0x9061e2,"\x8d\x04\xc8\x5e\xc2\x04\x00\x33\xc0\x5e\xc2\x04\x00") &&
                matchesCode(image,0x906130,"\x66\x8b\x41\x0c\xc3") &&
                matchesCode(image,0x4514e0,"\x8b\x46\x08\xdb\x46\x08\x81\xec\x00\x01\x00\x00\x85\xc0\x53\x55\x57") &&
                matchesCode(image,0x450bd0,"\x8b\x46\x08\xdb\x46\x08\x81\xec\x00\x01\x00\x00\x85\xc0\x53\x55\x57") &&
                matchesCode(image,0x45154a,"\x8b\x56\x60\xd9\x5e\x18\x8b\x8a\xb4\x00\x00\x00") &&
                matchesCode(image,0x450c3a,"\x8b\x56\x60\xd9\x5e\x18\x8b\x8a\xb4\x00\x00\x00") &&
                matchesCode(image,0x451bbf,"\x8d\x46\x20\x89\x10\x8b\x54\x24\x28\x89\x50\x04") &&
                matchesCode(image,0x451c0a,"\x8d\x46\x2c\x89\x10\x8b\x54\x24\x28") &&
                matchesCode(image,0x451c31,"\x51\x8d\x4e\x38\xd9\xe0\xd9\x1c\x24\xe8\x51\x41\x4a\x00") &&
                matchesCode(image,0x451318,"\x8d\x4e\x38\xd9\x1c\x24\xe8\x1d\x4a\x4a\x00") &&
                matchesCode(image,0x451d6e,"\x8b\x4c\x24\x34\x51\xe8\x38\x29\x4a\x00\x8b\x44\x24\x4c\x80\x48\x32\x03\x8b\x7e\x60\x8b\x8f\xb4\x00\x00\x00\x8b\x41\x20\x8b\x11\x83\xc4\x04\x50\xff\x52\x40\x0f\xb7\xc0\x50\x8d\x8c\x24\x88\x00\x00\x00\xe8\x6b\xe6\x4a\x00") &&
                matchesCode(image,0x45144e,"\x8b\x44\x24\x2c\x50\xe8\x58\x32\x4a\x00\x8b\x44\x24\x64\x80\x48\x32\x03\x8b\x7e\x60\x8b\x8f\xb4\x00\x00\x00\x8b\x41\x20\x8b\x11\x83\xc4\x04\x50\xff\x52\x40\x0f\xb7\xc0\x50\x8d\x8c\x24\x88\x00\x00\x00\xe8\x8b\xef\x4a\x00") &&
                matchesCode(image,0x451dd5,"\x8b\x17\x8b\xcf\xff\x52\x40\x6a\x01\x6a\x00\x8b\xcf\xe8\xd9\x50\x4a\x00\x8b\x4e\x60\x6a\x01\x6a\x00\xe8\xcd\x50\x4a\x00\x5f\x5d\x5b\x81\xc4\x00\x01\x00\x00\xc3") &&
                matchesCode(image,0x4514b5,"\x8b\x17\x8b\xcf\xff\x52\x40\x6a\x01\x6a\x00\x8b\xcf\xe8\xf9\x59\x4a\x00\x8b\x4e\x60\x6a\x01\x6a\x00\xe8\xed\x59\x4a\x00\x5f\x5d\x5b\x81\xc4\x00\x01\x00\x00\xc3") &&
                matchesCode(image,0x8f6ec0,"\x8b\x54\x24\x04\x56\x8b\xf1\x8b\x4c\x24\x0c\x8b\x06\x51\x52\x8b\xce") &&
                matchesCode(image,0x900410,"\x83\xec\x24\x53\x8b\x5c\x24\x2c\x85\xdb\x7f\x2a") &&
                redirectSites(image,calls,pages);
        }();
        return installed;
    }
}
