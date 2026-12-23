//	Internal path generation engine

#include "CvGameCoreDLL.h"
#include "NavalDecisionDiagnostics.h"
#include "PathDestinationCheck.h"
#include "CvPlot.h"
#include "CvUnit.h"
#include "PathHeuristicCache.h"
#include "PathQueryMemo.h"
#include "StagingPathSearch.h"
#include "ContractTravel.h"
#include "UnitTravelConnectivity.h"
#include "RoadConnectivity.h"
#include "PathQueueReset.h"
#include "AIPerf.h"
#include "CvGameAI.h"
#include "CvGlobals.h"
#include "CvMap.h"
#include "CvPathGenerator.h"
#include "CvRandom.h"
#include "CvPlayerAI.h"
#include "CheckSum.h"
#include "hash.h"

#ifdef DYNAMIC_PATH_STRUCTURE_VALIDATION
#define	VALIDATE_TREE(x,y,z)	ValidateTree(x,y,z);
#else
#define	VALIDATE_TREE(x,y,z)	;
#endif

#define SIGNIFICANT_PATHING_FLAGS	(~(MOVE_DIRECT_ATTACK | MOVE_MAX_MOVES | MOVE_RECONSIDER_ON_LEAVING_OWNED | MOVE_AVOID_ENEMY_UNITS | MOVE_WITH_CAUTION | MOVE_HEAL_AS_NEEDED25))

#define	MAX_DEFAULT_OPTIMIZATION_PERCENT		10000
#define	OPTIMIZATION_PERCENT_LOSS_PER_DISTANCE	200
#define	CEILING_ITERATIONS						20000
#define	MIN_OPTIMIZATION_ITERATIONS				200
#define	MAX_EXTRA_SEARCH_MULTIPLIER				10
#define	MAX_UNCHANGED_EXPANSIONS				128

#ifndef FINAL_RELEASE
static bool g_tracePathing = false;
#define	TRACE_PATHING	g_tracePathing
#else
#define TRACE_PATHING	false
#endif
//#define	DETAILED_TRACE



CvPath::const_iterator::const_iterator(CvPathNode* cursorNode)
{
	m_cursorNode = cursorNode;
}

CvPath::const_iterator& CvPath::const_iterator::operator++()
{
	if (m_cursorNode)
	{
		if (m_cursorNode->m_bProcessedAsTerminus)
		{
			m_cursorNode = NULL;
		}
		else m_cursorNode = m_cursorNode->m_firstChild;
	}
	return (*this);
}

bool CvPath::const_iterator::operator==(const const_iterator& other) const
{
	return m_cursorNode == other.m_cursorNode;
}

bool CvPath::const_iterator::operator!=(const const_iterator& other) const
{
	return m_cursorNode != other.m_cursorNode;
}

CvPlot* CvPath::const_iterator::plot() const
{
	return m_cursorNode ? m_cursorNode->m_plot : NULL;
}

int CvPath::const_iterator::turn() const
{
	return m_cursorNode ? m_cursorNode->m_iPathTurns : NULL;
}

int CvPath::const_iterator::movementRemaining() const
{
	return m_cursorNode ? m_cursorNode->m_iMovementRemaining : 0;
}

CvPath::CvPath()
	: m_startNode(NULL)
	, m_endNode(NULL)
{}

void CvPath::Set(CvPathNode* startNode)
{
	PROFILE_EXTRA_FUNC();
	m_startNode = startNode;
	m_endNode = m_startNode;

	if (startNode)
	{
		if (TRACE_PATHING)
		{
			OutputDebugString("Path generated:\n");
		}

		while (m_endNode && m_endNode->m_firstChild && !m_endNode->m_bProcessedAsTerminus)
		{
			if (TRACE_PATHING)
			{
				OutputDebugString(CvString::format("\t->(%d,%d) [cost %d, turns %d]\n", m_endNode->m_plot->getX(), m_endNode->m_plot->getY(), m_endNode->m_iCostTo, m_endNode->m_iPathTurns).c_str());
			}
			m_endNode = m_endNode->m_firstChild;
		}
	}
}

const CvPath::const_iterator CvPath::begin() const
{
	return CvPath::const_iterator(m_startNode);
}

const CvPath::const_iterator CvPath::end() const
{
	return CvPath::const_iterator(NULL);
}

int CvPath::length() const
{
	return m_endNode ? m_endNode->m_iPathTurns : MAX_INT;
}

CvPlot* CvPath::lastPlot() const
{
	return m_endNode ? m_endNode->m_plot : NULL;
}

int	CvPath::cost() const
{
	return m_endNode ? m_endNode->m_iCostTo : -1;
}

bool CvPath::containsEdge(const CvPlot* pFromPlot, const CvPlot* pToPlot) const
{
	PROFILE_EXTRA_FUNC();

	CvPathNode*	pNode = m_startNode;

	while (pNode && pNode->m_firstChild)
	{
		if (pNode->m_plot == pFromPlot && pNode->m_firstChild->m_plot == pToPlot)
		{
			return true;
		}
		pNode = pNode->m_firstChild;
	}
	return false;
}

bool CvPath::containsNode(const CvPlot* pPlot) const
{
	PROFILE_EXTRA_FUNC();

	CvPathNode*	pNode = m_startNode;

	while (pNode)
	{
		if (pNode->m_plot == pPlot)
		{
			return true;
		}
		pNode = pNode->m_firstChild;
	}
	return false;
}

void CvPath::trimBefore(const CvPlot* pPlot)
{
	PROFILE_EXTRA_FUNC();

	CvPathNode*	pNode = m_startNode;

	while (pNode)
	{
		if (pNode->m_plot == pPlot)
		{
			m_startNode = pNode;
			break;
		}
		pNode = pNode->m_firstChild;
	}
}

int CvPath::movementRemaining() const
{
	return m_endNode ? m_endNode->m_iMovementRemaining : 0;
}

class CvPathGeneratorPlotInfo
{
public:
	CvPathGeneratorPlotInfo()
		: pNode(NULL)
		, m_iEdgesValidated(0)
		, bKnownInvalidNode(false)
		, plot(NULL)
		, next(NULL)
	{}

	CvPathNode* pNode;
	int			m_iEdgesValidated;	//	Bitmap by direction out
	bool		bKnownInvalidNode;
	const CvPlot* plot;
	CvPathGeneratorPlotInfo* next;
};

class CvPathPlotInfoStore
{
public:
	CvPathPlotInfoStore(CvMap* pMap, int iStartSeq)
		: m_buckets(4096, static_cast<CvPathGeneratorPlotInfo*>(NULL))
	{
	}

	~CvPathPlotInfoStore()
	{
	}

	void reset()
	{
		std::fill(m_buckets.begin(),m_buckets.end(),static_cast<CvPathGeneratorPlotInfo*>(NULL));
		m_allocationPool.reset();
	}

	CvPathGeneratorPlotInfo* getPlotInfo(const CvPlot* pPlot, bool bCreateIfNotFound = true)
	{
		PROFILE_FUNC();

		// Plot slots outlive local generators. Instance-local buckets retain the
		// owning pool and also survive interleaved searches by other generators.
		size_t hash=reinterpret_cast<size_t>(pPlot)>>4;
		hash*=2654435761U;
		const size_t bucket=(hash^(hash>>16))&(m_buckets.size()-1);
		for(CvPathGeneratorPlotInfo* info=m_buckets[bucket];info;info=info->next)
			if(info->plot==pPlot)return info;

		// Cache miss: allocate and initialize if allowed
		if (!bCreateIfNotFound)
		{
			return NULL;
		}

		// Value-initialize for safety
		CvPathGeneratorPlotInfo* pInfo = m_allocationPool.allocateNode();
		pInfo->pNode = NULL;
		pInfo->bKnownInvalidNode = false;
		pInfo->m_iEdgesValidated = 0;

		pInfo->plot=pPlot;
		pInfo->next=m_buckets[bucket];
		m_buckets[bucket]=pInfo;

		return pInfo;
	}

	void clearPlotInfo(const CvPlot* pPlot)
	{
		CvPathGeneratorPlotInfo* info=getPlotInfo(pPlot,false);
		if(info)info->pNode=NULL;
	}

private:
	std::vector<CvPathGeneratorPlotInfo*> m_buckets;
	CvAllocationPool<CvPathGeneratorPlotInfo> m_allocationPool;
};

// Unlink a node (well strictly a subtree)
static void UnlinkNode(CvPathNode* node)
{
	if (node->m_parent)
	{
		if (node->m_parent->m_firstChild != node)
		{
			FAssertMsg(node->m_prevSibling != node->m_nextSibling, "Node links are a loop");
			FAssertMsg(node->m_prevSibling != NULL, "Node is not first, but prev link is not valid");

			node->m_prevSibling->m_nextSibling = node->m_nextSibling;

			FAssert(node->m_prevSibling->m_prevSibling == NULL || node->m_prevSibling->m_prevSibling != node->m_prevSibling->m_nextSibling);
		}
		else node->m_parent->m_firstChild = node->m_nextSibling;

		if (node->m_nextSibling)
		{
			FAssert(node->m_nextSibling != node->m_prevSibling);

			node->m_nextSibling->m_prevSibling = node->m_prevSibling;

			FAssert(node->m_nextSibling->m_prevSibling == NULL || node->m_nextSibling->m_prevSibling != node->m_nextSibling->m_nextSibling);
		}
	}
	node->m_iModificationSeq++;
}

void CvPathGenerator::ValidatePlotInfo(CvPathGeneratorPlotInfo* pPlotInfo)
{
	if (pPlotInfo->pNode && pPlotInfo->pNode->m_plot)
	{
		CvPathGeneratorPlotInfo* test = m_plotInfo->getPlotInfo(pPlotInfo->pNode->m_plot, false);
		FAssert(test == pPlotInfo);
	}
}

CvPathGenerator::CvPathGenerator(CvMap* pMap)
	: m_routeTurn(-1)
	, m_routeCursor(0)
	, m_routeGeneration(RoadConnectivity::routeTypesGeneration())
	, m_map(pMap)
	, m_limitRoadCorridor(false)
	, m_nextQueueOrder(0)
	, m_plotInfo(new CvPathPlotInfoStore(pMap, 0))
	, m_nodeAllocationPool(new CvAllocationPool<CvPathNode>())
	, m_bFoundRoute(false)
	, m_iTerminalNodeCost(0)
	, m_pBestTerminalNode(NULL)
	, m_pReplacedNonTerminalNode(NULL)
	, m_pTerminalPlot(NULL)
	, m_currentGroupMembershipChecksum(0)
	, m_pFrom(NULL)
	, m_iFlags(0)
	, m_iTurn(0)
	, m_iSeq(0)
	, m_HeuristicFunc(NULL)
	, m_CostFunc(NULL)
	, m_ValidFunc(NULL)
	, m_TerminusValidFunc(NULL)
	, m_TurnEndValidCheckNeeded(NULL)
	, m_nodesProcessed(0)
	, m_nodesCosted(0)
{
	reset();
}

CvPathGenerator::~CvPathGenerator()
{
	//SAFE_DELETE(m_priorityQueue);
	SAFE_DELETE(m_plotInfo);
	SAFE_DELETE(m_nodeAllocationPool);
}

void CvPathGenerator::enqueuePathNode(CvPathNode* node, int queuedCost)
{
	const priorityQueueEntry entry = { node, queuedCost, m_nextQueueOrder++ };
	m_priorityQueue.push(entry);
}

void CvPathGenerator::reset()
{
	m_iSeq = 0;
	m_iTurn = -1;
	m_currentGroupMembershipChecksum = 0;
	m_pReplacedNonTerminalNode = NULL;
	m_pBestTerminalNode = NULL;
	m_pFrom = NULL;
}

void CvPathGenerator::setMap(CvMap* map)
{
	m_map = map;
	m_routeTurn = -1;
	m_replayedPath.Set(NULL);
	reset();
	m_generatedPath.Set(NULL);
	m_pTerminalPlot = NULL;
	m_iTerminalNodeCost = 0;
	m_bFoundRoute = false;
	m_limitRoadCorridor = false;
	resetPathQueue(m_priorityQueue);
	m_nextQueueOrder = 0;
	m_nodeAllocationPool->reset();
	// Keep the store's sequence across maps. Plots still carry the generation
	// of the previous search and a pointer into this store's allocation pool.
	m_plotInfo->reset();
}

void CvPathGenerator::Initialize(HeuristicCost HeuristicFunc, EdgeCost CostFunc, EdgeValidity ValidFunc, TerminusValidity TerminusValidFunc, TurnEndValidityCheckRequired TurnEndValidCheckNeeded)
{
	m_HeuristicFunc				= HeuristicFunc;
	m_CostFunc					= CostFunc;
	m_ValidFunc					= ValidFunc;
	m_TerminusValidFunc			= TerminusValidFunc;
	m_TurnEndValidCheckNeeded	= TurnEndValidCheckNeeded;
}

#ifdef DYNAMIC_PATH_STRUCTURE_VALIDATION
bool CvPathGenerator::ValidateTreeInternal(CvPathNode* root, int& iValidationSeq, CvPathNode* unreferencedNode, CvPathNode* referencedNode, int& iQueuedCount)
{
	PROFILE_EXTRA_FUNC();
	bool bResult = (!referencedNode || root == referencedNode);
	int	iStartSeq = iValidationSeq;

	if (root)
	{
		CvPathNode*	child;

		FAssert(m_nodeAllocationPool->isAllocated(root));
		FAssert(root != unreferencedNode);

		if (root->m_bIsQueued)
		{
			iQueuedCount++;
		}

		for (child = root->m_firstChild; child; child = child->m_nextSibling)
		{
			FAssert(child->m_iValidationSeq == 0 || iStartSeq - child->m_iValidationSeq >= 0);	//	Couched this way to allow for seq wrapping
			FAssert(child->m_parent == root);

			if (child->m_prevSibling)
			{
				FAssert(child == child->m_prevSibling->m_nextSibling);
			}
			else
			{
				FAssert(child == root->m_firstChild);
			}

			child->m_iValidationSeq = ++iValidationSeq;

			bResult |= ValidateTreeInternal(child, iValidationSeq, unreferencedNode, referencedNode, iQueuedCount);
		}
	}
	return bResult;
}

