#include "CvGameCoreDLL.h"
#include "DoctrinePromotions.h"
#include "CvUnit.h"
#include "CvCity.h"
#include "CvPlot.h"
#include "CvPlayerAI.h"
#include "CvInfos.h"
#include "CvBuildingInfo.h"
#include "CvGameAI.h"

namespace DoctrinePromotions
{
    namespace
    {
        const char* keys[COUNT] = {
            "FLAMING", "IMPERIAL", "ATTRITION", "COASTAL", "HOLYWAR", "CHIVALRY",
            "GREEKFIRE", "MARKSMAN", "MANOUEVER", "PATRIOTIC", "SEAMANSHIP",
            "ENGINEERCORPS", "TRENCH", "BLITZKRIEG", "PROJECTION", "GUERILLAWAR"
        };
        const char prefix[] = "PROMOTION_DOCTRINE_";

        PromotionTypes promotion(int s, int r)
        {
            CvString name; name.Format("%s%s_%d", prefix, keys[s], r);
            return (PromotionTypes)GC.getInfoTypeForString(name.c_str());
        }
        BuildingTypes building(int s)
        {
            const CvString name = CvString("BUILDING_DOCTRINE_") + keys[s];
            return (BuildingTypes)GC.getInfoTypeForString(name.c_str());
        }
        bool primary(const CvUnit& unit, const char* name)
        {
            return unit.getUnitCombatType() == GC.getInfoTypeForString(name);
        }
        bool combat(const CvUnit& unit, const char* name)
        {
            return unit.isHasUnitCombat((UnitCombatTypes)GC.getInfoTypeForString(name));
        }
        bool mountedArcher(const CvUnit& unit)
        {
            return primary(unit, "UNITCOMBAT_MOUNTED")
                && (combat(unit, "UNITCOMBAT_WEAPON_DIST_SHORTBOW")
                    || combat(unit, "UNITCOMBAT_WEAPON_DIST_LONGBOW"));
        }
        int selected(const CvUnit& unit)
        {
            for (PromotionTypes p = unit.getNextOwnedPromotion(NO_PROMOTION);
                p != NO_PROMOTION; p = unit.getNextOwnedPromotion(p))
            {
                const int s = school(p);
                if (s >= 0) return s;
            }
            return -1;
        }
        bool atSchool(const CvUnit& unit)
        {
            const CvPlot* plot = unit.plot();
            const CvCity* city = plot ? plot->getPlotCity() : NULL;
            return city && city->getOwner() == unit.getOwner() && !unit.isCargo();
        }
        bool known(const CvUnit& unit, int s)
        {
            const BuildingTypes b = building(s);
            return b != NO_BUILDING && GET_PLAYER(unit.getOwner()).getBuildingCount(b) > 0;
        }
    }

    bool enabled() { return GC.getGame().isOption(GAMEOPTION_COMBAT_MILITARY_DOCTRINES); }

    void processOwned(bool adding)
    {
        const BuildingTypes trench = building(12);
        for (int p = 0; p < MAX_PLAYERS; ++p)
        {
            CvPlayerAI& player = GET_PLAYER((PlayerTypes)p);
            if (!player.isAlive()) continue;
            if (trench != NO_BUILDING)
                foreach_(const CvCity* city, player.cities())
                    if (city->isActiveBuilding(trench))
                        player.changeCityDefenseModifier(GC.getBuildingInfo(trench).getAllCityDefenseModifier() * (adding ? 1 : -1));
            foreach_(CvUnit* unit, player.units())
            {
                for (PromotionTypes promo = unit->getNextOwnedPromotion(NO_PROMOTION);
                    promo != NO_PROMOTION; promo = unit->getNextOwnedPromotion(promo))
                    if (school(promo) >= 0) unit->processPromotion(promo, adding);
                if (adding) train(*unit);
            }
        }
    }

    int school(int p)
    {
        if (p < 0 || p >= GC.getNumPromotionInfos()) return -1;
        const char* name = GC.getPromotionInfo((PromotionTypes)p).getType();
        if (strncmp(name, prefix, sizeof(prefix) - 1)) return -1;
        name += sizeof(prefix) - 1;
        for (int s = 0; s < COUNT; ++s)
        {
            const size_t length = strlen(keys[s]);
            if (!strncmp(name, keys[s], length) && name[length] == '_'
                && name[length + 1] >= '0' && name[length + 1] <= '3'
                && name[length + 2] == '\0') return s;
        }
        return -1;
    }
    int rank(int p)
    {
        if (school(p) < 0) return -1;
        const char* name = GC.getPromotionInfo((PromotionTypes)p).getType();
        return name[strlen(name) - 1] - '0';
    }
    bool isBase(int p) { return rank(p) == 0; }
    bool isFoundation(int b)
    {
        return b >= 0 && b < GC.getNumBuildingInfos()
            && !strncmp(GC.getBuildingInfo((BuildingTypes)b).getType(), "BUILDING_DOCTRINE_", 17);
    }

