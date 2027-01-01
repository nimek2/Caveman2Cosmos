#pragma once

// A single 4 x 4 patch. Each axis spans 32 height intervals. All passes
// clamp the same vertices at the edges, including a partial last patch.
struct GroundView {
    struct Origin { float x,y; };
    IDirect3DVertexBuffer9* placements=nullptr;
    UINT capacity=0;
    std::vector<Origin> origins;
    std::vector<MapModels::Block> blocks;
    float previous[16]={};
    bool cached=false,uploaded=false;
};
struct GroundGrid : GroundView {
    // BtS can submit both sides of the map seam on every frame.
    GroundView other;
    struct Position { float x,y,z; };
    static constexpr UINT side=33,vertices=side*side,faces=32*32*2;
    IDirect3DVertexBuffer9* mesh=nullptr;
    IDirect3DIndexBuffer9* indices=nullptr;
    IDirect3DVertexDeclaration9* layout=nullptr;
    float scale=0,halfX=0,halfY=0;

    void lost() {
        MapModels::release(mesh);
        MapModels::release(indices);
        MapModels::release(placements);
        MapModels::release(layout);
        MapModels::release(other.placements);
        other=GroundView{};
        capacity=0;
        cached=uploaded=false;
    }
    ~GroundGrid() { lost(); }

    bool open(IDirect3DDevice9* d,UINT w,UINT h) {
        scale=LandscapeCache::plotSize;
        halfX=w*.5f;
        halfY=h*.5f;
        const D3DVERTEXELEMENT9 elements[]={
            {0,0,D3DDECLTYPE_FLOAT3,0,D3DDECLUSAGE_POSITION,0},
            {1,0,D3DDECLTYPE_FLOAT2,0,D3DDECLUSAGE_TEXCOORD,0},D3DDECL_END()};
        if (FAILED(d->CreateVertexDeclaration(elements,&layout)) ||
            FAILED(d->CreateVertexBuffer(vertices*sizeof(Position),D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&mesh,nullptr)) ||
            FAILED(d->CreateIndexBuffer(faces*6,D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&indices,nullptr)))
            return false;
        void* dst;
        if (FAILED(mesh->Lock(0,0,&dst,0))) return false;
        Position* p=static_cast<Position*>(dst);
        for (UINT y=0;y<side;++y) for (UINT x=0;x<side;++x)
            *p++={float(x)*(scale/8),-float(y)*(scale/8),0};
        if (FAILED(mesh->Unlock()) || FAILED(indices->Lock(0,0,&dst,0))) return false;
        WORD* out=static_cast<WORD*>(dst);
        for (UINT y=0;y<32;++y) for (UINT x=0;x<32;++x) {
            const WORD n=WORD(y*side+x);
            *out++=n; *out++=n+side; *out++=n+side+1;
            *out++=n; *out++=n+side+1; *out++=n+1;
        }
        return SUCCEEDED(indices->Unlock());
    }

    // BtS queues partial globe updates before it sets the camera viewport.
    // Cull with the supplied frustum, but draw only into its rectangle in
    // the map texture. Snap both edges to pixels and adjust the transform
    // so the samples line up with a full update, even at the map seam.
    bool overviewViewport(IDirect3DDevice9* d,const float*& clip,float (&adjusted)[16]) const {
        const float sx=clip[0]*halfX*scale,sy=clip[5]*halfY*scale;
        if (clip[1] || clip[2] || clip[4] || clip[6] || sx<=0 || sy<=0 ||
            (sx<=1.0001f && sy<=1.0001f)) return true;
        D3DVIEWPORT9 v;
        if (FAILED(d->GetViewport(&v))) return false;
        memcpy(adjusted,clip,sizeof(adjusted));
        auto fit=[](DWORD& start,DWORD& size,float zoom,float sign,float& factor,float& shift) {
            const float half=.5f*size,center=half*(1-sign*shift/zoom),radius=half/zoom;
            const float lo=(std::max)(0.f,std::round(center-radius));
            const float hi=(std::min)(float(size),std::round(center+radius));
            if (hi<=lo) return false;
            factor*=size/(zoom*(hi-lo));
            shift=sign*(size-lo-hi)/(hi-lo);
            start+=DWORD(lo);
            size=DWORD(hi-lo);
            return true;
        };
        clip=adjusted;
        return fit(v.X,v.Width,sx,1,adjusted[0],adjusted[3])
            && fit(v.Y,v.Height,sy,-1,adjusted[5],adjusted[7])
            && SUCCEEDED(d->SetViewport(&v));
    }