void CvPathGenerator::ValidateTree(CvPathNode* root, CvPathNode* unreferencedNode, CvPathNode* referencedNode)
{
	static int iSeq = 0;
	int iQueuedCount = 0;

	FAssert(ValidateTreeInternal(root, iSeq, unreferencedNode, referencedNode, iQueuedCount));
	//FAssert(iQueuedCount == m_priorityQueue.size());
}
#endif

//	Link a node into a specified parent
void CvPathGenerator::LinkNode(CvPathNode* node, CvPathNode* parent)
{
	FAssert(node != m_pReplacedNonTerminalNode);

	node->m_prevSibling = NULL;

	FAssert(!parent->m_firstChild || parent->m_firstChild != node && parent->m_firstChild->m_nextSibling != node);
	if ((node->m_nextSibling = parent->m_firstChild) != NULL )
	{
		parent->m_firstChild->m_prevSibling = node;
	}

	parent->m_firstChild = node;
	node->m_parent = parent;
}

//	Move node to some other point in the tree
void CvPathGenerator::RelinkNode(CvPathNode* node, CvPathNode* parent)
{
	UnlinkNode(node);
	LinkNode(node, parent);
}

CvPathNode*	CvPathGenerator::allocatePathNode()
{
	CvPathNode* node = m_nodeAllocationPool->allocateNode();

	node->m_parent = NULL;
	node->m_firstChild = NULL;
	node->m_nextSibling = NULL;
	node->m_prevSibling = NULL;
	node->m_iPathTurns = 0;
	node->m_iMovementRemaining = 0;
	node->m_plot = NULL;
	node->m_iCostTo = 0;
	node->m_iCostFrom = 0;
	node->m_iEdgesIncluded = 0;
	node->m_bProcessedAsTerminus = false;
	node->m_iPathSeq = -1;
	node->m_iLowestDequeueCost = MAX_INT;
	node->m_iRecalcThreshold = MAX_INT;
	node->m_bIsKnownRoute = false;
#ifdef DYNAMIC_PATH_STRUCTURE_VALIDATION
	node->m_iValidationSeq = 0;
	node->m_bIsQueued = false;
#endif

	return node;
}

bool CvPathGenerator::isDescendantOfReplacedNode(CvPathNode* node) const
{
	PROFILE_EXTRA_FUNC();

	if (m_pReplacedNonTerminalNode
	&&  m_pReplacedNonTerminalNode->m_iPathTurns <= node->m_iPathTurns)
	{
		while (node)
		{
			if (node == m_pReplacedNonTerminalNode)
			{
				return true;
			}
			node = node->m_parent;
		}
	}
	return false;
}

void CvPathGenerator::AdjustChildTreeCosts(CvPathNode* node, int iAmount, bool bHasQueued)
{
	PROFILE_EXTRA_FUNC();
	if (iAmount != 0)
	{
		node->m_iCostTo += iAmount;
		node->m_iPathTurns = node->m_parent->m_iPathTurns + (node->m_parent->m_iMovementRemaining == 0 ? 1 : 0);

		if (TRACE_PATHING)
		{
			OutputDebugString(CvString::format("\tAdjust costTo (%d,%d) by %d, new cost/turns: %d/%d\n", node->m_plot->getX(), node->m_plot->getY(), iAmount, node->m_iCostTo, node->m_iPathTurns).c_str());
		}

		const bool bNeedsRequeue = (-iAmount > node->m_iRecalcThreshold);

		node->m_iRecalcThreshold += iAmount;
		if (node->m_iRecalcThreshold < 0)
		{
			node->m_iRecalcThreshold = 0;
		}

		if (bNeedsRequeue)
		{
			if (!bHasQueued)
			{
				if (TRACE_PATHING)
				{
					OutputDebugString(CvString::format("Requeue in cost adjustment (%d,%d) with new cost %d\n", node->m_plot->getX(), node->m_plot->getY(), node->m_iCostTo).c_str());
				}
				node->m_iPathSeq = m_iSeq;

				enqueuePathNode(node, node->m_iCostTo);

				bHasQueued = true;
			}
			else node->m_iPathSeq = -1;

			if (node->m_plot)
			{
				CvPlot* const* nodeNeighbors = GC.getMap().pathNeighbors(node->m_plot);
				for (int iI = 0; iI < NUM_DIRECTION_TYPES; iI++ )
				{
					CvPlot* pAdjacentPlot = nodeNeighbors[iI];
					if (pAdjacentPlot)
					{
						CvPathGeneratorPlotInfo* pAdjacentInfo = m_plotInfo->getPlotInfo(pAdjacentPlot, false);

						if (pAdjacentInfo && pAdjacentInfo->pNode)
						{
							pAdjacentInfo->pNode->m_iEdgesIncluded &= ~(1 << iI);
						}
					}
				}
			}
		}

		CvPathNode* child;

		for(child = node->m_firstChild; child; child = child->m_nextSibling)
		{
			AdjustChildTreeCosts(child, iAmount, bHasQueued);
		}
	}
}

void CvPathGenerator::OrphanChildTree(CvPathNode* node)
{
	PROFILE_EXTRA_FUNC();
	CvPathNode*	child;

	node->m_parent = NULL;

	for (child = node->m_firstChild; child; child = child->m_nextSibling)
	{
		OrphanChildTree(child);
	}
}

void CvPathGenerator::DeleteChildTree(CvPathNode* node, bool bIsDeletionRoot)
{
	PROFILE_EXTRA_FUNC();
	CvPathNode* child;

	if (!bIsDeletionRoot)
	{
		if (TRACE_PATHING)
		{
			OutputDebugString(CvString::format("\tDelete child (%d,%d)\n", node->m_plot->getX(), node->m_plot->getY()).c_str());
		}
		if (m_pBestTerminalNode == node)
		{
			m_pBestTerminalNode = NULL;
		}
		if (m_pReplacedNonTerminalNode == node)
		{
			m_pReplacedNonTerminalNode = NULL;
		}

		FAssert(node->m_plot);

		CvPathGeneratorPlotInfo* pPlotInfo = m_plotInfo->getPlotInfo(node->m_plot, false);
		if (pPlotInfo && pPlotInfo->pNode == node)
		{
			pPlotInfo->pNode = NULL;
		}
	}
	else
	{
		for(child = node->m_firstChild; child; child = child->m_nextSibling)
		{
			OrphanChildTree(child);
		}
	}

	CvPlot* const* nodeNeighbors = GC.getMap().pathNeighbors(node->m_plot);
	for(int iI = 0; iI < NUM_DIRECTION_TYPES; iI++ )
	{
		CvPlot* pAdjacentPlot = nodeNeighbors[iI];
		if (pAdjacentPlot)
		{
			CvPathGeneratorPlotInfo* pAdjacentInfo = m_plotInfo->getPlotInfo(pAdjacentPlot, false);

			if (pAdjacentInfo && pAdjacentInfo->pNode)
			{
				if ((pAdjacentInfo->pNode->m_iEdgesIncluded & (1 << iI)) != 0
				&&   pAdjacentInfo->pNode->m_parent
				&&   pAdjacentInfo->pNode->m_iPathSeq == m_iSeq
				&&   !bIsDeletionRoot)
				{
					if (TRACE_PATHING)
					{
						OutputDebugString(CvString::format("Requeue after subtree deletion (%d,%d) with cost %d\n", pAdjacentInfo->pNode->m_plot->getX(), pAdjacentInfo->pNode->m_plot->getY(), pAdjacentInfo->pNode->m_iCostTo).c_str());
					}
					node->m_iPathSeq = m_iSeq;

					enqueuePathNode(pAdjacentInfo->pNode, pAdjacentInfo->pNode->m_iCostTo);
				}
				pAdjacentInfo->pNode->m_iEdgesIncluded &= ~(1 << iI);
			}
		}
	}

	if (m_pReplacedNonTerminalNode && m_pReplacedNonTerminalNode->m_parent == node)
	{
		DeleteChildTree(m_pReplacedNonTerminalNode, false);
	}

	for(child = node->m_firstChild; child; child = child->m_nextSibling)
	{
		DeleteChildTree(child, false);
	}
	node->m_firstChild = NULL;
}

bool CvPathGenerator::groupMatches(const CvSelectionGroup* pGroup, int iFlags, uint32_t& iGroupMembershipChecksum)
{
	PROFILE_EXTRA_FUNC();
	// The caller stores this output even on a miss (new flags/turn/group).
	// Unit IDs are player-local, so include the owner in cache identity.
	iGroupMembershipChecksum = 0;
	CheckSum(iGroupMembershipChecksum, (uint32_t)pGroup->getOwner());

	foreach_(const CvUnit* pLoopUnit, pGroup->units())
	{
		CheckSum(iGroupMembershipChecksum, pLoopUnit->getID());
	}
	if (m_iFlags != iFlags || m_iTurn != GC.getGame().getGameTurn())
	{
		return false;
	}

	return m_currentGroupMembershipChecksum == iGroupMembershipChecksum;
}

void CvPathGenerator::invalidateChangedRoutes()
{
	const unsigned __int64 generation = RoadConnectivity::routeTypesGeneration();
	if (generation == m_routeGeneration) return;

	// A road or rail edit can leave the same group on the same plot with
	// different edge costs. Shared routes are repriced on replay.
	m_routeGeneration = generation;
	CvSelectionGroup::setGroupToCacheFor(NULL);
	reset();
}

bool CvPathGenerator::movementMatches(const CvSelectionGroup* pGroup, const CvPlot* pFrom) const
{
	if (!m_pFrom) return false;
	// Spending moves in place invalidates all descendants. When following a
	// route, compare the actual balance with the node we have reached.
	const CvPathGeneratorPlotInfo* info = m_plotInfo->getPlotInfo(pFrom, false);
	return info && info->pNode && info->pNode->m_iPathTurns == 0
		&& info->pNode->m_iMovementRemaining == pGroup->movesLeft();
}

bool CvPathGenerator::haveRouteLength(const CvPlot* pTo, CvSelectionGroup* pGroup, int iFlags, int& iRouteLen)
{
	if (m_routeGeneration != RoadConnectivity::routeTypesGeneration()) return false;
	uint32_t dummy;
	// Only consider flags that effect the calculated path
	iFlags &= SIGNIFICANT_PATHING_FLAGS;

	if (groupMatches(pGroup, iFlags, dummy) && m_pFrom == pGroup->plot() && movementMatches(pGroup, m_pFrom))
	{
		CvPathGeneratorPlotInfo* pPlotInfo = m_plotInfo->getPlotInfo(pTo, false);

		if (pPlotInfo && pPlotInfo->pNode)
		{
			iRouteLen = pPlotInfo->pNode->m_iPathTurns;
			return true;
		}
		return false;
	}
	return false;
}


bool CvPathGenerator::isBetterPath(CvPathNode* existing, CvPathNode* from, int iEdgeCost, int iMovementRemaining) const
{
	if (existing->m_iCostTo < from->m_iCostTo + iEdgeCost)
	{
		return false;
	}
	if (existing->m_iCostTo == from->m_iCostTo + iEdgeCost)
	{
		// Path length as next tie breaker
		int iProposedPathTurns = from->m_iPathTurns + (from->m_iMovementRemaining == 0);

		if (existing->m_iPathTurns < iProposedPathTurns)
		{
			return false;
		}
		if (existing->m_iPathTurns == iProposedPathTurns)
		{
			return (
				   existing->m_iMovementRemaining < iMovementRemaining
				|| existing->m_iPathSeq != m_iSeq && existing->m_iMovementRemaining == iMovementRemaining
				|| existing->m_parent == from
			);
		}
	}
	return true;
}

const CvPlot* CvPathGenerator::getTerminalPlot() const
{
	return m_pTerminalPlot;
}

//#define LIGHT_VALIDATION
#ifdef LIGHT_VALIDATION
static void ValidatePathNode(CvPathNode* node)
{
	bool bResult = true;

	if (node->m_parent)
	{
		if (node->m_prevSibling)
		{
			if (node->m_prevSibling->m_nextSibling != node)
			{
				OutputDebugString("node->m_prevSibling->m_nextSibling != node\n");
				bResult = false;
			}

			if (!node->m_parent->m_firstChild || node->m_parent->m_firstChild == node)
			{
				OutputDebugString("!node->m_parent->m_firstChild || node->m_parent->m_firstChild == node\n");
				bResult = false;
			}
		}
		else if (node->m_parent->m_firstChild != node)
		{
			OutputDebugString("node->m_parent->m_firstChild != node\n");
			bResult = false;
		}

		if (node->m_nextSibling && node->m_nextSibling->m_prevSibling != node)
		{
			OutputDebugString("node->m_nextSibling->m_prevSibling != node\n");
			bResult = false;
		}

		if (node->m_iPathTurns != node->m_parent->m_iPathTurns && node->m_parent->m_iMovementRemaining != 0)
		{
			OutputDebugString("node->m_iPathTurns != node->m_parent->m_iPathTurns && node->m_parent->m_iMovementRemaining != 0\n");
			bResult = false;
		}
	}
	else if (node->m_prevSibling || node->m_nextSibling)
	{
		OutputDebugString("node->m_prevSibling || node->m_nextSibling\n");
		bResult = false;
	}

	if (node->m_firstChild)
	{
		if (node->m_firstChild->m_parent != node)
		{
			OutputDebugString("node->m_firstChild->m_parent != node\n");
			bResult = false;
		}
		if (node->m_firstChild->m_prevSibling)
		{
			OutputDebugString("node->m_firstChild->m_prevSibling != NULL\n");
			bResult = false;
		}
	}

	if (!bResult)
	{
		OutputDebugString("Node validation failure\n");
	}
}
#endif


