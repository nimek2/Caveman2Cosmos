#pragma once
#include "../../Sources/MapMarkers.h"

// Screen-space overlay following OpenCiv4 MapView::drawOverlay and the
// MapWindow sign pass. Use the mod's CityBar.nif, GameFont and BUG strings.
// Flat and bent views share the same atlas, geometry and selection bounds.
namespace MapMarkers {
    struct Box { float l,b,r,t; };
    struct Sprite { float x,y,w,h; };
    struct Vertex { float x,y,z,w; DWORD color; float u,v; };
    struct Label {
        Item info;
        std::wstring title,size,production,icons;
        std::string button;
        explicit Label(const Item& src) : info(src),title(src.title),
            size(src.size ? src.size : L""),production(src.production ? src.production : L""),
            icons(src.icons ? src.icons : L""),button(src.button ? src.button : "") {
            info.title=info.size=info.production=info.icons=nullptr;
            info.button=nullptr;
            for (char& c:button) {
                if (c=='\\') c='/';
                if (c>='A' && c<='Z') c+=32;
            }
        }
    };

    struct Overlay {
        bool active=false,visible=false;
        int w=0,h=0,selected=-1;
        MapModels::File file;
        IDirect3DTexture9* atlas=nullptr;
        Box boxes[9];
        std::map<wchar_t,Sprite> glyphs;
        std::map<std::string,UINT> buttons;
        std::map<std::string,Sprite> loaded;
        std::map<int,Label> cities;
        std::vector<Label> signs;
        struct Hit { float left,top,right,bottom; int index; };
        std::vector<Hit> hits;
        std::vector<Vertex> vertices;
        ~Overlay() { if (atlas) atlas->Release(); }

        bool load(IDirect3DDevice9* d) {
            struct { char magic[4]; UINT letters,count; } header;
            if (!file.open(L"C2CMapMarkers.bin") || !file.read(&header,sizeof(header)) ||
                memcmp(header.magic,"MRK1",4) || header.letters>65536 || header.count>65536 ||
                !file.read(boxes,sizeof(boxes))) return false;
            for (unsigned i=0;i<header.letters;++i) {
                WORD g[5];
                if (!file.read(g,sizeof(g)) || g[1]+g[3]>528 || g[2]+g[4]>640) return false;
                glyphs[g[0]]={float(g[1]),float(g[2]),float(g[3]),float(g[4])};
            }
            if (!glyphs.count('?') || FAILED(d->CreateTexture(1024,1024,1,0,D3DFMT_A8R8G8B8,
                D3DPOOL_MANAGED,&atlas,nullptr))) return false;
            D3DLOCKED_RECT lock;
            if (FAILED(atlas->LockRect(0,&lock,nullptr,0))) return false;
            bool ok=true;
            for (int i=0;i<1024 && ok;++i) ok=file.read(static_cast<BYTE*>(lock.pBits)+i*lock.Pitch,4096);
            if (FAILED(atlas->UnlockRect(0)) || !ok) return false;
            const DWORD start=file.tell();
            if (start==INVALID_SET_FILE_POINTER || start>MAXDWORD-header.count*4096 || !file.seek(start+header.count*4096)) return false;
            for (unsigned i=0;i<header.count;++i) {
                UINT offset;
                WORD size;
                if (!file.read(&offset,4) || !file.read(&size,2) || !size || size>1024 ||
                    offset!=start+i*4096) return false;
                std::string path(size,0);
                if (!file.read(path.data(),size)) return false;
                buttons.emplace(std::move(path),offset);
            }
            return true;
        }
        Sprite icon(const std::string& key) {
            auto old=loaded.find(key);
            if (old!=loaded.end()) return old->second;
            const Sprite bevel={270,650,64,64};
            auto it=buttons.find(key);
            const int n=int(loaded.size());
            if (it==buttons.end() || n>=14*30 ||
                !file.seek(it->second)) return bevel;
            const int x=535+n%14*34,y=1+n/14*34;
            RECT area={x,y,x+32,y+32};
            D3DLOCKED_RECT lock;
            if (FAILED(atlas->LockRect(0,&lock,&area,0))) return bevel;
            bool ok=true;
            for (int j=0;j<32 && ok;++j) ok=file.read(static_cast<BYTE*>(lock.pBits)+j*lock.Pitch,128);
            if (FAILED(atlas->UnlockRect(0)) || !ok) return bevel;
            return loaded[key]={float(x),float(y),32,32};
        }
        void quad(float left,float top,float right,float bottom,DWORD color,Sprite s={341,651,1,1},bool tip=false) {
            const float u=s.x/1024,v=s.y/1024,r=(s.x+s.w)/1024,b=(s.y+s.h)/1024;
            const Vertex a={left,top,0,1,color,u,v},c={right,top,0,1,color,r,v},
                e={tip ? (left+right)*.5f : left,bottom,0,1,color,u,b},f={right,bottom,0,1,color,r,b};
            vertices.insert(vertices.end(),{a,c,e});
            if (!tip) vertices.insert(vertices.end(),{e,c,f});
        }
        float text(const std::wstring& value,float x,float y,float k,DWORD ink,bool measure=false) {
            const size_t first=vertices.size();
            float width=0;
            DWORD tint=ink;
            for (size_t i=0;i<value.size();++i) {
                const wchar_t ch=value[i];
                if (ch=='<') {
                    if (value.size()-i>=8 && !memcmp(value.c_str()+i,L"</color>",8*sizeof(wchar_t))) { tint=ink; i+=7; continue; }
                    const wchar_t* start=value.c_str()+i;
                    if (value.size()-i>=7 && !memcmp(start,L"<color=",7*sizeof(wchar_t))) {
                        const wchar_t* p=start+7;
                        unsigned rgba[4]={},j=0;
                        for (;j<4;++j) {
                            if (*p<'0' || *p>'9') break;
                            while (*p>='0' && *p<='9' && rgba[j]<=255)
                                rgba[j]=10*rgba[j]+(*p++-'0');
                            if (rgba[j]>255 || *p++!=(j==3 ? '>' : ',')) break;
                        }
                        if (j==4) {
                            tint=D3DCOLOR_ARGB(rgba[3],rgba[0],rgba[1],rgba[2]);
                            i+=p-start-1;
                            continue;
                        }
                    }
                }
                if (ch==' ') { width+=4; continue; }
                auto it=glyphs.find(ch);
                Sprite s=it==glyphs.end() ? glyphs.at('?') : it->second;
                const float h=s.h>18 ? 20.f : 18.f;
                if (s.h>18) { s.y+=1; s.h-=2; }
                if (!measure) quad(x+k*width,y,x+k*(width+s.w),y+k*h,tint,s);
                width+=s.w+1;
            }
            for (size_t i=first;i<vertices.size();++i) vertices[i].x-=k*.5f*width;
            return k*width;
        }

