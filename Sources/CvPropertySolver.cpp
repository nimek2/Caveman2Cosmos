//  $Header:
//------------------------------------------------------------------------------------------------
//
//  FILE:    CvPropertySolver.cpp
//
//  PURPOSE: Singleton class for solving the system of property manipulators
//
//------------------------------------------------------------------------------------------------

#include "CvGameCoreDLL.h"
#include "WorldTurnRpc.h"
#include "CvPropertyManipulators.h"
#include "FProfiler.h"
#include "CvGameAI.h"
#include "CvGlobals.h"
#include "CvInfos.h"
#include "SmartUnitProcessing.h"
#include "SmartPlots.h"
#include "AdaptiveCityManagement.h"

PropertySourceContext::PropertySourceContext(CvPropertySource* pSource, const CvGameObject* pObject) : m_pSource(pSource), m_pObject(pObject), m_iData1(0), m_iData2(0)
{
	m_iCurrentAmount = pObject->getPropertiesConst()->getValueByProperty(pSource->getProperty());
}

CvPropertySource* PropertySourceContext::getSource() const
{
	return m_pSource;
}

const CvGameObject* PropertySourceContext::getObject() const
{
	return m_pObject;
}

int PropertySourceContext::getData1() const
{
	return m_iData1;
}

int PropertySourceContext::getData2() const
{
	return m_iData2;
}

void PropertySourceContext::setData1(int iData)
{
	m_iData1 = iData;
}

void PropertySourceContext::setData2(int iData)
{
	m_iData2 = iData;
}

void PropertySourceContext::doPredict(CvPropertySolver* pSolver)
{
	const int iChange = m_pSource->getSourcePredict(m_pObject, m_iCurrentAmount, this);
	pSolver->addChange(m_pObject, m_pSource->getProperty(), iChange);
}

void PropertySourceContext::doCorrect(CvPropertySolver* pSolver)
{
	const PropertyTypes eProperty = m_pSource->getProperty();
	const int iPredicted = pSolver->getPredictValue(m_pObject, eProperty);
	const int iChange = m_pSource->getSourceCorrect(m_pObject, m_iCurrentAmount, iPredicted, this);
	pSolver->addChange(m_pObject, eProperty, iChange);
}


PropertyInteractionContext::PropertyInteractionContext(CvPropertyInteraction* pInteraction, const CvGameObject* pObject) : m_pInteraction(pInteraction), m_pObject(pObject)
{
	m_iCurrentAmountSource = pObject->getPropertiesConst()->getValueByProperty(pInteraction->getSourceProperty());
	m_iCurrentAmountTarget = pObject->getPropertiesConst()->getValueByProperty(pInteraction->getTargetProperty());
}

CvPropertyInteraction* PropertyInteractionContext::getInteraction() const
{
	return m_pInteraction;
}

const CvGameObject* PropertyInteractionContext::getObject() const
{
	return m_pObject;
}

void PropertyInteractionContext::doPredict(CvPropertySolver* pSolver)
{
	const std::pair<int,int> iChange = m_pInteraction->getPredict(m_iCurrentAmountSource, m_iCurrentAmountTarget);
	pSolver->addChange(m_pObject, m_pInteraction->getSourceProperty(), iChange.first);
	pSolver->addChange(m_pObject, m_pInteraction->getTargetProperty(), iChange.second);
}

void PropertyInteractionContext::doCorrect(CvPropertySolver* pSolver)
{
	const PropertyTypes ePropertySource = m_pInteraction->getSourceProperty();
	const PropertyTypes ePropertyTarget = m_pInteraction->getTargetProperty();
	const int iPredictedAmountSource = pSolver->getPredictValue(m_pObject, ePropertySource);
	const int iPredictedAmountTarget = pSolver->getPredictValue(m_pObject, ePropertyTarget);
	const std::pair<int,int> iChange = m_pInteraction->getCorrect(m_iCurrentAmountSource, m_iCurrentAmountTarget, iPredictedAmountSource, iPredictedAmountTarget);
	pSolver->addChange(m_pObject, ePropertySource, iChange.first);
	pSolver->addChange(m_pObject, ePropertyTarget, iChange.second);
}