namespace {
    struct OwnedRoadGraph {
        CvMap* map; PlayerTypes owner; TeamTypes team;
        OwnedRoadGraph(CvMap* m,const CvSelectionGroup* g):map(m),owner(g->getHeadOwner()),team(g->getHeadTeam()){}
        int size()const{return map->numPlots();}
        bool land(int id)const{const CvPlot* p=map->plotByIndex(id);return p->getOwner()==owner && !p->isWater() && p->isRevealed(team,false);}
        bool road(int id)const{const CvPlot* p=map->plotByIndex(id);return land(id) && (p->isRoute() || p->isCity());}
        int neighbor(int id,int d)const{const CvPlot* p=map->plotByIndex(id);const CvPlot* n=plotDirection(p->getX(),p->getY(),(DirectionTypes)d);return n?map->plotNum(n->getX(),n->getY()):-1;}
    };
    struct TenderPathTerrain
    {
        CvMap* map;
        bool landOnly;
        TenderPathTerrain(CvMap* m, bool land) : map(m), landOnly(land) {}
        int size() const { return map->numPlots(); }
        bool land(int index) const
        {
            const CvPlot* plot = map->plotByIndex(index);
            return !landOnly || !plot->isWater() || plot->isSeaTunnel();
        }
        int neighbor(int index, int direction) const
        {
            const CvPlot* next = map->pathAdjacentPlot(map->plotByIndex(index), direction);
            return next ? map->plotNum(next->getX(), next->getY()) : -1;
        }
    };
}

bool CvPathGenerator::generatePath(const CvPlot* pFrom, const CvPlot* pTo, CvSelectionGroup* pGroup, int iFlags, int iMaxTurns, int iOptimizationLimit, PathWorkBudget* workBudget)
{
    // Preserve existing tree/path reuse before attempting any extra guide.
    uint32_t checksum;
    if(pGroup && pGroup->getHeadUnit() && !pGroup->isHuman()
        && pGroup->getDomainType()==DOMAIN_LAND && iMaxTurns>1
        && pFrom->getArea()==pTo->getArea()
        && !(iFlags&(MOVE_DECLARE_WAR|MOVE_THROUGH_ENEMY|MOVE_DIRECT_ATTACK))
        && stepDistance(pFrom->getX(),pFrom->getY(),pTo->getX(),pTo->getY())>12
        && !groupMatches(pGroup,iFlags&SIGNIFICANT_PATHING_FLAGS,checksum))
    {
        // Reject illegal destinations before BFS/reset. Reuse only within
        // this read-only query, including its restricted search and fallback.
        PathDestinationCheck destination(this,pGroup,pTo->getX(),pTo->getY(),iFlags&SIGNIFICANT_PATHING_FLAGS,m_TerminusValidFunc);
        if(!destination.valid()||destination.requiresWar())
            return generatePathInternal(pFrom,pTo,pGroup,iFlags,iMaxTurns,iOptimizationLimit,0,workBudget);
        bool guide;
        {

            const OwnedRoadGraph graph(m_map,pGroup);
            guide=m_roadCorridor.build(graph,m_map->plotNum(pFrom->getX(),pFrom->getY()),m_map->plotNum(pTo->getX(),pTo->getY()));

        }
        if(guide)
        {

            reset();m_limitRoadCorridor=true;
            bool found;
            {found=generatePathInternal(pFrom,pTo,pGroup,iFlags,iMaxTurns,iOptimizationLimit,0,workBudget);}
            m_limitRoadCorridor=false;
            // Restricted trees must never answer a later unrestricted query.
            // reset leaves the returned path alive until the next query.
            reset();
            if(workBudget && workBudget->exhausted)return false;
            if(found){return true;}

        }
        return generatePathInternal(pFrom,pTo,pGroup,iFlags,iMaxTurns,iOptimizationLimit,0,workBudget);
    }
    return generatePathInternal(pFrom,pTo,pGroup,iFlags,iMaxTurns,iOptimizationLimit,0,workBudget);
}

bool CvPathGenerator::probeContractPath(const CvPlot* from, const CvPlot* target,
	CvSelectionGroup* group, int flags, int turns, int nodeLimit, int& nodes)
{
	const int before = m_nodesProcessed;
	const bool found = generatePathInternal(from, target, group, flags, turns, 0, nodeLimit);
	nodes = m_nodesProcessed - before;
	// An interrupted search must not leave a partial tree for a later order.
	if (!found && nodes >= nodeLimit) reset();
	return found;
}

void CvPathGenerator::RouteIndex::remove(int bucket, int slot)
{
	// FIFO replacement always evicts the oldest entry in both buckets.
	FAssert(older[slot] == -1);
	if (newer[slot] >= 0) older[newer[slot]] = -1;
	else head[bucket] = -1;
}

void CvPathGenerator::RouteIndex::insert(int bucket, short slot)
{
	older[slot] = head[bucket];
	newer[slot] = -1;
	if (head[bucket] >= 0) newer[head[bucket]] = slot;
	head[bucket] = slot;
}

int CvPathGenerator::routeBucket(const SharedRoute& route, bool byTarget)
{
	// Keep different groups and movement profiles in the same candidate set.
	size_t hash = byTarget ? route.target : Cv::hash_combine(route.source, route.target);
	hash = Cv::hash_combine(hash, route.owner);
	hash = Cv::hash_combine(hash, route.domain);
	hash = Cv::hash_combine(hash, route.flags);
	hash = Cv::hash_combine(hash, route.limit);
	return Cv::hash_combine(hash, route.optimization) % ROUTE_SLOTS;
}

CvPathGenerator::RouteStep& CvPathGenerator::indexedStep(unsigned short link)
{
	return m_routes[link / MAX_ROUTE_STEPS].steps[link % MAX_ROUTE_STEPS];
}

void CvPathGenerator::indexSteps(SharedRoute& route, bool insert)
{
	STATIC_ASSERT(ROUTE_SLOTS * MAX_ROUTE_STEPS <= 65536, fragment_link_overflow);
	const int base = (int)(&route - m_routes) * MAX_ROUTE_STEPS;
	// Insert and evict in the same order, even for collisions within a route.
	for (int i = 1; i + 1 < (int)route.steps.size(); ++i)
	{
		RouteStep& step = route.steps[i];
		unsigned short& head = m_byStep[step.plot % FRAGMENT_BUCKETS];
		if (insert)
		{
			const unsigned short link = static_cast<unsigned short>(base + i);
			step.older = head;
			if (head) indexedStep(head).newer = link;
			head = link;
		}
		else
		{
			// As in RouteIndex, FIFO always removes the oldest entry.
			FAssert(!step.older);
			if (step.newer) indexedStep(step.newer).older = 0;
			else head = 0;
		}
	}
}

CvPathGenerator::SharedRoute* CvPathGenerator::routeSlot(const CvSelectionGroup* group,
	const CvPlot* from, const CvPlot* to, int flags, int limit, int optimization)
{
	const int turn = GC.getGame().getGameTurn();
	if (turn != m_routeTurn)
	{
		for (int i = 0; i < ROUTE_SLOTS; ++i) m_routes[i].steps.clear();
		std::fill(m_byRoute.head, m_byRoute.head + ROUTE_SLOTS, -1);
		std::fill(m_byTarget.head, m_byTarget.head + ROUTE_SLOTS, -1);
		std::fill(m_byStep, m_byStep + FRAGMENT_BUCKETS, 0);
		m_routeTurn = turn;
		m_routeCursor = 0;
	}
	SharedRoute& key = m_routes[m_routeCursor];
	if (!key.steps.empty())
	{
		m_byRoute.remove(routeBucket(key, false), m_routeCursor);
		m_byTarget.remove(routeBucket(key, true), m_routeCursor);
		indexSteps(key, false);
	}
	m_routeCursor = (m_routeCursor + 1) % ROUTE_SLOTS;
	key.steps.clear();
	key.source = m_map->plotNum(from->getX(), from->getY());
	key.target = m_map->plotNum(to->getX(), to->getY());
	key.owner = group->getOwner();
	key.group = group->getID();
	key.domain = group->getDomainType();
	key.flags = flags;
	key.limit = limit;
	key.optimization = optimization;
	return &key;
}

void CvPathGenerator::saveRoute(SharedRoute& route, const CvSelectionGroup* group)
{
	const CvPathNode* node = m_generatedPath.m_startNode;
	while (node && route.steps.size() < MAX_ROUTE_STEPS)
	{
		const RouteStep step = { m_map->plotNum(node->m_plot->getX(), node->m_plot->getY()),
			node->m_iPathTurns, node->m_iMovementRemaining, node->m_iCostTo, 0, 0 };
		route.steps.push_back(step);
		if (node->m_bProcessedAsTerminus)
		{
			if (route.steps.size() > 1 && route.steps.front().plot == route.source
				&& step.plot == route.target && route.steps.front().turn == 0)
			{
				route.profile = group->uniformMovementProfile();
				const short slot = static_cast<short>(&route - m_routes);
				m_byRoute.insert(routeBucket(route, false), slot);
				m_byTarget.insert(routeBucket(route, true), slot);
				indexSteps(route, true);
				return;
			}
			break;
		}
		node = node->m_firstChild;
	}
	route.steps.clear();
}

bool CvPathGenerator::replayRoute(const SharedRoute& key, const CvSelectionGroup* group)
{
	// Prefer an exact profile. A different profile can still prove arrival
	// this turn, but cannot inherit another group's overnight stops.
	const SharedRoute* match = NULL;
	const UnitMovementProfile* profile = NULL;
	int moves = -1;
	for (int slot = m_byRoute.head[routeBucket(key, false)]; slot >= 0; slot = m_byRoute.older[slot])
	{
		const SharedRoute& route = m_routes[slot];
		if (route.source != key.source || route.target != key.target
			|| route.owner != key.owner || route.group == key.group || route.domain != key.domain
			|| route.flags != key.flags || route.limit != key.limit || route.optimization != key.optimization)
			continue;
		if (moves < 0)
		{
			moves = group->movesLeft();
			profile = group->uniformMovementProfile();
		}
		if (moves != route.steps.front().remaining) continue;
		if (profile && profile == route.profile)
		{
			match = &route;
			break;
		}
		if (!match && route.steps.back().turn == 0) match = &route;
	}
	return match && replaySteps(key, group, *match, moves, 0, (int)match->steps.size() - 1, 0, NULL);
}

bool CvPathGenerator::replayFragment(const SharedRoute& key, const CvSelectionGroup* group, bool interior)
{
	// Even an arrival this turn (turn zero) exceeds a negative limit.
	if (key.limit < 0) return false;
	int link = interior ? m_byStep[key.target % FRAGMENT_BUCKETS] : m_byTarget.head[routeBucket(key, true)];
	const int empty = interior ? 0 : -1;
	if (link == empty) return false;
	const CvPlot* from = m_map->plotByIndex(key.source);
	const CvPlot* target = m_map->plotByIndex(key.target);
	const int distance = stepDistance(from->getX(), from->getY(), target->getX(), target->getY());
	const SharedRoute* match = NULL;
	int join = 0, end = 0, prefix = 0, best = MAX_ROUTE_STEPS;
	while (link != empty)
	{
		const int slot = interior ? link / MAX_ROUTE_STEPS : link;
		const SharedRoute& route = m_routes[slot];
		const int last = interior ? link % MAX_ROUTE_STEPS : (int)route.steps.size() - 1;
		link = interior ? route.steps[last].older : m_byTarget.older[slot];
		if (route.steps[last].plot != key.target || route.owner != key.owner || route.group == key.group
			|| route.domain != key.domain || route.flags != key.flags || route.optimization != key.optimization)
			continue;
		// A clipped path may have a shorter turn limit. Replay enforces the new one.
		if (!interior && (route.source == key.source || route.limit != key.limit)) continue;

		// Keep at least one cached edge. Prefer fewer total steps, then a shorter connector.
		for (int i = last - 1; i >= 0 && last - i <= best; --i)
		{
			const CvPlot* to = m_map->plotByIndex(route.steps[i].plot);
			const int gap = stepDistance(from->getX(), from->getY(), to->getX(), to->getY());
			const int length = gap + last - i;
			if (gap > 2 || length > best || (length == best && gap >= prefix)) continue;
			// Avoid detours and short local searches for which a connector adds little.
			if (gap && (distance <= 2 || length > distance)) continue;
			match = &route;
			join = i;
			end = last;
			prefix = gap;
			best = length;
			if (gap == 0) break;
		}
	}
	if (!match) return false;
	const int moves = group->movesLeft();
	if (moves <= 0) return false;
	const CvPlot* via = NULL;
	if (prefix == 2)
	{
		// Price every legal two-edge connection without starting another path search.
		const CvPlot* anchor = m_map->plotByIndex(match->steps[join].plot);
		CvPlot* const* neighbors = m_map->pathNeighbors(from);
		int cheapest = MAX_INT;
		for (int d = 0; d < NUM_DIRECTION_TYPES; ++d)
		{
			const CvPlot* mid = neighbors[d];
			if (!mid || stepDistance(mid->getX(), mid->getY(), anchor->getX(), anchor->getY()) != 1) continue;
			int left = moves;
			const int first = replayEdge(key.flags, group, from, mid, left, 0, false, false);
			if (first <= 0 || left <= 0 || first >= cheapest) continue;
			const int second = replayEdge(key.flags, group, mid, anchor, left, 0, false, false);
			if (second <= 0 || left <= 0 || second >= cheapest - first) continue;
			cheapest = first + second;
			via = mid;
		}
		if (!via) return false;
	}
	return replaySteps(key, group, *match, moves, join, end, prefix, via);
}

