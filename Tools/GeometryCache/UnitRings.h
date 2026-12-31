#pragma once
#include "unitRingVS.h"
#include "unitRingPS.h"

// Only the ground selection and the red enemy effect belong to this pass.
// FormationMesh draws promotion effects. Waypoints and off-screen warnings stay native.
namespace RingHooks {
    static volatile LONG enabled;
    // The BtS update takes its owner in EAX. While we draw, keep the old
    // instance hidden, including a selection made before enabling FastGPU.
    __declspec(naked) static void selection() {
        __asm {
            cmp dword ptr [enabled],0
            je nativeSelection
            mov ecx,[eax]
            push 0
            mov eax,0x607d10
            call eax
            ret
        nativeSelection:
            mov edx,0x607e90
            jmp edx
        }
    }
    __declspec(naked) static void enemy() {
        __asm {
            cmp dword ptr [enabled],0
            je nativeEnemy
            ret
        nativeEnemy:
            mov eax,0x60d4c0
            jmp eax
        }
    }

    static bool match(UINT address,const char* signature,size_t length,bool code=true) {
        const BYTE* p=reinterpret_cast<const BYTE*>(address);
        MEMORY_BASIC_INFORMATION r;
        const DWORD access=code ? PAGE_EXECUTE_READ|PAGE_EXECUTE_READWRITE|PAGE_EXECUTE_WRITECOPY
            : PAGE_READONLY|PAGE_READWRITE|PAGE_WRITECOPY|PAGE_EXECUTE_READ|PAGE_EXECUTE_READWRITE|PAGE_EXECUTE_WRITECOPY;
        if (!VirtualQuery(p,&r,sizeof(r)) || r.AllocationBase!=GetModuleHandleW(nullptr) ||
            r.Type!=MEM_IMAGE || r.State!=MEM_COMMIT || (r.Protect&PAGE_GUARD) || !(r.Protect&access) ||
            length>r.RegionSize-size_t(p-static_cast<const BYTE*>(r.BaseAddress))) return false;
        return !memcmp(p,signature,length);
    }
    static bool install() {
        static bool installed=false;
        if (installed) return true;
        // Match both E8 operands and destinations, the marker constructor,
        // the virtual visibility slot and the hide operation before editing either site.
        if (!match(0x457fc6,"\x8b\x46\x7c\x85\xc0\x74\x05\xe8\xbe\xfe\x1a\x00\x8b\xbe\x80\x00\x00\x00\x85\xff",20)
            || !match(0x607e90,"\x83\xec\x08\x53\x55\x56\x57\x8b\xd8\xff\x15\x5c\x19\xbc\x00",15)
            || !match(0x607fdf,"\x8b\x1b\x8b\x13\x6a\x00\x8b\xcb\xff\x52\x70\x5f\x5e\x5d\x5b\x83\xc4\x08\xc3",19)
            || !match(0x607e4b,"\xc7\x06\xc4\x6e\xb0\x00\x89\x7e\x74",9)
            || !match(0xb06ec4+0x70,"\x10\x7d\x60\x00",4,false)
            || !match(0x607d10,"\x56\x8b\xf1\x8b\x46\x1c\x8a\x4c\x24\x08\x8b\xd0\xc1\xea\x07\x80\xe2\x01\x3a\xca"
                              "\x74\x20\x84\xc9\x74\x10\x0c\x80\xc7\x46\x7c\x00\x00\x80\x3f\x89\x46\x1c\x5e\xc2\x04\x00"
                              "\x24\x7f\xc7\x46\x7c\x00\x00\x00\x00\x89\x46\x1c\x5e\xc2\x04\x00",58)
            || !match(0x60b0e0,"\x80\x7c\x24\x04\x00\x74\x09\x8b\xce\xe8\xd2\x23\x00\x00\xeb\x30\x57\x8b\xbe\x90\x00\x00\x00",23)
            || !match(0x60d4c0,"\x64\xa1\x00\x00\x00\x00\x6a\xff\x68\x43\x87\xa3\x00\x50\x64\x89\x25\x00\x00\x00\x00",21)
            || !match(0x60d4db,"\x81\xc6\x90\x00\x00\x00\x83\x3e\x00\x0f\x85\x00\x01\x00\x00\x6a\x00\x68\xe4\x9b\xca\x00",22)
            || !match(0xca9be4,"EFFECT_ENEMY_GLOW_UNIT",sizeof("EFFECT_ENEMY_GLOW_UNIT"),false)) return false;
        BYTE* sites[]={reinterpret_cast<BYTE*>(0x457fcd),reinterpret_cast<BYTE*>(0x60b0e9)};
        const UINT targets[]={UINT(selection),UINT(enemy)};
        DWORD old[2],ignored;
        if (!VirtualProtect(sites[0],5,PAGE_EXECUTE_READWRITE,&old[0])) return false;
        if (!VirtualProtect(sites[1],5,PAGE_EXECUTE_READWRITE,&old[1])) {
            VirtualProtect(sites[0],5,old[0],&ignored);
            return false;
        }
        for (int i=0;i<2;++i) {
            const UINT offset=targets[i]-UINT(sites[i])-5;
            memcpy(sites[i]+1,&offset,4);
            FlushInstructionCache(GetCurrentProcess(),sites[i],5);
            VirtualProtect(sites[i],5,old[i],&ignored);
        }
        installed=true;
        return true;
    }
}

