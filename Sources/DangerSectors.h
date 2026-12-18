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
			int n = 0;
			for (int i = v-RADIUS; i <= v+RADIUS; ++i)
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
