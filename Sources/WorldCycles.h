#pragma once

// Keep both RNG streams, the order of neighbor visits, and Python 2 integer
// division. The caller dispatches rare effects before processing the next plot.
namespace WorldCycles
{
	struct Woods
	{
		TerrainTypes taiga, muddy, lush;
		FeatureTypes burnt, young, forest, ancient, jungle, bamboo;

		void grow(CvPlot& p) const
		{
			if (p.canHaveFeature(bamboo) && !GC.getGame().getSorenRandNum(10, "Bamboo"))
				p.setFeatureType(bamboo, 0);
			else if (p.canHaveFeature(young)) p.setFeatureType(young, 0);
		}

		bool visit(CvPlot& p) const
		{
			const FeatureTypes f = p.getFeatureType();
			CvGame& game = GC.getGame();
			bool burn = false;
			if (f == NO_FEATURE)
			{
				if (!game.getSorenRandNum(10, "New")) grow(p);
			}
			else if (f == burnt)
			{
				const ImprovementTypes old = p.getImprovementType();
				p.setFeatureType(NO_FEATURE, 0);
				if (game.getSorenRandNum(3, "new forest")) grow(p);
				if (p.getImprovementType() != old && p.canHaveImprovement(old, NO_TEAM, true))
					p.setImprovementType(old);
			}
			else if (f == bamboo) burn = !game.getSorenRandNum(50, "Burn");
			else if (f == young)
			{
				burn = game.getSorenRandNum(148, "forestChange") < 2;
				if (!burn)
				{
					const TerrainTypes t = p.getTerrainType();
					int variety = 0;
					if (t == taiga) variety = 2;
					else if (t != lush && t != muddy)
					{
						int leaf = 1, pine = 2;
						for (int x=p.getX()-1; x<=p.getX()+1; ++x)
							for (int y=p.getY()-1; y<=p.getY()+1; ++y)
							{
								if (x == p.getX() && y == p.getY()) continue;
								const CvPlot* q = GC.getMap().plot(x,y);
								if (q && q->getFeatureType() == forest)
								{
									if (q->getFeatureVariety()) ++pine;
									else ++leaf;
								}
							}
						variety = game.getSorenRandNum(100 + 100*leaf/pine, "Leafy") > 100 ? 0 : 1;
					}
					p.setFeatureType(forest, variety);
				}
			}
			else if (f == forest)
			{
				const int roll = game.getSorenRandNum(148, "forestChange");
				if (roll < 3) burn = true;
				else if (roll < 7) p.setFeatureType(ancient, 0);
			}
			else if (f == ancient)
			{
				const int roll = game.getSorenRandNum(64, "Burn");
				burn = roll < 4;
				if (roll == 4)
				{
					p.setFeatureType(NO_FEATURE, 0);
					p.setFeatureType(p.canHaveFeature(jungle) ? jungle : ancient, 0);
				}
			}
			else if (f == jungle) burn = !game.getSorenRandNum(200, "Burn");
			if (burn) p.setFeatureType(burnt, 0);
			return burn;
		}
	};

	enum Action { NONE, ERUPT, SLEEPING, AWAKEN, EXTINCT, REMOVE, FORM };
	struct Volcanoes
	{
		int active, dormant, odds, erupt, sleep, awaken, extinct, form;
		bool roll(int chance) const { return GC.getGame().getSorenRandNum(odds, "Volcano") < chance; }
		Action action(int f) const
		{
			if (f == active) return roll(erupt) ? ERUPT : (roll(sleep) ? SLEEPING : NONE);
			if (f == dormant) return roll(awaken) ? AWAKEN : (roll(extinct) ? EXTINCT : NONE);
			return REMOVE;
		}
	};
}
