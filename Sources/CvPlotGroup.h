#pragma once

// plotGroup.h

#ifndef CIV4_PLOT_GROUP_H
#define CIV4_PLOT_GROUP_H

#include "LinkedList.h"
#include <map>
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
    // Infrastructure-only port of routeRev's lazy trade threshold pages.
    // No exchange buckets, resource assignment or capacity rules are changed.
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

	inline int getLengthPlots() { return m_numPlots; }

	void mergeIn(CvPlotGroup* from, bool bRecalculateBonuses);
	static void colorRegion(CvPlot* pStartPlot, PlayerTypes eOwner, bool bRecalculateBonuses);
	static void startBulkRecalculate();
	static void endBulkRecalculate();

private:
    typedef std::map<int,std::vector<const CvPlot*> > LocalComponents;
    mutable std::map<int,LocalComponents> m_localTransportComponents;
    mutable std::map<std::pair<int,const CvPlot*>,std::pair<const CvPlot*,const CvPlot*> > m_landTransportCities;
    mutable unsigned __int64 m_landTransportGeneration;
    mutable MapTypes m_landTransportMap;
    void clearLandTransportCache() const {m_localTransportComponents.clear();m_landTransportCities.clear();}
    const CvPlot* getLocalTransportLabel(const LocalComponents& labels,const CvPlot& plot) const;
    void setLocalTransportLabel(LocalComponents& labels,const CvPlot& plot,const CvPlot* root) const;
    int getLandTransportEdgeTier(const CvPlot& from,const CvPlot& to) const;
	CvPlot* getRepresentativePlot() const;
	void plotEnumerator(bool (*pfFunc)(CvPlotGroup* onBehalfOf, CvPlot*, void*), void* param);
	static CvPlotGroup* colorRegionInternal(CvPlot* pPlot, PlayerTypes eOwner, CvPlotGroup* pPlotGroup, bool bRecalculateBonuses);

	int m_sessionAllocSeq;
	int m_sessionRecalcSeq;
	static int m_allocationSeqForSession;
	static int m_recalcSeqForSession;
	static int m_bulkRecalcStartSeq;

protected:

	int m_iID;

	PlayerTypes m_eOwner;

	int* m_paiNumBonuses;
	mutable int m_seedPlotX;
	mutable int m_seedPlotY;

	plotGroupHashInfo m_zobristHashes;
						//	XOR of the zobrist contributions from all
						//	constituent plots
public:
	int m_numPlots;
	mutable int m_numCities;
	//CLinkList<XYCoords> m_plots;

	//
	// Algorithm/range helpers
	//
	struct fn {
		DECLARE_MAP_FUNCTOR(CvPlotGroup, void, recalculatePlots);
		DECLARE_MAP_FUNCTOR(CvPlotGroup, void, RecalculateHashes);
	};
};

#endif