int CvPathGenerator::replayEdge(int flags, const CvSelectionGroup* group,
	const CvPlot* from, const CvPlot* to, int& moves, int turns, bool last, bool checkStop)
{
	if (m_limitRoadCorridor && !m_roadCorridor.allows(m_map->plotNum(to->getX(), to->getY()))) return 0;
	bool invalid = false;
	if (!m_ValidFunc(group, from->getX(), from->getY(), to->getX(), to->getY(),
		flags, last, false, turns, invalid)) return 0;
	int nodeCost;
	const int edge = m_CostFunc(this, group, from->getX(), from->getY(), to->getX(), to->getY(),
		flags, moves, turns, nodeCost, last);
	if (moves == 0 && checkStop && !m_ValidFunc(group, from->getX(), from->getY(),
		to->getX(), to->getY(), flags, last, true, turns, invalid)) return 0;
	return edge;
}

bool CvPathGenerator::replaySteps(const SharedRoute& key, const CvSelectionGroup* group,
	const SharedRoute& route, int moves, int join, int end, int prefix, const CvPlot* via)
{
	const std::vector<RouteStep>& steps = route.steps;
	const bool clipped = end != (int)steps.size() - 1;
	const bool fragment = clipped || join != 0 || prefix != 0;
	const bool sameTurn = steps.back().turn == 0;
	const bool checkStop = m_TurnEndValidCheckNeeded(group, key.flags);
	m_replayNodes.resize(end + 1 - join + prefix);
	CvPathNode& root = m_replayNodes.front();
	root.m_plot = m_map->plotByIndex(key.source);
	root.m_iPathTurns = root.m_iCostTo = 0;
	root.m_iMovementRemaining = moves;
	root.m_bProcessedAsTerminus = false;
	int turns = 0, cost = 0;
	for (int i = 1; i < (int)m_replayNodes.size(); ++i)
	{
		const int index = join + i - prefix;
		const int plot = i < prefix ? m_map->plotNum(via->getX(), via->getY()) : steps[index].plot;
		CvPathNode& parent = m_replayNodes[i-1];
		CvPathNode& node = m_replayNodes[i];
		const CvPlot* from = parent.m_plot;
		CvPlot* to = m_map->plotByIndex(plot);
		const bool last = i + 1 == (int)m_replayNodes.size();
		if (fragment && (to == root.m_plot || (i > prefix && to == via))) return false;
		if (moves == 0 && ++turns > key.limit) return false;
		const int edge = replayEdge(key.flags, group, from, to, moves, turns, last, checkStop);
		if (edge <= 0 || cost > MAX_INT - edge) return false;
		cost += edge;
		if (!fragment)
		{
			const RouteStep& step = steps[index];
			if (turns != step.turn || (sameTurn ? (cost > step.cost || moves < step.remaining)
				: (cost != step.cost || moves != step.remaining))) return false;
		}
		else
		{
			// A connector may change where the group has to stop. Only use it
			// when the entire joined route can be completed this turn.
			if (prefix && !last && moves == 0) return false;
			if (i > prefix)
			{
				const RouteStep& step = steps[index];
				// The new destination was priced as a transit tile. Its terminal
				// cost is computed above and cannot be compared to that edge.
				if (!(clipped && last) && edge > step.cost - steps[index-1].cost) return false;
				if (turns > step.turn - steps[join].turn) return false;
				if (!last && moves == 0 && (step.remaining != 0 || !route.profile
					|| route.profile != group->uniformMovementProfile())) return false;
			}
			// The cached edge can have been priced with a different movement
			// balance. Confirm the new balance before using it for the next step.
			int remaining = MAX_INT;
			foreach_(const CvUnit* unit, group->units())
			{
				const int available = parent.m_iMovementRemaining > 0 ? parent.m_iMovementRemaining : unit->maxMoves();
				remaining = std::min(remaining, std::max(0, available - to->movementCost(unit, from)));
			}
			if (moves != remaining) return false;
		}
		parent.m_firstChild = &node;
		node.m_parent = &parent;
		node.m_firstChild = NULL;
		node.m_plot = to;
		node.m_iCostTo = cost;
		node.m_iMovementRemaining = moves;
		node.m_iPathTurns = turns;
		node.m_bProcessedAsTerminus = last;
	}
	m_replayedPath.Set(&root);
	return true;
}

bool CvPathGenerator::repricePath(CvSelectionGroup* group, const CvPlot* from, int flags, int limit)
{
	m_generatedPath.trimBefore(from);
	CvPathNode* node = m_generatedPath.m_startNode;
	if (!node || node->m_plot != from) return false;

	// Keep only the selected chain. Neither the frontier nor the other nodes
	// can be reused after changing the balance, even if repricing fails.
	m_pFrom = NULL;
	m_pBestTerminalNode = NULL;
	m_pReplacedNonTerminalNode = NULL;
	CvSelectionGroup::setGroupToCacheFor(NULL);
	CvSelectionGroup::setGroupToCacheFor(group);
	const bool checkStop = m_TurnEndValidCheckNeeded(group, flags);
	int moves = group->movesLeft();
	int turns = 0, cost = 0;
	node->m_iMovementRemaining = moves;
	node->m_iPathTurns = node->m_iCostTo = 0;
	while (node != m_generatedPath.m_endNode)
	{
		CvPathNode* next = node->m_firstChild;
		if (!next || (moves == 0 && ++turns > limit)) return false;
		const bool last = next == m_generatedPath.m_endNode;
		if (!last && !moveToValid(group, next->m_plot, flags)) return false;
		const int edge = replayEdge(flags, group, node->m_plot, next->m_plot, moves, turns, last, checkStop);
		if (edge <= 0 || cost > MAX_INT - edge) return false;
		cost += edge;
		next->m_iMovementRemaining = moves;
		next->m_iPathTurns = turns;
		next->m_iCostTo = cost;
		node = next;
	}
	return true;
}

