"""Compare the production specialist tech totals with the original full scan."""

import subprocess

from NativeRegression import ROOT, compile_and_run, function


path = 'Sources/CvCity.cpp'
baseline = subprocess.check_output(['git', 'show', '7bd5147a8:' + path], cwd=ROOT).decode('latin1')
current = (ROOT / path).read_text(encoding='latin1')
info = (ROOT / 'Sources/CvInfos.cpp').read_text(encoding='latin1')
value_map = (ROOT / 'Sources/IDValueMap.h').read_text(encoding='latin1')
updates = ('updateExtraTechSpecialistHappiness', 'updateExtraTechSpecialistHealth',
           'updateSpecialistHappinessHealthFromTech')

fixture = r'''
#include <cassert>
#include <cstdio>
#include <utility>
#include <vector>
#include <boost155/foreach.hpp>

#define foreach_ BOOST_155_FOREACH
#define PROFILE_EXTRA_FUNC()
#define FASSERT_BOUNDS(low, high, value) assert((value) >= (low) && (value) < (high))

enum { TECH_COUNT = 943, SPECIALIST_COUNT = 20 };
typedef int TechTypes;
typedef int SpecialistTypes;
typedef std::pair<TechTypes, int> TechModifier;

template<class ID_, class Value_, int defaultValue = 0>
struct IDValueMap
{
    typedef std::pair<ID_, Value_> value_type;
    typedef typename std::vector<value_type>::const_iterator const_iterator;
    std::vector<value_type> m_map;

    const_iterator begin() const { return m_map.begin(); }
    const_iterator end() const { return m_map.end(); }
    bool empty() const { return m_map.empty(); }
    void add(ID_ id, Value_ value) { m_map.push_back(value_type(id, value)); }
    ACTUAL_GET_VALUE
};

typedef IDValueMap<TechTypes, int> TechModifiers;

struct CvSpecialistInfo
{
    TechModifiers m_aTechHappinessTypes, m_aTechHealthTypes;

    int getTechHappiness(TechTypes tech) const;
    int getTechHealth(TechTypes tech) const;
    const TechModifiers& getTechHappinessTypes() const { return m_aTechHappinessTypes; }
    const TechModifiers& getTechHealthTypes() const { return m_aTechHealthTypes; }
};

struct CvGame
{
    int activeTeam;
    int getActiveTeam() const { return activeTeam; }
};

struct Globals
{
    CvSpecialistInfo specialists[SPECIALIST_COUNT];
    CvGame game;
    int techCount;

    int getNumTechInfos() const { return techCount; }
    int getNumSpecialistInfos() const { return SPECIALIST_COUNT; }
    const CvSpecialistInfo& getSpecialistInfo(SpecialistTypes specialist) const
    {
        FASSERT_BOUNDS(0, SPECIALIST_COUNT, specialist);
        return specialists[specialist];
    }
    const CvGame& getGame() const { return game; }
} GC;

struct CvTeam
{
    bool knownTechs[TECH_COUNT];
    mutable int probes;

    bool isHasTech(TechTypes tech) const
    {
        FASSERT_BOUNDS(0, GC.getNumTechInfos(), tech);
        ++probes;
        return knownTechs[tech];
    }
} teams[2];

#define GET_TEAM(team) teams[team]

struct CvCity
{
    int assigned[SPECIALIST_COUNT], free[SPECIALIST_COUNT];
    int m_iExtraTechSpecialistHappiness, m_iExtraTechSpecialistHealth;
    int team;
    bool workDirty, infoDirty;

    int getTeam() const { return team; }
    int getSpecialistCount(SpecialistTypes specialist) const { return assigned[specialist]; }
    int getFreeSpecialistCount(SpecialistTypes specialist) const { return free[specialist]; }
    void AI_setAssignWorkDirty(bool dirty) { workDirty = dirty; }
    void setInfoDirty(bool dirty) { infoDirty = dirty; }

    int specialistCount(SpecialistTypes specialist) const;
    void updateExtraTechSpecialistHappiness();
    void updateExtraTechSpecialistHealth();
    void updateSpecialistHappinessHealthFromTech();
    void updateExtraTechSpecialistHappinessBefore();
    void updateExtraTechSpecialistHealthBefore();
    void updateSpecialistHappinessHealthFromTechBefore();
};

ACTUAL_METHODS

int beforeProbes = 0, afterProbes = 0, cases = 0;

void verify(CvCity& city, bool initialInfoDirty = false)
{
    CvTeam& team = teams[city.team];
    city.m_iExtraTechSpecialistHappiness = 12345;
    city.m_iExtraTechSpecialistHealth = -12345;
    city.workDirty = false;
    city.infoDirty = initialInfoDirty;
    team.probes = 0;
    city.updateSpecialistHappinessHealthFromTechBefore();
    const int happiness = city.m_iExtraTechSpecialistHappiness;
    const int health = city.m_iExtraTechSpecialistHealth;
    beforeProbes += team.probes;
    assert(city.workDirty);
    assert(city.infoDirty == (initialInfoDirty || city.team == GC.game.activeTeam));

    city.m_iExtraTechSpecialistHappiness = 12345;
    city.m_iExtraTechSpecialistHealth = -12345;
    city.workDirty = false;
    city.infoDirty = initialInfoDirty;
    team.probes = 0;
    city.updateSpecialistHappinessHealthFromTech();
    afterProbes += team.probes;
    assert(city.m_iExtraTechSpecialistHappiness == happiness);
    assert(city.m_iExtraTechSpecialistHealth == health);
    assert(city.workDirty);
    assert(city.infoDirty == (initialInfoDirty || city.team == GC.game.activeTeam));
    ++cases;
}

unsigned seed = 614771u;
int next(int range)
{
    seed = seed * 1664525u + 1013904223u;
    return (seed >> 8) % range;
}

void fillMap(TechModifiers& modifiers)
{
    modifiers.m_map.clear();
    const int entries = next(3) == 0 ? 1 + next(14) : 0;
    for (int i = 0; i < entries; ++i)
    {
        const int tech = i && next(3) == 0 ? modifiers.m_map[next(i)].first : next(TECH_COUNT + 2) - 1;
        modifiers.add(tech, next(31) - 15);
    }
}

int main()
{
    GC.techCount = TECH_COUNT;
    CvCity edge = CvCity();
    CvSpecialistInfo& specialist = GC.specialists[0];
    const int last = TECH_COUNT - 1;
    specialist.m_aTechHappinessTypes.add(last, -3);
    specialist.m_aTechHappinessTypes.add(0, 0);
    specialist.m_aTechHappinessTypes.add(0, 99);
    specialist.m_aTechHappinessTypes.add(last, 99);
    specialist.m_aTechHappinessTypes.add(-1, 99);
    specialist.m_aTechHappinessTypes.add(TECH_COUNT, 99);
    specialist.m_aTechHealthTypes.add(0, 4);
    specialist.m_aTechHealthTypes.add(4, 5);
    specialist.m_aTechHealthTypes.add(0, -99);
    specialist.m_aTechHealthTypes.add(TECH_COUNT, 99);
    teams[0].knownTechs[0] = true;
    teams[0].knownTechs[last] = true;

    verify(edge);
    assert(teams[0].probes == 0);
    edge.assigned[0] = 1;
    edge.free[0] = 2;
    verify(edge);
    assert(edge.m_iExtraTechSpecialistHappiness == -9);
    assert(edge.m_iExtraTechSpecialistHealth == 12);
    teams[0].knownTechs[last] = false;
    teams[0].knownTechs[4] = true;
    verify(edge);
    assert(edge.m_iExtraTechSpecialistHappiness == 0);
    assert(edge.m_iExtraTechSpecialistHealth == 27);
    edge.team = 1;
    verify(edge, true);
    assert(edge.m_iExtraTechSpecialistHappiness == 0);
    assert(edge.m_iExtraTechSpecialistHealth == 0);

    GC.techCount = 0;
    verify(edge);
    assert(teams[1].probes == 0);
    GC.techCount = TECH_COUNT;

    // Cover a dense custom map as well as the common sparse and empty maps.
    specialist.m_aTechHappinessTypes.m_map.clear();
    for (int tech = last; tech >= 0; --tech)
    {
        specialist.m_aTechHappinessTypes.add(tech, tech % 11 - 5);
        teams[1].knownTechs[tech] = tech % 2 == 0;
    }
    verify(edge);

    for (int i = 0; i < 1000; ++i)
    {
        CvCity city = CvCity();
        city.team = next(2);
        GC.game.activeTeam = next(2);
        for (int tech = 0; tech < TECH_COUNT; ++tech)
            teams[city.team].knownTechs[tech] = next(3) != 0;
        for (int s = 0; s < SPECIALIST_COUNT; ++s)
        {
            city.assigned[s] = next(2) == 0 ? 0 : next(12);
            city.free[s] = next(3) != 0 ? 0 : next(6);
            fillMap(GC.specialists[s].m_aTechHappinessTypes);
            fillMap(GC.specialists[s].m_aTechHealthTypes);
        }
        verify(city, next(2) == 0);
    }

    assert(afterProbes < beforeProbes);
    printf("%d specialist tech totals matched. Team technology checks %d -> %d.\n",
        cases * 2, beforeProbes, afterProbes);
    return 0;
}
'''

old_methods = []
for name in updates:
    body = function(baseline, 'void CvCity::' + name + '(')
    for rename in updates:
        body = body.replace(rename + '(', rename + 'Before(')
    old_methods.append(body)

actual_methods = '\n\n'.join((
    function(info, 'int CvSpecialistInfo::getTechHappiness('),
    function(info, 'int CvSpecialistInfo::getTechHealth('),
    function(current, 'int CvCity::specialistCount('),
    function(current, 'static void addSpecialistTechModifiers('),
    *old_methods,
    *(function(current, 'void CvCity::' + name + '(') for name in updates),
))
fixture = fixture.replace('ACTUAL_GET_VALUE', function(value_map, 'Value_ getValue('))
compile_and_run(fixture.replace('ACTUAL_METHODS', actual_methods), 'specialist_tech_modifiers')
