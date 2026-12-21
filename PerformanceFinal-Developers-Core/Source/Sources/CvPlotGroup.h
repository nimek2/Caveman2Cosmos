#pragma once

// plotGroup.h

#ifndef CIV4_PLOT_GROUP_H
#define CIV4_PLOT_GROUP_H

#include <vector>

typedef struct
{
	int resourceNodesHash;
	int allNodesHash;
} plotGroupHashInfo;

typedef struct
{
	plotGroupHashInfo	hashInfo;
	int					groupGenerationNumber;
} plotGroupCheckInfo;

class CvPlot;
class CvPlotGroup
	: private bst::noncopyable
{
friend class CvPlot;

public:
    // Compatibility facade for observer-specific lazy trade views. Legacy
    // serialized records are read for old saves, but do not define connectivity.
    bool hasLandConnectionAtTier(const CvPlot& source,const CvPlot& target,int tier) const;
    int getLandConnectionTier(const CvPlot& source,const CvPlot& target,int maxTier=11) const;
    static const std::vector<RouteTypes>& getExistingLandRouteTypes();
    const CvPlot* getLandConnectionCity(const CvPlot& source,int tier=1) const;
    void invalidateLocalTransportCache(int firstTier=1,int lastTier=11);

	CvPlotGroup();
	virtual ~CvPlotGroup();


	void init(int iID, PlayerTypes eOwner, CvPlot* pPlot, bool bRecalculateBonuses = true);
	void uninit();
	void reset(int iID = 0, PlayerTypes eOwner = NO_PLAYER, bool bConstructorCall = false);

	void addPlot(CvPlot* pPlot, bool bRecalculateBonuses);
	void removePlot(CvPlot* pPlot, bool bRecalculateBonuses = true);
	void recalculatePlots();

	int getID() const;
	void setID(int iID);

	inline PlayerTypes getOwner() const { return m_eOwner; }

	int getNumBonuses(const BonusTypes eBonus) const;
	bool hasBonus(const BonusTypes eBonus) const;
	void changeNumBonuses(const BonusTypes eBonus, const int iChange);

	int getNumCities();

	// for serialization
	void read(FDataStreamBase* pStream);
	void write(FDataStreamBase* pStream);
	//	Calculate the hashes after a fresh game load
	void RecalculateHashes();
	void Validate();

	int getLengthPlots();

	void mergeIn(CvPlotGroup* from, bool bRecalculateBonuses);
	static void colorRegion(CvPlot* pStartPlot, PlayerTypes eOwner, bool bRecalculateBonuses);
	static void startBulkRecalculate();
	static void endBulkRecalculate();

protected:

	int m_iID;

	PlayerTypes m_eOwner;

	int* m_paiNumBonuses;
	mutable int m_seedPlotX;
	mutable int m_seedPlotY;

public:
	int m_numPlots;
	mutable int m_numCities;

	//
	// Algorithm/range helpers
	//
	struct fn {
		DECLARE_MAP_FUNCTOR(CvPlotGroup, void, recalculatePlots);
		DECLARE_MAP_FUNCTOR(CvPlotGroup, void, RecalculateHashes);
	};
};

#endif
