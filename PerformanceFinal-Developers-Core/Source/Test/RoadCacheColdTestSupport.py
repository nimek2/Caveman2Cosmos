"""Actual old/current physical caches with immutable matching consumers.

Request lifetime policy is tested in PersistentConnectionRequestsRegression;
these cache-only comparisons must not mix it with the cold-cache optimization.
"""
import re
import os
import runpy
import subprocess
import NativeRegression
from NativeRegression import ROOT, function

BASE = os.environ.get('C2C_ROAD_CACHE_BASELINE', '5a543a387967884bd3792a503b79dadb8b7809f5')
TIER_CONSUMER = 'hasLandConnectionAtTier' in subprocess.check_output(
    ['git','show',BASE+':Sources/ConnectionRequests.cpp'],cwd=ROOT,text=True)


def source_and_body():
    captured = []
    previous = NativeRegression.compile_and_run
    try:
        NativeRegression.compile_and_run = lambda source, name: captured.append(source)
        runpy.run_path(str(ROOT / 'Test/SharedRoadWorkerDecisionsRegression.py'), run_name='capture')
    finally:
        NativeRegression.compile_and_run = previous
    assert len(captured) == 1
    source, body = captured[0].split('int main()', 1)
    if 'int cityScans=0,routeQueries=0,nativePaths=0,routeSearches=0;' not in source:
        source = source.replace('int cityScans=0,routeQueries=0,nativePaths=0;',
            'int cityScans=0,routeQueries=0,nativePaths=0,routeSearches=0;')
    old = lambda path: subprocess.check_output(['git', 'show', BASE + ':' + path], cwd=ROOT).decode('latin1')
    strip = lambda text: re.sub(r'^#include[^\n]*\n', '', text, flags=re.M)
    frozen=lambda path: subprocess.check_output(['git','show','b260d5d8e:'+path],cwd=ROOT).decode('latin1')
    source = source.replace(strip(frozen('Sources/ConnectionRequests.cpp')),
        strip(old('Sources/ConnectionRequests.cpp')),1)
    source = source.replace(function(frozen('Sources/CvUnitAI.cpp'),
        'bool CvUnitAI::AI_routeCity('),function(old('Sources/CvUnitAI.cpp'),
        'bool CvUnitAI::AI_routeCity('),1)
    graph = old('Sources/ReadOnlyRouteConnectivity.h').replace('#pragma once', '').replace(
        'ReadOnlyRouteConnectivity', 'ReadOnlyRouteConnectivityBaseline')
    road = strip(old('Sources/RoadConnectivity.cpp')).replace(
        'RoadConnectivity', 'RoadConnectivityBaseline').replace(
        'ReadOnlyRouteConnectivity', 'ReadOnlyRouteConnectivityBaseline')
    road_header = old('Sources/RoadConnectivity.h').replace('#pragma once', '').replace(
        'RoadConnectivity', 'RoadConnectivityBaseline')
    board_header = strip(old('Sources/ConnectionRequests.h')).replace('#pragma once', '').replace(
        'ConnectionRequests', 'ConnectionRequestsBaseline')
    board = strip(old('Sources/ConnectionRequests.cpp')).replace(
        'ConnectionRequests', 'ConnectionRequestsBaseline').replace(
        'RoadConnectivity', 'RoadConnectivityBaseline').replace(
        'ReadOnlyRouteConnectivity', 'ReadOnlyRouteConnectivityBaseline')
    worker = function(old('Sources/CvUnitAI.cpp'),
        'bool CvUnitAI::AI_routeCity(').replace('AI_routeCity(', 'AI_routeCityBaseline(').replace(
        'ConnectionRequests::', 'ConnectionRequestsBaseline::')
    # The historical baseline supported the optional dual-layer rail module.
    # Both cache implementations see the same single-layer roads here.
    if 'RailRoadRevolution::enabled()' in road and 'namespace RailRoadRevolution' not in source:
        source = 'namespace RailRoadRevolution {bool enabled(){return false;}}\n' + source
    if 'getRouteTypeForBuild(' in road and 'getRouteTypeForBuild(' not in source:
        route_accessor = 'int getRouteType()const{return road;}'
        assert source.count(route_accessor) == 1
        source = source.replace(route_accessor,
            route_accessor + '\n int getRouteTypeForBuild(RouteTypes)const{return getRouteType();}')
    current_road = strip((ROOT / 'Sources/RoadConnectivity.cpp').read_text())
    source = source.replace(current_road, graph + road_header + road + board_header + board + current_road, 1)
    source = source.replace('bool AI_routeCity();bool AI_routeCityBefore();',
        'bool AI_routeCity();bool AI_routeCityBefore();bool AI_routeCityBaseline();')
    source, replacements = re.subn(r'void setup\(CvCity\(&cities\)\[2\],CvUnitAI&worker[^\n]*\{',
        lambda match: worker + '\n' + match[0] + '\n'
        'RoadConnectivityBaseline::reset();ConnectionRequestsBaseline::reset();', source)
    assert replacements == 1
    assert 'bool CvUnitAI::AI_routeCityBaseline()' in source
    return source, 'int main()' + body