void PropertyPropagatorContext::initialize(CvPropertyPropagator* pPropagator, const CvGameObject* pObject,
	const std::vector<const CvGameObject*>* neighbors)
{
	PROFILE_EXTRA_FUNC();
	m_pPropagator = pPropagator;
	m_pObject = pObject;
	if (neighbors) m_apTargetObjects.reserve(neighbors->size() + 1);
	pPropagator->getTargetObjects(pObject, m_apTargetObjects, neighbors);
	const PropertyTypes eProperty = pPropagator->getProperty();
	m_aiCurrentAmount.reserve(m_apTargetObjects.size());

	// For nonnegative diffusion both correction passes can only reduce a
	// positive gradient. A zero transfer stays zero even with incoming flow.
	const int percent = neighbors && pPropagator->getType() == PROPERTYPROPAGATOR_DIFFUSE
		? static_cast<CvPropertyPropagatorDiffuse*>(pPropagator)->getPercent() : -1;
	for (size_t i = 0; i < m_apTargetObjects.size(); ++i)
	{
		const CvGameObject* object = m_apTargetObjects[i];
		const int amount = object->getPropertiesConst()->getValueByProperty(eProperty);
		if (i && percent >= 0 && (int64_t(m_aiCurrentAmount[0]) - amount) * percent < 100) continue;
		m_apTargetObjects[m_aiCurrentAmount.size()] = object;
		m_aiCurrentAmount.push_back(amount);
	}
	m_apTargetObjects.resize(m_aiCurrentAmount.size());
}

CvPropertyPropagator* PropertyPropagatorContext::getPropagator() const
{
	return m_pPropagator;
}

const CvGameObject* PropertyPropagatorContext::getObject() const
{
	return m_pObject;
}

std::vector<const CvGameObject*>* PropertyPropagatorContext::getTargetObjects()
{
	return &m_apTargetObjects;
}

void PropertyPropagatorContext::doPredict(CvPropertySolver* pSolver)
{
	PROFILE_EXTRA_FUNC();
	std::vector<int>& aiPredict = pSolver->getCache1();
	aiPredict.resize(m_aiCurrentAmount.size());
	m_pPropagator->getPredict(m_aiCurrentAmount, aiPredict);

	const PropertyTypes eProperty = m_pPropagator->getProperty();
	for(int i=0; i<(int)aiPredict.size(); i++)
	{
		pSolver->addChange(m_apTargetObjects[i], eProperty, aiPredict[i]);
	}
}

void PropertyPropagatorContext::doCorrect(CvPropertySolver* pSolver)
{
	PROFILE_EXTRA_FUNC();
	const PropertyTypes eProperty = m_pPropagator->getProperty();
	std::vector<int>& aiPredict = pSolver->getCache1();
	// Scratch belongs to this context only: the previous prediction/correction
	// must not remain at the front and be mistaken for these target values.
	aiPredict.resize(m_apTargetObjects.size());
	for(int i=0; i<(int)m_apTargetObjects.size(); i++)
	{
		aiPredict[i] = pSolver->getPredictValue(m_apTargetObjects[i], eProperty);
	}
	std::vector<int>& aiCorrect = pSolver->getCache2();
	aiCorrect.assign(m_aiCurrentAmount.size(), 0);
	m_pPropagator->getCorrect(m_aiCurrentAmount, aiPredict, aiCorrect);
	for(int i=0; i<(int)aiCorrect.size(); i++)
	{
		pSolver->addChange(m_apTargetObjects[i], eProperty, aiCorrect[i]);
	}
}


void PropertySolverMap::addChange(const CvGameObject* pObject, PropertyTypes eProperty, int iChange)
{
	if (!SmartPlots::enabled)
	{
		m_mapPropertyChanges[pObject].changeValueByProperty(eProperty, iChange);
		return;
	}
	if (!iChange) return;
	Recent& hit = changes[bucket(pObject)];
	if (hit.object != pObject)
	{
		hit.object = pObject;
		hit.value = &m_mapPropertyChanges[pObject];
	}
	hit.value->changeValueByProperty(eProperty, iChange);
}