        void city(const Label& label,float x,float y,float k,bool chosen,POINT mouse) {
            const Item& info=label.info;
            auto X=[&](float u) { return x+k*u; };
            auto Y=[&](float v) { return y-k*v; };
            auto art=[&](int n,Sprite s,DWORD color=~0u) {
                const Box& box=boxes[n];
                quad(X(box.l),Y(box.t),X(box.r),Y(box.b),color,s);
            };
            hits.push_back({X(boxes[3].l),Y(boxes[2].t),X(boxes[4].r),Y(boxes[2].b),info.x+info.y*w});
            bool capital=info.flags&Capital;
            if (chosen || (mouse.x>=X(boxes[3].l) && mouse.x<X(boxes[4].r) &&
                mouse.y>=Y(boxes[2].t) && mouse.y<Y(boxes[2].b))) {
                const unsigned alpha=chosen ? unsigned(191+63*sinf(GetTickCount()%750*.00837758f)) : 128;
                art(0,{0,capital ? 720.f : 790.f,256,64},(alpha<<24)|0xffffff);
            }
            art(1,{341,651,1,1},0x80000000);
            auto bar=[&](float top,const Bar& b) {
                float f=0;
                for (int j=0;j<3;++j) {
                    const float e=std::clamp(f+b.fraction[j],f,1.f);
                    if (e>f) quad(X(-60+162*f),Y(top-1),X(-60+162*e),Y(top-15),b.color[j]);
                    f=e;
                }
            };
            bar(0,info.food);bar(-15,info.work);
            art(2,{0,650,128,32});
            art(3,{capital ? 200.f : 132.f,650,64,64},info.dot);
            if (info.flags&Production) art(4,icon(label.button));
            text(label.size,X(boxes[8].l),Y(boxes[8].b+.5f),k*1.404f,info.ink);
            text(label.title,X(boxes[5].l),Y(boxes[5].b+.5f),k*.8f,~0u);
            text(label.production,X(boxes[6].l),Y(boxes[6].b+.5f),k*.8f,~0u);
            text(label.icons,X(boxes[7].l),Y(boxes[7].b+.5f),k*.9f,~0u);
        }

