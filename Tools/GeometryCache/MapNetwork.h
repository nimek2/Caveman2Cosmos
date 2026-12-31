// Included inside MapModels. The CPU only schedules material streams. The
// same GPU-selected model reference drives mesh fetch, tree cuts and borders.
struct Network {
    IDirect3DPixelShader9* resolve=nullptr;
    IDirect3DTexture9 *tiles=nullptr,*rules=nullptr,*meshes=nullptr;
    struct Stream { UINT batch; float row; };
    std::vector<Stream> styles[16]; // river, 12 routes, bridge, rail bridge, docks
    float inv=0;
    bool active=false;

    void lost() {
        release(resolve); release(tiles); release(rules); release(meshes);
        for (auto& s:styles) s.clear();
        active=false;
    }
    bool open(IDirect3DDevice9* d,const MapModels& map) {
        if (map.networkModels>1023 || !map.triangles ||
            FAILED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(networkPS),&resolve))) return false;
        using Pixel=MapPass::Texel;
        // The two coordinate hashes only need their residues modulo the
        // common multiple of the installed XML variant counts.
        for (const Range& r:map.ranges) if (r.count && 48%r.count) return false;
        constexpr UINT first=13*256+16;
        const UINT rows=(first+map.choices.size()+255)/256;
        inv=1.f/rows;
        if (!MapPass::fill(d,rules,256,rows,[&](Pixel* row,UINT y) {
            for (UINT i=0;i<256;++i) {
                const UINT k=y*256+i;
                if (k<map.ranges.size()) {
                    auto r=map.ranges[k];
                    row[i]={float(first+r.first),float(r.count)};
                } else if (k<first) {
                    row[i]={float(bankIndex[k-13*256])};
                } else if (k-first<map.choices.size()) {
                    auto v=map.choices[k-first];
                    row[i]={float(4*(v.model+1)+v.turn),float(v.outlet)};
                } else row[i]={};
            }
        })) return false;
        // A NIF can contain several shapes sharing the same material.
        // Give each occurrence its own row, preserving the original order.
        struct Layer { UINT batch,ordinal; };
        std::vector<Layer> layers;
        std::vector<std::vector<UINT>> modelRows(map.parts.size());
        for (UINT id=0;id<map.parts.size();++id) {
            const auto& parts=map.parts[id];
            for (UINT i=0;i<parts.size();++i) {
                const UINT batch=parts[i].batch;
                UINT n=0;
                for (UINT j=0;j<i;++j) if (parts[j].batch==batch) ++n;
                UINT r=0;
                while (r<layers.size() && (layers[r].batch!=batch || layers[r].ordinal!=n)) ++r;
                if (r==layers.size()) layers.push_back({batch,n});
                modelRows[id].push_back(r);
            }
        }
        const UINT height=layers.size();
        if (!height || height>1024) return false;
        auto include=[&](UINT type,UINT model) {
            auto& list=styles[type];
            for (UINT r:modelRows[model]) {
                const float v=(r+.5f)/height;
                if (std::none_of(list.begin(),list.end(),[v](Stream s){return s.row==v;}))
                    list.push_back({layers[r].batch,v});
            }
        };
        for (UINT i=0;i<map.ranges.size();++i) {
            const auto& range=map.ranges[i];
            for (UINT j=0;j<range.count;++j) include(i/256,map.choices[range.first+j].model);
        }
        if (map.spans) for (UINT i=0;i<3;++i) include(13+i,map.networkModels+i);
        return MapPass::fill(d,meshes,1024,height,[&](Pixel* row,UINT y) {
            memset(row,0,1024*sizeof(*row));
            for (UINT id=0;id<map.parts.size();++id) {
                for (UINT j=0;j<modelRows[id].size();++j) if (modelRows[id][j]==y) {
                    Part p=map.parts[id][j];
                    // Crossings have fixed meshes, outside the route directory.
                    row[id<map.networkModels ? id+1 : 0]={float(p.start),float(p.count)};
                }
            }
        });
    }
    bool update(IDirect3DDevice9* d,MapModels& m) {
        const float dims[]={1.f/m.w,1.f/m.h,inv,m.flood ? 1.f : 0.f};
        if (!MapPass::fill(d,tiles,m.w,m.h,[&](MapPass::Texel* row,UINT y) {
            for (UINT x=0;x<UINT(m.w);++x) {
                const DWORD v=m.map[y*m.w+x];
                const UINT seed=x*73856093u ^ y*19349663u;
                const UINT river=(seed^(seed>>16))*0x7feb352du;
                const UINT hash=(seed^(seed>>16))%48+48*((river^(river>>15))%48);
                row[x]={float((v>>24)&15),float((v>>16)&15),float(crossings(v)),float(((v>>8)&127)+128*hash)};
            }
        })) return false;
        return MapPass::run(d,m.objects.network,m.w,m.h,resolve,dims,1,{tiles,rules},m.wrap);
    }
    void schedule(Builder& build,int x,int y,DWORD data,bool spans) const {
        auto send=[&](UINT style,float code,float side) {
            for (const Stream& s:styles[style])
                build.add(s.batch,{x+.5f,y+.5f,code,s.row,side});
        };
        if (data&0xf0000) send(0,-2,1);
        const UINT type=(data>>24)&15;
        if (!type || type>12) return;
        send(type,-1,1);
        if (!spans) return;
        for (UINT flags=crossings(data),i=0;flags;i++,flags>>=2) {
            if (!(flags&3)) continue;
            const float code=-3.f-i;
            if ((flags&3)==1) {
                send(13,code,1);
                if (rail(type)) send(14,code,2);
            } else {
                send(15,code,3);
                send(15,code,-3);
            }
        }
    }
} network;