int PropertySolverMap::getPredictValue(const CvGameObject* pObject, PropertyTypes eProperty)
{
	// A zero-only prediction needs the original value, not an empty map entry.
	Recent& hit = predictions[bucket(pObject)];
	if (hit.object != pObject || !SmartPlots::enabled)
	{
		PropertySolverMapType::iterator it = m_mapProperties.find(pObject);
		hit.object = pObject;
		hit.value = it == m_mapProperties.end() ? NULL : &it->second;
	}
	return (hit.value ? hit.value : pObject->getPropertiesConst())->getValueByProperty(eProperty);
}

void PropertySolverMap::computePredictValues()
{
	PROFILE_EXTRA_FUNC();
	std::fill(changes, changes + CACHE_SIZE, Recent());
	if (SmartPlots::enabled && m_mapProperties.empty())
	{
		// These detached values are read only by property ID. Reuse the
		// prediction nodes and keep corrected deltas in a separate map.
		m_mapProperties.swap(m_mapPropertyChanges);
		for (PropertySolverMapType::iterator it = m_mapProperties.begin(); it != m_mapProperties.end(); ++it)
			it->second.addProperties(it->first->getPropertiesConst());
		return;
	}
	for (PropertySolverMapType::iterator it = m_mapPropertyChanges.begin(); it != m_mapPropertyChanges.end(); ++it)
	{
		const CvGameObject* pObject = it->first;
		PropertySolverMapType::iterator it2 = m_mapProperties.find(pObject);
		if (it2 == m_mapProperties.end())
		{
			const CvProperties* pObjProp = pObject->getProperties();
			it2 = m_mapProperties.insert(std::make_pair(pObject, CvProperties())).first;
			it2->second.addProperties(pObjProp);
		}
		it2->second.addProperties(&(it->second));
	}
	m_mapPropertyChanges.clear();
}


void PropertySolverMap::applyChanges()
{
	PROFILE_EXTRA_FUNC();
	for(PropertySolverMapType::iterator it = m_mapPropertyChanges.begin(); it != m_mapPropertyChanges.end(); ++it)
	{
		CvProperties* pProp = it->first->getProperties();
		pProp->addProperties(&(it->second));
	}
	m_mapPropertyChanges.clear();

	std::fill(changes, changes + CACHE_SIZE, Recent());
	std::fill(predictions, predictions + CACHE_SIZE, Recent());
	// Changes are applied, clear the intermediate values
	m_mapProperties.clear();
}



void CvPropertySolver::instantiateSource(const CvGameObject* pObject, CvPropertySource* pSource)
{
	if (pSource->isActive(pObject))
	{
		m_aSourceContexts.push_back(PropertySourceContext(pSource, pObject));
	}
}

void callInstantiateSource(const CvGameObject* pObject, CvPropertySource* pSource, CvPropertySolver* pSolver)
{
	pSolver->instantiateSource(pObject, pSource);
}

void CvPropertySolver::instantiateInteraction(const CvGameObject* pObject, CvPropertyInteraction* pInteraction)
{
	if (pInteraction->isActive(pObject))
	{
		m_aInteractionContexts.push_back(PropertyInteractionContext(pInteraction, pObject));
	}
}

void callInstantiateInteraction(const CvGameObject* pObject, CvPropertyInteraction* pInteraction, CvPropertySolver* pSolver)
{
	pSolver->instantiateInteraction(pObject, pInteraction);
}

void CvPropertySolver::instantiatePropagator(const CvGameObject* pObject, CvPropertyPropagator* pPropagator)
{
	if (pPropagator->isActive(pObject))
	{
		// Populate the final slot directly to avoid copying both vectors.
		m_aPropagatorContexts.push_back(PropertyPropagatorContext());
		PropertyPropagatorContext& context = m_aPropagatorContexts.back();
		if (SmartPlots::enabled && pPropagator->getRelation() == NO_RELATION
			&& pPropagator->getTargetObjectType() == GAMEOBJECT_PLOT
			&& pPropagator->getTargetRelation() == RELATION_NEAR && pPropagator->getTargetRelationData() == 1)
		{
			// All direct manipulators for this object are contiguous. Never
			// reuse this scratch for a related object, even on the same plot.
			if (m_neighbors.empty()) pObject->enumerateRelated(m_neighbors, GAMEOBJECT_PLOT, RELATION_NEAR, 1);
			context.initialize(pPropagator, pObject, &m_neighbors);
			if (context.getTargetObjects()->size() <= 1 && pPropagator->getType() == PROPERTYPROPAGATOR_DIFFUSE)
				m_aPropagatorContexts.pop_back();
		}
		else context.initialize(pPropagator, pObject);
	}
}

