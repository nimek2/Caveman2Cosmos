// Included inside ObjectArt. Each stream covers the materials for a single
// species. The GPU selects its SE corner variant from the four adjacent plots.
struct Grove {
    IDirect3DTexture9 *meshes=nullptr,*markers=nullptr,*input=nullptr,*resolved=nullptr;
    IDirect3DIndexBuffer9* order=nullptr;
    IDirect3DVertexBuffer9* ids=nullptr;
    IDirect3DVertexDeclaration9* decl=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    IDirect3DVertexShader9* vs=nullptr;
    std::vector<Draw> passes;
    std::vector<UINT> visible;
    bool active=false,dirty=true;
    float step=0;
    void lost() {
        release(meshes); release(markers); release(input); release(resolved);
        release(order); release(ids); release(decl); release(ps); release(vs);
        passes.clear(); visible.clear(); active=false; dirty=true;
    }
    static float half(WORD h) {
        const int exp=(h>>10)&31;
        const float mantissa=float((h&1023)+(exp ? 1024 : 0));
        return ldexpf((h&32768)?-mantissa:mantissa,(exp ? exp : 1)-25);
    }
    bool open(IDirect3DDevice9* d,const ObjectArt& art,File& file,UINT points,UINT indices,DWORD indexOffset) {
        if (FAILED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(grovePS),&ps)) ||
            FAILED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(groveVS),&vs))) return false;
        using Pixel=MapPass::Texel;
        struct Vertex { short p[4],root[2]; WORD uv[2]; };
        std::vector<Vertex> vertices(points);
        std::vector<WORD> ix(indices);
        if (!file.read(vertices.data(),points*sizeof(Vertex)) ||
            SetFilePointer(file.h,indexOffset,nullptr,FILE_BEGIN)!=indexOffset || !file.read(ix.data(),indices*2)) return false;
        // Group identical material states without reordering alpha passes.
        std::vector<int> group(art.draws.size(),-1);
        UINT longest=0;
        const UINT variants=15*art.groups;
        for (UINT i=0;i<art.draws.size();++i) {
            const auto& part=art.draws[i];
            if (part.stream) continue;
            if (part.model>=variants) return false;
            UINT type=part.model/15;
            if (art.ice && type>=art.ice-1 && type<art.ice+7) type=art.ice-1;
            UINT g=0;
            for (;g<passes.size();++g) {
                const Draw& p=passes[g];
                if (p.model==type && p.texture==part.texture && p.stage==part.stage && p.material==part.material) break;
            }
            if (g==passes.size()) {
                Draw p=part; p.model=type;
                passes.push_back(p);
            }
            passes[g].faces=(std::max)(passes[g].faces,part.faces);
            longest=(std::max)(longest,part.faces*3);
            group[i]=g;
        }
        if (!longest || longest>65535 || passes.size()>512) return false;
        const UINT first=variants*passes.size();
        const UINT base=first+(indices+3)/4;
        const UINT rows=(base+2*points+1023)/1024;
        if (rows>4096) return false;
        step=1.f/rows;
        std::vector<Pixel> header(first);
        for (UINT i=0;i<group.size();++i) if (group[i]>=0) {
            const auto& p=art.draws[i];
            auto& ref=header[group[i]*variants+p.model];
            if (ref.y) return false;
            for (UINT j=p.start;j<p.start+3*p.faces;++j) if (ix[j]>=p.count) return false;
            ref={float(first*4+p.start),float(3*p.faces),float(base+2*p.first)};
        }
        if (!MapPass::fill(d,meshes,1024,rows,[&](Pixel* row,UINT y) {
            for (UINT x=0;x<1024;++x) {
                UINT k=y*1024+x;
                if (k<first) row[x]=header[k];
                else if (k<base) {
                    UINT j=(k-first)*4;
                    row[x]={float(ix[j]),j+1<indices ? float(ix[j+1]) : 0,j+2<indices ? float(ix[j+2]) : 0,
                            j+3<indices ? float(ix[j+3]) : 0};
                } else if (k-base<2*points) {
                    const Vertex& v=vertices[(k-base)/2];
                    row[x]=((k-base)&1) ? Pixel{float(v.root[0]),float(v.root[1]),half(v.uv[0]),half(v.uv[1])}
                                       : Pixel{float(v.p[0]),float(v.p[1]),float(v.p[2]),float(v.p[3])};
                }
            }
        })) return false;
        const D3DVERTEXELEMENT9 layout[]={
            {0,0,D3DDECLTYPE_FLOAT1,0,D3DDECLUSAGE_POSITION,0},
            {1,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,1},
            {1,20,D3DDECLTYPE_FLOAT1,0,D3DDECLUSAGE_TEXCOORD,6}, D3DDECL_END()
        };
        if (FAILED(d->CreateVertexDeclaration(layout,&decl)) ||
            FAILED(d->CreateVertexBuffer(4*longest,D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&ids,nullptr)) ||
            FAILED(d->CreateIndexBuffer(2*longest,D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&order,nullptr))) return false;
        void* dst;
        if (FAILED(ids->Lock(0,0,&dst,0))) return false;
        for (UINT j=0;j<longest;++j) static_cast<float*>(dst)[j]=float(j);
        if (FAILED(ids->Unlock()) || FAILED(order->Lock(0,0,&dst,0))) return false;
        for (UINT j=0;j<longest;++j) static_cast<WORD*>(dst)[j]=WORD(j);
        return SUCCEEDED(order->Unlock());
    }
    bool draw(IDirect3DDevice9* d,const ObjectArt& a,const std::vector<Bucket>& b) const {
        if (visible.empty()) return true;
        if (FAILED(d->SetVertexDeclaration(decl)) || FAILED(d->SetVertexShader(vs)) ||
            FAILED(d->SetStreamSource(0,ids,0,4)) || FAILED(d->SetIndices(order)) ||
            FAILED(d->SetTexture(D3DVERTEXTEXTURESAMPLER1,meshes))) return false;
        const float style[]={0,0,0,0};
        d->SetPixelShaderConstantF(0,style,1);
        for (UINT i:visible) {
            const auto& p=passes[i];
            const float param[]={float(i*15*a.groups),step,0,0};
            if (FAILED(d->SetVertexShaderConstantF(11,param,1)) ||
                FAILED(d->SetTexture(1,a.textures[p.texture])) || !setMaterial(d,p.material) ||
                !b[a.offset+p.model].draw(d,0,3*p.faces,0,p.faces)) return false;
        }
        return true;
    }
} grove;