bool CvPathGenerator::generatePathInternal(const CvPlot* pFrom, const CvPlot* pTo, CvSelectionGroup* pGroup, int iFlags, int iMaxTurns, int iOptimizationLimit, int iterationBudget, PathWorkBudget* workBudget)
{
	invalidateChangedRoutes();
    NAVAL_DIAG_QUERY(ASTAR,pGroup?pGroup->getOwner():-1,pGroup?pGroup->getID():-1,pFrom?pFrom->getX():-1,pFrom?pFrom->getY():-1,pTo?pTo->getX():-1,pTo?pTo->getY():-1,iFlags,iMaxTurns,iOptimizationLimit,0,0);
    NAVAL_DIAG_NODES(m_nodesProcessed,m_nodesCosted);

	// Never retain boolean safety across gameplay mutations.
	PlotDangerCacheScope dangerCache(pGroup ? pGroup->getOwner() : NO_PLAYER);
	CvUnit* const leader = pGroup ? pGroup->getHeadUnit() : NULL;
	const PathGroupHead pathHead = {
		leader, leader ? leader->getOwner() : NO_PLAYER, leader ? leader->getTeam() : NO_TEAM,
		leader ? leader->getDomainType() : NO_DOMAIN
	};
	m_replayedPath.Set(NULL);
	const bool landGroup = pathHead.domain == DOMAIN_LAND;
	PathHeuristicContext heuristicContext(pGroup, true, landGroup);
	if (pGroup) heuristicContext.preparePassage(pGroup->getNumUnits(), landGroup, leader ? &pathHead : NULL);
	PathQueryMemo::Scope queryMemo(pGroup,PathQueryMemo::mode() && pGroup && pGroup->getOwner()>=0 && pGroup->getOwner()<MAX_PC_PLAYERS && !pGroup->isHuman());
	AI_PERF_SCOPE(PATH);
	AI_PERF_COUNT(PATH_REQUESTS, 1);
	if(iMaxTurns>16)AI_PERF_COUNT(PATH_LONG_REQUESTS,1);
	const int iNodesProcessedBefore = m_nodesProcessed;
	const int iNodesCostedBefore = m_nodesCosted;
	PROFILE_FUNC();
	PROFILE_BEGIN_CONDITIONAL("CvPathGenerator::generatePath.Success", "CvPathGenerator::generatePath.Failure",PATH1);

	CvPathNode* root;
	bool bResult;
#ifdef LIGHT_VALIDATION
	bool bValidate = true;
#endif

	const int requestedFlags = iFlags;
	// Only consider flags that effect the calculated path
	iFlags &= SIGNIFICANT_PATHING_FLAGS;

	m_bFoundRoute = false;

	m_iSeq++;

	bool bRequiresWar;

	if (!PathDestinationCheck::validate(this,pGroup,pTo->getX(),pTo->getY(),iFlags,m_TerminusValidFunc,bRequiresWar))
	{
		m_generatedPath.Set(NULL);
		bResult = false;
	}
	else
	{
		m_pTerminalPlot = pTo;

		if (bRequiresWar)
		{
			iFlags |= MOVE_TERMINUS_DECLARES_WAR;
		}

		uint32_t iGroupMembershipChecksum;
		const bool sameMembers = groupMatches(pGroup, iFlags, iGroupMembershipChecksum);
		const bool bSameGroup = sameMembers && movementMatches(pGroup, pFrom);

		if (!bSameGroup)
		{
			CvSelectionGroup::setGroupToCacheFor(pGroup);
			CvPlot::NextCachePathEpoch();

			if (!pGroup->AI_isControlled())
			{
				m_useAIPathingAlways = getBugOptionBOOL("MainInterface__UseAIPathing", false);
			}
		}

		if (TRACE_PATHING)
		{
			OutputDebugString(CvString::format("Generate path from (%d,%d) to (%d,%d)\n", pFrom->getX(), pFrom->getY(), pTo->getX(), pTo->getY()).c_str());
		}

		bool bExistingValid = false;

		// Optimize the case where we'e just stepping along the previously calculated path (as continueMission() does)
		// If it is a MPOPTION_SIMULTANEOUS_TURNS game, don't apply that optimization to avoid sync issues
		// TBOOSDEBUGNOTE : Changed !isHuman() to MPOPTION_SIMULTANEOUS_TURNS because it wasn't protecting against AI opponents withdrawing then re-evaluating Safety checks.
		if (bSameGroup
		&& m_generatedPath.lastPlot() == pTo
		&& m_generatedPath.containsNode(pFrom)
		&& m_pBestTerminalNode
		&& m_pBestTerminalNode->m_iPathTurns <= iMaxTurns)
		{
			AI_PERF_SCOPE(PATH_REUSE_VALIDATION);
			bExistingValid = true;
			m_generatedPath.trimBefore(pFrom);

			// Validate we can still follow this path (visibility may have changed)
			for (CvPath::const_iterator itr = m_generatedPath.begin(); itr != m_generatedPath.end(); ++itr)
			{
				if (itr.plot() != pFrom && itr.plot() != pTo && !moveToValid(pGroup, itr.plot(), iFlags))
				{
					// Live passage disagrees with the cached route. Drop the
					// frontier, plot validity and edge costs before replanning.
					m_pFrom = NULL;
					m_pBestTerminalNode = NULL;
					m_pReplacedNonTerminalNode = NULL;
					CvPlot::NextCachePathEpoch();
					CvSelectionGroup::setGroupToCacheFor(NULL);
					CvSelectionGroup::setGroupToCacheFor(pGroup);
					bExistingValid = false;
					break;
				}
			}
		}

		if (sameMembers && !bSameGroup && m_generatedPath.lastPlot() == pTo
			&& !workBudget && iterationBudget == 0 && iMaxTurns >= 0 && !bRequiresWar && pFrom != pTo
			&& leader && !pGroup->isHuman() && pGroup->AI_isControlled()
			&& (landGroup || pathHead.domain == DOMAIN_SEA) && !leader->isTempUnit()
			&& !(requestedFlags & (MOVE_DIRECT_ATTACK | MOVE_THROUGH_ENEMY | MOVE_DECLARE_WAR))
			&& pGroup->plot() == pFrom && !pGroup->isAmphibPlot(pTo)
			&& (pTo->getNumUnits() == 0 || !pTo->isVisibleEnemyUnit(leader)))
		{
			bExistingValid = repricePath(pGroup, pFrom, iFlags, iMaxTurns);
		}

		// Destination validation and ordinary same-group reuse have priority.
		// Never shortcut capped work, hypothetical units, war or attack orders.
		SharedRoute* route = NULL;
		if (!bExistingValid && !workBudget && iterationBudget == 0 && !bRequiresWar
			&& pFrom != pTo && leader && !pGroup->isHuman() && pGroup->AI_isControlled()
			&& (landGroup || pathHead.domain == DOMAIN_SEA) && pGroup->getID() != 0
			&& !(requestedFlags & ~(MOVE_IGNORE_DANGER | MOVE_SAFE_TERRITORY | MOVE_NO_ENEMY_TERRITORY))
			&& !leader->isTempUnit() && !leader->isCargo() && !leader->hasCargo()
			&& pGroup->plot() == pFrom && !pGroup->isAmphibPlot(pTo)
			&& (pTo->getNumUnits() == 0 || !pTo->isVisibleEnemyUnit(leader)))
		{
			route = routeSlot(pGroup, pFrom, pTo, iFlags, iMaxTurns, iOptimizationLimit);
		}

		if (bExistingValid)
		{
			AI_PERF_COUNT(PATH_REUSED, 1);
			bResult = true;
		}
		else if (route && (replayRoute(*route, pGroup) || replayFragment(*route, pGroup, false)
			|| replayFragment(*route, pGroup, true)))
		{
			// The caller gets a private chain, not the previous group's tree.
			if (!bSameGroup) reset();
			AI_PERF_COUNT(PATH_REUSED, 1);
			bResult = true;
		}
		else
		{
			AI_PERF_COUNT(PATH_SEARCHES, 1);
			m_generatedPath.Set(NULL);

			if (!bSameGroup || pFrom != m_pFrom)
			{
				if (!bSameGroup) AI_PERF_COUNT(PATH_RESET_GROUP, 1);
				else AI_PERF_COUNT(PATH_RESET_ORIGIN, 1);
				resetPathQueue(m_priorityQueue);
				m_nextQueueOrder = 0;
				m_nodeAllocationPool->reset();
				m_plotInfo->reset();
				m_iTurn = GC.getGame().getGameTurn();

				m_pReplacedNonTerminalNode = NULL;
				m_pBestTerminalNode = NULL;
			}

			CvPathGeneratorPlotInfo* plotInfo = m_plotInfo->getPlotInfo(pFrom);

			if (!m_pBestTerminalNode || m_pBestTerminalNode->m_plot != pTo)
			{
				if (plotInfo->pNode)
				{
					root = plotInfo->pNode;
					root->m_iCostFrom = m_HeuristicFunc(pGroup, pFrom->getX(), pFrom->getY(), pTo->getX(), pTo->getY(), root->m_iLowestPossibleCostFrom);
					FAssert(pFrom == root->m_plot);
				}
				else
				{
					root = allocatePathNode();

					root->m_plot = (CvPlot*)pFrom;
					root->m_iCostFrom = m_HeuristicFunc(pGroup, pFrom->getX(), pFrom->getY(), pTo->getX(), pTo->getY(), root->m_iLowestPossibleCostFrom);
					root->m_iMovementRemaining = pGroup->movesLeft();
					plotInfo->pNode = root;
				}
				//GC.getGame().logOOSSpecial(50, pGroup->getID(), root->m_iMovementRemaining);

				ValidatePlotInfo(plotInfo);

				VALIDATE_TREE(root, m_pReplacedNonTerminalNode, m_pBestTerminalNode);

				//GC.getGame().logOOSSpecial(51, m_pBestTerminalNode->m_plot->getX(), m_pBestTerminalNode->m_plot->getY());
				//GC.getGame().logOOSSpecial(52, pTo->getX(), pTo->getY());
				if (!m_pBestTerminalNode)
				{
					m_pReplacedNonTerminalNode = NULL;
				}
				else if (m_pBestTerminalNode->m_plot != pTo)
				{
					if (m_pBestTerminalNode->m_plot != pFrom)
					{
						if (m_pReplacedNonTerminalNode)
						{
							FAssert(m_pReplacedNonTerminalNode->m_plot == m_pBestTerminalNode->m_plot);
						}

						// Put back a non-terminal variant of the old terminal node if we have one
						CvPathGeneratorPlotInfo* oldTerminalPlotInfo = m_plotInfo->getPlotInfo(m_pBestTerminalNode->m_plot);

						FAssert(oldTerminalPlotInfo->pNode == m_pBestTerminalNode);

						oldTerminalPlotInfo->pNode = m_pReplacedNonTerminalNode;

						if (m_pBestTerminalNode->m_parent)
						{
							FAssert(!m_pBestTerminalNode->m_firstChild);

							UnlinkNode(m_pBestTerminalNode);
						}

						// Edges that are valid into a terminal plot may not be to a non-terminal (direct attacks)
						oldTerminalPlotInfo->m_iEdgesValidated = 0;

						CvPathNode* replacedTerminalNode = m_pReplacedNonTerminalNode;

						if (m_pReplacedNonTerminalNode && m_pReplacedNonTerminalNode->m_parent)
						{
							m_pReplacedNonTerminalNode = NULL;

							LinkNode(replacedTerminalNode, replacedTerminalNode->m_parent);
						}

						ValidatePlotInfo(oldTerminalPlotInfo);

						VALIDATE_TREE(root, m_pBestTerminalNode, replacedTerminalNode);

#ifdef LIGHT_VALIDATION
						if (bValidate && replacedTerminalNode)
						{
							ValidatePathNode(replacedTerminalNode);
						}
#endif
					}
					m_pBestTerminalNode = NULL;
					m_pReplacedNonTerminalNode = NULL;
				}

				//GC.getGame().logOOSSpecial(53, m_pBestTerminalNode->m_plot->getX(), m_pBestTerminalNode->m_plot->getY());
				//GC.getGame().logOOSSpecial(54, pTo->getX(), pTo->getY());

				CvPathGeneratorPlotInfo* terminalPlotInfo = m_plotInfo->getPlotInfo(pTo);

				//GC.getGame().logOOSSpecial(55, pFrom->getX(), pFrom->getY());
				if (terminalPlotInfo->pNode && pFrom != pTo && !terminalPlotInfo->pNode->m_bProcessedAsTerminus)
				{
					VALIDATE_TREE(root, NULL, terminalPlotInfo->pNode);

					/* INVALID CHECK AS IT STANDS
					// Check it's within the allowed range
					if (terminalPlotInfo->pNode->m_iPathTurns > iMaxTurns)
					{
						return false;
					}
					*/

					// If we already know a route to the terminal plot recalculate its final
					// edge for the plot now being terminal and seed the best route with it
					m_pReplacedNonTerminalNode = terminalPlotInfo->pNode;

					CvPlot* pParentPlot = m_pReplacedNonTerminalNode->m_parent->m_plot;
					int iMovementRemaining = m_pReplacedNonTerminalNode->m_parent->m_iMovementRemaining;
					const int iPathTurns = m_pReplacedNonTerminalNode->m_parent->m_iPathTurns;

					UnlinkNode(m_pReplacedNonTerminalNode);

					int iNodeCost;
					const int iEdgeCost =
						(
							m_CostFunc(
								this,
								pGroup,
								pParentPlot->getX(),
								pParentPlot->getY(),
								pTo->getX(),
								pTo->getY(),
								iFlags,
								iMovementRemaining,
								iPathTurns,
								iNodeCost,
								true
							)
						);

					m_pBestTerminalNode = allocatePathNode();

					m_pBestTerminalNode->m_iBestToEdgeCost = iEdgeCost;
					m_pBestTerminalNode->m_iCostTo = iEdgeCost + m_pReplacedNonTerminalNode->m_parent->m_iCostTo;
					m_pBestTerminalNode->m_iPathTurns = m_pReplacedNonTerminalNode->m_parent->m_iPathTurns + (m_pReplacedNonTerminalNode->m_parent->m_iMovementRemaining == 0 ? 1 : 0);
					m_pBestTerminalNode->m_plot = (CvPlot*)pTo;
					m_pBestTerminalNode->m_bProcessedAsTerminus = true;
					m_pBestTerminalNode->m_bIsKnownRoute = m_pReplacedNonTerminalNode->m_bIsKnownRoute;
					m_pBestTerminalNode->m_iMovementRemaining = iMovementRemaining;

					LinkNode(m_pBestTerminalNode, m_pReplacedNonTerminalNode->m_parent);

					terminalPlotInfo->pNode = m_pBestTerminalNode;
					m_iTerminalNodeCost = iNodeCost;

					ValidatePlotInfo(terminalPlotInfo);
					FAssert(m_pReplacedNonTerminalNode->m_plot == m_pBestTerminalNode->m_plot);

					VALIDATE_TREE(root, m_pReplacedNonTerminalNode, m_pBestTerminalNode);

					//DeleteChildTree(m_pReplacedNonTerminalNode,true);
					//m_pReplacedNonTerminalNode = NULL;
#ifdef LIGHT_VALIDATION
					if (bValidate)
					{
						ValidatePathNode(m_pBestTerminalNode);
					}
#endif
				}

				//GC.getGame().logOOSSpecial(56, pFrom->getX(), pFrom->getY(), iFlags);
				//GC.getGame().logOOSSpecial(57, iGroupMembershipChecksum, m_iSeq);
				m_iFlags = iFlags;
				m_currentGroupMembershipChecksum = iGroupMembershipChecksum;
				m_pFrom = pFrom;

				root->m_iPathSeq = m_iSeq;

				// Special-case pFrom == pTo
				if (pFrom == pTo)
				{
					m_pBestTerminalNode = root;

					root->m_bProcessedAsTerminus = true;
					FAssert(!m_pReplacedNonTerminalNode || m_pReplacedNonTerminalNode->m_plot == m_pBestTerminalNode->m_plot);
				}
				else
				{
					root->m_bProcessedAsTerminus = false;

					if (!m_pBestTerminalNode || !m_pBestTerminalNode->m_bIsKnownRoute)
					{

						enqueuePathNode(root, 0);
#ifdef DYNAMIC_PATH_STRUCTURE_VALIDATION
						root->m_bIsQueued = true;
#endif
					}
					else if (m_pBestTerminalNode->m_iMovementRemaining != 0)
					{
#ifdef LIGHT_VALIDATION
						if (bValidate)
						{
							OutputDebugString("Validate initial best path...\n");
							for (CvPathNode* node = m_pBestTerminalNode; node; node = node->m_parent)
							{
								OutputDebugString(CvString::format("Validate %08lx (%d,%d)\n", node, node->m_plot->getX(), node->m_plot->getY()).c_str());
								ValidatePathNode(node);
							}
						}
#endif
						// Re-evaluate which adjacent plot to come at this plot from if the known node is not turn ending
						CvPlot* const* terminalNeighbors = GC.getMap().pathNeighbors(pTo);
						for (int iI = 0; iI < NUM_DIRECTION_TYPES; iI++)
						{
							CvPlot* pAdjacentPlot = terminalNeighbors[iI];
							if (pAdjacentPlot)
							{
								CvPathGeneratorPlotInfo* pAdjacentPlotInfo = m_plotInfo->getPlotInfo(pAdjacentPlot, false);

								if (pAdjacentPlotInfo
								&& pAdjacentPlotInfo->pNode
								&& !isDescendantOfReplacedNode(pAdjacentPlotInfo->pNode)
								&& pAdjacentPlotInfo->pNode != m_pBestTerminalNode->m_parent
								&& pAdjacentPlotInfo->pNode->m_bIsKnownRoute)
								{
									int iMovementRemaining = pAdjacentPlotInfo->pNode->m_iMovementRemaining;
									const int iPathTurns = pAdjacentPlotInfo->pNode->m_iPathTurns;
									int iNodeCost;
									const int iEdgeCost =
										(
											m_CostFunc(
												this,
												pGroup,
												pAdjacentPlot->getX(),
												pAdjacentPlot->getY(),
												pTo->getX(),
												pTo->getY(),
												iFlags,
												iMovementRemaining,
												iPathTurns,
												iNodeCost,
												true
											)
										);
									if (pAdjacentPlotInfo->pNode->m_iCostTo + iEdgeCost < m_pBestTerminalNode->m_iCostTo)
									{
										m_pBestTerminalNode->m_iCostTo = pAdjacentPlotInfo->pNode->m_iCostTo + iEdgeCost;
										m_pBestTerminalNode->m_iMovementRemaining = iMovementRemaining;
										m_pBestTerminalNode->m_iPathTurns = pAdjacentPlotInfo->pNode->m_iPathTurns + (pAdjacentPlotInfo->pNode->m_iMovementRemaining == 0 ? 1 : 0);
#ifdef LIGHT_VALIDATION
										if (bValidate)
										{
											OutputDebugString("Validate path to new better parent...\n");
											for (CvPathNode* node = pAdjacentPlotInfo->pNode; node; node = node->m_parent)
											{
												OutputDebugString(CvString::format("Validate %08lx (%d,%d)\n", node, node->m_plot->getX(), node->m_plot->getY()).c_str());
												ValidatePathNode(node);
											}
										}
#endif
										RelinkNode(m_pBestTerminalNode, pAdjacentPlotInfo->pNode);
#ifdef LIGHT_VALIDATION
										if (bValidate)
										{
											OutputDebugString("Validate relinked best path...\n");
											for (CvPathNode* node = m_pBestTerminalNode; node; node = node->m_parent)
											{
												OutputDebugString(CvString::format("Validate %08lx (%d,%d)\n", node, node->m_plot->getX(), node->m_plot->getY()).c_str());
												ValidatePathNode(node);
											}
										}
#endif
									}
								}
							}
						}
					}
				}

				const bool bTurnEndValidCheckNeeded = m_TurnEndValidCheckNeeded(pGroup, iFlags);
				int iIterations = 0;
				int iMaxIterations = -1;

				//GC.getGame().logOOSSpecial(58, pTo->getX(), pTo->getY(), iFlags);
				//GC.getGame().logOOSSpecial(59, iGroupMembershipChecksum, m_iSeq);
				const bool useDefaultBudget = iOptimizationLimit == -1;
				int defaultIterationLimit = -1;
				int unchangedExpansions = 0;
				if (useDefaultBudget)
				{
					// Set a default for optimization processing dependent on the step distance
					//	(accept less perfect paths as they get longer)
					const int iStepDistance = stepDistance(pFrom->getX(), pFrom->getY(), pTo->getX(), pTo->getY());

					if (iStepDistance > 8)
					{
						iOptimizationLimit = std::max(0, MAX_DEFAULT_OPTIMIZATION_PERCENT - iStepDistance * OPTIMIZATION_PERCENT_LOSS_PER_DISTANCE);
					}
				}

				const int hardLimit = iterationBudget > 0 ? iterationBudget : MAX_INT;
				while (!m_priorityQueue.empty() && iIterations < hardLimit)
				{
					if (workBudget && workBudget->stop(iIterations, m_nodesCosted - iNodesCostedBefore))
						break;
					CvPathNode* node;

					m_nodesProcessed++;
					iIterations++;

					if (iMaxIterations >= 0)
					{
						if (iIterations > iMaxIterations && m_pBestTerminalNode)
						{
							if (TRACE_PATHING)
							{
								OutputDebugString(CvString::format("Path optimization terminated after %d iterations (max %d based on optimization allowance percentage %d)\n", iIterations, iMaxIterations, iOptimizationLimit).c_str());
								OutputDebugString(CvString::format("Best path length is %d\n", m_pBestTerminalNode->m_iPathTurns).c_str());
							}
							break;
						}
					}
					else if (iIterations > CEILING_ITERATIONS)
					{
						if (TRACE_PATHING)
						{
							OutputDebugString(CvString::format("Path optimization terminated after %d iterations (ceiling reached)\n", iIterations).c_str());
						}
						break;
					}

					// Cap extra work at 1000% of the work to the first usable path.
					// A path inherited from the tree needs no further search.
					const bool optimizing = useDefaultBudget && m_pBestTerminalNode
						&& m_pBestTerminalNode->m_iPathTurns <= iMaxTurns;
					if (optimizing)
					{
						const int completed = iIterations - 1; // This node has not been popped yet.
						if (defaultIterationLimit < 0)
							defaultIterationLimit = completed * (1 + MAX_EXTRA_SEARCH_MULTIPLIER);
						if (completed >= defaultIterationLimit)
							break;
					}

					// Dequeue this node now we are dealing with it
					{
						PROFILE("CvPathGenerator::generatePath.popNode");

						priorityQueueEntry entry = m_priorityQueue.top();
						m_priorityQueue.pop();
						node = entry.node;
#ifdef DYNAMIC_PATH_STRUCTURE_VALIDATION
						node->m_bIsQueued = false;
#endif
						if (TRACE_PATHING)
						{
							OutputDebugString(CvString::format("Dequeue (%d,%d): %d\n", node->m_plot->getX(), node->m_plot->getY(), node->m_iCostTo).c_str());
						}

						//if (node->m_iCostTo != entry.iQueuedCost)
						if (node->m_iLowestDequeueCost < entry.iQueuedCost)
						{
							if (TRACE_PATHING)
							{
								OutputDebugString("    ...discarded since already superseded\n");
							}
							continue;
						}
						node->m_iLowestDequeueCost = node->m_iCostTo;
						node->m_iRecalcThreshold = MAX_INT;
					}

					const CvPlot* nodePlot = node->m_plot;
					//CvPathGeneratorPlotInfo* nodePlotInfo = m_plotInfo->getPlotInfo(nodePlot);
					const int iPathTurns = node->m_iPathTurns + (node->m_iMovementRemaining == 0 ? 1 : 0);

					if (m_plotInfo->getPlotInfo(nodePlot)->pNode != node)
					{
						//	This queued node has already been superseded
						continue;
					}

					if (node->m_iPathTurns <= iMaxTurns)
					{
						//PROFILE("CvPathGenerator::generatePath.processNode");
#ifdef LIGHT_VALIDATION
						if (bValidate)
						{
							ValidatePathNode(node);
						}
#endif
						if (m_pBestTerminalNode
						&& node->m_iCostTo + node->m_iLowestPossibleCostFrom + m_iTerminalNodeCost >= m_pBestTerminalNode->m_iCostTo)
						{
							if (TRACE_PATHING)
							{
								OutputDebugString(
									CvString::format(
										"Reject because costTo(%d)+minCostFrom(%d)+finalNodeCost(%d) > existingPathCost(%d)\n",
										node->m_iCostTo,
										node->m_iLowestPossibleCostFrom,
										m_iTerminalNodeCost,
										m_pBestTerminalNode->m_iCostTo
									).c_str()
								);
							}
							//	This branch cannot lead to a better solution than the one we already have
							continue;
						}

						// Snapshot the score, since the terminal node can change in place.
						const int bestCost = optimizing ? m_pBestTerminalNode->m_iCostTo : 0;
						const int bestTurns = optimizing ? m_pBestTerminalNode->m_iPathTurns : 0;
						const int bestMoves = optimizing ? m_pBestTerminalNode->m_iMovementRemaining : 0;

						CvPlot* const* plotNeighbors = GC.getMap().pathNeighbors(nodePlot);
						for (int iI = 0; iI < NUM_DIRECTION_TYPES; iI++)
						{
							VALIDATE_TREE(root, m_pReplacedNonTerminalNode, m_pBestTerminalNode);
							VALIDATE_TREE(root, NULL, node);

							CvPlot* pAdjacentPlot = plotNeighbors[iI];

							if (pAdjacentPlot && pAdjacentPlot != pFrom
                                && (!m_limitRoadCorridor || m_roadCorridor.allows(m_map->plotNum(pAdjacentPlot->getX(),pAdjacentPlot->getY()))))
							{
								CvPathGeneratorPlotInfo* pAdjacentPlotInfo = m_plotInfo->getPlotInfo(pAdjacentPlot);
								const bool isTerminus = pAdjacentPlot == pTo;

								if (isTerminus || !pAdjacentPlotInfo->bKnownInvalidNode)
								{
									PROFILE("CvPathGenerator::ProcessNode.NotKnownInvalid");

									int iMovementRemaining = node->m_iMovementRemaining;
									bool bValid;
									bool bUseExistingNode = false;

									m_nodesCosted++;

									FAssert(!pAdjacentPlotInfo->pNode || pAdjacentPlotInfo->pNode->m_plot == pAdjacentPlot);

									if (pAdjacentPlotInfo->pNode && pAdjacentPlotInfo->pNode->m_iCostTo <= node->m_iCostTo)
									{
										if (TRACE_PATHING)
										{
											OutputDebugString(CvString::format("\tReject (%d,%d) - already as cheap as this parent\n", pAdjacentPlot->getX(), pAdjacentPlot->getY()).c_str());
										}
										continue;
									}

									if (pAdjacentPlotInfo->pNode
									&& (pAdjacentPlotInfo->pNode->m_iEdgesIncluded & (1 << iI)) != 0
									&& !isDescendantOfReplacedNode(pAdjacentPlotInfo->pNode))
									{
										//	If the adjacent node already has a tree node associated with it and this edge
										// has already been taken into account then either:
										//		1) This edge is the one that is to the lowest cost route to the adjacent node, in which case use it
										//		2) This edge was not the lowest cost route to the adjacent route in which case we don't need to process it
										if (pAdjacentPlotInfo->pNode->m_parent != node)
										{
											if (TRACE_PATHING)
											{
												if (pAdjacentPlotInfo->pNode->m_parent)
												{
													OutputDebugString(
														CvString::format(
															"\tReject (%d,%d) - lower cost route (%d) known from (%d,%d) [%d]\n",
															pAdjacentPlot->getX(), pAdjacentPlot->getY(),
															pAdjacentPlotInfo->pNode->m_iCostTo,
															pAdjacentPlotInfo->pNode->m_parent->m_plot->getX(),
															pAdjacentPlotInfo->pNode->m_parent->m_plot->getY(),
															pAdjacentPlotInfo->pNode->m_parent->m_iCostTo
														).c_str()
													);
												}
												else FErrorMsg("error");
											}
											continue;
										}
										else
										{
											bValid = true;
											bUseExistingNode = true;
										}
									}
									else if ((pAdjacentPlotInfo->m_iEdgesValidated & (1 << iI)) != 0)
									{
										bValid = true;
									}
									else
									{
										bValid =
											(
												m_ValidFunc(
													pGroup,
													nodePlot->getX(),
													nodePlot->getY(),
													pAdjacentPlot->getX(),
													pAdjacentPlot->getY(),
													iFlags,
													isTerminus,
													false,
													iPathTurns,
													pAdjacentPlotInfo->bKnownInvalidNode
												)
											);
										if (TRACE_PATHING && !bValid)
										{
											OutputDebugString(CvString::format("\tReject (%d,%d) - invalid node\n", pAdjacentPlot->getX(), pAdjacentPlot->getY()).c_str());
										}
									}

									if (bValid)
									{
										CvPathNode* newNode;

										pAdjacentPlotInfo->m_iEdgesValidated |= (1 << iI);

										if (bUseExistingNode)
										{
											PROFILE("CvPathGenerator::ProcessNode.UseExisting");

											newNode = pAdjacentPlotInfo->pNode;

											if (m_pBestTerminalNode)
											{
												const int iMinFinalCost = newNode->m_iCostTo + (isTerminus ? 0 : m_iTerminalNodeCost);

												if (iMinFinalCost > m_pBestTerminalNode->m_iCostTo)
												{
													const int iThreshold = iMinFinalCost - m_pBestTerminalNode->m_iCostTo;

													if (node->m_iRecalcThreshold > iThreshold)
													{
														node->m_iRecalcThreshold = iThreshold;
													}

													//	This branch cannot lead to a better solution than the one we already have
													if (TRACE_PATHING)
													{
														OutputDebugString(
															CvString::format(
																"\tReject (%d,%d): min final (existing node) cost %d > %d\n",
																pAdjacentPlot->getX(), pAdjacentPlot->getY(),
																iMinFinalCost, m_pBestTerminalNode->m_iCostTo
															).c_str()
														);
													}
													continue;
												}
											}
											newNode->m_iCostTo = newNode->m_iBestToEdgeCost + node->m_iCostTo;
										}
										else
										{
											PROFILE("CvPathGenerator::ProcessNode.MeasureCost");

											int iNodeCost;
											const int iEdgeCost =
												(
													m_CostFunc(
														this,
														pGroup,
														nodePlot->getX(),
														nodePlot->getY(),
														pAdjacentPlot->getX(),
														pAdjacentPlot->getY(),
														iFlags,
														iMovementRemaining,
														iPathTurns,
														iNodeCost,
														pAdjacentPlot == pTo
													)
												);
											if (bTurnEndValidCheckNeeded && iMovementRemaining == 0
											&&
												!m_ValidFunc(
													pGroup,
													nodePlot->getX(),
													nodePlot->getY(),
													pAdjacentPlot->getX(),
													pAdjacentPlot->getY(),
													iFlags,
													isTerminus,
													true,
													iPathTurns,
													pAdjacentPlotInfo->bKnownInvalidNode
												)
											)
											{
												// Re-evaluation of edge, knowing we would end a turn there shows it to be invalid
												if (TRACE_PATHING)
												{
													OutputDebugString(CvString::format("\tReject (%d,%d): invalid as turn end\n", pAdjacentPlot->getX(), pAdjacentPlot->getY()).c_str());
												}
												continue;
											}

											if (m_pBestTerminalNode)
											{
												const int iMinFinalCost =
													(
														node->m_iCostTo
														+ std::max(iEdgeCost, node->m_iLowestPossibleCostFrom)
														+ (isTerminus ? 0 : m_iTerminalNodeCost)
													);
												if (iMinFinalCost > m_pBestTerminalNode->m_iCostTo)
												{
													const int iThreshold = iMinFinalCost - m_pBestTerminalNode->m_iCostTo;

													if (node->m_iRecalcThreshold > iThreshold)
													{
														node->m_iRecalcThreshold = iThreshold;
													}

													//	This branch cannot lead to a better solution than the one we already have
													if (TRACE_PATHING)
													{
														OutputDebugString(
															CvString::format(
																"\tReject (%d,%d): min final cost %d > %d\n",
																pAdjacentPlot->getX(), pAdjacentPlot->getY(),
																iMinFinalCost, m_pBestTerminalNode->m_iCostTo
															).c_str()
														);
													}
													continue;
												}
											}

											VALIDATE_TREE(root, NULL, NULL);

											if (!pAdjacentPlotInfo->pNode)
											{
												// Not yet visited - queue a new node for it
												newNode = allocatePathNode();

												VALIDATE_TREE(root, newNode, NULL);

												LinkNode(newNode, node);

												VALIDATE_TREE(root, NULL, newNode);
											}
											else // Visited previously
											{
												newNode = pAdjacentPlotInfo->pNode;

												// Is this route superior to the one we already have
												if (newNode->m_iCostTo > node->m_iCostTo + iEdgeCost)
												{
													// For now just trim the old tree rooted here and recalculate it,
													// but (TODO) adjust the existing tree nodes if end turn boundaries align
													newNode = pAdjacentPlotInfo->pNode;
												}
												// Equal cost is considered in precisely one case -
												// retracing the (best) steps taken by a previous path
												else if (!isBetterPath(newNode, node, iEdgeCost, iMovementRemaining))
												{
													const int iThreshold = node->m_iCostTo + iEdgeCost - newNode->m_iCostTo;

													if (node->m_iRecalcThreshold > iThreshold)
													{
														node->m_iRecalcThreshold = iThreshold;
													}

													if (TRACE_PATHING)
													{
														OutputDebugString(
															CvString::format(
																"\tReject (%d,%d): %d > %d\n",
																pAdjacentPlot->getX(), pAdjacentPlot->getY(),
																node->m_iCostTo + iEdgeCost, newNode->m_iCostTo
															).c_str()
														);
													}
													continue;
												}

												FAssert(!newNode->m_bIsKnownRoute || node->m_iCostTo + iEdgeCost == newNode->m_iCostTo);
												RelinkNode(newNode, node);

												if (newNode->m_iMovementRemaining != iMovementRemaining
												|| isDescendantOfReplacedNode(newNode))
												{
													PROFILE("CvPathGenerator::ProcessNode.DeleteChildTree");

													// Need to recalculate the descendent tree since turn ends won't occur in the same places
													DeleteChildTree(newNode, true);

													newNode->m_iPathSeq = -1;	//	Force reprocess
												}
												else
												{
													AdjustChildTreeCosts(newNode, node->m_iCostTo + iEdgeCost - newNode->m_iCostTo, false);
												}
												VALIDATE_TREE(root, NULL, newNode);
											}

											pAdjacentPlotInfo->pNode = newNode;

											newNode->m_iCostTo = node->m_iCostTo + iEdgeCost;
											newNode->m_iPathTurns = node->m_iPathTurns + (node->m_iMovementRemaining == 0 ? 1 : 0);
											newNode->m_iMovementRemaining = iMovementRemaining;
											newNode->m_plot = pAdjacentPlot;
											newNode->m_iBestToEdgeCost = iEdgeCost;
											if (TRACE_PATHING)
											{
												OutputDebugString(CvString::format("Adjust costTo (%d,%d): %d\n", pAdjacentPlot->getX(), pAdjacentPlot->getY(), newNode->m_iCostTo).c_str());
											}
#ifdef LIGHT_VALIDATION
											if (bValidate)
											{
												ValidatePathNode(newNode);
											}
#endif

											ValidatePlotInfo(pAdjacentPlotInfo);

											if (isTerminus)
											{
												m_iTerminalNodeCost = iNodeCost;
											}

											VALIDATE_TREE(root, m_pReplacedNonTerminalNode, m_pBestTerminalNode);
										}

										newNode->m_iEdgesIncluded |= (1 << iI);
										newNode->m_iCostFrom = m_HeuristicFunc(pGroup, pAdjacentPlot->getX(), pAdjacentPlot->getY(), pTo->getX(), pTo->getY(), newNode->m_iLowestPossibleCostFrom);

										// If this reaches the destination then set current least cost info
										if (isTerminus)
										{
											newNode->m_bProcessedAsTerminus = true;

											if (iOptimizationLimit != -1 && iMaxIterations == -1)
											{
												if (iOptimizationLimit == 0)
												{
													iMaxIterations = iIterations;
												}
												else
												{
													iMaxIterations = std::max(iIterations + MIN_OPTIMIZATION_ITERATIONS, (100 + iOptimizationLimit) * iIterations / 100);
												}

												if (TRACE_PATHING)
												{
													OutputDebugString(CvString::format(
														"Setting iteration limit of %d after finding terminus on iteration %d (optimization allowance percent %d)\n",
														iMaxIterations, iIterations, iOptimizationLimit
													).c_str());
												}
											}

											if (!m_pBestTerminalNode || isBetterPath(m_pBestTerminalNode, node, newNode->m_iCostTo - node->m_iCostTo, iMovementRemaining))
											{
												if (TRACE_PATHING)
												{
													OutputDebugString(
														CvString::format(
															"New best cost to terminus @(%d,%d): %d\n",
															pAdjacentPlot->getX(), pAdjacentPlot->getY(),
															newNode->m_iCostTo
														).c_str()
													);
												}
												m_pBestTerminalNode = newNode;
												FAssert(m_pReplacedNonTerminalNode == NULL || m_pReplacedNonTerminalNode->m_plot == m_pBestTerminalNode->m_plot);

												//	TODO - maybe back-propagate actual costs to neighbour heuristic costs at this point
											}
											else if (TRACE_PATHING)
											{
												OutputDebugString(
													CvString::format(
														"New route to terminus @(%d,%d): %d, greater than existing best cost %d\n",
														pAdjacentPlot->getX(), pAdjacentPlot->getY(),
														newNode->m_iCostTo, m_pBestTerminalNode->m_iCostTo
													).c_str()
												);
											}
										}
										else //	Queue up the node unless it's the terminus
										{
											newNode->m_bProcessedAsTerminus = false;

											if (newNode->m_iPathSeq != m_iSeq)
											{
												PROFILE("CvPathGenerator::generatePath.insertNode");

												if (TRACE_PATHING)
												{
													OutputDebugString(CvString::format("\tQueue (%d,%d): %d\n", pAdjacentPlot->getX(), pAdjacentPlot->getY(), newNode->m_iCostTo).c_str());
												}
#ifdef DYNAMIC_PATH_STRUCTURE_VALIDATION
												newNode->m_bIsQueued = true;
#endif
												newNode->m_iPathSeq = m_iSeq;

												enqueuePathNode(newNode, newNode->m_iCostTo);
											}
										}
									}
								}
								else if (TRACE_PATHING)
								{
									OutputDebugString(CvString::format("\tReject (%d,%d): previously found to be invalid\n", pAdjacentPlot->getX(), pAdjacentPlot->getY()).c_str());
								}
							}
						}

						// Count only completed expansions, never stale or pruned queue entries.
						if (optimizing && m_pBestTerminalNode
							&& m_pBestTerminalNode->m_iCostTo == bestCost
							&& m_pBestTerminalNode->m_iPathTurns == bestTurns
							&& m_pBestTerminalNode->m_iMovementRemaining == bestMoves)
						{
							if (++unchangedExpansions >= MAX_UNCHANGED_EXPANSIONS)
								break;
						}
						else
						{
							unchangedExpansions = 0;
						}
					}
				}
				//GC.getGame().logOOSSpecial(60, m_pBestTerminalNode->m_plot->getX(), m_pBestTerminalNode->m_plot->getY());
				VALIDATE_TREE(root, m_pReplacedNonTerminalNode, m_pBestTerminalNode);
			}
			else
			{
				//GC.getGame().logOOSSpecial(61, m_pBestTerminalNode->m_plot->getX(), m_pBestTerminalNode->m_plot->getY());
				root = plotInfo->pNode;

				FAssert(pFrom == root->m_plot);

				VALIDATE_TREE(root, m_pReplacedNonTerminalNode, m_pBestTerminalNode);
			}

			//GC.getGame().logOOSSpecial(62, pTo->getX(), pTo->getY(), iMaxTurns);
			//	Have to check max turns here since even if we know a route it might be too far if it is known due to
			//	caching of previous paths rather than freshly calculated
			if ((!workBudget || !workBudget->exhausted) && m_pBestTerminalNode && m_pBestTerminalNode->m_iPathTurns <= iMaxTurns)
			{
				PROFILE("CvPathGenerator::generatePath.finalizePath");

				// Relink the optimal path so that the best branch is the first child at each step
				CvPathNode* node;
				CvPathNode* descendantNode = NULL;

				FAssert(m_pBestTerminalNode->m_bProcessedAsTerminus);

#ifdef LIGHT_VALIDATION
				for (node = m_pBestTerminalNode; node; node = node->m_parent)
				{
					if (bValidate)
					{
						OutputDebugString(CvString::format("Validate %08lx (%d,%d)\n", node, node->m_plot->getX(), node->m_plot->getY()).c_str());
						ValidatePathNode(node);
					}
				}
#endif
				for (node = m_pBestTerminalNode; node; node = node->m_parent)
				{
#ifdef LIGHT_VALIDATION
					if (bValidate)
					{
						ValidatePathNode(node);
					}
#endif
					if (descendantNode && descendantNode != node->m_firstChild)
					{
						FAssert(descendantNode->m_prevSibling);

						UnlinkNode(descendantNode);
						LinkNode(descendantNode, node);
					}

					node->m_bIsKnownRoute = true;
					descendantNode = node;
					//GC.getGame().logOOSSpecial(63, node->m_plot->getX(), node->m_plot->getY(), node->m_iPathTurns);
#ifdef LIGHT_VALIDATION
					if (bValidate)
					{
						ValidatePathNode(node);
					}
#endif
				}
				FAssert(descendantNode && descendantNode == root);

				m_generatedPath.Set(descendantNode);
				if (route) saveRoute(*route, pGroup);
				//GC.getGame().logOOSSpecial(64, descendantNode->m_plot->getX(), descendantNode->m_plot->getY(), descendantNode->m_iPathTurns);

				VALIDATE_TREE(root, m_pReplacedNonTerminalNode, m_pBestTerminalNode);
				bResult = true;
			}
			else bResult = false;
		}
	}
	if (workBudget)
	{
		workBudget->consume(m_nodesProcessed - iNodesProcessedBefore, m_nodesCosted - iNodesCostedBefore);
		if (workBudget->exhausted)
		{
			// A partial search cannot establish failure or finalize a path.
			reset();
			bResult = false;
		}
	}
	if (!bResult) AI_PERF_COUNT(PATH_FAILURES, 1);
	AI_PERF_COUNT(PATH_NODES_PROCESSED, m_nodesProcessed - iNodesProcessedBefore);
	AI_PERF_COUNT(PATH_NODES_COSTED, m_nodesCosted - iNodesCostedBefore);
	PROFILE_END_CONDITIONAL(bResult, PATH1);
	//GC.getGame().logOOSSpecial(65, (int)bResult);

	NAVAL_DIAG_NODE_RETURN((bResult));
}