void callInstantiatePropagator(const CvGameObject* pObject, CvPropertyPropagator* pPropagator, CvPropertySolver* pSolver)
{
	pSolver->instantiatePropagator(pObject, pPropagator);
}

void CvPropertySolver::instantiateManipulators(const CvGameObject* pObject, const CvPropertyManipulators* pMani)
{
	PROFILE_EXTRA_FUNC();
	// Sources
	foreach_(CvPropertySource* pSource, pMani->getSources())
	{
		const RelationTypes eRelation = pSource->getRelation();
		if (eRelation == NO_RELATION)
		{
			instantiateSource(pObject, pSource);
		}
		else
		{
			pObject->foreachRelated(pSource->getObjectType(), eRelation, bind(callInstantiateSource, _1, pSource, this), pSource->getRelationData());
		}
	}
	// Interactions
	foreach_(CvPropertyInteraction* pInteraction, pMani->getInteractions())
	{
		const RelationTypes eRelation = pInteraction->getRelation();
		if (eRelation == NO_RELATION)
		{
			instantiateInteraction(pObject, pInteraction);
		}
		else
		{
			pObject->foreachRelated(pInteraction->getObjectType(), eRelation, bind(callInstantiateInteraction, _1, pInteraction, this), pInteraction->getRelationData());
		}
	}
	// Propagators
	foreach_(CvPropertyPropagator* pPropagator, pMani->getPropagators())
	{
		const RelationTypes eRelation = pPropagator->getRelation();
		if (eRelation == NO_RELATION)
		{
			instantiatePropagator(pObject, pPropagator);
		}
		else
		{
			pObject->foreachRelated(pPropagator->getObjectType(), eRelation, bind(callInstantiatePropagator, _1, pPropagator, this), pPropagator->getRelationData());
		}
	}
}

void CvPropertySolver::instantiateGlobalManipulators(const CvGameObject *pObject)
{
	PROFILE_EXTRA_FUNC();
	m_neighbors.clear();
	foreach_(const CvPropertyManipulators* pMani, m_applicable)
	{
		instantiateManipulators(pObject, pMani);
	}
}

// helper functions
void callInstantiateManipulators(const CvGameObject* pObject, const CvPropertyManipulators* pMani, CvPropertySolver* pSolver)
{
	pSolver->instantiateManipulators(pObject, pMani);
}

void callInstantiateGlobalManipulators(const CvGameObject* pObject, CvPropertySolver* pSolver)
{
	PROFILE_EXTRA_FUNC();
	pSolver->instantiateGlobalManipulators(pObject);
	pObject->foreachManipulator(bind(callInstantiateManipulators, pObject, _1, pSolver));
}

// A relation selects another object, so its type must never filter the source.
template<class T>
static bool applies(const std::vector<T*>& rules, GameObjectTypes type)
{
	foreach_(const T* rule, rules)
		if (rule->getRelation() != NO_RELATION || rule->getObjectType() == NO_GAMEOBJECT
			|| rule->getObjectType() == type) return true;

	return false;
}

void CvPropertySolver::gatherActiveManipulators()
{
	PROFILE_EXTRA_FUNC();
	for (int i=0; i<NUM_GAMEOBJECTS; i++)
	{
		const GameObjectTypes type = (GameObjectTypes)i;
		const bool filter = (type == GAMEOBJECT_UNIT && SmartUnits::enabled)
			|| (type == GAMEOBJECT_PLOT && SmartPlots::enabled)
			|| (type == GAMEOBJECT_CITY && AdaptiveCities::option.enabled);
		m_applicable.clear();
		foreach_(const CvPropertyManipulators* group, m_apGlobalManipulators)
		{
			if (!filter || applies(group->getSources(), type) || applies(group->getInteractions(), type)
				|| applies(group->getPropagators(), type)) m_applicable.push_back(group);
		}
		GC.getGame().getGameObject()->foreach(type, bind(callInstantiateGlobalManipulators, _1, this));
	}
	m_neighbors.clear();
	m_applicable.clear();
}

