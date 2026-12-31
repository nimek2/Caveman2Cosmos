#pragma once
#include "globePS.h"
#include "globeRoutesPS.h"
#include "globeBordersPS.h"

// BtS chooses the zoom level *before* it notifies the globe layers. Keep
// its camera interpolation and normal zoom level, including for wheel input.
// Only a bridge with a complete terrain surface may take over these calls.
namespace LandscapeCache { namespace Globe {
    using Grid::exclusive;
    static bool ready=false,round=false;
    static float distance=0,pending=0,fov=0;
    static bool __fastcall draw(const BYTE* manager);

    // BtS snaps requested zoom out of a band around the old texture
    // transition. Give that interval an empty upper bound while we own it.
    __declspec(naked) static void upperLimit() {
        __asm {
            cmp byte ptr [ready],0
            je nativeLimit
            fldz
            ret
        nativeLimit:
            mov eax,0x42f9a0
            jmp eax
        }
    }

    // At the far side of the sky threshold the next fader would select
    // partial (4) or full (8) globe. Distance was spilled at [esp+10h].
    __declspec(naked) static void selectZoom() {
        __asm {
            cmp byte ptr [ready],0
            je nativeZoom
            mov eax,[esp+0x14]
            mov dword ptr [pending],eax
            add esp,4
            mov eax,0x447c52
            jmp eax
        nativeZoom:
            mov eax,0x41b7f0
            jmp eax
        }
    }
    // All paths converge here, including a direct jump back to close zoom.
    __declspec(naked) static void finishZoom() {
        __asm {
            mov eax,dword ptr [pending]
            mov dword ptr [distance],eax
            mov dword ptr [pending],0
            mov eax,0x447d30
            jmp eax
        }
    }
    // The exclusive scene owns both the globe and the flat overlays.
    // Mixed rendering retains the independent overlays on the flat map.
    __declspec(naked) static void updateGlobe() {
        __asm {
            cmp byte ptr [exclusive],0
            jne skipLayers
            cmp byte ptr [ready],0
            je nativeUpdate
            cmp dword ptr [distance],0
            jne skipLayers
            ret 4
        skipLayers:
            add esp,8
            mov eax,0x4580cb
            jmp eax
        nativeUpdate:
            mov eax,0x4694e0
            jmp eax
        }
    }
    // Replace the whole world pass, before the first wrapped camera, object
    // queue or city billboard. The interface pass still runs afterwards.
    static void __fastcall drawFlat(const BYTE* manager) { MapMarkers::flat(manager); }
    __declspec(naked) static void renderWorld() {
        __asm {
            mov ecx,[esp+4]
            call draw
            test al,al
            jz nativeWorld
            ret 4
        nativeWorld:
            push dword ptr [esp+4]
            mov eax,0x45cc70
            call eax
            mov ecx,[esp+4]
            call drawFlat
            ret 4
        }
    }