bool CvPathGenerator::newgeneratePath(const CvPlot* pFrom, const CvPlot* pTo, CvSelectionGroup* pGroup, int iFlags, int iMaxTurns, int iOptimizationLimit)
{
	invalidateChangedRoutes();
	m_replayedPath.Set(NULL);
	// Never retain boolean safety across gameplay mutations.
	PlotDangerCacheScope dangerCache(pGroup ? pGroup->getOwner() : NO_PLAYER);
	PROFILE_FUNC();
	PROFILE_BEGIN_CONDITIONAL("CvPathGenerator::generatePath.Success","CvPathGenerator::generatePath.Failure",PATH2);

	// Only consider flags that affect the calculated path
	iFlags &= SIGNIFICANT_PATHING_FLAGS;
	m_bFoundRoute = false;
	m_iSeq++;

	bool bRequiresWar;
	if (!m_TerminusValidFunc(pGroup, pTo->getX(), pTo->getY(), iFlags, bRequiresWar))
	{
		m_generatedPath.Set(NULL);
		PROFILE_END_CONDITIONAL(false,PATH2);
		return false;
	}
	if (bRequiresWar)
	{
		iFlags |= MOVE_TERMINUS_DECLARES_WAR;
	}

	uint32_t iGroupMembershipChecksum;
	const bool bSameGroup = groupMatches(pGroup, iFlags, iGroupMembershipChecksum)
		&& movementMatches(pGroup, pFrom);

	if (!bSameGroup)
	{
		CvSelectionGroup::setGroupToCacheFor(pGroup);
		CvPlot::NextCachePathEpoch();
		if (!pGroup->AI_isControlled())
		{
			m_useAIPathingAlways = getBugOptionBOOL("MainInterface__UseAIPathing", false);
		}
	}

	// Fast path: reuse previous path if possible
	bool bExistingValid = false;
	if (bSameGroup
		&& m_generatedPath.lastPlot() == pTo
		&& m_generatedPath.containsNode(pFrom)
		&& m_pBestTerminalNode
		&& m_pBestTerminalNode->m_iPathTurns <= iMaxTurns)
	{
		m_generatedPath.trimBefore(pFrom);
		bExistingValid = true;
		for (CvPath::const_iterator itr = m_generatedPath.begin(); itr != m_generatedPath.end(); ++itr)
		{
			if (itr.plot() != pFrom && itr.plot() != pTo && !moveToValid(pGroup, itr.plot(), iFlags))
			{
				// Live passage disagrees with the cached route. Drop the
				// frontier, plot validity and edge costs before replanning.
				m_pFrom = NULL;
				m_pBestTerminalNode = NULL;
				m_pReplacedNonTerminalNode = NULL;
				CvPlot::NextCachePathEpoch();
				CvSelectionGroup::setGroupToCacheFor(NULL);
				CvSelectionGroup::setGroupToCacheFor(pGroup);
				bExistingValid = false;
				break;
			}
		}
	}
	if (bExistingValid)
	{
		PROFILE_END_CONDITIONAL(true, PATH2);
		return true;
	}

	// Clear queued references before pool reset/reuse, without comparing nodes.
	m_generatedPath.Set(NULL);
	resetPathQueue(m_priorityQueue);
	m_nextQueueOrder = 0;
	if (!bSameGroup || pFrom != m_pFrom)
	{
		m_nodeAllocationPool->reset();
		m_plotInfo->reset();
		m_iTurn = GC.getGame().getGameTurn();
		m_pReplacedNonTerminalNode = NULL;
		m_pBestTerminalNode = NULL;
	}

	CvPathGeneratorPlotInfo* plotInfo = m_plotInfo->getPlotInfo(pFrom);
	CvPathNode* root = plotInfo->pNode;
	if (!root)
	{
		root = allocatePathNode();
		root->m_plot = (CvPlot*)pFrom;
		plotInfo->pNode = root;
	}
	root->m_iCostFrom = m_HeuristicFunc(pGroup, pFrom->getX(), pFrom->getY(), pTo->getX(), pTo->getY(), root->m_iLowestPossibleCostFrom);
	root->m_iMovementRemaining = pGroup->movesLeft();
	root->m_iPathSeq = m_iSeq;
	root->m_bProcessedAsTerminus = (pFrom == pTo);

	m_pTerminalPlot = pTo;
	m_iFlags = iFlags;
	m_currentGroupMembershipChecksum = iGroupMembershipChecksum;
	m_pFrom = pFrom;

	// Priority queue setup
	enqueuePathNode(root, 0);

	const bool bTurnEndValidCheckNeeded = m_TurnEndValidCheckNeeded(pGroup, iFlags);
	int iIterations = 0;
	int iMaxIterations = -1;
	if (iOptimizationLimit == -1)
	{
		const int iStepDistance = stepDistance(pFrom->getX(), pFrom->getY(), pTo->getX(), pTo->getY());
		if (iStepDistance > 8)
		{
			iOptimizationLimit = std::max(0, MAX_DEFAULT_OPTIMIZATION_PERCENT - iStepDistance * OPTIMIZATION_PERCENT_LOSS_PER_DISTANCE);
		}
	}

	// Main A* loop
	while (!m_priorityQueue.empty())
	{
		priorityQueueEntry entry = m_priorityQueue.top();
		m_priorityQueue.pop();
		CvPathNode* node = entry.node;
		m_nodesProcessed++;
		iIterations++;

		if (iMaxIterations >= 0 && iIterations > iMaxIterations && m_pBestTerminalNode)
			break;
		if (iIterations > CEILING_ITERATIONS)
			break;

		const CvPlot* nodePlot = node->m_plot;
		const int iPathTurns = node->m_iPathTurns + (node->m_iMovementRemaining == 0 ? 1 : 0);

		// Prune superseded nodes
		if (m_plotInfo->getPlotInfo(nodePlot)->pNode != node)
			continue;
		if (node->m_iPathTurns > iMaxTurns)
			continue;
		if (m_pBestTerminalNode &&
			node->m_iCostTo + node->m_iLowestPossibleCostFrom + m_iTerminalNodeCost >= m_pBestTerminalNode->m_iCostTo)
			continue;

		// Expand neighbors
		CvPlot* const* plotNeighbors = GC.getMap().pathNeighbors(nodePlot);
		for (int iI = 0; iI < NUM_DIRECTION_TYPES; iI++)
		{
			CvPlot* pAdjacentPlot = plotNeighbors[iI];
			if (!pAdjacentPlot || pAdjacentPlot == pFrom) continue;

			CvPathGeneratorPlotInfo* pAdjacentPlotInfo = m_plotInfo->getPlotInfo(pAdjacentPlot);
			const bool isTerminus = (pAdjacentPlot == pTo);

			// Prune invalid nodes
			if (!isTerminus && pAdjacentPlotInfo->bKnownInvalidNode)
				continue;

			int iMovementRemaining = node->m_iMovementRemaining;
			bool bValid = false, bUseExistingNode = false;
			m_nodesCosted++;

			// Prune if already as cheap as this parent
			if (pAdjacentPlotInfo->pNode && pAdjacentPlotInfo->pNode->m_iCostTo <= node->m_iCostTo)
				continue;

			// Edge already processed
			if (pAdjacentPlotInfo->pNode &&
				(pAdjacentPlotInfo->pNode->m_iEdgesIncluded & (1 << iI)) != 0 &&
				!isDescendantOfReplacedNode(pAdjacentPlotInfo->pNode))
			{
				if (pAdjacentPlotInfo->pNode->m_parent != node)
					continue;
				bValid = true;
				bUseExistingNode = true;
			}
			else if ((pAdjacentPlotInfo->m_iEdgesValidated & (1 << iI)) != 0)
			{
				bValid = true;
			}
			else
			{
				bValid = m_ValidFunc(
					pGroup,
					nodePlot->getX(), nodePlot->getY(),
					pAdjacentPlot->getX(), pAdjacentPlot->getY(),
					iFlags,
					isTerminus,
					false,
					iPathTurns,
					pAdjacentPlotInfo->bKnownInvalidNode
				);
			}
			if (!bValid) continue;

			CvPathNode* newNode = nullptr;
			pAdjacentPlotInfo->m_iEdgesValidated |= (1 << iI);

			if (bUseExistingNode)
			{
				newNode = pAdjacentPlotInfo->pNode;
				if (m_pBestTerminalNode)
				{
					const int iMinFinalCost = newNode->m_iCostTo + (isTerminus ? 0 : m_iTerminalNodeCost);
					if (iMinFinalCost > m_pBestTerminalNode->m_iCostTo)
						continue;
				}
				newNode->m_iCostTo = newNode->m_iBestToEdgeCost + node->m_iCostTo;
			}
			else
			{
				int iNodeCost;
				const int iEdgeCost = m_CostFunc(
					this, pGroup,
					nodePlot->getX(), nodePlot->getY(),
					pAdjacentPlot->getX(), pAdjacentPlot->getY(),
					iFlags,
					iMovementRemaining,
					iPathTurns,
					iNodeCost,
					isTerminus
				);
				if (bTurnEndValidCheckNeeded && iMovementRemaining == 0 &&
					!m_ValidFunc(
						pGroup,
						nodePlot->getX(), nodePlot->getY(),
						pAdjacentPlot->getX(), pAdjacentPlot->getY(),
						iFlags,
						isTerminus,
						true,
						iPathTurns,
						pAdjacentPlotInfo->bKnownInvalidNode
					))
					continue;

				if (m_pBestTerminalNode)
				{
					const int iMinFinalCost = node->m_iCostTo + std::max(iEdgeCost, node->m_iLowestPossibleCostFrom) + (isTerminus ? 0 : m_iTerminalNodeCost);
					if (iMinFinalCost > m_pBestTerminalNode->m_iCostTo)
						continue;
				}

				if (!pAdjacentPlotInfo->pNode)
				{
					newNode = allocatePathNode();
					LinkNode(newNode, node);
				}
				else
				{
					newNode = pAdjacentPlotInfo->pNode;
					if (newNode->m_iCostTo > node->m_iCostTo + iEdgeCost)
					{
						// For now just trim the old tree rooted here and recalculate it
					}
					else if (!isBetterPath(newNode, node, iEdgeCost, iMovementRemaining))
					{
						continue;
					}
					RelinkNode(newNode, node);
					if (newNode->m_iMovementRemaining != iMovementRemaining || isDescendantOfReplacedNode(newNode))
					{
						DeleteChildTree(newNode, true);
						newNode->m_iPathSeq = -1;
					}
					else
					{
						AdjustChildTreeCosts(newNode, node->m_iCostTo + iEdgeCost - newNode->m_iCostTo, false);
					}
				}
				pAdjacentPlotInfo->pNode = newNode;
				newNode->m_iCostTo = node->m_iCostTo + iEdgeCost;
				newNode->m_iPathTurns = node->m_iPathTurns + (node->m_iMovementRemaining == 0 ? 1 : 0);
				newNode->m_iMovementRemaining = iMovementRemaining;
				newNode->m_plot = pAdjacentPlot;
				newNode->m_iBestToEdgeCost = iEdgeCost;
				if (isTerminus)
					m_iTerminalNodeCost = iNodeCost;
			}

			newNode->m_iEdgesIncluded |= (1 << iI);
			newNode->m_iCostFrom = m_HeuristicFunc(pGroup, pAdjacentPlot->getX(), pAdjacentPlot->getY(), pTo->getX(), pTo->getY(), newNode->m_iLowestPossibleCostFrom);

			if (isTerminus)
			{
				newNode->m_bProcessedAsTerminus = true;
				if (iOptimizationLimit != -1 && iMaxIterations == -1)
				{
					if (iOptimizationLimit == 0)
						iMaxIterations = iIterations;
					else
						iMaxIterations = std::max(iIterations + MIN_OPTIMIZATION_ITERATIONS, (100 + iOptimizationLimit) * iIterations / 100);
				}
				if (!m_pBestTerminalNode || isBetterPath(m_pBestTerminalNode, node, newNode->m_iCostTo - node->m_iCostTo, iMovementRemaining))
				{
					m_pBestTerminalNode = newNode;
				}
			}
			else
			{
				newNode->m_bProcessedAsTerminus = false;
				if (newNode->m_iPathSeq != m_iSeq)
				{
					newNode->m_iPathSeq = m_iSeq;
					enqueuePathNode(newNode, newNode->m_iCostTo);
				}
			}
		}
	}

	// Finalize path
	if (m_pBestTerminalNode && m_pBestTerminalNode->m_iPathTurns <= iMaxTurns)
	{
		CvPathNode* node;
		CvPathNode* descendantNode = NULL;
		for (node = m_pBestTerminalNode; node; node = node->m_parent)
		{
			if (descendantNode && descendantNode != node->m_firstChild)
			{
				UnlinkNode(descendantNode);
				LinkNode(descendantNode, node);
			}
			node->m_bIsKnownRoute = true;
			descendantNode = node;
		}
		m_generatedPath.Set(descendantNode);
		PROFILE_END_CONDITIONAL(true,PATH2);
		return true;
	}
	PROFILE_END_CONDITIONAL(false,PATH2);
	return false;
}


