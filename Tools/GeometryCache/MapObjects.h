#pragma once
// Included inside MapModels. Object placements share the terrain block list,
// instance stream, height samples, fog mask and clip transform with routes.
struct ObjectArt {
    struct Entry { char tag[96]; int variety; };
    struct Draw {
        UINT model,stream,texture,first,count,start,faces,stage,material;
    };
    static constexpr UINT stride[]={16,24,40};
    UINT groups=0, bonuses=0, rows=0, offset=0, networkModels=0, ice=0;
    float sea=64;
    std::vector<Entry> directory;
    std::vector<TreeRadii> bonusCuts;
    std::vector<Draw> draws;
    std::vector<UINT> visible;
    std::vector<DWORD> cells;
    IDirect3DVertexBuffer9* vb[3]={};
    IDirect3DVertexDeclaration9* decl[3]={};
    IDirect3DVertexShader9* vertex[3]={};
    IDirect3DPixelShader9* pixel=nullptr;
    IDirect3DIndexBuffer9* ib=nullptr;
    IDirect3DTexture9* poses=nullptr;
    std::vector<IDirect3DTexture9*> textures;
    IDirect3DTexture9 *cuts=nullptr,*network=nullptr;
    bool active=false,attempted=false;

#include "MapGrove.h"
    void lost() {
        grove.lost();
        active=false;
        for (UINT i=0;i<3;++i) { release(vb[i]); release(decl[i]); release(vertex[i]); }
        release(wildlife); animals.clear();
        release(pixel); release(ib); release(poses); release(cuts); release(network);
        for (auto& t:textures) release(t);
        visible.clear();
    }
    static bool palette(IDirect3DDevice9* d,File& file,UINT rows,IDirect3DTexture9*& poses,
                        UINT width=192,D3DFORMAT fmt=D3DFMT_A16B16G16R16F,FarmLayouts* farms=nullptr) {
        // Two rows per bone for idle/worked. Each frame is a 3x4 matrix.
        const UINT pitch=width*(fmt==D3DFMT_A16B16G16R16F ? 8 : 16);
        IDirect3DTexture9* staging=nullptr;
        if (FAILED(d->CreateTexture(width,rows,1,0,fmt,D3DPOOL_DEFAULT,&poses,nullptr)) ||
            FAILED(d->CreateTexture(width,rows,1,0,fmt,D3DPOOL_SYSTEMMEM,&staging,nullptr))) return false;
        D3DLOCKED_RECT r;
        bool ok=SUCCEEDED(staging->LockRect(0,&r,nullptr,0));
        if (ok) {
            for (UINT y=0;y<rows && ok;++y)
                ok=file.read(static_cast<BYTE*>(r.pBits)+r.Pitch*y,pitch);
            if (ok && farms) ok=farms->measure(r,rows,width);
            ok=SUCCEEDED(staging->UnlockRect(0)) && ok && SUCCEEDED(d->UpdateTexture(staging,poses));
        }
        staging->Release();
        return ok;
    }
    // Separate animation data lets existing OBJ2 meshes keep their
    // packed bind pose, bone indices and textures.
    struct Animal {
        float bind[4],base,rate[3];
    };
    std::vector<Animal> animals;
    IDirect3DTexture9* wildlife=nullptr;
    UINT wildlifeRows=0;

    bool loadWildlife(IDirect3DDevice9* d) {
        File file;
        struct { char magic[4]; UINT count,height; } h;
        if (!file.open(L"C2CMapWildlife.bin") || !file.read(&h,sizeof(h)) ||
            memcmp(h.magic,"WLD1",4) || !h.count || h.count>bonuses || !h.height || h.height>4096) return false;
        std::vector<Animal> data(bonuses);
        for (UINT i=0;i<h.count;++i) {
            struct { char tag[96]; UINT stream,first,count; Animal art; } item;
            if (!file.read(&item,sizeof(item)) || item.tag[95] || !item.count ||
                !(item.art.bind[3]>0) || !std::isfinite(item.art.base)) return false;
            for (float value:item.art.bind) if (!std::isfinite(value)) return false;
            for (float rate:item.art.rate)
                if (!std::isfinite(rate) || (item.stream==2 ? rate<=0 : rate!=0)) return false;
            const UINT id=lookup(item.tag,-1);
            if (!id || data[id-1].bind[3]) return false;
            const UINT firstModel=15*groups+3*(id-1);
            bool found=false;
            for (const Draw& part:draws) if (part.model>=firstModel && part.model<firstModel+3) {
                if (item.stream!=part.stream || item.first!=part.first || item.count!=part.count) return false;
                found=true;
            }
            if (!found) return false;
            data[id-1]=item.art;
        }
        if (!palette(d,file,h.height,wildlife)) return false;
        wildlifeRows=h.height;
        animals.swap(data);
        return true;
    }

