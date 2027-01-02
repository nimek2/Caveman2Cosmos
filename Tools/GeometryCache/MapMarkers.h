#pragma once
#include "../../Sources/MapMarkers.h"
#include "yieldsVS.h"

// Screen-space overlay following OpenCiv4 MapView::drawOverlay and the
// MapWindow sign pass. Use the mod's CityBar.nif, GameFont and BUG strings.
// The map and the native globe share the atlas, geometry and selection bounds.
namespace MapMarkers {
    // Borrow BtS's parsed CIV4DetailManager faders. The keys in the loaded
    // table are VC71 strings. Both names exceed the inline capacity.
    struct Faders {
        const BYTE* details=nullptr;
        const BYTE* distanceKey=nullptr;
        const BYTE* angle=nullptr;
        bool bind(const BYTE* owner) {
            if (!owner) return false;
            if (owner==details && distanceKey && angle) return true;
            details=owner;
            distanceKey=angle=nullptr;
            const BYTE* head=*reinterpret_cast<const BYTE* const*>(owner+16);
            if (!head) return false;
            UINT remaining=*reinterpret_cast<const UINT*>(owner+20);
            for (const BYTE* n=*reinterpret_cast<const BYTE* const*>(head);n && n!=head && remaining--;
                n=*reinterpret_cast<const BYTE* const*>(n)) {
                const BYTE* key=n+8;
                const UINT size=*reinterpret_cast<const UINT*>(key+20);
                if (size<16 || size>*reinterpret_cast<const UINT*>(key+24)) continue;
                const char* name=*reinterpret_cast<const char* const*>(key+4);
                if (!name) continue;
                if (size==sizeof("CITYBILLBOARD_SCALE")-1 && !memcmp(name,"CITYBILLBOARD_SCALE",size))
                    distanceKey=key;
                if (size==sizeof("CITYBILLBOARD_ANGLE_SCALE")-1 && !memcmp(name,"CITYBILLBOARD_ANGLE_SCALE",size))
                    angle=*reinterpret_cast<const BYTE* const*>(n+36);
            }
            return distanceKey && angle;
        }
    };
    static Faders faders;
    // The same distance evaluator switches from eye-to-target distance
    // to zoom^2 between CAMERA_MIN_DISTANCE and the current map maximum.
    __declspec(naked) static float __fastcall distanceScale(const BYTE*,const BYTE*) {
        __asm {
            mov eax,ecx
            push edx
            mov edx,0x448d20
            call edx
            ret
        }
    }
    __declspec(naked) static float __stdcall angleScale(const BYTE*,float) {
        __asm {
            push esi
            mov esi,[esp+8]
            push dword ptr [esp+12]
            mov eax,0x417ac0
            call eax
            pop esi
            ret 8
        }
    }
    struct Point {
        float x,y,z;
        float dot(Point b) const { return x*b.x+y*b.y+z*b.z; }
        Point operator+(Point b) const { return {x+b.x,y+b.y,z+b.z}; }
        Point operator-(Point b) const { return {x-b.x,y-b.y,z-b.z}; }
        Point operator*(float k) const { return {x*k,y*k,z*k}; }
    };
    // Sample the same deformed globe grid as BtS. No city entity, sign
    // model or secondary globe is involved in these coordinate queries.
    __declspec(naked) static void __fastcall globePoint(const BYTE*,const Point*,Point*,Point*) {
        __asm {
            push ebx
            push edi
            push esi
            mov edi,ecx
            mov eax,edx
            mov ebx,[esp+16]
            push edx
            mov edx,0x466ca0
            call edx
            pop eax
            mov esi,[esp+20]
            mov edx,0x466c30
            call edx
            pop esi
            pop edi
            pop ebx
            ret 8
        }
    }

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

    #include "MapYields.h"

