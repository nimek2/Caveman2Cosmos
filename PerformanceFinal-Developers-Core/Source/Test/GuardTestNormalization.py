"""Isolate later independently tested fixes in historical guard microbenchmarks."""
from NativeRegression import function


def normalize_guard_followups(text, reference):
    signature = 'bool CvUnitAI::AI_guardCity('
    current, previous = function(text, signature), function(reference, signature)
    # Master removed an explicit integer `2` from a bool parameter whose
    # default is true; both calls admit any defenders, with identical results.
    if 'PUF_isNotCityAIType) : 0, 2)' in previous:
        current = current.replace('PUF_isNotCityAIType) : 0)', 'PUF_isNotCityAIType) : 0, 2)')
    old_happy = 'bool bGuardInCity = !pCity->AI_isAdequateHappinessMilitary(-1);'
    new_happy = ('// Only subtract a prospective departure while we are in this city.\n'
                 '\t\t\t\t\t// An outpost guard has already left its happiness garrison;\n'
                 '\t\t\t\t\t// subtracting it again causes an immediate recall and repeat.\n'
                 '\t\t\t\t\tbool bGuardInCity = !pCity->AI_isAdequateHappinessMilitary(atPlot(pPlot) ? -1 : 0);')
    if old_happy in previous and new_happy in current:
        # GuardHappinessOffsetRegression executes the replacement expression.
        current = current.replace(new_happy, old_happy, 1)
    if 'const PlayerTypes defenderOwner =' in current and 'const PlayerTypes defenderOwner =' not in previous:
        condition = 'if ((pBestPlot != NULL) && (pBestGuardPlot != NULL))'
        tail = function(current[current.rindex(condition):], condition)
        legacy = function(previous[previous.rindex(condition):], condition)
        assert 'AI_setAsGarrison(destination)' in tail and 'getUnit(defenderId)' in tail
        assert 'MISSIONAI_GUARD_CITY, NULL' in legacy
        # GuardReinforcementContractRegression executes the whole replacement.
        current = current.replace(tail, legacy, 1)
    return text.replace(function(text, signature), current, 1)