    // D3D clip planes in world space. Test the most positive point of
    // each box, with a guard band for art extending past a plot centre.
    struct Frustum {
        float planes[6][4];
        explicit Frustum(const float* m) {
            for (int i=0;i<4;++i) {
                planes[0][i]=m[12+i]+m[i];   planes[1][i]=m[12+i]-m[i];
                planes[2][i]=m[12+i]+m[4+i]; planes[3][i]=m[12+i]-m[4+i];
                planes[4][i]=m[8+i];        planes[5][i]=m[12+i]-m[8+i];
            }
        }
        bool intersects(float left,float bottom,float right,float top) const {
            for (const auto& p:planes)
                if (p[0]*(p[0]<0 ? left : right)+p[1]*(p[1]<0 ? bottom : top)+
                    p[2]*(p[2]<0 ? 0 : 255)+p[3]<0) return false;
            return true;
        }
    };

    // Split the longer dimension. Off-screen rectangles cost one test,
    // independent of their area. No per-map tree or per-patch nodes.
    void visit(const Frustum& f,int x,int y,int nx,int ny) {
        const float left=(4*x-halfX-.5f)*scale,top=(halfY+.5f-4*y)*scale;
        const float pad=scale*.5f;
        if (!f.intersects(left-pad,top-4*ny*scale-pad,left+4*nx*scale+pad,top+pad)) return;
        if (nx>1 && nx>=ny) {
            visit(f,x,y,nx/2,ny);
            visit(f,x+nx/2,y,nx-nx/2,ny);
        } else if (ny>1) {
            visit(f,x,y,nx,ny/2);
            visit(f,x,y+ny/2,nx,ny-ny/2);
        } else {
            origins.push_back({left,top});
            blocks.push_back({4*x-1,int(2*halfY)-4*y});
        }
    }

    bool select(const float* clip) {
        if (cached && !memcmp(previous,clip,sizeof(previous))) return true;
        if (other.cached && !memcmp(other.previous,clip,sizeof(previous))) {
            std::swap(static_cast<GroundView&>(*this),other);
            return true;
        }
        Frustum f(clip);
        // BtS supplies translated cameras for map wrapping. Reject entire
        // copies first so they do not evict a stationary camera's batch.
        if (!f.intersects(-halfX*scale,-halfY*scale,halfX*scale,halfY*scale)) return false;
        std::swap(static_cast<GroundView&>(*this),other);
        origins.clear();
        blocks.clear();
        visit(f,0,0,(int(2*halfX)+4)/4,(int(2*halfY)+4)/4);
        memcpy(previous,clip,sizeof(previous));
        cached=!origins.empty();
        // Sub-tile pans often move the camera without changing any origins.
        if (other.uploaded && other.blocks==blocks) {
            std::swap(placements,other.placements);
            std::swap(capacity,other.capacity);
            other.uploaded=false;
            uploaded=true;
        } else uploaded=false;
        return cached;
    }

    bool draw(IDirect3DDevice9* d) {
        const UINT count=origins.size();
        if (capacity<count) {
            MapModels::release(placements);
            capacity=0;
            if (FAILED(d->CreateVertexBuffer((count+64)*sizeof(Origin),D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,
                0,D3DPOOL_DEFAULT,&placements,nullptr))) return false;
            capacity=count+64;
        }
        if (!uploaded) {
            void* dst;
            if (FAILED(placements->Lock(0,count*sizeof(Origin),&dst,D3DLOCK_DISCARD))) return false;
            memcpy(dst,origins.data(),count*sizeof(Origin));
            if (FAILED(placements->Unlock())) return false;
            uploaded=true;
        }
        return SUCCEEDED(d->SetVertexDeclaration(layout)) &&
            SUCCEEDED(d->SetStreamSource(0,mesh,0,sizeof(Position))) &&
            SUCCEEDED(d->SetStreamSourceFreq(0,D3DSTREAMSOURCE_INDEXEDDATA|count)) &&
            SUCCEEDED(d->SetStreamSource(1,placements,0,sizeof(Origin))) &&
            SUCCEEDED(d->SetStreamSourceFreq(1,D3DSTREAMSOURCE_INSTANCEDATA|1)) &&
            SUCCEEDED(d->SetIndices(indices)) &&
            SUCCEEDED(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,vertices,0,faces));
    }
};
