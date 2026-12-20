// A group can have several outstanding needs at the same meeting point.
static bool sameSpecialty(const CvUnitSelectionCriteria& a, const CvUnitSelectionCriteria& b)
{
    return a.m_eProperty==b.m_eProperty && a.m_eHealUnitCombat==b.m_eHealUnitCombat
        && a.m_eVisibility==b.m_eVisibility && a.m_bIsCommander==b.m_bIsCommander
        && a.m_bIsCommodore==b.m_bIsCommodore && a.m_bIsHealer==b.m_bIsHealer
        && a.m_bPropertyBeneficial==b.m_bPropertyBeneficial && a.m_eUnitAI==b.m_eUnitAI
        && a.m_bNoNegativeProperties==b.m_bNoNegativeProperties
        && a.m_bIgnoreNotUnitAIs==b.m_bIgnoreNotUnitAIs && a.m_bIgnoreGrowth==b.m_bIgnoreGrowth
        && a.m_eIgnoreAdvisor==b.m_eIgnoreAdvisor;
}

static bool sameRequest(const workRequest& wr, int id, UnitAITypes role, int flags, const CvUnitSelectionCriteria& spec)
{
    return wr.iUnitId==id && wr.eAIType==role && wr.eUnitFlags==flags && sameSpecialty(wr.criteria,spec);
}