struct UnitRings {
    IDirect3DVertexBuffer9 *mesh=nullptr,*locations=nullptr;
    IDirect3DIndexBuffer9* indices=nullptr;
    IDirect3DVertexDeclaration9* decl=nullptr;
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    IDirect3DTexture9 *poses=nullptr,*textures[3]={};
    std::vector<UnitMotion::Ring> batch;
    std::wstring source;
    UINT first[7]={};
    int width=0,height=0,wrap=0;
    float step=0,seconds[2]={};
    bool dirty=false;
    ~UnitRings() { reset(); }
    void reset() {
        MapModels::release(mesh);
        MapModels::release(indices);
        MapModels::release(locations);
        MapModels::release(decl);
        MapModels::release(vs);
        MapModels::release(ps);
        MapModels::release(poses);
        for (auto& t:textures) MapModels::release(t);
        dirty=true;
    }
    bool load(IDirect3DDevice9* d) {
        MapModels::File f;
        f.h=CreateFileW(source.c_str(),GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,0,nullptr);
        struct { char id[4]; float duration[2]; UINT count[6]; } header;
        if (f.h==INVALID_HANDLE_VALUE || !f.read(&header,sizeof(header)) || memcmp(header.id,"RNG1",4)) return false;
        for (int i=0;i<2;++i) {
            seconds[i]=header.duration[i];
            if (!(seconds[i]>.01f && seconds[i]<=120)) return false;
        }
        for (int i=0;i<6;++i) {
            if (!header.count[i] || header.count[i]%3 || header.count[i]>8192) return false;
            first[i+1]=first[i]+header.count[i];
        }
        BYTE frames[6*UnitBuffers::posePitch];
        if (!f.read(frames,sizeof(frames)) || !UnitBuffers::uploadPalette(d,6,frames,poses)) return false;
        UINT bytes=first[6]*32;
        if (FAILED(d->CreateVertexBuffer(bytes,D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&mesh,nullptr)) ||
            !f.upload(mesh,bytes) ||
            FAILED(d->CreateIndexBuffer(first[6]*2,D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&indices,nullptr))) return false;
        WORD* p=nullptr;
        if (FAILED(indices->Lock(0,0,reinterpret_cast<void**>(&p),0))) return false;
        for (UINT j=0;j<first[6];++j) p[j]=WORD(j);
        if (FAILED(indices->Unlock())) return false;
        for (auto& t:textures) if (!f.texture(d,&t)) return false;
        const D3DVERTEXELEMENT9 layout[]={
            {0,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_POSITION,0},
            {0,16,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,0},
            {1,0,D3DDECLTYPE_FLOAT3,0,D3DDECLUSAGE_TEXCOORD,1},D3DDECL_END()};
        return SUCCEEDED(d->CreateVertexDeclaration(layout,&decl))
            && SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(unitRingVS),&vs))
            && SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(unitRingPS),&ps));
    }
    bool prepare(IDirect3DDevice9* d) {
        if (!ps && !load(d)) { reset(); return false; }
        if (!dirty || batch.empty()) return true;
        MapModels::release(locations);
        if (FAILED(d->CreateVertexBuffer(UINT(batch.size())*12,D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&locations,nullptr))) return false;
        float* out=nullptr;
        if (FAILED(locations->Lock(0,0,reinterpret_cast<void**>(&out),0))) return false;
        for (const auto& r:batch) {
            *out++=r.x+.5f; *out++=r.y+.5f; *out++=r.z;
        }
        dirty=FAILED(locations->Unlock());
        return !dirty;
    }
    bool set(IDirect3DDevice9* d,const UnitMotion::RingView* frame,const std::wstring& root) {
        batch.clear();
        RingHooks::enabled=0;
        if (!frame) return true;
        if (root.empty() || frame->width<=0 || frame->height<=0 || !(frame->step>0) ||
            frame->count>65536 || (frame->count && !frame->rings)) return false;
        source=root+L"selection.rng";
        width=frame->width; height=frame->height; step=frame->step; wrap=frame->wrap;
        if (frame->count) batch.assign(frame->rings,frame->rings+frame->count);
        dirty=true;
        if (!prepare(d) || !RingHooks::install()) {
            batch.clear();
            return false;
        }
        RingHooks::enabled=1;
        return true;
    }
    void draw(IDirect3DDevice9* d,const float* clip,const MapSurface& surface) {
        if (batch.empty() || !prepare(d)) return;
        const auto& field=surface.field;
        const float grid[]={float(width),float(height),step,surface.borders.coast.sea};
        const float inv[]={field.tw ? 1.f/field.tw : 0,field.th ? 1.f/field.th : 0,
                           wrap&1 ? 1.f : 0.f,wrap&2 ? 1.f : 0.f};
        const double now=GetTickCount64()*.001;
        const float mode[]={surface.texture && field.valid(width,height) ? 1.f : 0.f,
            float(fmod(now,seconds[0])/seconds[0]),float(fmod(now,seconds[1])/seconds[1]),0};
        const DWORD z=D3DVERTEXTEXTURESAMPLER0;
        d->SetTexture(z,field.terrain);
        d->SetTexture(z+1,poses);
        for (DWORD s:{z,z+1,DWORD(1)}) {
            const DWORD filter=s==1 ? D3DTEXF_LINEAR : D3DTEXF_POINT;
            d->SetSamplerState(s,D3DSAMP_MINFILTER,filter);
            d->SetSamplerState(s,D3DSAMP_MAGFILTER,filter);
            d->SetSamplerState(s,D3DSAMP_MIPFILTER,s==1 ? D3DTEXF_LINEAR : D3DTEXF_NONE);
            d->SetSamplerState(s,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP);
            d->SetSamplerState(s,D3DSAMP_ADDRESSV,D3DTADDRESS_CLAMP);
            d->SetSamplerState(s,D3DSAMP_SRGBTEXTURE,FALSE);
        }
        d->SetStreamSource(0,mesh,0,32);
        d->SetIndices(indices);
        d->SetStreamSourceFreq(1,D3DSTREAMSOURCE_INSTANCEDATA|1);
        d->SetVertexDeclaration(decl);
        d->SetVertexShader(vs);
        d->SetPixelShader(ps);
        d->SetVertexShaderConstantF(0,clip,4);
        d->SetVertexShaderConstantF(7,grid,1);
        d->SetVertexShaderConstantF(8,inv,1);
        d->SetVertexShaderConstantF(12,mode,1);
        d->SetRenderState(D3DRS_ZENABLE,TRUE);
        d->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL);
        d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE);
        d->SetRenderState(D3DRS_ALPHATESTENABLE,FALSE);
        d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE);
        d->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE);
        d->SetRenderState(D3DRS_BLENDOP,D3DBLENDOP_ADD);
        d->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA);
        d->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
        auto layer=[&](UINT index,UINT end,UINT image,UINT offset,UINT count) {
            d->SetTexture(1,textures[image]);
            d->SetStreamSource(1,locations,offset*12,12);
            d->SetStreamSourceFreq(0,D3DSTREAMSOURCE_INDEXEDDATA|count);
            const UINT n=first[end]-first[index];
            d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,first[index],n,first[index],n/3);
        };
        const UINT dots=batch[0].style;
        const UINT selected=dots>=1 && dots<=3 ? 1 : 0;
        if (selected) {
            layer(0,1,0,0,1);
            layer(dots,dots+1,1,0,1);
        }
        if (batch.size()>selected) layer(4,6,2,selected,UINT(batch.size())-selected);
        d->SetStreamSourceFreq(0,1);
        d->SetStreamSourceFreq(1,1);
        d->SetTexture(z+1,nullptr);
    }
};