        void sign(const Label& label,float x,float y,float k,float least) {
            const float half=.5f*(std::max)(least,text(label.title,0,0,.7f,~0u,true)+12)*k;
            const DWORD color=label.info.flags&Landmark ? 0xff000000 : 0xffcccccc;
            quad(x-half,y-29.5f*k,x+half,y-14*k,color,{0,690,128,16});
            quad(x-6.6f*k,y-14.5f*k,x+6.6f*k,y,color,{341,651,1,1},true);
            text(label.title,x,y-29.6f*k,k*.7f,~0u);
        }

        void flush(IDirect3DDevice9* d) {
            if (vertices.empty()) return;
            d->SetStreamSourceFreq(0,1);
            d->SetStreamSourceFreq(1,1);
            d->SetVertexShader(nullptr);
            d->SetPixelShader(nullptr);
            d->SetFVF(D3DFVF_XYZRHW|D3DFVF_DIFFUSE|D3DFVF_TEX1);
            d->SetTexture(0,atlas);
            d->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_LINEAR);
            d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_LINEAR);
            d->SetSamplerState(0,D3DSAMP_MIPFILTER,D3DTEXF_NONE);
            d->SetSamplerState(0,D3DSAMP_SRGBTEXTURE,FALSE);
            d->SetTextureStageState(0,D3DTSS_TEXCOORDINDEX,0);
            d->SetTextureStageState(0,D3DTSS_TEXTURETRANSFORMFLAGS,D3DTTFF_DISABLE);
            d->SetTextureStageState(0,D3DTSS_COLOROP,D3DTOP_MODULATE);
            d->SetTextureStageState(0,D3DTSS_COLORARG1,D3DTA_TEXTURE);
            d->SetTextureStageState(0,D3DTSS_COLORARG2,D3DTA_DIFFUSE);
            d->SetTextureStageState(0,D3DTSS_ALPHAOP,D3DTOP_MODULATE);
            d->SetTextureStageState(0,D3DTSS_ALPHAARG1,D3DTA_TEXTURE);
            d->SetTextureStageState(0,D3DTSS_ALPHAARG2,D3DTA_DIFFUSE);
            d->SetTextureStageState(1,D3DTSS_COLOROP,D3DTOP_DISABLE);
            d->SetTextureStageState(1,D3DTSS_ALPHAOP,D3DTOP_DISABLE);
            d->SetRenderState(D3DRS_ZENABLE,FALSE);
            d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE);
            d->SetRenderState(D3DRS_STENCILENABLE,FALSE);
            d->SetRenderState(D3DRS_ALPHATESTENABLE,FALSE);
            d->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE);
            d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE);
            d->SetRenderState(D3DRS_FOGENABLE,FALSE);
            d->SetRenderState(D3DRS_LIGHTING,FALSE);
            d->SetRenderState(D3DRS_SCISSORTESTENABLE,FALSE);
            d->SetRenderState(D3DRS_COLORWRITEENABLE,15);
            d->SetRenderState(D3DRS_BLENDOP,D3DBLENDOP_ADD);
            d->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA);
            d->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
            d->SetRenderState(D3DRS_SEPARATEALPHABLENDENABLE,FALSE);
            for (size_t i=0;i<vertices.size();i+=3*32768) {
                UINT count=UINT((std::min)((vertices.size()-i)/3,size_t(32768)));
                d->DrawPrimitiveUP(D3DPT_TRIANGLELIST,count,&vertices[i],sizeof(Vertex));
            }
        }

        struct View {
            float x,y,span,bend,vertical,tilt,shift,zoom;
        };

        void draw(Device& device,const float* target,const View* globe) {
            if (!active || !visible) return;
            IDirect3DDevice9* d=device.actual;
            D3DVIEWPORT9 vp;
            if (FAILED(d->GetViewport(&vp))) return;
            const auto& patches=device.ground.patches;
            const float* m=patches.previous;
            if (!globe && (!patches.cached || m[14]==0)) return;
            const float scale=LandscapeCache::plotSize;
            const float width=vp.Width,height=vp.Height;
            // The last ground pass may have used the camera translated by
            // one circumference. Centre both axes in that camera's copy.
            float tx=target[0],ty=target[1];
            if (!globe && device.surface.wrap) {
                const float shift=m[4]*m[12]+m[5]*m[13]+m[6]*m[14];
                const float u=m[0]*tx+m[1]*ty+m[2]*target[2]+m[3];
                const float v=m[4]*tx+m[5]*ty+m[6]*target[2]+m[7]-
                    shift*(m[12]*tx+m[13]*ty+m[14]*target[2]+m[15]);
                const float a=m[4]-shift*m[12],b=m[5]-shift*m[13];
                const float det=m[0]*b-m[1]*a;
                if (fabsf(det)>.00001f) {
                    if (device.surface.wrap&1) tx+=roundf((m[1]*v-b*u)/(det*w*scale))*w*scale;
                    if (device.surface.wrap&2) ty+=roundf((a*u-m[0]*v)/(det*h*scale))*h*scale;
                }
            }
            const float cx=globe ? globe->x : tx/scale+w*.5f;
            const float cy=globe ? globe->y : ty/scale+h*.5f;
            const float zoom=globe ? globe->zoom : 0.f;
            const float unit=height/800;
            const float fx=sqrtf(m[0]*m[0]+m[1]*m[1]+m[2]*m[2]);
            const float yaw=fx>0 ? atan2f(m[1],m[0]) : 0.f;
            const float distance=globe ? 10000.f : m[12]*tx+m[13]*ty+m[14]*target[2]+m[15];
            const float plots=distance/scale;
            const float cityScale=unit*(globe ? .65f-.15f*zoom :
                std::clamp(1.19f-.010f*plots,1.07f,1.5f)-(std::clamp((plots-21)/21,0.f,1.f)*.35f+
                std::clamp((plots-42)/14,0.f,1.f)*.07f));
            const float least=(std::max)(0.f,137.f-44.5f*logf((std::max)(12.3f,plots)/14.85f));
            POINT mouse={-1,-1};
            if (GetCursorPos(&mouse)) ScreenToClient(GetActiveWindow(),&mouse);
            auto wrap=[](float n,int extent) { return n-floorf(n/extent+.5f)*extent; };
            vertices.clear();
            hits.clear();
            auto project=[&](const Label& label,bool bar,bool chosen) {
                const Item& p=label.info;
                float x=p.x+.5f-cx,y=p.y+.5f-cy;
                if (device.surface.wrap&1) x=wrap(x,w);
                if (device.surface.wrap&2) y=wrap(y,h);
                float sx,sy,depth=distance,shrink=1;
                if (globe) {
                    if (bar) y-=.415f;
                    // Forward transform of MapGlobe.hlsl. The outward normal
                    // faces away on the hidden hemisphere. C2C's angle scale
                    // runs from .2 at the horizon to 1 at the centre.
                    if (globe->bend>.015f) {
                        const float invR=globe->bend*6.2831853f/w;
                        const float lat=(cy+y-h*.5f)*globe->vertical,lon=x*invR;
                        if (fabsf(lat)>1.5707964f) return;
                        const float z=cosf(lat)*cosf(lon);
                        const float facing=z*cosf(globe->tilt)+sinf(lat)*sinf(globe->tilt);
                        if (facing<=0) return;
                        shrink=.2f+.8f*facing;
                        const float t=(std::min)(1.f,(globe->bend-.015f)/.045f),blend=t*t*(3-2*t);
                        x+=(cosf(lat)*sinf(lon)/invR-x)*blend;
                        y+=((sinf(lat)*cosf(globe->tilt)-z*sinf(globe->tilt))/invR-y)*blend;
                    }
                    sx=.5f*(width+x*height/globe->span);
                    sy=.5f*height*(1-globe->shift-y/globe->span);
                } else {
                    x=x*scale+tx;
                    y=y*scale+ty;
                    if (bar) { x-=sinf(yaw)*scale*.415f; y-=cosf(yaw)*scale*.415f; }
                    const float z=bar ? 64.f : p.height;
                    auto dot=[&](const float* row) { return row[0]*x+row[1]*y+row[2]*z+row[3]; };
                    depth=dot(m+12);
                    if (depth<distance*.01f || depth<=0) return;
                    const float px=dot(m)/depth,py=dot(m+4)/depth;
                    sx=.5f*width*(1+px);
                    sy=.5f*height*(1-py);
                    shrink=sqrtf(distance/depth)/sqrtf(1+px*px/(fx*fx));
                }
                sx+=vp.X-.5f; sy+=vp.Y-.5f;
                const float k=bar ? cityScale*shrink : unit*shrink*(std::max)(.9f,2200.f/depth);
                if (sx < -512*k || sx>width+512*k || sy < -60*k || sy>height+60*k) return;
                if (bar) city(label,sx,sy,k,chosen,mouse);
                else sign(label,sx,sy,k,least);
            };
            for (auto& c:cities) project(c.second,true,c.first==selected);
            for (auto& s:signs) project(s,false,false);
            flush(d);
        }
    };

    static std::unique_ptr<Overlay> overlay;
    static bool own=false;
    __declspec(naked) static void submit() {
        __asm {
            cmp byte ptr [own],0
            je original
            ret 4
        original:
            mov eax,0x5fe1a0
            jmp eax
        }
    }
    // The native city keeps its ordinary entity and buildings. Its optional
    // billboard slot starts null and both refresh and teardown accept null.
    // Skip just the allocation and initialisation of that child.
    __declspec(naked) static void cityChild() {
        __asm {
            cmp byte ptr [own],0
            je nativeChild
            add esp,8
            mov eax,0x5fa6f7
            jmp eax
        nativeChild:
            mov eax,0x8f4320
            jmp eax
        }
    }
    // Keep the player, plot and caption for saves and editing. Take the
    // existing data-only exit before measuring text or building the NIF.
    __declspec(naked) static void signArt() {
        __asm {
            cmp byte ptr [own],0
            je nativeSign
            mov al,1
            ret 4
        nativeSign:
            mov eax,0x4fa270
            jmp eax
        }
    }
    static bool install() {
        using namespace LandscapeCache;
        const BYTE* image=reinterpret_cast<const BYTE*>(GetModuleHandleW(nullptr));
        const Site hooks[]={
            {0x5fa6c3,0x8f4320,"\x78\x68\x28\x01\x00\x00","\x83\xc4\x04\x89\x44\x24\x10",UINT(cityChild)},
            {0x6083ea,0x4fa270,"\x15\x1c\x1a\xbc\x00\x50","\x84\xc0\x0f\x85\x89\x04\x00",UINT(signArt)},
            {0x434ff4,0x5fe1a0,"\x00\x00\x00\x57\x8b\xce","\x5f\x5e\xc2\x04\x00\xcc\xcc",UINT(submit)},
            {0x608ab1,0x5fe1a0,"\x4c\x24\x78\x51\x8b\xcd","\x8b\x4c\x24\x68\x5f\x5e\x5d",UINT(submit)}
        };
        constexpr UINT pages[]={0x434000,0x5fa000,0x608000};
        return matchesCode(image,0x5fa343,"\x89\x5e\x78\x89\x9e\x80") &&
            matchesCode(image,0x5fa437,"\x8b\x4d\x78\x3b\xcb\x74\x0a\x8b\x11\x6a\x01\xff\x52\x0c\x89\x5d\x78") &&
            matchesCode(image,0x8f4320,"\x56\x8b\x74\x24\x08\xeb\x11\x56") &&
            matchesCode(image,0x5fa6cf,"\x85\xc0\xc6\x44\x24\x20\x04\x74\x08\x50\xe8\xb2\x86\xe3\xff\xeb\x02\x33\xc0\x88\x5c\x24\x20\x8b\x4e\x74\x89\x46\x78\x89\x48\x74\x8b\x4e\x78\x8b\x11\xff\x52\x18\xe8\xc4\xd2\xe4\xff") &&
            matchesCode(image,0x432d90,"\x6a\xff\x68\xc4\x6c\xa3\x00\x64\xa1\x00\x00\x00\x00") &&
            matchesCode(image,0x5fa9f0,"\x56\x8b\xf1\x83\x7e\x78\x00\x74\x08\x8b\x4e\x78\x8b\x01\xff\x50\x28\x8b\xce\x5e") &&
            matchesCode(image,0x4fa270,"\x56\xff\x15\x5c\x19\xbc\x00\x8b\xc8\xff\x15\x50\x1a\xbc\x00\x8b\xc8\xff\x15\x18\x1f\xbc\x00\x84\xc0") &&
            matchesCode(image,0x4fa2c2,"\xb0\x01\x5e\xc2\x04\x00\x32\xc0\x5e\xc2\x04\x00") &&
            matchesCode(image,0x6083ef,"\x84\xc0\x0f\x85\x89\x04\x00\x00") &&
            matchesCode(image,0x608880,"\x8d\x4c\x24\x34\xc7\x44\x24\x58\xff\xff\xff\xff\xff\x15\xcc\xc3\xa9\x00\x8b\x4c\x24\x50\x5f\x5e\x5d\x64\x89\x0d\x00\x00\x00\x00\x5b\x83\xc4\x4c\xc2\x08\x00") &&
            matchesCode(image,0x434fe0,"\x56\x57\x8b\x7c\x24\x0c\x8b\xf1\x8b\x06\x57\xff\x90\xc4\x00\x00\x00") &&
            matchesCode(image,0x608aaa,"\x8b\x4c\x24\x78\x51\x8b\xcd") &&
            matchesCode(image,0x5fe1a0,"\x57\x8b\xf9\x8b\x07\xff\x90\x9c\x00\x00\x00\x84\xc0\x74\x78") &&
            matchesCode(image,0x5fe227,"\x5f\xc2\x04\x00") && redirectSites(image,hooks,pages);
    }
    static bool installOnce() {
        static const bool installed=install();
        return installed;
    }
    static void __fastcall flat(const BYTE* manager) {
        Device* d=surfaceDevice;
        if (!own || !manager || !d) return;
        Guard guard(d->cs);
        const BYTE* camera=*reinterpret_cast<const BYTE* const*>(manager+8);
        IDirect3DStateBlock9* saved=nullptr;
        if (camera && overlay && SUCCEEDED(d->actual->CreateStateBlock(D3DSBT_ALL,&saved))) {
            overlay->draw(*d,reinterpret_cast<const float*>(camera+0x17c),nullptr);
            saved->Apply();
            saved->Release();
        }
    }
}