void CvPropertySolver::predictSources()
{
	PROFILE_EXTRA_FUNC();
	foreach_(PropertySourceContext& context, m_aSourceContexts)
	{
		context.doPredict(this);
	}
}

void CvPropertySolver::correctSources()
{
	PROFILE_EXTRA_FUNC();
	foreach_(PropertySourceContext& context, m_aSourceContexts)
	{
		context.doCorrect(this);
	}
}

void CvPropertySolver::predictInteractions()
{
	PROFILE_EXTRA_FUNC();
	foreach_(PropertyInteractionContext& context, m_aInteractionContexts)
	{
		context.doPredict(this);
	}
}

void CvPropertySolver::correctInteractions()
{
	PROFILE_EXTRA_FUNC();
	foreach_(PropertyInteractionContext& context, m_aInteractionContexts)
	{
		context.doCorrect(this);
	}
}

void CvPropertySolver::predictPropagators()
{
	PROFILE_EXTRA_FUNC();
	foreach_(PropertyPropagatorContext& context, m_aPropagatorContexts)
	{
		context.doPredict(this);
	}
}

void CvPropertySolver::correctPropagators()
{
	PROFILE_EXTRA_FUNC();
	foreach_(PropertyPropagatorContext& context, m_aPropagatorContexts)
	{
		context.doCorrect(this);
	}
}


void callResetPropertyChange(const CvGameObject* pObject)
{
	pObject->getProperties()->clearChange();
}

std::vector<int>& CvPropertySolver::getCache1()
{
	return m_aiCache1;
}

std::vector<int>& CvPropertySolver::getCache2()
{
	return m_aiCache2;
}

int CvPropertySolver::getPredictValue(const CvGameObject *pObject, PropertyTypes eProperty)
{
	return m_mapProperties.getPredictValue(pObject, eProperty);
}

void CvPropertySolver::addChange(const CvGameObject* pObject, PropertyTypes eProperty, int iChange)
{
	m_mapProperties.addChange(pObject, eProperty, iChange);
}

void CvPropertySolver::resetPropertyChanges()
{
	PROFILE_EXTRA_FUNC();
	for (int i=0; i<NUM_GAMEOBJECTS; i++)
	{
		GC.getGame().getGameObject()->foreach((GameObjectTypes)i, callResetPropertyChange);
	}
}

void CvPropertySolver::gatherGlobalManipulators()
{
	PROFILE_EXTRA_FUNC();
	// Global manipulators first
	for (int i=0; i<GC.getNumPropertyInfos(); i++)
	{
		m_apGlobalManipulators.push_back(GC.getPropertyInfo((PropertyTypes)i).getPropertyManipulators());
	}
}

void CvPropertySolver::gatherAndSolve()
{
	WorldTurn::checkpoint();
	gatherActiveManipulators();

	// Propagators first
	WorldTurn::checkpoint();
	predictPropagators();
	m_mapProperties.computePredictValues();
	WorldTurn::checkpoint();
	correctPropagators();
	m_mapProperties.applyChanges();
	m_aPropagatorContexts.clear();

	// Interactions next
	WorldTurn::checkpoint();
	predictInteractions();
	m_mapProperties.computePredictValues();
	WorldTurn::checkpoint();
	correctInteractions();
	m_mapProperties.applyChanges();
	m_aInteractionContexts.clear();

	// Sources last
	WorldTurn::checkpoint();
	predictSources();
	m_mapProperties.computePredictValues();
	WorldTurn::checkpoint();
	correctSources();
	m_mapProperties.applyChanges();
	m_aSourceContexts.clear();
}


void CvPropertySolver::doTurn()
{
	PROFILE_FUNC();

	resetPropertyChanges();

	gatherGlobalManipulators();

	gatherAndSolve();

	m_apGlobalManipulators.clear();
}

