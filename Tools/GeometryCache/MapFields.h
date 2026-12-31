// Compact rows for actual farms only, including plots outside the camera.
// Slot 0 stores the world key. A house never competes with its own field.
struct Fields {
    IDirect3DPixelShader9 *shore=nullptr,*resolve=nullptr;
    IDirect3DTexture9 *plots=nullptr,*input=nullptr,*land=nullptr,*output=nullptr;
    UINT rows=0,columns=0;
    bool dirty=true,disabled=false;
    void clear() {
        release(plots); release(input); release(land); release(output);
        rows=columns=0;
    }
    void lost() {
        clear();
        release(shore); release(resolve);
        dirty=true; disabled=false;
    }
    bool update(IDirect3DDevice9* d,const MapModels& m,const MapHeights& field,const Improvements& art) {
        if (!dirty || disabled) return true;
        dirty=false;
        std::vector<UINT> keys;
        UINT slots=0,houses=0;
        for (const auto& entry:art.sites) {
            const auto& f=entry.second.farm;
            if (!f.buildings) continue;
            keys.push_back(entry.first);
            slots=(std::max)(slots,f.count);
            houses=(std::max)(houses,f.houses);
        }
        if (!slots) { clear(); return true; }
        if (art.farms.header->pieces>=1048576 || keys.size()>4096) return false;
        if (!shore && FAILED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(farmShorePS),&shore))) return false;
        if (!resolve && FAILED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(fieldsPS),&resolve))) return false;
        if (rows<keys.size() || columns<1+slots+houses) {
            clear();
            rows=(keys.size()+31)&~31u;
            columns=1+slots+houses;
        }
        using Pixel=MapPass::Texel;
        UINT k=0;
        if (!MapPass::fill(d,plots,m.w,m.h,[&](Pixel* line,UINT y) {
            memset(line,0,m.w*sizeof(*line));
            while (k<keys.size() && keys[k]/m.w==y) {
                const auto& f=art.sites.at(keys[k]).farm;
                line[keys[k]%m.w]={float(k+1),float(f.count),float(f.houses),float(f.overlay)};
                ++k;
            }
        })) return false;
        if (!MapPass::fill(d,input,columns,rows,[&](Pixel* line,UINT row) {
            memset(line,0,columns*sizeof(*line));
            if (row>=keys.size()) return;
            const UINT key=keys[row];
            const auto& f=art.sites.at(key).farm;
            line[0]={float(key%m.w),float(key/m.w),float(f.count),float((f.fields-art.farms.pieces)*16+(f.banks&15))};
            for (UINT i=0;i<f.count;++i) {
                const auto p=art.farms.footprint(f,i);
                line[i+1]={p.x,p.y,p.diagonal ? -p.u : p.u,p.v};
            }
            for (UINT i=0;i<f.houses;++i) {
                const auto& p=f.buildings[i];
                const float half=(i ? 1.f : 4.f)/24;
                line[slots+1+i]={p.x/16384.f,p.y/16384.f,(p.turn&1) ? -half : half,half};
            }
        })) return false;
        const float params[]={1.f/columns,1.f/rows,float(m.w),float(m.h),
            1.f/field.tw,1.f/field.th,float(m.wrap&1),float((m.wrap>>1)&1),
            m.objects.sea,float(slots+1),1.f/art.height,0};
        return MapPass::run(d,land,columns,rows,shore,params,3,{field.terrain,input,art.leaves}) &&
               MapPass::run(d,output,columns,rows,resolve,params,3,{plots,input,land},m.wrap);
    }
} fieldsGPU;
