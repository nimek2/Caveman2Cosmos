#pragma once

// Increment only when existing games must rebuild stored modifiers or repair
// persistent totals. AI/cache/compiler/performance changes do not bump this.
namespace ModifierRecalculation
{
	enum { CURRENT_VERSION = 1 }; // Food, free grants, dependencies and yield totals.

	struct State
	{
		int completedVersion;
		unsigned int completedAssetCheckSum;

		State() : completedVersion(0), completedAssetCheckSum(0) {}

		bool isRequired(unsigned int currentAssetCheckSum) const
		{
			return completedVersion != CURRENT_VERSION
				|| completedAssetCheckSum != currentAssetCheckSum;
		}

		void complete(unsigned int currentAssetCheckSum)
		{
			completedVersion = CURRENT_VERSION;
			completedAssetCheckSum = currentAssetCheckSum;
		}
	};
}
