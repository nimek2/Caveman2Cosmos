#pragma once

// Two world-space UV layers share a texture. The local pack stores the
// scale, U/V rates and alpha from each WaterPlaneInfo, in that order.
struct MapWater {
    IDirect3DTexture9* image=nullptr;
    float layers[8]={};
    DWORD start=GetTickCount();
    void lost() { MapModels::release(image); }
    bool open(IDirect3DDevice9* d,MapModels::File& file) {
        if (!file.read(layers,sizeof(layers))) return false;
        for (float value:layers) if (!std::isfinite(value)) return false;
        return layers[0]>0 && layers[4]>0 && layers[7]>=0 && layers[7]<=1 && file.texture(d,&image);
    }
    float elapsed() const { return (GetTickCount()-start)*.001f; }

    bool sample(IDirect3DDevice9* d) const {
        return SUCCEEDED(d->SetSamplerState(7,D3DSAMP_MINFILTER,D3DTEXF_LINEAR)) &&
            SUCCEEDED(d->SetSamplerState(7,D3DSAMP_MAGFILTER,D3DTEXF_LINEAR)) &&
            SUCCEEDED(d->SetSamplerState(7,D3DSAMP_MIPFILTER,D3DTEXF_LINEAR)) &&
            SUCCEEDED(d->SetSamplerState(7,D3DSAMP_ADDRESSU,D3DTADDRESS_WRAP)) &&
            SUCCEEDED(d->SetSamplerState(7,D3DSAMP_ADDRESSV,D3DTADDRESS_WRAP)) &&
            SUCCEEDED(d->SetSamplerState(7,D3DSAMP_SRGBTEXTURE,FALSE)) &&
            SUCCEEDED(d->SetTexture(7,image));
    }
    bool bind(IDirect3DDevice9* d) const {
        const float time[]={elapsed(),0,0,0};
        return sample(d) && SUCCEEDED(d->SetVertexShaderConstantF(9,layers,2)) &&
            SUCCEEDED(d->SetVertexShaderConstantF(11,time,1)) &&
            SUCCEEDED(d->SetPixelShaderConstantF(5,layers+4,1)) &&
            SUCCEEDED(d->SetRenderState(D3DRS_ZWRITEENABLE,TRUE));
    }
};
