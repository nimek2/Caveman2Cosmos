// Included inside MapMarkers. The optional YLD1 trailer follows the button
// directory so an existing city atlas can still be used without yield art.
struct YieldLayer {
    struct Stack {
        Point base;
        int amounts[3];
        float scale;
        DWORD tint;
    };
    struct Corner {
        Point anchor;
        DWORD tint;
        float x,y,u,v;
    };
    float layout[27]; // per model: billboard Y followed by x, y, size, UV height per slot
    IDirect3DTexture9* strip=nullptr;
    IDirect3DVertexShader9* shader=nullptr;
    IDirect3DPixelShader9* pixel=nullptr;
    IDirect3DVertexBuffer9* buffer=nullptr;
    std::map<int,Stack> plots;
    UINT capacity=0,count=0;
    bool dirty=false;

    ~YieldLayer() {
        if (buffer) buffer->Release();
        if (shader) shader->Release();
        if (pixel) pixel->Release();
        if (strip) strip->Release();
    }
    void load(MapModels::File& file,IDirect3DDevice9* d) {
        char magic[4];
        if (!file.read(magic,4) || memcmp(magic,"YLD1",4) || !file.read(layout,sizeof(layout))) return;
        IDirect3DTexture9* texture=nullptr;
        if (FAILED(d->CreateTexture(64,1920,1,0,D3DFMT_DXT3,D3DPOOL_MANAGED,&texture,nullptr))) return;
        D3DLOCKED_RECT lock;
        if (SUCCEEDED(texture->LockRect(0,&lock,nullptr,0))) {
            bool ok=true;
            for (int i=0;i<480 && ok;++i) ok=file.read(static_cast<BYTE*>(lock.pBits)+i*lock.Pitch,256);
            if (SUCCEEDED(texture->UnlockRect(0)) && ok &&
                SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(yieldsVS),&shader)) &&
                SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(globeOverlayPS),&pixel))) {
                strip=texture;
                return;
            }
        }
        texture->Release();
    }

    bool change(int x,int y,int w,int h,const int* values,float scale,float alpha) {
        if (!strip || x<0 || x>=w || y<0 || y>=h) return false;
        const int id=x+w*y;
        if (!values && !scale) {
            if (plots.erase(id)) dirty=true;
            return true;
        }
        if (values) {
            // BtS samples at both offsets of stack zero, but applies only
            // the Y offset to the billboard. The terrain query uses eight
            // intervals per tile and the NW-SE diagonal, then clamps to sea.
            LandscapeCache::CachedTerrain field;
            const float size=LandscapeCache::plotSize;
            if (!field.data || field.w!=UINT(w) || field.h!=UINT(h) || size<100) return false;
            const float u=(40/size-.5f)*8,v=(.5f-50/size)*8;
            const int col=int(floorf(u)),row=int(floorf(v));
            const UINT i=16*(x+1)+2*col,j=16*(h-y)+2*row;
            const BYTE* p=field.data+j*field.stride+i;
            const float a=p[0],b=p[2],c=p[2*field.stride],e=p[2*field.stride+2];
            const float fx=u-col,fy=v-row;
            const float z=a+(b-a)*fx+(c-a)*fy+(a+e-b-c)*(std::min)(fx,fy);
            Stack& s=plots[id];
            s.base={(x+.5f-w*.5f)*size,(y-h*.5f)*size+50,(std::max)(field.sea,z)+6};
            for (int k=0;k<3;++k) s.amounts[k]=std::clamp(values[k],0,29);
        }
        auto it=plots.find(id);
        if (it==plots.end()) return false;
        it->second.scale=scale;
        it->second.tint=0xffffff | (DWORD(alpha*255+.5f)<<24);
        dirty=true;
        return true;
    }

    bool upload(IDirect3DDevice9* d) {
        if (!dirty) return true;
        const UINT needed=UINT(plots.size())*2*3*6; // two passes, three yields, six vertices
        if (needed>capacity) {
            const UINT n=(needed+1023)&~1023u;
            IDirect3DVertexBuffer9* next=nullptr;
            if (FAILED(d->CreateVertexBuffer(n*sizeof(Corner),D3DUSAGE_WRITEONLY,0,D3DPOOL_MANAGED,&next,nullptr))) return false;
            if (buffer) buffer->Release();
            buffer=next;
            capacity=n;
        }
        void* dst;
        if (FAILED(buffer->Lock(0,needed*sizeof(Corner),&dst,0))) return false;
        auto out=static_cast<Corner*>(dst);
        // Two native passes share the same layout, even when one slot is
        // empty. Preserve the space but skip transparent quads.
        for (int pass=0;pass<2;++pass) for (const auto& item:plots) {
            const Stack& s=item.second;
            const int n=(s.amounts[0]>0)+(s.amounts[1]>0)+(s.amounts[2]>0);
            const float* box=layout+(n==3 ? 14 : n==2 ? 5 : 0);
            Point anchor=s.base;
            anchor.y+=*box++*s.scale;
            for (int k=0;k<3;++k) {
                const int amount=s.amounts[k];
                if (!amount) continue;
                const int units=pass ? amount%5 : amount/5;
                if (units) {
                    const float v=(10*k+(pass ? 0 : 4)+units-1)/30.f;
                    for (int corner : {0,1,2,3,2,1}) {
                        const float right=float(corner>>1),bottom=float(corner&1);
                        *out++={anchor,s.tint,(box[0]+right*box[2])*s.scale,
                            (box[1]+(1-bottom)*box[2])*s.scale,right,v+bottom*box[3]};
                    }
                }
                box+=4;
            }
        }
        count=UINT(out-static_cast<Corner*>(dst));
        if (FAILED(buffer->Unlock())) return false;
        dirty=false;
        return true;
    }

    void draw(IDirect3DDevice9* d,const BYTE* const* cameras,const BYTE* const* end) {
        if (!upload(d) || !count) return;
        d->SetVertexShader(shader);
        d->SetPixelShader(pixel);
        d->SetFVF(D3DFVF_XYZ|D3DFVF_DIFFUSE|D3DFVF_TEX2);
        d->SetStreamSource(0,buffer,0,sizeof(Corner));
        d->SetTexture(0,strip);
        d->SetSamplerState(0,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP);
        d->SetSamplerState(0,D3DSAMP_ADDRESSV,D3DTADDRESS_CLAMP);
        for (auto c=cameras;c!=end;++c) {
            d->SetVertexShaderConstantF(0,reinterpret_cast<const float*>(*c+172),4);
            d->SetVertexShaderConstantF(4,reinterpret_cast<const float*>(*c+136),1);
            for (UINT i=0;i<count;i+=3*32768)
                d->DrawPrimitive(D3DPT_TRIANGLELIST,i,(std::min)(32768u,(count-i)/3));
        }
    }
};