    bool eligible(const CvUnit& unit, int s)
    {
        if (!enabled() || s < 0 || s >= COUNT || unit.isTempUnit() || unit.isDead()
            || unit.isNPC() || unit.isAnimal() || !unit.canFight()) return false;
        const bool sea = s == 3 || s == 6 || s == 10 || s == 14;
        if (unit.getDomainType() != (sea ? DOMAIN_SEA : DOMAIN_LAND)) return false;
        switch (s)
        {
        case 0: return primary(unit, "UNITCOMBAT_RECON") || primary(unit, "UNITCOMBAT_ARCHER") || primary(unit, "UNITCOMBAT_THROWING");
        case 1: case 4: return primary(unit, "UNITCOMBAT_MELEE");
        case 2: return primary(unit, "UNITCOMBAT_MOUNTED");
        case 3: case 6: case 10: return primary(unit, "UNITCOMBAT_WOODEN_SHIPS");
        case 5: return primary(unit, "UNITCOMBAT_MOUNTED") && !mountedArcher(unit)
            && (combat(unit, "UNITCOMBAT_ARMOR_MEDIUM") || combat(unit, "UNITCOMBAT_ARMOR_HEAVY"));
        case 7: return primary(unit, "UNITCOMBAT_ARCHER") || mountedArcher(unit);
        case 8: case 12: return primary(unit, "UNITCOMBAT_GUN");
        case 9: return primary(unit, "UNITCOMBAT_GUN") || primary(unit, "UNITCOMBAT_MOUNTED");
        case 11: return primary(unit, "UNITCOMBAT_SIEGE");
        case 13: return primary(unit, "UNITCOMBAT_TRACKED") || primary(unit, "UNITCOMBAT_WHEELED");
        case 14: return true; // Domain and ability to fight already checked.
        case 15: return primary(unit, "UNITCOMBAT_GUN") || primary(unit, "UNITCOMBAT_RECON");
        }
        return false;
    }

    bool allows(const CvUnit& unit, int p, bool forFree, bool forStatus, bool battlefield)
    {
        const int s = school(p);
        if (s < 0) return true;
        const int r = rank(p);
        if (battlefield || r == 0 && !forFree && !forStatus || !eligible(unit, s)) return false;
        if (r == 0)
        {
            // Both the status command and automatic grants use the same rules.
            // The city check prevents training at an allied or occupied port.
            return atSchool(unit) && known(unit, s) && selected(unit) < 0;
        }
        // Do not let free/battlefield awards skip any paid rank or its base.
        return !forFree && !forStatus && selected(unit) == s
            && unit.isHasPromotion(promotion(s, 0))
            && unit.isHasPromotion(promotion(s, r - 1));
    }

    void train(CvUnit& unit)
    {
        if (!enabled() || !unit.canFight() || unit.isNPC() || unit.isTempUnit() || !atSchool(unit) || selected(unit) >= 0) return;
        int choices = 0, bestValue = MIN_INT;
        PromotionTypes best = NO_PROMOTION;
        for (int s = 0; s < COUNT; ++s)
        {
            if (!known(unit, s)) continue;
            const PromotionTypes p = promotion(s, 0);
            if (p == NO_PROMOTION || !unit.canAcquirePromotion(p, PromotionRequirements::ForStatus)) continue;
            ++choices;
            int value = 0;
            if (!unit.isHuman() || unit.isAutoPromoting())
                for (int r = 0; r < RANKS; ++r)
                    value += GET_PLAYER(unit.getOwner()).AI_promotionValue(promotion(s, r), unit.getUnitType(), &unit, unit.AI_getUnitAIType());
            if (value > bestValue) { bestValue = value; best = p; }
        }
        // With several schools humans choose a free permanent status in the
        // existing action bar. Never silently choose the first XML definition.
        if (best != NO_PROMOTION && (choices == 1 || !unit.isHuman() || unit.isAutoPromoting()))
            unit.setHasPromotion(best, true, PromotionApply::Free);
    }

    bool canFoundAny(const CvUnit& founder)
    {
        if (!enabled() || founder.isCommander() || founder.isCommodore()) return false;
        const bool admiral = founder.getUnitType() == GC.getInfoTypeForString("UNIT_GREAT_ADMIRAL");
        const bool general = founder.getUnitType() == GC.getInfoTypeForString("UNIT_GREAT_GENERAL");
        if (!admiral && !general) return false;
        for (int s = 0; s < COUNT; ++s)
        {
            const bool sea = s == 3 || s == 6 || s == 10 || s == 14;
            const BuildingTypes b = building(s);
            if (sea == admiral && b != NO_BUILDING
                && GET_PLAYER(founder.getOwner()).canConstruct(b, false, false, true)) return true;
        }
        return false;
    }

    int barbarianCap(const CvUnit& unit, const CvUnit* victim, bool barbarian, int cap)
    {
        if (!enabled()) return cap;
        const PromotionTypes passage = promotion(0, 2);
        if (cap >= 0 && (barbarian || victim && victim->isHominid() && !victim->isAnimal())
            && passage != NO_PROMOTION && unit.isHasPromotion(passage)) return cap + 25;
        return cap; // Preserve unlimited XP and the separate animal limit.
    }
    int featureDamage(const CvUnit& unit, int feature, int damage)
    {
        if (!enabled() || damage <= 0 || feature == NO_FEATURE) return damage;
        if (strncmp(GC.getFeatureInfo((FeatureTypes)feature).getType(), "FEATURE_REEF", 12)) return damage;
        const PromotionTypes coastal = promotion(3, 3), seamanship = promotion(10, 2);
        return (coastal != NO_PROMOTION && unit.isHasPromotion(coastal)
            || seamanship != NO_PROMOTION && unit.isHasPromotion(seamanship)) ? 0 : damage;
    }
}
