#pragma once

// A group head may keep one numeric objective. Never keep a path, a pointer,
// a successful legality check, or a negative search result across turns.
namespace AIPlans
{
	enum Kind { EMPTY, GARRISON, RESOURCE, SETTLE, EXPLORE, WORK_CITY, SIEGE, RETREAT, UPGRADE, KIND_COUNT };

	struct Context
	{
		int owner, team, group, size, role, map, origin;
	};

	struct Plan
	{
		Kind kind;
		Context source;
		int firstTurn, lastTurn, target, targetOwner, object, policy;
		unsigned int generation;

		Plan() : kind(EMPTY) {}
		void clear() { kind = EMPTY; }

		void remember(Kind next, const Context& now, int turn, unsigned int epoch,
			int index, int owner, int detail, int rule)
		{
			kind = next;
			source = now;
			firstTurn = lastTurn = turn;
			generation = epoch;
			target = index;
			targetOwner = owner;
			object = detail;
			policy = rule;
		}

		// Consume the candidate before validation. Only a successful check may
		// renew it. The original deadline does not slide with subsequent hits.
		bool take(Kind wanted, const Context& now, int turn, unsigned int epoch, int rule)
		{
			if (kind != wanted || turn == lastTurn) return false;
			clear();
			const int period = wanted == SIEGE || wanted == EXPLORE || wanted == RETREAT || wanted == UPGRADE ? 3 : 5;
			return generation == epoch && policy == rule && turn > firstTurn
				&& turn - firstTurn < period && turn - lastTurn == 1
				&& source.owner == now.owner && source.team == now.team
				&& source.group == now.group && source.size == now.size
				&& source.role == now.role && source.map == now.map
				&& (now.origin != source.origin || wanted == GARRISON
					|| (wanted == RESOURCE && now.origin == target));
		}

		void accept(Kind wanted, int turn, int origin)
		{
			kind = wanted;
			lastTurn = turn;
			source.origin = origin;
		}
	};

	extern bool enabled;
	void reset();
	void beginRound(int turn, bool usePlans);
}