namespace LandscapeCache { namespace Globe { static bool installOnce(); } }

extern "C" __declspec(dllexport) int __cdecl C2CMapMarkers1(MapMarkers::Command command,
    const MapMarkers::Item* value,int a,int b) {
    using namespace MapMarkers;
    Device* d=surfaceDevice;
    if (!d) return false;
    Guard guard(d->cs);
    if (command==Reset) {
        // A map switch drops the old labels, never the exclusive scene contract.
        own=LandscapeCache::Grid::exclusive;
        overlay.reset();
        return true;
    }
    // Prepare before any city entities are initialised. A missing atlas or
    // incompatible camera leaves both marker constructors untouched.
    if (command==Prepare || command==Begin) {
        if (command==Begin && (a<=0 || b<=0 || int(d->ground.w)!=a || int(d->ground.h)!=b)) return false;
        static bool available=true;
        if (!available) return false;
        if (!overlay) {
            auto next=std::make_unique<Overlay>();
            if (!LandscapeCache::installed || !next->load(d->actual) ||
                !LandscapeCache::Globe::installOnce()) return available=false;
            if (!installOnce()) return available=false;
            overlay=std::move(next);
        }
        overlay->w=a;overlay->h=b;
        own=true;
        return true;
    }
    if (!overlay) return false;
    Overlay& o=*overlay;
    if (command==Pick) {
        if (own && o.visible) for (auto i=o.hits.rbegin();i!=o.hits.rend();++i)
            if (a>=i->left && b>=i->top && a<i->right && b<i->bottom) return i->index+1;
        return 0;
    }
    if (command==Frame) {
        o.active=own=true;o.visible=a!=0;o.selected=b;
    } else if (command==Signs) o.signs.clear();
    else if (value && value->x>=0 && value->y>=0 && value->x<o.w && value->y<o.h) {
        const int id=value->x+value->y*o.w;
        if (command==City) {
            o.cities.erase(id);
            if (value->title) o.cities.emplace(id,*value);
        } else if (command==Sign && value->title) o.signs.emplace_back(*value);
    }
    return true;
}
