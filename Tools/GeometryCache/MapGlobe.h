#pragma once
#include "globePS.h"
#include "globeSinglePS.h"
#include "globeSkyVS.h"
#include "globeCapVS.h"

#include "GlobeGrid.h"

// Reuse the current overview texture, light maps, per-view camera and fades.
struct MapGlobe {
    IDirect3DPixelShader9 *single=nullptr,*layered=nullptr;
    static bool supportedGrid() {
        using namespace LandscapeCache;
        const BYTE* image=reinterpret_cast<const BYTE*>(GetModuleHandleW(nullptr));
        return UINT(image)==0x400000 &&
            imageRange(image,reinterpret_cast<const void*>(0xc871c8),5*sizeof(float),dataRead) &&
            imageRange(image,reinterpret_cast<const void*>(0xae6be4),36,dataRead) &&
            *reinterpret_cast<const UINT*>(0xae6be4+4)==0x465d20 &&
            *reinterpret_cast<const UINT*>(0xae6be4+8)==0x465d40 &&
            *reinterpret_cast<const UINT*>(0xae6bfc+4)==0x465c90 &&
            *reinterpret_cast<const UINT*>(0xae6bfc+8)==0x465cc0 &&
            matchesCode(image,0x465d20,"\x8b\x44\x24\x04\x8b\x4c\x24\x08\xc7\x00\x01\x00\x00\x00\xc7\x01\x01\x00\x00\x00\xc2\x08\x00") &&
            matchesCode(image,0x450090,"\x83\xec\x14\x56\x57\x8b\x7c\x24\x20\x8b\xf1\x3b\x7e\x08\x75\x14\x8b\x44\x24\x24\x50\x6a\x00\xe8\xe4\xff\xff\xff") &&
            matchesCode(image,0x4500b4,"\x53\x8b\x5c\x24\x28\x85\xdb\x75\x15\x8b\x4e\x0c\x51\x57\x8b\xce\xe8\xc7\xff\xff\xff") &&
            matchesCode(image,0x4500e7,"\x8b\x4e\x5c\x8b\x11\x8d\x44\x24\x24\x50\x8d\x44\x24\x18\x50\xff\x52\x04") &&
            matchesCode(image,0x45021e,"\x8d\x47\x05\xd9\x5c\x24\x1c\xf7\xf1\x8d\x43\x05\x39\x44\x24\x24") &&
            matchesCode(image,0x450240,"\x8b\x4e\x5c\x8b\x11\x55\x8b\x28\x53\x57\xff\x52\x08") &&
            matchesCode(image,0x451ce5,"\x8b\xce\xe8\xa4\xe3\xff\xff") &&
            matchesCode(image,0x4513c5,"\x8b\xce\xe8\xc4\xec\xff\xff") &&
            matchesCode(image,0x4515f5,"\xe8\xd6\xec\xff\xff\xd8\x4e\x14\x83\xc4\x08") &&
            matchesCode(image,0x450ce5,"\xe8\xe6\xf5\xff\xff\xd8\x4e\x10\x83\xc4\x08") &&
            matchesCode(image,0x4502d0,"\xdb\x44\x24\x04\xd9\x44\x24\x08\xdc\x0d\x10\x68\xb1\x00\xdd\x05\x08\x68\xb1\x00") &&
            matchesCode(image,0x8f5d40,"\x83\xec\x08\xd9\x44\x24\x0c\xd9\xfb\xd9\x5c\x24\x04\xd9\x1c\x24") &&
            matchesCode(image,0x8f5d90,"\x83\xec\x08\xd9\x44\x24\x0c\xd9\xfb\xd9\x5c\x24\x04\xd9\x1c\x24") &&
            matchesCode(image,0x4503ef,"\x8b\x74\x24\x44\x89\x46\x5c\x8b\x44\x24\x48\x89\x4e\x08\x8b\x4c\x24\x4c\x89\x56\x0c\x8b\x54\x24\x58\x89\x46\x10\x8a\x44\x24\x54\x57\x89\x4e\x14\x89\x56\x18\x89\x76\x04") &&
            matchesCode(image,0x4666a3,"\x8b\x46\x10\x8b\xd3\x8b\xcf\xd9\x1c\x24\x50\xe8\x1d\x9d\xfe\xff\x8b\x46\x0c") &&
            matchesCode(image,0x451d80,"\x8b\x7e\x60\x8b\x8f\xb4\x00\x00\x00\x8b\x41\x20\x8b\x11") &&
            matchesCode(image,0x451d25,"\x8b\x46\x08\x8b\x4e\x60\x8b\x91\xb4\x00\x00\x00\x8b\x4a\x24") &&
            matchesCode(image,0x45029e,"\xd9\x46\x1c\xd8\x4e\x18\x5e\xd8\x05\x80\x67\xb1\x00") &&
            matchesCode(image,0x45158f,"\xd9\x05\xc8\x71\xc8\x00\xdc\x0d\x90\x69\xb1\x00") &&
            matchesCode(image,0x46662e,"\x8b\x46\x0c\x8b\x4c\x24\x24") &&
            matchesCode(image,0x466645,"\xe8\x86\x9d\xfe\xff") &&
            matchesCode(image,0x4503d0,"\x6a\xff\x64\xa1\x00\x00\x00\x00\x68\x4c\x55\xa2\x00\x50") &&
            matchesCode(image,0x465c90,"\x8b\x41\x0c\x8b\x50\x04\x8b\x52\x50\x2b\x50\x30\x8b\x44\x24\x04\x89\x10\x8b\x49\x0c\x8b\x51\x04\x8b\x42\x54\x2b\x41\x34\x8b\x4c\x24\x08\x89\x01\xc2\x08\x00") &&
            matchesCode(image,0x465cc0,"\x8b\x41\x0c\x8b\x50\x30\x56\x8b\x70\x34\xd1\xea\x03\x54\x24\x08\x57\x8b\x78\x04\x8b\x47\x50\xd1\xee\x03\x74\x24\x10\x3b\xd0\x73\x10\x3b\x77\x54\x73\x0b\x0f\xaf\xc6\x03\x47\x58\x8a\x04\x10\xeb\x02") &&
            matchesCode(image,0x465cf3,"\x8b\x51\x0c\x8b\x52\x04\xd9\x42\x4c\x0f\xb6\xc0\xd8\x49\x04\x89\x44\x24\x10\x5f\x5e\xdb\x44\x24\x08\xde\xc9\xd8\x41\x08\xc2\x08\x00") &&
            matchesCode(image,0x465d40,"\xd9\x41\x04\xc2\x08\x00") &&
            matchesCode(image,0x465eb1,"\xa1\x3c\x73\xc8\x00\x56\x8b\xb0\x98\x00\x00\x00\x8b\x4e\x08") &&
            matchesCode(image,0x9061cb,"\x66\x8b\x74\x24\x08\x83\xe2\x3f\x66\x3b\xf2\x73\x11\x0f\xb7\x49\x0c\x0f\xb7\xd6\x0f\xaf\xca") &&
            matchesCode(image,0x4665f7,"\xc7\x00\xfc\x6b\xae\x00\x89\x48\x0c\x89\x50\x08\xc7\x40\x04\x00\x00\x80\x3f") &&
            matchesCode(image,0x466658,"\x8b\x4c\x24\x2c\xc7\x00\xe4\x6b\xae\x00\x89\x48\x04") &&
            matchesCode(image,0x4515c0,"\xe8\xfb\x0b\x00\x00") &&
            matchesCode(image,0x4521c0,"\xd9\x05\xd8\x71\xc8\x00\xd8\x25\xd4\x71\xc8\x00\xd9\x05\xd0\x71\xc8\x00\xd8\x25\xcc\x71\xc8\x00\xde\xf9");
    }
    static bool lighting(IDirect3DDevice9* d,const D3DMATERIAL9& m,const D3DMATRIX& world,float* out) {
        DWORD ambient=0,lit=0;
        BOOL on=FALSE;
        D3DLIGHT9 light;
        if (FAILED(d->GetRenderState(D3DRS_LIGHTING,&lit)) || !lit ||
            FAILED(d->GetRenderState(D3DRS_AMBIENT,&ambient)) ||
            FAILED(d->GetLightEnable(0,&on)) || !on || FAILED(d->GetLight(0,&light)) ||
            light.Type!=D3DLIGHT_DIRECTIONAL) return false;
        for (UINT i=1;i<8;++i)
            if (SUCCEEDED(d->GetLightEnable(i,&on)) && on) return false;
        const auto& l=light.Direction;
        const float length=sqrtf(l.x*l.x+l.y*l.y+l.z*l.z);
        if (!(length>0)) return false;
        for (UINT i=0;i<3;++i) {
            const float global=((ambient>>(16-i*8))&255)/255.f;
            out[i]=(&m.Emissive.r)[i]+(&m.Ambient.r)[i]*(global+(&light.Ambient.r)[i]);
            out[4+i]=-(l.x*world.m[i][0]+l.y*world.m[i][1]+l.z*world.m[i][2])/length;
            out[8+i]=(&m.Diffuse.r)[i]*(&light.Diffuse.r)[i];
        }
        return true;
    }
    GlobePass::Grid surface,clouds;
    IDirect3DVertexShader9 *vertexShader=nullptr,*skyShader=nullptr,*capShader=nullptr;
    IDirect3DPixelShader9 *gridShader=nullptr,*overlayShader=nullptr;
    bool grids=false;
    void invalidate() {
        surface.clear();
        clouds.clear();
    }
    // Keep the two live texture transforms (including cloud drift) and
    // the lens of each translated camera. Only ordinary 2D UVs are valid.
    static bool coordinates(IDirect3DDevice9* d,UINT stage,UINT uv,float* out) {
        DWORD index,mode;
        if (FAILED(d->GetTextureStageState(stage,D3DTSS_TEXCOORDINDEX,&index)) || index!=uv ||
            FAILED(d->GetTextureStageState(stage,D3DTSS_TEXTURETRANSFORMFLAGS,&mode))) return false;
        D3DMATRIX m={};
        if (mode==D3DTTFF_DISABLE) m._11=m._22=1;
        else if (mode!=D3DTTFF_COUNT2 || FAILED(d->GetTransform(D3DTRANSFORMSTATETYPE(D3DTS_TEXTURE0+stage),&m)))
            return false;
        out[0]=m._11; out[1]=m._21; out[2]=m._31;
        out[4]=m._12; out[5]=m._22; out[6]=m._32;
        return true;
    }
    // Use the game's static sky asset directly. Its triangle strip has
    // no depth test or write and samples the star texture without a UV transform.
    bool drawSky(IDirect3DDevice9* d,INT base,UINT count,UINT triangles,HRESULT& result) {
        DWORD fvf,z,write,index,mode;
        D3DMATERIAL9 mat;
        D3DMATRIX matrices[3];
        if (!skyShader || FAILED(d->GetFVF(&fvf)) || fvf!=(D3DFVF_XYZ|D3DFVF_NORMAL|D3DFVF_TEX1) ||
            FAILED(d->GetRenderState(D3DRS_ZENABLE,&z)) || z ||
            FAILED(d->GetRenderState(D3DRS_ZWRITEENABLE,&write)) || write ||
            FAILED(d->GetTextureStageState(0,D3DTSS_TEXCOORDINDEX,&index)) || index ||
            FAILED(d->GetTextureStageState(0,D3DTSS_TEXTURETRANSFORMFLAGS,&mode)) || mode ||
            FAILED(d->GetMaterial(&mat)) || mat.Emissive.r!=1 || mat.Emissive.g!=1 || mat.Emissive.b!=1 ||
            FAILED(d->GetTransform(D3DTS_WORLD,matrices)) ||
            FAILED(d->GetTransform(D3DTS_VIEW,matrices+1)) ||
            FAILED(d->GetTransform(D3DTS_PROJECTION,matrices+2))) return false;
        IDirect3DStateBlock9* state=nullptr;
        if (FAILED(d->CreateStateBlock(D3DSBT_ALL,&state))) return false;
        const float emission[]={1,1,1,mat.Diffuse.a};
        bool ok=SUCCEEDED(d->SetVertexShader(skyShader)) && SUCCEEDED(d->SetPixelShader(overlayShader)) &&
            SUCCEEDED(d->SetVertexShaderConstantF(0,&matrices[0]._11,12)) &&
            SUCCEEDED(d->SetVertexShaderConstantF(12,emission,1));
        if (ok) {
            result=d->DrawIndexedPrimitive(D3DPT_TRIANGLESTRIP,base,0,count,0,triangles);
            ok=SUCCEEDED(result);
        }
        state->Apply();
        state->Release();
        return ok;
    }
    bool drawGrid(IDirect3DDevice9* d,UINT count,UINT triangles,UINT wrap,float params[][4],HRESULT& result) {
        GlobePass::Grid* grid=nullptr;
        const BYTE* mesh=nullptr;
        for (auto* candidate:{&surface,&clouds}) {
            const auto* p=*reinterpret_cast<const BYTE* const*>(GlobePass::current+(candidate==&surface ? 12 : 16));
            if (!p) continue;
            const auto* dims=reinterpret_cast<const UINT*>(p+8);
            if (count==(dims[0]+1)*(dims[1]+1) && triangles==2*dims[0]*dims[1]) {
                mesh=p;
                if (grid) return false;
                grid=candidate;
            }
        }
        // BtS bends along X for cylindrical and toroidal maps. Only
        // a map that wraps exclusively on Y uses the other orientation.
        if (!grid || !grid->prepare(d,mesh,wrap==2)) return false;
        auto& g=*grid;
        const UINT stride=g.nx+1;
        params[4][0]=1.f/g.nx;
        params[4][1]=1.f/g.ny;
        params[4][2]=g.rise;
        params[4][3]=float(g.vertical);
        bool ok=SUCCEEDED(d->SetFVF(D3DFVF_XYZ)) &&
            SUCCEEDED(d->SetStreamSource(0,g.vertices,0,sizeof(GlobePass::Point))) &&
            SUCCEEDED(d->SetIndices(g.indices)) &&
            SUCCEEDED(d->SetVertexShaderConstantF(21,&g.columns.front().along,stride));
        // Larger maps share one row between consecutive strips. The
        // triangle indices stay absolute and each quad is visited once.
        bool submitted=false;
        for (UINT y=0;ok && y<g.ny;) {
            const UINT rows=(std::min)(g.ny-y,230u-stride);
            params[5][0]=float(stride)-float(y);
            ok=SUCCEEDED(d->SetVertexShaderConstantF(12,params[0],9)) &&
                SUCCEEDED(d->SetVertexShaderConstantF(21+stride,&g.rows[y].along,rows+1));
            if (!ok) { result=E_FAIL; break; }
            result=d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,y*stride,(rows+1)*stride,6*y*g.nx,2*rows*g.nx);
            if (FAILED(result)) break;
            submitted=true;
            y+=rows;
        }
        return submitted;
    }
    bool draw(IDirect3DDevice9* d,IDirect3DPixelShader9* shader,INT base,UINT count,UINT triangles,UINT wrap,HRESULT& result) {
        if (!grids || !shader) return false;
        DWORD fvf;
        if (FAILED(d->GetFVF(&fvf))) return false;
        const bool cap=fvf==(D3DFVF_XYZ|D3DFVF_NORMAL|D3DFVF_DIFFUSE|D3DFVF_TEX2);
        if (cap) {
            DWORD source;
            if (!capShader || shader!=layered || !surface.owner ||
                FAILED(d->GetRenderState(D3DRS_DIFFUSEMATERIALSOURCE,&source)) || source!=D3DMCS_MATERIAL) return false;
        } else if (fvf!=(D3DFVF_XYZ|D3DFVF_NORMAL|D3DFVF_TEX1)) return false;
        D3DMATRIX matrices[3];
        D3DMATERIAL9 mat;
        float params[9][4]={};
        const UINT uv=cap ? 1 : 0;
        if (FAILED(d->GetTransform(D3DTS_WORLD,matrices)) ||
            FAILED(d->GetTransform(D3DTS_VIEW,matrices+1)) ||
            FAILED(d->GetTransform(D3DTS_PROJECTION,matrices+2)) ||
            FAILED(d->GetMaterial(&mat)) || !coordinates(d,0,uv,params[0]) ||
            (shader==layered && !coordinates(d,1,uv,params[2])) ||
            !lighting(d,mat,matrices[0],params[6])) return false;
        params[5][1]=mat.Diffuse.a;
        IDirect3DStateBlock9* state=nullptr;
        if (FAILED(d->CreateStateBlock(D3DSBT_ALL,&state))) return false;
        bool submitted=false;
        if (SUCCEEDED(d->SetVertexShader(cap ? capShader : vertexShader)) &&
            SUCCEEDED(d->SetPixelShader(shader==single ? overlayShader : gridShader)) &&
            SUCCEEDED(d->SetVertexShaderConstantF(0,&matrices[0]._11,12))) {
            // BtS fits each cap to the current rim. Project the joined
            // mesh in place, including the translated copy across the seam.
            if (cap) {
                if (SUCCEEDED(d->SetVertexShaderConstantF(12,params[0],9))) {
                    result=d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,base,0,count,0,triangles);
                    submitted=SUCCEEDED(result);
                }
            } else submitted=drawGrid(d,count,triangles,wrap,params,result);
        }
        state->Apply();
        state->Release();
        return submitted;
    }
    ~MapGlobe() {
        MapModels::release(vertexShader);
        MapModels::release(skyShader);
        MapModels::release(capShader);
        MapModels::release(gridShader);
        MapModels::release(overlayShader);
        MapModels::release(single);
        MapModels::release(layered);
    }
    bool open(IDirect3DDevice9* d) {
        grids=supportedGrid() &&
            (vertexShader || SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(globeVS),&vertexShader))) &&
            (gridShader || SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(globeGridPS),&gridShader))) &&
            (overlayShader || SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(globeOverlayPS),&overlayShader))) &&
            GlobePass::install();
        if (overlayShader && !skyShader)
            d->CreateVertexShader(reinterpret_cast<const DWORD*>(globeSkyVS),&skyShader);
        if (grids && !capShader)
            d->CreateVertexShader(reinterpret_cast<const DWORD*>(globeCapVS),&capShader);
        return (single || SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(globeSinglePS),&single))) &&
            (layered || SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(globePS),&layered)));
    }
    IDirect3DPixelShader9* material(IDirect3DDevice9* d) const {
        // Other globe layers can draw in this interval too. Accept only
        // the stock fixed-function materials, independent of grid size.
        DWORD fvf=0;
        constexpr DWORD mesh=D3DFVF_XYZ|D3DFVF_NORMAL;
        if (FAILED(d->GetFVF(&fvf)) || (fvf!=(mesh|D3DFVF_TEX1) &&
            fvf!=(mesh|D3DFVF_DIFFUSE|D3DFVF_TEX2))) return nullptr;
        IDirect3DVertexShader9* vertex=nullptr;
        if (FAILED(d->GetVertexShader(&vertex))) return nullptr;
        if (vertex) { vertex->Release(); return nullptr; }
        IDirect3DPixelShader9* shader=nullptr;
        if (FAILED(d->GetPixelShader(&shader))) return nullptr;
        if (shader) { shader->Release(); return nullptr; }
        auto state=[&](UINT stage,D3DTEXTURESTAGESTATETYPE key,DWORD expected) {
            DWORD value;
            return SUCCEEDED(d->GetTextureStageState(stage,key,&value)) && value==expected;
        };
        auto modulate=[&](UINT stage,DWORD source,DWORD alpha) {
            return state(stage,D3DTSS_COLOROP,D3DTOP_MODULATE) &&
                state(stage,D3DTSS_COLORARG1,D3DTA_TEXTURE) && state(stage,D3DTSS_COLORARG2,source) &&
                state(stage,D3DTSS_ALPHAOP,alpha) && state(stage,D3DTSS_ALPHAARG1,D3DTA_TEXTURE) &&
                state(stage,D3DTSS_ALPHAARG2,source);
        };
        if (state(1,D3DTSS_COLOROP,D3DTOP_DISABLE))
            return modulate(0,D3DTA_DIFFUSE,D3DTOP_MODULATE) ? single : nullptr;
        return state(2,D3DTSS_COLOROP,D3DTOP_DISABLE) &&
            modulate(0,D3DTA_DIFFUSE,D3DTOP_SELECTARG2) && modulate(1,D3DTA_CURRENT,D3DTOP_MODULATE)
            ? layered : nullptr;
    }
};
