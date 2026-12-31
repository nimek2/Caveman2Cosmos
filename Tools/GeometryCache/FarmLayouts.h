#pragma once

// References point into the immutable layout section of C2CMapImprovements.
// A recipe owns a small set of alternatives. Only its selected prefix is resident.
struct FarmLayouts {
    struct Header {
        UINT firstModel, eras, styles, variants, patterns, pieces;
        WORD cultivated[3][2]; // Rice, wheat and potatoes, idle and worked.
    };
    struct Recipe { UINT first, rate; };
    struct Pattern { UINT buildings, fields; BYTE houses, count; WORD banks; };
    struct Piece { short x,y; WORD model; BYTE turn, area; };
    struct Selection {
        const Piece *buildings,*fields;
        UINT houses, count, banks;
        WORD overlay;
        BYTE treeCut;

        bool corn;
    };
    const Header* header=nullptr;
    const char* names=nullptr;
    const Recipe* recipes=nullptr;
    const Pattern* patterns=nullptr;
    const Piece* pieces=nullptr;

    struct Extent { float u,v; };
    std::vector<Extent> bounds;

    // Measure the soil mesh once, in the existing upload. A stalk or shadow
    // can extend beyond this footprint and must not displace nearby fields.
    bool measure(const D3DLOCKED_RECT& r,UINT rows,UINT width) {
        const UINT limit=rows*width;
        if (header->pieces>limit) return false;
        auto texel=[&](UINT i) {
            return reinterpret_cast<const float*>(static_cast<const BYTE*>(r.pBits)+
                (i/width)*r.Pitch)+4*(i%width);
        };
        for (UINT i=0;i<header->pieces;++i) {
            const Piece& p=pieces[i];
            Extent& b=bounds[p.model];
            if (!(p.area&15) || b.u!=0) continue;
            const float address=texel(i)[2];
            if (!(address>=0 && address<limit)) return false;
            const float* span=texel(UINT(address));
            if (!(span[0]>=0 && span[0]<=limit && span[1]>=0 && span[1]<=(limit-span[0])/2)) return false;
            if (!span[1]) { b.u=-1; continue; }
            for (UINT j=0;j<UINT(span[1]);++j) {
                const float* v=texel(UINT(span[0])+2*j);
                b.u=(std::max)(b.u,fabsf(v[0]));
                b.v=(std::max)(b.v,fabsf(v[1]));
            }
        }
        return true;
    }

    struct Plot {
        float x,y,u,v;
        bool diagonal;
        // Project the two footprints onto their local axes. All authored
        // rotations are multiples of 45 degrees.
        bool overlaps(const Plot& b,int dx,int dy) const {
            const float a=x-b.x-dx,c=y-b.y-dy;
            const float k=.70710678f;
            const float r=k*(u+v),s=k*(b.u+b.v);
            if ((!diagonal || !b.diagonal) &&
                (fabsf(a)>=(diagonal?r:u)+(b.diagonal?s:b.u) ||
                 fabsf(c)>=(diagonal?r:v)+(b.diagonal?s:b.v))) return false;
            return !(diagonal || b.diagonal) ||
                (fabsf(a+c)*k<(diagonal?u:r)+(b.diagonal?b.u:s) &&
                 fabsf(c-a)*k<(diagonal?v:r)+(b.diagonal?b.v:s));
        }
    };

    Plot footprint(const Selection& farm,UINT i) const {
        const Piece* p=&farm.fields[i];
        // The corn and soil leaves can occur in either order at one site.
        if (bounds[p->model].u<0) {
            for (UINT j=0;j<farm.count;++j) {
                const Piece& q=farm.fields[j];
                if (q.x==p->x && q.y==p->y && bounds[q.model].u>0) { p=&q; break; }
            }
        }
        Extent b=bounds[p->model];
        if (b.u<=0) b.u=b.v=sqrtf(float(p->area&15))/24;
        if (p->turn&2) std::swap(b.u,b.v);
        return {p->x/16384.f,p->y/16384.f,b.u,b.v,(p->turn&1)!=0};
    }

