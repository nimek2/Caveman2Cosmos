#pragma once

// Shared by the full tactical grid and the read-only economic phase preview.
// Include after CvPlot. The preview never ages or writes the real grid.
namespace TurnDanger
{
	inline int decay(int previous) { return 2 * previous / 3; }

	inline int source(const CvPlot* plot, PlayerTypes owner, TeamTypes team)
	{
		if (!plot->isVisible(team, false)) return 0;
		int strength = plot->getVisibleEnemyStrength(owner) * 2;
		if (team != plot->getTeam()) strength += plot->getVisibleNonAllyStrength(owner);
		return strength / 3;
	}

	inline int contribution(int strength, int dx, int dy)
	{
		return strength / (1 << std::max(abs(dx), abs(dy)));
	}

	// Invert addPlotDangerSource for one city tile. The symmetric stencil
	// also preserves map wrapping and attenuation at the edge of an area.
	inline int preview(const CvPlot* center, PlayerTypes owner, TeamTypes team)
	{
		int value = decay(center->getDangerCount(owner));
		for (int dx = -2; dx <= 2; ++dx)
		{
			for (int dy = -2; dy <= 2; ++dy)
			{
				const CvPlot* p = plotXY(center->getX(), center->getY(), dx, dy);
				if (p && p->getArea() == center->getArea())
					value += contribution(source(p, owner, team), dx, dy);
			}
		}
		return value;
	}
}