    bool open(IDirect3DDevice9* d) {
        File file;
        struct Header {
            char magic[4];
            UINT trees,resources,parts,images,poses,points[3],indices;
        } h;
        if (!file.open(L"C2CMapObjects.bin") || !file.read(&h,sizeof(h)) || memcmp(h.magic,"OBJ2",4) ||
            !h.trees || h.trees>255 || !h.resources || h.resources>255 || !h.parts || h.parts>16384 ||
            !h.images || h.images>128 || !h.poses || h.poses>4096 || !h.indices || h.indices>8388608) return false;
        groups=h.trees; bonuses=h.resources; rows=h.poses;
        directory.resize(groups+bonuses);
        textures.resize(h.images);
        draws.resize(h.parts);
        if (!file.read(directory.data(),directory.size()*sizeof(Entry)) ||
            !file.read(draws.data(),draws.size()*sizeof(Draw))) return false;
        for (const auto& e:directory) if (!*e.tag || e.tag[95]) return false;
        ice=0;
        for (UINT i=0;i<groups;++i)
            if (directory[i].variety==-2 && !strcmp(directory[i].tag,"ART_DEF_FEATURE_ICE") && i+8<=groups)
                ice=i+1;
        for (const auto& part:draws) {
            if (part.model>=15*groups+3*bonuses || part.stream>=3 ||
                (part.stream!=0)!=(part.model>=15*groups) || part.texture>=h.images ||
                part.first>=h.points[part.stream] || part.count>h.points[part.stream]-part.first ||
                part.start>=h.indices || part.faces>(h.indices-part.start)/3) return false;
        }
        // All declarations use the same instance layout in stream 1.
        const D3DVERTEXELEMENT9 tree[]={
            {0,0,D3DDECLTYPE_SHORT4,0,D3DDECLUSAGE_POSITION,0},
            {0,8,D3DDECLTYPE_SHORT2,0,D3DDECLUSAGE_TEXCOORD,3},
            {0,12,D3DDECLTYPE_FLOAT16_2,0,D3DDECLUSAGE_TEXCOORD,0},
            {1,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,1},
            {1,16,D3DDECLTYPE_FLOAT1,0,D3DDECLUSAGE_TEXCOORD,2},
            {1,20,D3DDECLTYPE_FLOAT1,0,D3DDECLUSAGE_TEXCOORD,6}, D3DDECL_END()
        };
        const D3DVERTEXELEMENT9 resource[]={
            {0,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_POSITION,0},
            {0,16,D3DDECLTYPE_FLOAT2,0,D3DDECLUSAGE_TEXCOORD,0},
            {1,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,1},
            {1,16,D3DDECLTYPE_FLOAT1,0,D3DDECLUSAGE_TEXCOORD,2},
            {1,20,D3DDECLTYPE_FLOAT1,0,D3DDECLUSAGE_TEXCOORD,6}, D3DDECL_END()
        };
        const D3DVERTEXELEMENT9 animal[]={
            resource[0],resource[1],
            {0,24,D3DDECLTYPE_SHORT4,0,D3DDECLUSAGE_TEXCOORD,3},
            {0,32,D3DDECLTYPE_UBYTE4N,0,D3DDECLUSAGE_TEXCOORD,4},
            {0,36,D3DDECLTYPE_UBYTE4,0,D3DDECLUSAGE_TEXCOORD,5},
            resource[2],resource[3],resource[4], D3DDECL_END()
        };
        const D3DVERTEXELEMENT9* layouts[]={tree,resource,animal};
        const BYTE* shaders[]={treeVS,resourceVS,animalVS};
        const DWORD start=SetFilePointer(file.h,0,nullptr,FILE_CURRENT);
        for (UINT i=0;i<3;++i) {
            if (!h.points[i] || h.points[i]>1048576) return false;
            const UINT bytes=h.points[i]*stride[i];
            if (FAILED(d->CreateVertexDeclaration(layouts[i],&decl[i])) ||
                FAILED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(shaders[i]),&vertex[i])) ||
                FAILED(d->CreateVertexBuffer(bytes,D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&vb[i],nullptr)) ||
                !file.upload(vb[i],bytes)) return false;
        }
        const DWORD indices=SetFilePointer(file.h,0,nullptr,FILE_CURRENT);
        if (FAILED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(objectPS),&pixel)) ||
            FAILED(d->CreateIndexBuffer(h.indices*2,D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&ib,nullptr)) ||
            !file.upload(ib,h.indices*2)) return false;
        for (auto& t:textures) if (!file.texture(d,&t)) return false;
        if (!palette(d,file,rows,poses)) return false;
        if (!loadWildlife(d)) release(wildlife);
        const UINT height=64*((networkModels+16)/16);
        if (FAILED(d->CreateTexture(64,height,1,D3DUSAGE_DYNAMIC,D3DFMT_R32F,D3DPOOL_DEFAULT,&cuts,nullptr))) return false;
        D3DLOCKED_RECT bits;
        if (FAILED(cuts->LockRect(0,&bits,nullptr,D3DLOCK_DISCARD))) return false;
        bool ok=true;
        for (UINT y=0;y<height && ok;++y) ok=file.read(static_cast<BYTE*>(bits.pBits)+y*bits.Pitch,256);
        TreeCuts markers;
        if (FAILED(cuts->UnlockRect(0)) || !ok || !markers.read(file,bonuses)) return false;
        bonusCuts.assign(2*(bonuses+1),{});
        for (UINT id=1;id<=bonuses;++id) {
            bonusCuts[2*id].add(markers,id);
            bonusCuts[2*id+1].add(markers,id,.31f,-.30f,0,.35f);
        }
        if (SetFilePointer(file.h,start,nullptr,FILE_BEGIN)==start)
            grove.active=grove.open(d,*this,file,h.points[0],h.indices,indices);
        if (!grove.active) grove.lost();
        return true;
    }

    // Numeric IDs are local to the installed catalogue. Never substitute a
    // different variety if an art definition was unavailable at build time.
    UINT lookup(const char* tag,int variety) const {
        if (variety==-2) return ice && !strcmp(tag,directory[ice-1].tag) ? ice : 0;
        UINT first=variety<0 ? groups : 0, count=variety<0 ? bonuses : groups;
        for (UINT i=0;i<count;++i) {
            const Entry& e=directory[first+i];
            if (e.variety==variety && !strcmp(e.tag,tag)) return i+1;
        }
        return 0;
    }

    void select(Builder& build,int x,int y,const DWORD* q,UINT seed) const {
        UINT id=(q[0]>>8)&255;
        if (id && id<=bonuses) {
            const UINT state=(q[0]&65536) ? ((q[0]&131072) ? 2 : 1) : 0;
            const bool city=(q[0]&262144)!=0;
            if (grove.active)
                build.add(offset+groups*15+3*(id-1)+state,{x+.5f,y+.5f,-1,0,0});
            else
                build.add(offset+groups*15+3*(id-1)+state,{x+(city?.81f:.5f),y+(city?.20f:.5f),city?.35f:1.f,
                            float((UINT(x)*37+UINT(y)*71)&127)/128,state==2?1.f:0.f});
        }
        // Each distinct species needs one material stream. The shader
        // decides which of the connected meshes that stream will fetch.
        if (grove.active) {
            for (UINT i=0;i<4;++i) {
                const UINT type=q[i]&255;
                if (!type || type>groups) continue;
                UINT j=0;
                while (j<i && (q[j]&255)!=type) ++j;
                if (j==i) build.add(offset+type-1,{x+1.f,float(y),float(i),0,0});
            }
            return;
        }
        // A shared corner may contain up to four different tree varieties.
        // Each gets exactly the NIF matching its NW, NE, SE, SW quadrants.
        UINT mask=0,clear=0,radii=0;
        for (UINT i=0;i<4;++i) {
            if (q[i]&0xfff00) clear|=1u<<i;
            UINT radius=(q[i]>>21)&63;
            const UINT bonus=(q[i]>>8)&255;
            if (bonus && bonus<=bonuses)
                radius=bonusCuts[2*bonus+((q[i]>>18)&1)].merge(i,radius);
            radii|=radius<<(6*i);
            if (q[i]&255) mask|=1u<<i;
        }
        for (UINT i=0;mask && i<4;++i) {
            if (!(mask&(1u<<i))) continue;
            UINT type=q[i]&255, bits=1u<<i;
            for (UINT j=i+1;j<4;++j) if ((q[j]&255)==type) bits|=1u<<j;
            mask&=~bits;
            // All four quadrants use the same physical corner, including
            // across the seam. The full ice tile has eight authored variants.
            if (type==ice) type+=(seed^(seed>>16))%(bits==15 ? 8 : 3);
            if (type<=groups)
                build.add(offset+15*(type-1)+bits-1,{x+1.f,float(y),float(radii),float(clear),0});
        }
    }

    static bool setMaterial(IDirect3DDevice9* d,UINT state) {
        const UINT flags=state&0xffff, ref=(state>>16)&255, depth=state>>24;
        // NiAlphaProperty numbers do not match the D3D9 enums.
        static constexpr D3DBLEND factors[]={
            D3DBLEND_ONE,D3DBLEND_ZERO,D3DBLEND_SRCCOLOR,D3DBLEND_INVSRCCOLOR,
            D3DBLEND_DESTCOLOR,D3DBLEND_INVDESTCOLOR,D3DBLEND_SRCALPHA,D3DBLEND_INVSRCALPHA,
            D3DBLEND_DESTALPHA,D3DBLEND_INVDESTALPHA,D3DBLEND_SRCALPHASAT};
        static constexpr D3DCMPFUNC tests[]={
            D3DCMP_ALWAYS,D3DCMP_LESS,D3DCMP_EQUAL,D3DCMP_LESSEQUAL,
            D3DCMP_GREATER,D3DCMP_NOTEQUAL,D3DCMP_GREATEREQUAL,D3DCMP_NEVER};
        const bool blend=(flags&1)!=0, test=(flags&0x200)!=0;
        const UINT src=(flags>>1)&15, dst=(flags>>5)&15;
        if (blend && (src>=_countof(factors) || dst>=_countof(factors))) return false;
        return SUCCEEDED(d->SetRenderState(D3DRS_ZENABLE,(depth&1) ? D3DZB_TRUE : D3DZB_FALSE))
            && SUCCEEDED(d->SetRenderState(D3DRS_ZWRITEENABLE,(depth&2)!=0))
            && SUCCEEDED(d->SetRenderState(D3DRS_ALPHABLENDENABLE,blend))
            && (!blend || (SUCCEEDED(d->SetRenderState(D3DRS_SRCBLEND,factors[src]))
                        && SUCCEEDED(d->SetRenderState(D3DRS_DESTBLEND,factors[dst]))))
            && SUCCEEDED(d->SetRenderState(D3DRS_ALPHATESTENABLE,test))
            && (!test || (SUCCEEDED(d->SetRenderState(D3DRS_ALPHAFUNC,tests[(flags>>10)&7]))
                       && SUCCEEDED(d->SetRenderState(D3DRS_ALPHAREF,ref))));
    }

    bool draw(IDirect3DDevice9* d,const std::vector<Bucket>& buckets,int wrap) {
        if (visible.empty() && grove.visible.empty()) return true;
        const DWORD sampler=D3DVERTEXTEXTURESAMPLER1;
        const float poseTime[]={1.f/rows,(GetTickCount()%64000)*.001f,1.f/(64*((networkModels+16)/16)),sea};
        if (FAILED(d->SetTexture(D3DVERTEXTEXTURESAMPLER2,cuts)) ||
            FAILED(d->SetTexture(D3DVERTEXTEXTURESAMPLER3,grove.active ? grove.resolved : network)) ||
            FAILED(d->SetTexture(sampler,poses)) || FAILED(d->SetVertexShaderConstantF(10,poseTime,1)) ||
            FAILED(d->SetIndices(ib)) || FAILED(d->SetPixelShader(pixel))) return false;
        for (DWORD s=sampler;s<=D3DVERTEXTEXTURESAMPLER3;++s) {
            d->SetSamplerState(s,D3DSAMP_MINFILTER,D3DTEXF_POINT);
            d->SetSamplerState(s,D3DSAMP_MAGFILTER,D3DTEXF_POINT);
            d->SetSamplerState(s,D3DSAMP_MIPFILTER,D3DTEXF_NONE);
            bool map=s==D3DVERTEXTEXTURESAMPLER3;
            d->SetSamplerState(s,D3DSAMP_ADDRESSU,map ? ((wrap&1)?D3DTADDRESS_WRAP:D3DTADDRESS_BORDER) : D3DTADDRESS_CLAMP);
            d->SetSamplerState(s,D3DSAMP_ADDRESSV,map ? ((wrap&2)?D3DTADDRESS_WRAP:D3DTADDRESS_BORDER) : D3DTADDRESS_CLAMP);
            d->SetSamplerState(s,D3DSAMP_BORDERCOLOR,0);
        }
        d->SetRenderState(D3DRS_DEPTHBIAS,0);
        if (grove.active) {
            if (!grove.draw(d,*this,buckets) || FAILED(d->SetTexture(sampler,poses)) ||
                FAILED(d->SetIndices(ib)) || !MapPass::bind(d,D3DVERTEXTEXTURESAMPLER2,grove.input,wrap)) return false;
        }
        UINT stream=~0u,tex=~0u,material=~0u;
        const float clock=(GetTickCount()%4096000)*.001f;
        bool configured=false,previous=false;
        for (UINT i:visible) {
            const Draw& part=draws[i];
            const Bucket& b=buckets[offset+part.model];
            if (stream!=part.stream) {
                stream=part.stream;
                configured=false;
                const float style[]={stream ? 1.f : 0.f,0,0,0};
                d->SetPixelShaderConstantF(0,style,1);
                if (FAILED(d->SetVertexDeclaration(decl[stream])) || FAILED(d->SetVertexShader(vertex[stream])) ||
                    FAILED(d->SetStreamSource(0,vb[stream],0,stride[stream]))) return false;
            }
            if (part.stream) {
                const UINT model=part.model-15*groups;
                const Animal* animal=!animals.empty() && animals[model/3].bind[3]>0 ? &animals[model/3] : nullptr;
                // OBJ2 has separate draw ranges for wild, improved idle
                // and worked. Use that same state for the animation.
                const UINT state=model%3;
                if (animal || !configured || previous) {
                    const float identity[]={0,0,0,1};
                    if (FAILED(d->SetVertexShaderConstantF(11,animal ? animal->bind : identity,1))) return false;
                    if (part.stream==2) {
                        const float clip[]={animal ? animal->base+state+.5f : 0,animal ? 1.f/wildlifeRows : 0,
                                            animal ? animal->rate[state] : 0,clock};
                        if (FAILED(d->SetVertexShaderConstantF(12,clip,1)) ||
                            FAILED(d->SetTexture(sampler,animal ? wildlife : poses))) return false;
                    }
                    previous=animal!=nullptr;
                    configured=true;
                }
            }
            if (material!=part.material && !setMaterial(d,material=part.material)) return false;
            if (tex!=part.texture) d->SetTexture(1,textures[tex=part.texture]);
            if (!b.draw(d,part.first,part.count,part.start,part.faces)) return false;
        }
        return true;
    }
};