const CvPath& CvPathGenerator::getLastPath() const
{
	return m_replayedPath.lastPlot() ? m_replayedPath : m_generatedPath;
}

bool CvPathGenerator::generatePathForHypotheticalUnit(const CvPlot* pFrom, const CvPlot* pTo, PlayerTypes ePlayer, UnitTypes eUnit, int iFlags, int iMaxTurns, const std::vector<int>* tenderGuide)
{
	AI_PERF_SCOPE(HYPOTHETICAL_PATH);
	PROFILE_FUNC();
	if (eUnit == NO_UNIT)
	{
		FErrorMsg("Cannot generate path for NO_UNIT");
		return false;
	}

	CvUnit*	pTempUnit = GET_PLAYER(ePlayer).getTempUnit(eUnit, pFrom->getX(), pFrom->getY());

	pTempUnit->finishMoves();

	//	Force flush of pathing cache since although we are using the same (pseudo) group
	//	all the time its starting plot varies
	m_currentGroupMembershipChecksum = 0;

	//	FUTURE - might want to move the no-land-units-across-water flags up to the callers once they
	//	become aware of it.  For now it's here to prevent paths Python generates to build roads etc
	//	crossing water
	bool bResult = false;
	if (!tenderGuide)
		bResult = generatePath(pFrom, pTo, pTempUnit->getGroup(), iFlags | MOVE_NO_LAND_UNITS_ACROSS_WATER, iMaxTurns);
	else if (!tenderGuide->empty() && UnitTravelConnectivity::landUnitCanReach(pTempUnit,pTo)
		&& ContractTravel::mayArrive(pTempUnit,pTo,iMaxTurns))
	{
		// Tendering needs one legal route, not a globally optimal one. The
		// corridor admits land tunnels and never falls back to a wider search.
		const TenderPathTerrain terrain(m_map,pTempUnit->getDomainType()==DOMAIN_LAND);
		m_roadCorridor.setGuide(terrain,*tenderGuide);
		CvSelectionGroup::setGroupToCacheFor(NULL);
		reset();
		m_limitRoadCorridor = true;
		bResult = generatePathInternal(pFrom,pTo,pTempUnit->getGroup(),iFlags,iMaxTurns,0,1024);
		m_limitRoadCorridor = false;
		reset();
		CvSelectionGroup::setGroupToCacheFor(NULL);
	}

	GET_PLAYER(ePlayer).releaseTempUnit();

	return bResult;
}
//#endif

