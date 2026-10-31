"""Compare ordinary construction with the exact pre-doctrine-tuning selector."""
from NativeRegression import ROOT

# Both branch baselines have this exact same construction selector. Reuse the
# established randomized adapter while comparing with the immediate baseline,
# which already contains the city-route and path-limit optimizations.
driver=(ROOT/'Test/ConstructionCityRouteRegression.py').read_text()
assert driver.count("BASE='3a59f3d8a'")==1
driver=driver.replace("BASE='3a59f3d8a'", "BASE='df97f0ee9'")
assert driver.count('assert(af==0&&bf>0&&ao<=bo);')==1
driver=driver.replace('assert(af==0&&bf>0&&ao<=bo);', 'assert(af==bf&&ap==bp&&ao==bo);')
driver=driver.replace("'construction_city_route'", "'DoctrineConstructionParity'")
exec(compile(driver, str(ROOT/'Test/ConstructionCityRouteRegression.py'), 'exec'))