    struct Overlay {
        bool visible=false;
        bool showYields=false;
        YieldLayer yields;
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
            const DWORD start=SetFilePointer(file.h,0,nullptr,FILE_CURRENT);
            if (SetFilePointer(file.h,header.count*4096,nullptr,FILE_CURRENT)==INVALID_SET_FILE_POINTER) return false;
            for (unsigned i=0;i<header.count;++i) {
                UINT offset;
                WORD size;
                if (!file.read(&offset,4) || !file.read(&size,2) || !size || size>1024 ||
                    offset!=start+i*4096) return false;
                std::string path(size,0);
                if (!file.read(path.data(),size)) return false;
                buttons.emplace(std::move(path),offset);
            }
            yields.load(file,d);
            return true;
        }
        Sprite icon(const std::string& key) {
            auto old=loaded.find(key);
            if (old!=loaded.end()) return old->second;
            const Sprite bevel={270,650,64,64};
            auto it=buttons.find(key);
            const int n=int(loaded.size());
            if (it==buttons.end() || n>=14*30 ||
                SetFilePointer(file.h,it->second,nullptr,FILE_BEGIN)==INVALID_SET_FILE_POINTER) return bevel;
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

        void sign(const Label& label,float x,float y,float k) {
            const float half=.5f*(std::max)(128.f,text(label.title,0,0,.7f,~0u,true)+12)*k;
            const DWORD color=label.info.flags&Landmark ? 0xff000000 : 0xffcccccc;
            quad(x-half,y-29.5f*k,x+half,y-14*k,color,{0,690,128,16});
            quad(x-6.6f*k,y-14.5f*k,x+6.6f*k,y,color,{341,651,1,1},true);
            text(label.title,x,y-29.6f*k,k*.7f,~0u);
        }

        void bind(IDirect3DDevice9* d) {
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
        }
        void flush(IDirect3DDevice9* d) {
            if (vertices.empty()) return;
            bind(d);
            for (size_t i=0;i<vertices.size();i+=3*32768) {
                UINT count=UINT((std::min)((vertices.size()-i)/3,size_t(32768)));
                d->DrawPrimitiveUP(D3DPT_TRIANGLELIST,count,&vertices[i],sizeof(Vertex));
            }
        }

        void draw(Device& device,const BYTE* manager,const BYTE* globe) {
            IDirect3DDevice9* d=device.actual;
            D3DVIEWPORT9 vp;
            if (FAILED(d->GetViewport(&vp))) return;
            hits.clear();
            vertices.clear();
            const BYTE* const* cameras=*reinterpret_cast<const BYTE* const* const*>(manager+16);
            const BYTE* const* end=*reinterpret_cast<const BYTE* const* const*>(manager+20);
            if (!cameras || cameras==end) return;
            if (!globe && showYields && !yields.plots.empty()) {
                bind(d);
                yields.draw(d,cameras,end);
            }
            if (!visible || !faders.bind(*reinterpret_cast<const BYTE* const*>(0xc871b4))) return;
            const float cityScale=distanceScale(faders.details,faders.distanceKey);
            const float scale=LandscapeCache::plotSize;
            POINT mouse={-1,-1};
            if (GetCursorPos(&mouse)) ScreenToClient(GetActiveWindow(),&mouse);
            auto project=[&](const Label& label,bool bar,bool chosen) {
                const Item& p=label.info;
                Point anchor={(p.x+.5f-w*.5f)*scale,(p.y+.5f-h*.5f)*scale,p.height};
                // The city layout uses the centre of its terrain sample.
                if (bar) { anchor.x-=scale/32; anchor.y+=scale/32; }
                Point normal={0,0,1},south={0,-1,0};
                if (globe) {
                    Point surface;
                    globePoint(globe,&anchor,&surface,&normal);
                    anchor=surface+normal*30;
                    const float r=sqrtf(normal.x*normal.x+normal.z*normal.z);
                    if (r>0) south={normal.x*normal.y/r,-r,normal.z*normal.y/r};
                }
                // Wrapped maps have a camera for each visible copy. Use its
                // current world-to-clip matrix, including the UI lens shift.
                for (auto c=cameras;c!=end;++c) {
                    const float* m=reinterpret_cast<const float*>(*c+172);
                    const Point eye=*reinterpret_cast<const Point*>(*c+136);
                    const Point ray=eye-anchor;
                    const float length=sqrtf(ray.dot(ray));
                    if (length<=0 || (globe && ray.dot(normal)<=0)) continue;
                    if (!globe) {
                        const float* axis=reinterpret_cast<const float*>(*c+108);
                        south={axis[3],-axis[0],0};
                    }
                    auto dot=[](const float* row,Point p) {
                        return row[0]*p.x+row[1]*p.y+row[2]*p.z+row[3];
                    };
                    const float base=dot(m+12,anchor);
                    if (base<=0 || fabsf(dot(m,anchor))>2*base || fabsf(dot(m+4,anchor))>2*base) continue;
                    const float focal=vp.Width*sqrtf(m[0]*m[0]+m[1]*m[1]+m[2]*m[2]);
                    // NiCamera projects a 125-unit bound and multiplies the
                    // result by .008. Scale is evaluated at the parent.
                    const float projected=std::clamp(focal/base,.1f,25.f);
                    const float face=angleScale(faders.angle,normal.dot(ray)/length);
                    const float world=fabsf(face*(bar ? cityScale/projected : (std::max)(.5f,1/projected)));
                    // The city child sits 80 world units south. The sign
                    // child sits five local units above its scaled parent.
                    const Point point=bar ? anchor+south*80 : anchor+normal*(5*world);
                    const float depth=dot(m+12,point);
                    if (depth<=0) continue;
                    const float sx=vp.X+.5f*vp.Width*(1+dot(m,point)/depth);
                    const float sy=vp.Y+.5f*vp.Height*(1-dot(m+4,point)/depth);
                    const float k=world*focal/depth;
                    if (sx < -512*k || sx>vp.Width+512*k || sy < -60*k || sy>vp.Height+60*k) continue;
                    if (bar) city(label,sx,sy,k,chosen,mouse);
                    else sign(label,sx,sy,k*1.25f);
                }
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
    static void __fastcall render(const BYTE* manager,const BYTE* globe) {
        Device* d=surfaceDevice;
        if (!own || !manager || !d) return;
        Guard guard(d->cs);
        IDirect3DStateBlock9* saved=nullptr;
        if (overlay && (overlay->visible || (!globe && overlay->showYields && !overlay->yields.plots.empty()))
            && SUCCEEDED(d->actual->CreateStateBlock(D3DSBT_ALL,&saved))) {
            overlay->draw(*d,manager,globe);
            saved->Apply();
            saved->Release();
        }
    }
    // Draw once after the last world pass, before the interface. The
    // transition mode renders the flat pass first and ends in globePass.
    __declspec(naked) static void flatPass() {
        __asm {
            push dword ptr [esp+4]
            mov eax,0x45cc70
            call eax
            mov ecx,[esp+4]
            xor edx,edx
            call render
            ret 4
        }
    }
    using GlobePass::current;
    __declspec(naked) static void globePass() {
        __asm {
            push eax
            mov dword ptr [current],eax
            mov ecx,0x467550
            call ecx
            mov dword ptr [current],0
            pop edx
            mov ecx,esi
            jmp render
        }
    }
    // The globe draw is shared with the terrain bridge. Its installation
    // must not depend on whether the optional marker atlas was loaded.
    static bool installGlobePass() {
        using namespace LandscapeCache;
        static const bool installed=[]() {
            const BYTE* image=reinterpret_cast<const BYTE*>(GetModuleHandleW(nullptr));
            const Site hooks[]={
                {0x45cbb8,0x467550,"\x8b\x86\x98\x00\x00\x00","\x80\xbe\x0c\x01\x00\x00\x00",UINT(globePass)},
            };
            constexpr UINT pages[]={0x45c000};
            return UINT(image)==0x400000 &&
                imageRange(image,reinterpret_cast<const void*>(0xc8733c),sizeof(void*),dataRead) &&
                matchesCode(image,0x45cb78,"\xe8\x43\xae\xfe\xff\x8b\x00\x83\xf8\x08\x77\x39\x0f\xb6\x88\x64\xcc\x45\x00\xff\x24\x8d\x54\xcc\x45\x00") &&
                matchesCode(image,0x45cb9a,"\x56\xe8\xd0\x00\x00\x00\x8b\x0d\xf0\xa6\xbc\x00\x6a\x00\xba\x06\x00\x00\x00\xe8\xae\x1b\x00\x00\x8b\x86\x98\x00\x00\x00") &&
                matchesCode(image,0x45cc54,"\x92\xcb\x45\x00\x9a\xcb\x45\x00\xb2\xcb\x45\x00\xbd\xcb\x45\x00\x00\x00\x00\x03\x01\x03\x03\x03\x02") &&
                matchesCode(image,0x467550,"\x53\x8b\xd8\xa1\x3c\x73\xc8\x00\x55\x56\xc6\x83\xf4\x00\x00\x00\x01") &&
                matchesCode(image,0x4677d0,"\x5f\x5e\x5d\xc6\x83\xf4\x00\x00\x00\x00\x5b\xc3") &&
                redirectSites(image,hooks,pages);
        }();
        return installed;
    }
    // The stock globe collects city entities and dereferences the
    // billboard slot unconditionally. Take its end-of-city-list path
    // before the first such access. Keep the other globe layers intact.
    __declspec(naked) static void globeCities() {
        __asm {
            cmp byte ptr [own],0
            je nativeCities
            add esp,4
            mov eax,0x469bea
            jmp eax
        nativeCities:
            mov eax,0x4c5c90
            jmp eax
        }
    }
    // Return an empty VC71 vector to the same collector for map signs.
    __declspec(naked) static void globeSigns() {
        __asm {
            cmp byte ptr [own],0
            je nativeSigns
            mov eax,[esp+8]
            xor edx,edx
            mov [eax],edx
            mov [eax+4],edx
            mov [eax+8],edx
            mov [eax+12],edx
            ret 12
        nativeSigns:
            mov eax,0x608d80
            jmp eax
        }
    }
    static bool install() {
        using namespace LandscapeCache;
        const BYTE* image=reinterpret_cast<const BYTE*>(GetModuleHandleW(nullptr));
        const Site hooks[]={
            {0x469b0c,0x4c5c90,"\x00\x00\x00\x8b\x6e\x04","\x8b\x88\xcc\x00\x00\x00\x80",UINT(globeCities)},
            {0x469c15,0x608d80,"\x8d\x44\x24\x1c\x50\x56","\x33\xed\x89\x6c\x24\x40\x8b",UINT(globeSigns)},
            {0x45cb93,0x45cc70,"\x8d\x54\xcc\x45\x00\x56","\xeb\x23\x56\xe8\xd0\x00\x00",UINT(flatPass)},
            {0x5fa6c3,0x8f4320,"\x78\x68\x28\x01\x00\x00","\x83\xc4\x04\x89\x44\x24\x10",UINT(cityChild)},
            {0x6083ea,0x4fa270,"\x15\x1c\x1a\xbc\x00\x50","\x84\xc0\x0f\x85\x89\x04\x00",UINT(signArt)},
            {0x434ff4,0x5fe1a0,"\x00\x00\x00\x57\x8b\xce","\x5f\x5e\xc2\x04\x00\xcc\xcc",UINT(submit)},
            {0x608ab1,0x5fe1a0,"\x4c\x24\x78\x51\x8b\xcd","\x8b\x4c\x24\x68\x5f\x5e\x5d",UINT(submit)}
        };
        constexpr UINT pages[]={0x434000,0x45c000,0x469000,0x5fa000,0x608000};
        return UINT(image)==0x400000 &&
            imageRange(image,reinterpret_cast<const BYTE*>(0xc8717c),60,PAGE_READWRITE) &&
            imageRange(image,reinterpret_cast<const BYTE*>(0xc8733c),4,PAGE_READWRITE) &&
            // World dispatch, camera list and NiCamera transform.
            matchesCode(image,0x45cc70,"\x55\x8b\xec\x83\xe4\xf8\x6a\xff\x68\x59\xb2\xa2\x00") &&
            matchesCode(image,0x45d41d,"\xc2\x04\x00") &&
            matchesCode(image,0x467651,"\x8b\x0d\x3c\x73\xc8\x00\x8b\x51\x10\x85\xd2\x75\x04\x33\xc0\xeb\x08\x8b\x41\x14\x2b\xc2\xc1\xf8\x02\x3b\xf0") &&
            matchesCode(image,0x45b10c,"\x8d\x75\x30\x8d\x7b\x30\xb9\x09\x00\x00\x00\xf3\xa5\x8d\x8d\xec\x00\x00\x00\x51\x8b\xcb") &&
            matchesCode(image,0x8fad30,"\x83\xec\x18\x8b\x41\x64\x8b\x51\x70\x89\x04\x24\x8b\x41\x7c\x89\x54\x24\x04") &&
            matchesCode(image,0x8fb1e5,"\x8d\xb3\xac\x00\x00\x00\x8d\xbd\xac\x00\x00\x00\xb9\x10\x00\x00\x00\xf3\xa5\x8d\x8b\x88\x00\x00\x00") &&
            matchesCode(image,0x434d9e,"\x8b\x8c\x24\xb0\x00\x00\x00\x81\xc1\x88\x00\x00\x00") &&
            // Live detail manager, fader lookup, keys, distance and angle evaluation.
            matchesCode(image,0x4479d6,"\xa1\xb4\x71\xc8\x00\x85\xc0\x75\x3a") &&
            matchesCode(image,0x434e0e,"\xe8\xad\x2b\x01\x00\x83\x38\x04\x74\x0a\xe8\xa3\x2b\x01\x00\x83\x38\x08\x75\x56") &&
            matchesCode(image,0x434ec1,"\x8d\x58\x08\xe8\x37\x48\xff\xff\x8b\x54\x24\x10\x8b\x44\x24\x2c\x8b\x72\x24\x50\xe8\xe6\x2b\xfe\xff") &&
            matchesCode(image,0x434f3d,"\xe8\x7e\x2a\x01\x00\xe8\xd9\x3d\x01\x00") &&
            matchesCode(image,0x448d20,"\x51\x53\x56\x8b\xf0\x8b\x06\x83\xf8\x04\x74\x14\x83\xf8\x08\x74\x0f\xa1\x3c\x73\xc8\x00\x8b\x40\x08\xe8\x22\x35\xfe\xff\xeb\x1e") &&
            matchesCode(image,0x448d40,"\x8b\x0d\x3c\x73\xc8\x00\x8b\x51\x08\x8b\x82\x6c\x01\x00\x00\x8b\xc8\x51\x89\x44\x24\x0c\xe8\xb5\x6b\xfe\xff") &&
            matchesCode(image,0x448d6c,"\x8d\x5e\x08\xe8\x8c\x09\xfe\xff\x8b\x4c\x24\x08\x8b\x54\x24\x10\x8b\x72\x24\x51\xe8\x3b\xed\xfc\xff\x5e\x5b\x59\xc2\x04\x00") &&
            matchesCode(image,0x429700,"\x51\x55\x8b\x6c\x24\x10\x56\x8b\x73\x20\x57\x8b\xc5\xe8\x0e\x1f\xff\xff") &&
            matchesCode(image,0x42975c,"\x8b\x4b\x08\x8b\x44\x24\x14\x5f\x5e\x89\x08\x5d\x59\xc2\x08\x00") &&
            matchesCode(image,0x41b624,"\x8b\x77\x14\x85\xf6") &&
            matchesCode(image,0x41b63a,"\x8b\x6f\x18\x2b\xf1\x33\xd2\x8d\x5f\x04\x83\xfd\x10\x72\x04\x8b\x3b") &&
            matchesCode(image,0x417ac0,"\xd9\x44\x24\x04\x83\xec\x08\x53\x8b\x5e\x20\xd8\x1b\xdf\xe0") &&
            matchesCode(image,0x417b52,"\x83\xc4\x08\xc2\x04\x00") &&
            matchesCode(image,0x42c260,"\xd9\x80\x3c\x01\x00\x00\xd8\xa0\x7c\x01\x00\x00\xd9\x80\x40\x01\x00\x00\xd8\xa0\x80\x01\x00\x00\xd9\x80\x44\x01\x00\x00\xd8\xa0\x84\x01\x00\x00") &&
            matchesCode(image,0x42f964,"\xa1\x7c\x71\xc8\x00\xd8\x4c\x24\x08") &&
            // City and sign collection on the stock globe.
            matchesCode(image,0x469afb,"\xff\x15\xf4\x1c\xbc\x00\x84\xc0\x0f\x84\xa4\x00\x00\x00\x8b\x6e\x04") &&
            matchesCode(image,0x4c5c90,"\x6a\xff\x68\x0b\xfd\xa3\x00\x64\xa1\x00\x00\x00\x00") &&
            matchesCode(image,0x469b47,"\x8b\x6d\x78\x8b\x55\x00\x8b\xcd\xff\x92\x9c\x00\x00\x00") &&
            matchesCode(image,0x469be4,"\x0f\x8c\xb6\xfe\xff\xff\x8b\x15\x3c\x73\xc8\x00\x8b\xb2\x84\x00\x00\x00") &&
            matchesCode(image,0x469c0c,"\xff\xd3\x50\x8d\x44\x24\x1c\x50\x56\xe8\x66\xf1\x19\x00") &&
            matchesCode(image,0x608d80,"\x6a\xff\x68\xb8\xe4\xa1\x00\x64\xa1\x00\x00\x00\x00\x50") &&
            matchesCode(image,0x608e9e,"\x8b\xc6\x5e\x5d\x5b\x64\x89\x0d\x00\x00\x00\x00\x83\xc4\x24\xc2\x0c\x00") &&
            matchesCode(image,0x469c1a,"\x33\xed\x89\x6c\x24\x40\x8b\x4c\x24\x1c\x85\xc9\x75\x04\x33\xc0\xeb\x09\x8b\x44\x24\x20\x2b\xc1\xc1\xf8\x02\x3b\xe8\x7d\x53") &&
            matchesCode(image,0x469c8c,"\x8b\x0d\x3c\x73\xc8\x00\x8b\xb1\x88\x00\x00\x00") &&
            matchesCode(image,0x469d99,"\x8b\x44\x24\x1c\x85\xc0\x5e\x5d\x5b\x74\x09\x50\xe8\x0c\xa9\x48\x00") &&
            // Globe surface and normal conversions, including their register arguments.
            matchesCode(image,0x46abbd,"\x8d\x5c\x24\x28\x8b\xcf\x89\x54\x24\x10\xe8\xd4\xc0\xff\xff\x8b\x4c\x24\x1c\x8b\x54\x24\x20\x8d\x44\x24\x10\x8d\x74\x24\x34\x89\x4c\x24\x10\x89\x54\x24\x14\xe8\x47\xc0\xff\xff") &&
            matchesCode(image,0x466ca0,"\x83\xec\x28\x8b\x50\x04\x56\x57\x8b\xf9\x8b\x08\x8d\x44\x24\x0c\x50\x57") &&
            matchesCode(image,0x466cc6,"\xe8\xd5\xfd\xff\xff\x8b\x7f\x0c\x6a\x00\x8d\x74\x24\x28\x8d\x44\x24\x10\xe8\x23\xb1\xfe\xff") &&
            matchesCode(image,0x466d2e,"\x04\x89\x42\x08\xdd\xd8\x8b\xc3\x83\xc4\x28\xc3") &&
            matchesCode(image,0x466c30,"\x83\xec\x3c\x8b\x08\x8b\x50\x04\x8d\x04\x24\x50") &&
            matchesCode(image,0x466c51,"\xe8\x4a\xfe\xff\xff\x6a\x00\x8d\x4c\x24\x1c\x51\x8b\x4f\x0c\x8d\x44\x24\x08\xe8\x77\x9b\xfe\xff") &&
            matchesCode(image,0x466c8f,"\x89\x4a\x04\x89\x42\x08\x8b\xc6\x83\xc4\x3c\xc3") &&
            matchesCode(image,0x466aa0,"\x83\xec\x38\x53\x55\x8b\x6c\x24\x48\x56\x57\x8d\x54\x24\x50") &&
            matchesCode(image,0x451e00,"\x83\xec\x74\xd9\x00\x53\xd8\x77\x10\x55\x83\xec\x08") &&
            matchesCode(image,0x4507e0,"\x81\xec\xb0\x00\x00\x00\xd9\x00\x53\x55\x56\x8b\xf1\xd8\x76\x10") &&
            matchesCode(image,0x5fa343,"\x89\x5e\x78\x89\x9e\x80\x00\x00\x00") &&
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
            matchesCode(image,0x5fe227,"\x5f\xc2\x04\x00") &&
            faders.bind(*reinterpret_cast<const BYTE* const*>(0xc871b4)) &&
            installGlobePass() && redirectSites(image,hooks,pages);
    }
}

static bool markerTerrainLayout() {
    // Marker rendering can be active without the plot highlight hooks.
    // Verify the scene's sea-level offset independently in GetHeightmapZ.
    static const bool layout=LandscapeCache::matchesCode(reinterpret_cast<const BYTE*>(GetModuleHandleW(nullptr)),
        0x476fba,"\x8b\x15\x3c\x73\xc8\x00\x8b\x92\x8c\x00\x00\x00\x8b\x52\x2c");
    return layout;
}

extern "C" __declspec(dllexport) bool __cdecl C2CMapYields1(int x,int y,const int* values,float scale,float alpha) {
    Device* d=surfaceDevice;
    if (!d || !markerTerrainLayout()) return false;
    Guard guard(d->cs);
    auto& o=MapMarkers::overlay;
    return o && o->yields.change(x,y,o->w,o->h,values,scale,alpha);
}

// Cities and signs use the plot centre. The small city offset is only
// for projection and must not shift the terrain sample.
extern "C" __declspec(dllexport) bool __cdecl C2CMapMarkerHeight1(int x,int y,float* z) {
    Device* d=surfaceDevice;
    if (!markerTerrainLayout() || !d || !z) return false;
    Guard guard(d->cs);
    LandscapeCache::CachedTerrain field;
    if (!field.data || !MapMarkers::overlay || field.w!=UINT(MapMarkers::overlay->w) ||
        field.h!=UINT(MapMarkers::overlay->h) || UINT(x)>=field.w || UINT(y)>=field.h) return false;
    *z=field.at(16*(x+1),16*(field.h-y));
    return true;
}

extern "C" __declspec(dllexport) int __cdecl C2CMapMarkers1(MapMarkers::Command command,
    const MapMarkers::Item* value,int a,int b) {
    using namespace MapMarkers;
    Device* d=surfaceDevice;
    if (!d) return false;
    Guard guard(d->cs);
    if (command==Reset) {
        d->indicators.active=false;
        if (overlay) {
            overlay->cities.clear();overlay->signs.clear();overlay->hits.clear();
            overlay->yields.plots.clear();
            overlay->showYields=false;
            overlay->visible=false;
        }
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
            if (!LandscapeCache::installed || !next->load(d->actual)) return available=false;
            static const bool installed=install();
            if (!installed) return available=false;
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
    if (command==Indicators) d->indicators.active=a!=0;
    else if (command==Frame) {
        o.visible=a==1;
        o.showYields=a!=0;
        o.selected=b;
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