    static bool install() {
        const BYTE* image=reinterpret_cast<const BYTE*>(GetModuleHandleW(nullptr));
        const Site hooks[]={
            {0x42bfba,0x42f9a0,"\x69\xb1\x00\xd9\x1c\x24","\xd9\x5c\x24\x04\x83\xc4\x04",UINT(upperLimit)},
            {0x447c2f,0x41b7f0,"\x28\xbe\x03\x00\x00\x00","\xd9\x44\x24\x10\x8b\x40\x20",UINT(selectZoom)},
            {0x447d1f,0x447d30,"\xc6\x01\xeb\xd7\x8b\xf7","\x5f\x5e\x5d\x5b\x59\xc3\xcc",UINT(finishZoom)},
            {0x458029,0x4694e0,"\x7c\x24\x14\x74\x06\x57","\xe8\x6d\xd6\x00\x00\x8b\x48",UINT(updateGlobe)},
            {0x45cb93,0x45cc70,"\x8d\x54\xcc\x45\x00\x56","\xeb\x23\x56\xe8\xd0\x00\x00",UINT(renderWorld)}
        };
        // Check both original paths and the two branch destinations, including
        // stack cleanup, the zoom dispatch table and the camera member offsets.
        if (UINT(image)!=0x400000 ||
            !imageRange(image,reinterpret_cast<const void*>(0xc8717c),sizeof(float),dataRead) ||
            !imageRange(image,reinterpret_cast<const void*>(0xc8733c),sizeof(void*),dataRead) ||
            !matchesCode(image,0x42bfc6,"\xd9\x44\x24\x0c\xd8\x54\x24\x04\xdf\xe0\xf6\xc4\x01\x75\x24\xd8\x14\x24\xdf\xe0\xf6\xc4\x41\x7a\x1a\xd8\x9b\xf0\x01\x00\x00") ||
            !matchesCode(image,0x42f9a0,"\x83\xec\x08\xa1\x7c\x71\xc8\x00\x89\x04\x24\xff\x15\x5c\x19\xbc\x00\x8b\xc8\xff\x15\x88\x1c\xbc\x00") ||
            !matchesCode(image,0x42fa3f,"\xd8\x0c\x24\x83\xc4\x08\xc3") ||
            !matchesCode(image,0x42f964,"\xa1\x7c\x71\xc8\x00\xd8\x4c\x24\x08") ||
            !matchesCode(image,0x447b60,"\x51\x8b\x0d\x3c\x73\xc8\x00\x53\x55\x56\x57\x8b\xf8\x8b\x41\x08\xd9\x80\x3c\x01\x00\x00\x05\x3c\x01\x00\x00\x80\xb9\xb8\x00\x00\x00\x00\xd8\x60\x40\xd9\x40\x04\x8b\x2f\xd8\x60\x44\xd9\x40\x08\xd8\x60\x48") ||
            !matchesCode(image,0x447ba3,"\xd9\xfa\xdd\xdb\xdd\xd8\xdd\xd8\xd9\x5c\x24\x10") ||
            !matchesCode(image,0x447c10,"\xbe\x01\x00\x00\x00\xe8\xd6\x3b\xfd\xff\xd9\x44\x24\x10\x8b\x40\x20\xd8\x18\xdf\xe0\xf6\xc4\x05\x7b\x28") ||
            !matchesCode(image,0x41b7f0,"\x8b\x47\x04\x83\x3c\xb0\x00\x75\x24") ||
            !matchesCode(image,0x447c3b,"\xd8\x18\xdf\xe0\xf6\xc4\x05\x7a\x07\xbb\x04\x00\x00\x00\xeb\x0c\xbb\x08\x00\x00\x00\xeb\x05\xbb\x02\x00\x00\x00\x3b\xdd\x0f\x84\xbe\x00\x00\x00") ||
            !matchesCode(image,0x447ce4,"\x53\x55\x89\x1f\xe8\xb3\xd9\x01\x00\xe8\xce\xda\x01\x00") ||
            !matchesCode(image,0x4657c0,"\x83\x7c\x24\x08\x08\x56\x57\x8b\xf8") ||
            !matchesCode(image,0x447d30,"\x6a\xff\x68\x80\x50\xa2\x00\x64\xa1\x00\x00\x00\x00") ||
            !matchesCode(image,0x457f5b,"\xe8\x60\xfa\xfe\xff\xe8\xfb\xfb\xfe\xff") ||
            !matchesCode(image,0x45801a,"\x8b\x8e\x98\x00\x00\x00\x85\xc9\x8b\x7c\x24\x14\x74\x06\x57") ||
            !matchesCode(image,0x4694e0,"\x64\xa1\x00\x00\x00\x00\x6a\xff\x68\x16\x00\xa5\x00") ||
            !matchesCode(image,0x469a4b,"\x5d\x81\xc4\x34\x02\x00\x00\xc2\x04\x00") ||
            !matchesCode(image,0x4656a0,"\x6a\xff\x68\x0b\xfd\xa3\x00\x64\xa1\x00\x00\x00\x00") ||
            !matchesCode(image,0x458066,"\xe8\x55\xf9\xfe\xff\x83\x38\x04\x74\x5b\xe8\x4b\xf9\xfe\xff\x83\x38\x08\x74\x51") ||
            !matchesCode(image,0x4580cb,"\xe8\xc0\x21\x00\x00\x53\x8b\xfe") ||
            !matchesCode(image,0x45a290,"\x83\xec\x08\x57\xff\x15\x5c\x19\xbc\x00") ||
            !matchesCode(image,0x4479c0,"\x6a\xff\x68\x0b\xfd\xa3\x00\x64\xa1\x00\x00\x00\x00") ||
            !matchesCode(image,0x45cb78,"\xe8\x43\xae\xfe\xff\x8b\x00\x83\xf8\x08\x77\x39\x0f\xb6\x88\x64\xcc\x45\x00\xff\x24\x8d\x54\xcc\x45\x00") ||
            !matchesCode(image,0x45cc54,"\x92\xcb\x45\x00\x9a\xcb\x45\x00\xb2\xcb\x45\x00\xbd\xcb\x45\x00\x00\x00\x00\x03\x01\x03\x03\x03\x02") ||
            !matchesCode(image,0x45cc70,"\x55\x8b\xec\x83\xe4\xf8\x6a\xff\x68\x59\xb2\xa2\x00") ||
            !matchesCode(image,0x45cc93,"\x8b\x75\x08\x8b\x86\x8c\x00\x00\x00\x33\xdb\x3b\xc3\x57") ||
            !matchesCode(image,0x45d419,"\x5b\x8b\xe5\x5d\xc2\x04\x00")) return false;
        constexpr UINT pages[]={0x42b000,0x447000,0x458000,0x45c000};
        return redirectSites(image,hooks,pages);
    }

