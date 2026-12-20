"""Exercise production correction with consecutive contexts of different sizes."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
solver = (root / 'Sources/CvPropertySolver.cpp').read_text(encoding='latin1')
prop = (root / 'Sources/CvPropertyPropagator.cpp').read_text(encoding='latin1')
src = r'''
#include <algorithm>
#include <vector>
#include <iostream>
#define PROFILE_EXTRA_FUNC()
typedef int PropertyTypes;
struct CvGameObject { int predicted; };
struct CvPropertyPropagatorDiffuse {
    int m_iPercent = 10;
    int getProperty() { return 0; }
    void getCorrect(const std::vector<int>&, const std::vector<int>&, std::vector<int>&) const;
};
struct CvPropertySolver {
    std::vector<int> scratch, corrected, changes;
    std::vector<int>& getCache1() { return scratch; }
    std::vector<int>& getCache2() { return corrected; }
    int getPredictValue(const CvGameObject* obj, int) { return obj->predicted; }
    void addChange(const CvGameObject*, int, int delta) { changes.push_back(delta); }
};
struct PropertyPropagatorContext {
    CvPropertyPropagatorDiffuse* m_pPropagator;
    std::vector<const CvGameObject*> m_apTargetObjects;
    std::vector<int> m_aiCurrentAmount;
    void doCorrect(CvPropertySolver*);
};
'''
src += prop[prop.index('void CvPropertyPropagatorDiffuse::getCorrect'):prop.index('void CvPropertyPropagatorDiffuse::buildDisplayString')]
src += solver[solver.index('void PropertyPropagatorContext::doCorrect'):solver.index('void PropertySolverMap::addChange')]
src += r'''
int main() {
    CvPropertySolver solver;
    solver.scratch = {-4,2,2}; // deltas from last prediction
    CvGameObject a{90}, b{50}, c{10};
    CvPropertyPropagatorDiffuse prop;
    PropertyPropagatorContext first{&prop, {&a,&b}, {100,0}};
    PropertyPropagatorContext second{&prop, {&a,&b,&c}, {100,0,0}};
    first.doCorrect(&solver);
    second.doCorrect(&solver);
    for (int n : solver.changes) std::cout << n << " ";
    std::cout << "scratch=" << solver.scratch.size() << std::endl;
    return solver.changes != std::vector<int>{-8,8,-18,8,10}
        || solver.scratch != std::vector<int>{90,50,10};
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = tmp + '/test'
    subprocess.run(['g++', '-x', 'c++', '-std=c++14', '-O2', *os.getenv('CXXFLAGS','').split(), '-', '-o', exe], input=src, text=True, check=True)
    subprocess.run([exe], check=True)
