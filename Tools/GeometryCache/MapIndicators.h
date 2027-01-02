#pragma once
#include "indicatorsVS.h"
#include "indicatorsPS.h"

static bool __fastcall sampleIndicator(const float* point,const void* land,float* z);
// The scene passes the height field in EAX and position in ECX.
// Keep the original arguments intact for the native fallback.
__declspec(naked) static void indicatorHeight() {
    __asm {
        push eax
        push ecx
        sub esp,4
        mov edx,eax
        push esp
        call sampleIndicator
        test al,al
        jz nativeHeight
        fld dword ptr [esp]
        add esp,12
        ret 4
    nativeHeight:
        add esp,4
        pop ecx
        pop eax
        push 0x4b7d80
        ret
    }
}
// Layer icons, messages and SELECTION share the same indicator pass.
// The latter two can appear without a layer change. BtS owns layout,
// hit regions and help text, and supplies the angle, tint and button UVs.
struct MapIndicators {
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9 *icon=nullptr,*arrow=nullptr;
    ~MapIndicators() {
        MapModels::release(vs);
        MapModels::release(icon);
        MapModels::release(arrow);
    }

    void open(IDirect3DDevice9* d) {
        if (vs) return;
        if (FAILED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(indicatorsPS),&icon)) ||
            FAILED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(globeOverlayPS),&arrow)) ||
            FAILED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(indicatorsVS),&vs))) {
            MapModels::release(icon);
            MapModels::release(arrow);
            return;
        }
        using namespace LandscapeCache;
        static const bool installed=[]() {
            const auto image=reinterpret_cast<const BYTE*>(GetModuleHandleW(nullptr));
            const Site calls[]={{0x497eef,0x4b7d80,"\x60\x53\x8d\x4c\x24\x48","\xd9\x44\x24\x60\xd8\xd9\xdf",UINT(indicatorHeight)}};
            const UINT pages[]={0x497000};
            return imageRange(image,reinterpret_cast<const void*>(0xc8733c),4,dataRead) &&
                matchesCode(image,0x497ec5,"\xa1\x3c\x73\xc8\x00\x89\x4c\x24\x44\x89\x54\x24\x48\xc7\x44\x24\x4c\x00\x00\x00\x00\x8b\x80\x8c\x00\x00\x00\x8b\x48\x2c\x8b\x40\x04\x89\x4c\x24\x60") &&
                matchesCode(image,0x497ef4,"\xd9\x44\x24\x60\xd8\xd9\xdf\xe0\xf6\xc4\x41\x75\x06\xdd\xd8\xd9\x44\x24\x60\xd9\x5c\x24\x4c") &&
                matchesCode(image,0x4b7d80,"\x83\xec\x0c\x55\x8b\x28\x85\xed\x74\x67\x8b\x11\x53\x8b\x58\x54\x89\x54\x24\x08") &&
                matchesCode(image,0x4b7de7,"\x5f\x5e\x5b\x5d\x83\xc4\x0c\xc2\x04\x00") &&
                redirectSites(image,calls,pages);
        }();
        if (!installed) {
            MapModels::release(vs);
            MapModels::release(icon);
            MapModels::release(arrow);
        }
    }

    bool draw(IDirect3DDevice9* d,UINT count,UINT faces) const {
        const bool pointer=count==3;
        DWORD fvf;
        if (!vs || (!pointer && count!=4) || faces!=count-2 ||
            FAILED(d->GetFVF(&fvf)) || fvf!=(D3DFVF_XYZ|(pointer ? D3DFVF_TEX1 : D3DFVF_TEX2))) return false;
        auto stage=[&](UINT n,D3DTEXTURESTAGESTATETYPE key,DWORD value) {
            DWORD actual;
            return SUCCEEDED(d->GetTextureStageState(n,key,&actual)) && actual==value;
        };
        if (pointer) {
            if (MapPass::fixedLayers(d)!=1) return false;
        } else {
            IDirect3DVertexShader9* vertex=nullptr;
            IDirect3DPixelShader9* pixel=nullptr;
            if (FAILED(d->GetVertexShader(&vertex))) return false;
            if (vertex) { vertex->Release(); return false; }
            if (FAILED(d->GetPixelShader(&pixel))) return false;
            if (pixel) { pixel->Release(); return false; }
            if (!stage(0,D3DTSS_COLOROP,D3DTOP_MODULATE) || !stage(0,D3DTSS_COLORARG2,D3DTA_TFACTOR) ||
                !stage(0,D3DTSS_ALPHAOP,D3DTOP_SELECTARG1) || !stage(1,D3DTSS_COLOROP,D3DTOP_BLENDCURRENTALPHA) ||
                !stage(1,D3DTSS_TEXCOORDINDEX,1) || !stage(2,D3DTSS_COLOROP,D3DTOP_SELECTARG1) ||
                !stage(2,D3DTSS_COLORARG1,D3DTA_CURRENT) || !stage(2,D3DTSS_ALPHAOP,D3DTOP_SELECTARG1) ||
                !stage(2,D3DTSS_TEXCOORDINDEX,0) || !stage(3,D3DTSS_COLOROP,D3DTOP_DISABLE)) return false;
        }
        D3DMATRIX matrices[3];
        DWORD tint;
        D3DMATERIAL9 mat;
        if (FAILED(d->GetTransform(D3DTS_PROJECTION,matrices+2)) || matrices[2]._44!=1 ||
            FAILED(d->GetTransform(D3DTS_WORLD,matrices)) || matrices[0]._32!=-1 ||
            FAILED(d->GetTransform(D3DTS_VIEW,matrices+1)) || matrices[1]._23!=1 ||
            FAILED(d->GetMaterial(&mat)) || FAILED(d->GetRenderState(D3DRS_TEXTUREFACTOR,&tint))) return false;
        const float color[]={pointer ? mat.Emissive.r : ((tint>>16)&255)/255.f,
            pointer ? mat.Emissive.g : ((tint>>8)&255)/255.f,
            pointer ? mat.Emissive.b : (tint&255)/255.f,mat.Diffuse.a};
        float previous[13*4];
        if (FAILED(d->GetVertexShaderConstantF(0,previous,13))) return false;
        const bool drawn=SUCCEEDED(d->SetVertexShader(vs)) && SUCCEEDED(d->SetPixelShader(pointer ? arrow : icon)) &&
            SUCCEEDED(d->SetVertexShaderConstantF(0,&matrices[0]._11,12)) &&
            SUCCEEDED(d->SetVertexShaderConstantF(12,color,1)) &&
            SUCCEEDED(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,count,0,faces));
        d->SetVertexShaderConstantF(0,previous,13);
        d->SetPixelShader(nullptr);
        d->SetVertexShader(nullptr);
        return drawn;
    }
};