    static bool installOnce() {
        static const bool installed=install();
        return installed;
    }

    static bool open(Device& d) {
        MapGround& g=d.ground;
        MapSurface& s=d.surface;
        if (!enabled || !Grid::active || !g.active || !g.apply || d.terrain.lost || d.terrain.disabled ||
            !s.texture || s.w!=g.w || s.h!=g.h || !s.borders.active || !s.borders.allViews ||
            !s.models.objects.network || !s.field.terrain) return false;
        auto shader=[&](IDirect3DPixelShader9*& slot,const BYTE* bytes) {
            return slot || SUCCEEDED(d.actual->CreatePixelShader(reinterpret_cast<const DWORD*>(bytes),&slot));
        };
        return shader(g.globe,globePS) && shader(g.globeBorders,globeBordersPS) && shader(g.globeRoutes,globeRoutesPS);
    }

    static bool project(Device& device,const float* target) {
        IDirect3DDevice9* d=device.actual;
        MapGround& g=device.ground;
        MapSurface& s=device.surface;
        MapBorders& b=s.borders;
        MapWater& water=b.coast.water;
        D3DVIEWPORT9 vp;
        if (FAILED(d->GetViewport(&vp)) || !vp.Width || !vp.Height ||
            !s.field.upload(d,g.w,g.h) || !g.upload() || FAILED(g.apply->Apply())) return false;
        const float w=float(g.w),h=float(g.h),aspect=float(vp.Width)/vp.Height;
        const float x=target[0]/plotSize+w*.5f,y=target[1]/plotSize+h*.5f;
        // Start tangent to the top-down terrain camera. Grow curvature
        // continuously until one circumference spans the wrapped map.
        const float farPlane=*reinterpret_cast<const float*>(0xc8717c);
        const float t=std::clamp((distance-10000.f)/(std::max)(1.f,farPlane-10000.f),0.f,1.f);
        const float blend=t*t*(3-2*t),bend=round ? blend : 0.f;
        const float radius=w/6.2831853f;
        // The configured FOV is adjusted for the display by BtS. Match
        // the actual focal length at handoff, including translated cameras.
        const auto& view=g.patches;
        const float* c=view.previous;
        const float focal=sqrtf(c[0]*c[0]+c[1]*c[1]+c[2]*c[2])*aspect;
        const float nearSpan=10000.f/plotSize*(view.cached && c[14]!=0 && focal>0 ? 1/focal : tanf(fov*.008726646f));
        const float fit=round ? radius/.72f : (std::max)(w/aspect,h)*.54f;
        const float span=nearSpan+((std::max)(fit,nearSpan)-nearSpan)*t;
        const float vertical=bend*((1-bend)/radius+bend*3.14159265f/h);
        const float tilt=(y-h*.5f)*vertical;
        const float constants[]={
            1/w,1/h,1,h,
            water.layers[0],water.layers[1],water.layers[2],water.layers[3],
            water.layers[4],water.layers[5],water.layers[6],water.image ? water.layers[7] : 0.f,
            x,y,bend/radius,vertical, w,h,span,float(s.wrap),
            sinf(tilt),cosf(tilt),bend,1/plotSize,
            -1,0,0,MapSurface::explored,
            1.f/s.field.tw,1.f/s.field.th,b.coast.sea,water.elapsed()};
        struct Vertex { float x,y,z,rhw,u,v; };
        const float left=float(vp.X)-.5f,top=float(vp.Y)-.5f,right=left+vp.Width,bottom=top+vp.Height;
        // BtS moves the optical centre up to leave room for the HUD.
        // Project the forward vector through the last world camera; the
        // translation of a wrapped copy cancels out of this dot product.
        const float shift=view.cached && c[14]!=0 ? c[4]*c[12]+c[5]*c[13]+c[6]*c[14] : 0.f;
        const Vertex quad[]={{left,top,0,1,-aspect,1-shift},{right,top,0,1,aspect,1-shift},
                             {left,bottom,0,1,-aspect,-1-shift},{right,bottom,0,1,aspect,-1-shift}};
        auto pass=[&](IDirect3DPixelShader9* shader) {
            return SUCCEEDED(d->SetPixelShader(shader)) &&
                SUCCEEDED(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,quad,sizeof(Vertex)));
        };
        auto sample=[&](DWORD n,IDirect3DTexture9* tex,bool linear,bool wrap) {
            const DWORD filter=linear ? D3DTEXF_LINEAR : D3DTEXF_POINT;
            return SUCCEEDED(d->SetTexture(n,tex)) &&
                SUCCEEDED(d->SetSamplerState(n,D3DSAMP_MAGFILTER,filter)) &&
                SUCCEEDED(d->SetSamplerState(n,D3DSAMP_MINFILTER,filter)) &&
                SUCCEEDED(d->SetSamplerState(n,D3DSAMP_MIPFILTER,D3DTEXF_NONE)) &&
                SUCCEEDED(d->SetSamplerState(n,D3DSAMP_ADDRESSU,wrap ? (s.wrap&1 ? D3DTADDRESS_WRAP : D3DTADDRESS_BORDER) : D3DTADDRESS_CLAMP)) &&
                SUCCEEDED(d->SetSamplerState(n,D3DSAMP_ADDRESSV,wrap ? (s.wrap&2 ? D3DTADDRESS_WRAP : D3DTADDRESS_BORDER) : D3DTADDRESS_CLAMP)) &&
                SUCCEEDED(d->SetSamplerState(n,D3DSAMP_BORDERCOLOR,0)) &&
                SUCCEEDED(d->SetSamplerState(n,D3DSAMP_SRGBTEXTURE,FALSE));
        };
        if (FAILED(d->SetStreamSourceFreq(0,1)) || FAILED(d->SetStreamSourceFreq(1,1)) ||
            FAILED(d->SetVertexShader(nullptr)) || FAILED(d->SetFVF(D3DFVF_XYZRHW|D3DFVF_TEX1)) ||
            FAILED(d->SetRenderState(D3DRS_ZENABLE,FALSE)) || FAILED(d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE)) ||
            FAILED(d->SetRenderState(D3DRS_STENCILENABLE,FALSE)) ||
            FAILED(d->SetRenderState(D3DRS_COLORWRITEENABLE,15)) ||
            FAILED(d->SetPixelShaderConstantF(0,constants,8)) ||
            !sample(0,s.field.terrain,false,false) || !sample(7,s.texture,false,true) ||
            !sample(9,water.image,true,false) ||
            FAILED(d->SetSamplerState(9,D3DSAMP_ADDRESSU,D3DTADDRESS_WRAP)) ||
            FAILED(d->SetSamplerState(9,D3DSAMP_ADDRESSV,D3DTADDRESS_WRAP)) || !pass(g.globe)) return false;
        const float phase[]={1/w,1/h,-6.2831853f*(GetTickCount()%5000)*.0002f,0};
        const bool ok=SUCCEEDED(d->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE)) &&
            SUCCEEDED(d->SetRenderState(D3DRS_BLENDOP,D3DBLENDOP_ADD)) &&
            SUCCEEDED(d->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA)) &&
            SUCCEEDED(d->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA)) &&
            SUCCEEDED(d->SetRenderState(D3DRS_SEPARATEALPHABLENDENABLE,FALSE)) &&
            SUCCEEDED(d->SetPixelShaderConstantF(0,phase,1)) &&
            sample(0,s.texture,false,true) && pass(g.globeRoutes) &&
            sample(1,s.models.objects.network,false,true) && sample(2,b.sheets,false,false) &&
            sample(3,b.masks,true,false) && sample(4,b.palette,false,false) && pass(g.globeBorders);
        if (ok && MapMarkers::overlay) {
            const MapMarkers::Overlay::View camera={x,y,span,bend,vertical,tilt,shift,t};
            MapMarkers::overlay->draw(device,target,&camera);
        }
        return ok;
    }

    static bool __fastcall draw(const BYTE* manager) {
        if (!Grid::exclusive && !distance) return false;
        if (!manager || !Grid::scene) return Grid::exclusive;
        if (*reinterpret_cast<BYTE* const*>(manager+0x8c)!=Grid::scene) return false;
        Device* d=surfaceDevice;
        if (!d || d->terrain.lost || !Grid::active) return Grid::exclusive;
        Guard guard(d->cs);
        const BYTE* camera=*reinterpret_cast<const BYTE* const*>(manager+8);
        IDirect3DStateBlock9* saved=nullptr;
        if (!camera || FAILED(d->actual->CreateStateBlock(D3DSBT_ALL,&saved))) return Grid::exclusive;
        bool drawn=false;
        if (distance && ready && open(*d))
            drawn=project(*d,reinterpret_cast<const float*>(camera+0x17c));
        if (!drawn && Grid::exclusive && d->ground.active)
            drawMap(*d,camera);
        saved->Apply();
        saved->Release();
        return drawn || Grid::exclusive;
    }
} }

// Version 1: mode 0 releases the scene, 1 keeps a flat map, 2 allows a sphere.
// Called by the graphics thread after the active team's surface is current.
extern "C" __declspec(dllexport) unsigned __cdecl C2CMapGlobe1(int mode,float angle) {
    namespace G=LandscapeCache::Globe;
    Device* d=surfaceDevice;
    if (d && mode && angle>0 && angle<180 && LandscapeCache::installed) {
        Guard guard(d->cs);
        if (G::installOnce() && G::open(*d)) {
            G::ready=true;
            G::round=mode==2;
            G::fov=angle;
            return G::distance>0 ? 2 : 1;
        }
    }
    G::ready=false;
    G::distance=G::pending=0;
    return 0;
}
