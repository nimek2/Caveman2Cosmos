#pragma once

// One read-only strike/bombing selector. Never retain a candidate across
// execution of a mission. Keep player and unit slot order for equal odds.
class AirDecision
{
	struct Candidate
	{
		const CvUnit* unit;
		int x, y, range, chance;
	};
	const CvUnit& attacker;
	const int radius;
	bool queried, ready;
	unsigned long long revision;
	std::vector<Candidate> candidates;

	void prepare()
	{
		candidates.clear();
		for (int i=0; i<MAX_PLAYERS; ++i)
		{
			const CvPlayer& player = GET_PLAYER((PlayerTypes)i);
			if (!player.isAlive() || attacker.isInvisible(player.getTeam(),false,false)) continue;
			TurnRoster::Candidates nearby(player,TurnRoster::AIR,radius,attacker.plot());
			while (const CvUnit* u = nearby.next())
			{
				if (!u->canAirDefend() || u->isMadeInterception() || !attacker.isEnemy(player.getTeam(),NULL,u)) continue;
				if (u->getDomainType()==DOMAIN_AIR && (u->hasMoved() || !u->getGroup()
					|| u->getGroup()->getActivityType()!=ACTIVITY_INTERCEPT)) continue;
				const Candidate c = {u,u->getX(),u->getY(),u->airRange(),u->currInterceptionProbability()};
				if (c.chance>0) candidates.push_back(c);
			}
		}
		revision = UnitWork::reachRevision();
		ready = true;
	}

public:
	AirDecision(const CvUnit& unit,int range) : attacker(unit),radius(range),queried(false),ready(false),revision(0) {}

	const CvUnit* best(const CvPlot* target)
	{
		// A single query is cheaper with the native target-specific index.
		if (!SmartUnits::enabled || !queried || attacker.isHuman() || attacker.isNPC()
			|| stepDistance(attacker.getX(),attacker.getY(),target->getX(),target->getY())>radius)
		{
			queried = true;
			return attacker.bestInterceptor(target);
		}
		if (!ready || revision!=UnitWork::reachRevision()) prepare();
		int score = 0;
		const CvUnit* winner = NULL;
		for (size_t i=0; i<candidates.size(); ++i)
		{
			const Candidate& c = candidates[i];
			if (c.chance>score && plotDistance(c.x,c.y,target->getX(),target->getY())<=c.range)
			{
				winner = c.unit;
				score = c.chance;
			}
		}
		return winner;
	}
};