    bool read(const BYTE*& data,UINT size,UINT models) {
        if (size<sizeof(Header)) return false;
        const auto& h=*reinterpret_cast<const Header*>(data);
        if (!h.eras || !h.styles || h.eras>256 || h.styles>256 || !h.variants ||
            h.variants>256 || !h.firstModel || h.firstModel>models) return false;
        for (const auto& ids:h.cultivated) for (WORD id:ids)
            if (id && (id<h.firstModel || id>models)) return false;
        const UINT n=h.eras+h.styles, count=h.eras*h.styles*2*5*4;
        if (sizeof(Header)+n*64+count*sizeof(Recipe)+UINT64(h.patterns)*sizeof(Pattern)
            +UINT64(h.pieces)*sizeof(Piece)>size) return false;
        names=reinterpret_cast<const char*>(&h+1);
        recipes=reinterpret_cast<const Recipe*>(names+n*64);
        patterns=reinterpret_cast<const Pattern*>(recipes+count);
        pieces=reinterpret_cast<const Piece*>(patterns+h.patterns);
        for (UINT i=0;i<n;++i) if (names[i*64+63]) return false;
        for (UINT i=0;i<count;++i) if (UINT64(recipes[i].first)+h.variants>h.patterns) return false;
        for (UINT i=0;i<h.patterns;++i) {
            const Pattern& p=patterns[i];
            if (UINT64(p.buildings)+p.houses>h.pieces || UINT64(p.fields)+p.count>h.pieces) return false;
        }
        for (UINT i=0;i<h.pieces;++i)
            if (pieces[i].model<h.firstModel || pieces[i].model>models || pieces[i].turn>=8) return false;
        data=reinterpret_cast<const BYTE*>(pieces+h.pieces);
        bounds.assign(models+1,Extent{});
        header=&h;
        return true;
    }

    bool select(Selection& out,const char* era,const char* style,bool vertical,UINT bonus,
                UINT flags,UINT x,UINT y,UINT yields,UINT banks) const {
        const Header& h=*header;
        UINT e=0,s=0;
        while (e<h.eras && strcmp(names+64*e,era)) ++e;
        while (s<h.styles && strcmp(names+64*(h.eras+s),style)) ++s;
        if (e==h.eras || s==h.styles) return false;
        const Recipe& recipe=recipes[(((e*h.styles+s)*2+vertical)*5+bonus)*4+(flags&3)];
        // World coordinates survive viewport rolls. Never consume a game RNG draw.
        UINT seed=x*0x9e3779b9u+y*0x85ebca6bu+e*0xc2b2ae35u;
        seed=(seed^(seed>>16))*0x7feb352du;
        seed^=seed>>15;
        const Pattern* best=nullptr;
        UINT score=5;
        for (UINT i=0;i<h.variants && score;++i) {
            const Pattern& p=patterns[recipe.first+(seed+i)%h.variants];
            UINT hit=p.banks & banks, cost=0;
            while (hit) { hit&=hit-1; ++cost; }
            if (cost<score) { best=&p; score=cost; }
        }
        if (!best) return false;
        out={pieces+best->buildings,pieces+best->fields,best->houses,0,banks,0,BYTE(best->banks>>8),bonus==1};
        if (bonus>=2 && (flags&64)) {
            out.overlay=h.cultivated[bonus-2][(flags&128)!=0];
            if (!out.overlay) return false;
        }
        const UINT64 target=UINT64(yields)*recipe.rate;
        UINT cells=0;
        while (out.count<best->count && cells<target) {
            const Piece& p=out.fields[out.count];
            if (!(banks & (p.area>>4))) cells+=p.area&15;
            ++out.count;
        }
        return true;
    }
};