typedef struct
{
	int		iStartX;
	int		iStartY;
	int		iEndX;
	int		iEndY;
	int		iPathLen;
	int		iEndCost;
	bool	bResult;
} attemptedPathRecord;

void CvPathGenerator::SelfTest()
{
	PROFILE_FUNC();

	CvMap&		map = GC.getMap();
	int			iMapSize = map.numPlots();
	CvRandom	rand;
	int			iPathsSuccessful = 0;
#define NUM_PATHS		10000
#define	MAX_DISTANCE	30
#define	NUM_PATHS_PER_START_POINT	50
	char buffer[100];
	attemptedPathRecord	attemptTrace[NUM_PATHS_PER_START_POINT];

	rand.init(0);

	int iPathsRemaining = NUM_PATHS;
	// Pick an arbitrary unit with more than 1 movement point
	const UnitTypes eLandUnit = GC.getUNIT_WORKER();
	FAssert(eLandUnit != NO_UNIT);

	while (iPathsRemaining > 0)
	{
		CvPlot*	pStartPlot = map.plotByIndex(rand.getInt()%iMapSize);
		// For now just land paths considered
		if (!pStartPlot->isWater())
		{
			CvUnit*	pTempUnit = GET_PLAYER((PlayerTypes)0).getTempUnit(eLandUnit, pStartPlot->getX(), pStartPlot->getY());

			pTempUnit->finishMoves();

			// Force flush of pathing cache since although we are using the
			//	same (pseudo) group all the time its starting plot varies
			reset();

			for (int iI = 0; iI < NUM_PATHS_PER_START_POINT; iI++)
			{
				CvPlot*	pEndPlot = map.plot((pStartPlot->getX() + rand.getInt()%(MAX_DISTANCE*2) + map.getGridWidth() - MAX_DISTANCE)%map.getGridWidth(),(std::max(0,(int)(pStartPlot->getY() - MAX_DISTANCE + rand.getInt()%(MAX_DISTANCE*2))))%map.getGridHeight());

				attemptTrace[iI].iStartX = pStartPlot->getX();
				attemptTrace[iI].iStartY = pStartPlot->getY();
				attemptTrace[iI].iEndX = pEndPlot->getX();
				attemptTrace[iI].iEndY = pEndPlot->getY();

				// For now just land paths considered
				if (!pEndPlot->isWater())
				{
					iPathsRemaining--;
#ifdef _DEBUG
					sprintf(buffer, "Attempt to path from (%d,%d) to (%d,%d)\r\n", pStartPlot->getX(), pStartPlot->getY(), pEndPlot->getX(), pEndPlot->getY());
					OutputDebugString(buffer);

					if (113 == attemptTrace[iI].iStartX && 21 == attemptTrace[iI].iStartY && 133 == attemptTrace[iI].iEndX && 9 == attemptTrace[iI].iEndY)
					{
						g_tracePathing = true;
					}
#endif
					attemptTrace[iI].bResult = generatePath(pStartPlot, pEndPlot, pTempUnit->getGroup(), 0, MAX_INT);
#ifdef _DEBUG
					g_tracePathing = false;
#endif

					if (attemptTrace[iI].bResult)
					{
#ifdef _DEBUG
						OutputDebugString("    successful\r\n");
#endif
						iPathsSuccessful++;

						const CvPath& path = getLastPath();

						attemptTrace[iI].iPathLen = path.length();
						attemptTrace[iI].iEndCost = path.cost();
					}
#ifdef _DEBUG
					else OutputDebugString("    failed\r\n");
#endif
				}
			}
			GET_PLAYER((PlayerTypes)0).releaseTempUnit();
		}
	}

	sprintf(buffer,"%d paths out of %d successful\r\n", iPathsSuccessful, NUM_PATHS);
	OutputDebugString(buffer);

	PROFILE_SET_COUNT(CvPathGeneratorNodesProcessed, m_nodesProcessed);
	PROFILE_SET_COUNT(CvPathGeneratorNodesCosted, m_nodesCosted);
}
