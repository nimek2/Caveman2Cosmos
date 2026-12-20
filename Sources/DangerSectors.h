#pragma once
#include <vector>

namespace TurnIndexes
{
	// Mark possible query centers on write. Each read then needs one sector,
	// including when the radius straddles a seam in a partially filled sector.
	struct DangerSectors
	{
		typedef unsigned long long Stamp;
		enum { RADIUS = 4 };
		int width, height, stride, teams;
		bool wrapX, wrapY;
		Stamp clock, global;
		std::vector<Stamp> stamps;
		DangerSectors() : width(0), height(0), stride(0), teams(0), wrapX(false), wrapY(false), clock(1), global(1) {}
		void reset(int w, int h, int n, bool wx, bool wy)
		{
			width = w; height = h; stride = (w+7)/8; teams = n;
			wrapX = wx; wrapY = wy;
			global = ++clock;
			stamps.assign(size_t(stride)*((h+7)/8)*(n+1), 0);
		}
		static int axis(int v, int limit, bool wrap, int* out)
		{
			return bands(v, RADIUS, limit, wrap, out);
		}
		// Read the complete square, including partial sectors across either
		// map seam. The four-tile write halo remains conservative for tactics.
		// Geography uses the exact, unpadded sectors from TravelCache.
		enum { MAX_REACH = 12 };
		static int bands(int center, int radius, int limit, bool wrap, int* out)
		{
			int n = 0;
			for (int i = center-radius; i <= center+radius; ++i)
			{
				int p = i;
				if (p < 0 || p >= limit)
				{
					if (!wrap) continue;
					p = (p%limit+limit)%limit;
				}
				if (!n || out[n-1] != p/8) out[n++] = p/8;
			}
			return n;
		}
		Stamp region(int x, int y, int team, int radius, const std::vector<unsigned>& terrain, unsigned& revision) const
		{
			revision = 0;
			if (radius < 0 || radius > MAX_REACH || team < 0 || team >= teams || !width || !height
				|| terrain.size() != size_t(stride)*((height+7)/8)) return 0;
			int xs[2*MAX_REACH+1], ys[2*MAX_REACH+1];
			const int nx = bands(x,radius,width,wrapX,xs), ny = bands(y,radius,height,wrapY,ys);
			Stamp latest = global;
			for (int i=0; i<nx; ++i)
				for (int j=0; j<ny; ++j)
				{
					const int sector = ys[j]*stride+xs[i], offset = sector*(teams+1);
					if (terrain[sector] > revision) revision = terrain[sector];
					if (stamps[offset] > latest) latest = stamps[offset];
					if (stamps[offset+1+team] > latest) latest = stamps[offset+1+team];
				}
			return latest;
		}
		void touch(int x, int y, int team)
		{
			if (x < 0 || y < 0 || x >= width || y >= height) { global = ++clock; return; }
			int xs[9], ys[9];
			const int nx = axis(x,width,wrapX,xs), ny = axis(y,height,wrapY,ys);
			const int layer = team >= 0 && team < teams ? team+1 : 0;
			++clock;
			for (int i=0; i<nx; ++i)
				for (int j=0; j<ny; ++j)
					stamps[(ys[j]*stride+xs[i])*(teams+1)+layer] = clock;
		}
		Stamp read(int x, int y, int team, int range) const
		{
			if (range > RADIUS || x < 0 || y < 0 || x >= width || y >= height || team < 0 || team >= teams) return clock;
			const int offset = (y/8*stride+x/8)*(teams+1);
			const Stamp local = stamps[offset], sight = stamps[offset+1+team];
			const Stamp latest = local > sight ? local : sight;
			return latest > global ? latest : global;
		}
	};
	extern DangerSectors sectors;
}
