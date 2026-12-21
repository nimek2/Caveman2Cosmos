"""Exercise the actual opt-in logger: gating, nesting, counts and empty-scope cost."""
from pathlib import Path
import csv
from NativeRegression import compile_and_run, ROOT

source=r'''
#include <windows.h>
#include <assert.h>
#include <stdlib.h>
#define C2C_TERRITORY_SCAN_PROFILE 1
#define MAX_PLAYERS 64
struct ProfileTestGame {
    int turn;
    bool isFinalInitialized() const { return true; }
    int getGameTurn() const { return turn; }
} game;
struct ProfileTestGlobals { ProfileTestGame& getGame() { return game; } } GC;
#include "TerritoryScanProfile.h"
#include "TerritoryScanProfile.inl"
int main() {
    _putenv("C2C_TERRITORY_SCAN_PROFILE=TerritoryScanProfileFixture.tsv");
    game.turn=12;
    { TERRITORY_SCOPE(s, HasAdjacent, 0); TERRITORY_VISIT(s,true); }
    assert(TerritoryScanProfile::beginMeasurement());
    {
        TERRITORY_SCOPE(parent, PlotWar, 2);
        TERRITORY_VISIT(parent,false);
        TERRITORY_VISIT(parent,true);
        TERRITORY_BODY(parent);
        TERRITORY_SCOPE(child, BonusWar, 3);
        TERRITORY_VISIT(child,true);
        assert(!TerritoryScanProfile::beginMeasurement());
        TerritoryScanProfile::flush(); // Active scopes must not be cleared.
    }
    TerritoryScanProfile::flush();
    game.turn=13;
    for(int i=0;i<100000;++i) { TERRITORY_SCOPE(s, TechValue, 0); }
    {
        TERRITORY_SCOPE(s, ObjectPlayer, 0);
        for(int i=0;i<1000000;++i) {
            TERRITORY_VISIT(s,false);
            TERRITORY_RETAIN(s);
            TERRITORY_BODY(s);
        }
    }
    TerritoryScanProfile::flush();
    return 0;
}
'''
compile_and_run(source,'TerritoryScanProfileFixture',architecture='x64')
output=ROOT/'Build/NativeAIRegression/TerritoryScanProfileFixture.tsv'
rows=list(csv.DictReader(output.open(),delimiter='\t'))
assert len(rows)==4,rows
by={r['metric']:r for r in rows}
parent=by['AI_calculatePlotWarValue'];child=by['AI_calculateBonusWarValue']
assert (int(parent['calls']),int(parent['visited']),int(parent['retained']),int(parent['bodyCalls']))==(1,2,1,1)
assert int(child['calls'])==1 and int(child['visited'])==1
assert abs(float(parent['inclusiveMs'])-float(parent['exclusiveMs'])-float(child['inclusiveMs']))<0.00001
for row in rows:
    assert 0<=float(row['bodyExclusiveMs'])<=float(row['exclusiveMs'])<=float(row['inclusiveMs'])
    assert abs(float(row['residualMs'])+float(row['bodyExclusiveMs'])-float(row['exclusiveMs']))<0.00001
assert int(by['GameObjectPlayer.foreachPlots']['bodyCalls'])==1000000
assert int(by['GameObjectPlayer.foreachPlots']['retained'])==1000000
assert int(by['AI_techValue']['calls'])==100000
print('PASS: no pre-measurement rows; nested scopes, deferred flush and counters exact')
print('Empty scope measured ns:',float(by['AI_techValue']['inclusiveMs'])*1e6/100000)
print('Empty body residual ns:',float(by['GameObjectPlayer.foreachPlots']['residualMs'])*1e6/1000000)
print('Fixture:',output)
compile_and_run(r'''
#include "TerritoryScanProfile.h"
int main() {
    // Deliberately invalid names prove disabled observers do not evaluate args.
    TERRITORY_SCOPE(notDeclared, NotAMetric, missingFunction());
    TERRITORY_VISIT(notDeclared, missingFunction());
    TERRITORY_BODY(notDeclared);
    TERRITORY_RETAIN(notDeclared);
    TerritoryScanProfile::flush();
    return TerritoryScanProfile::beginMeasurement() ? 1 : 0;
}
''','TerritoryScanProfileDisabledFixture',architecture='x64')
print('PASS: ordinary builds remove all observer arguments and side effects')
