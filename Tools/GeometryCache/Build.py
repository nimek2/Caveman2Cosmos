"""Build the standalone C2C x86 Landscape Cache with the local clang-cl toolchain."""
import argparse
import re
import subprocess
from pathlib import Path


def forwarders(header, interface, count):
    # Generate the unmodified COM methods from the SDK, including inherited ones.
    text=header.split('DECLARE_INTERFACE_('+interface+',',1)[1].split('};',1)[0]
    methods=re.findall(r'STDMETHOD(?:_\(([^,]+),\s*(\w+)\)|\((\w+)\))\s*\((.*?)\)\s*PURE;',text,re.S)
    if len(methods)!=count:
        raise ValueError(interface)
    lines=['template<> struct Forward<'+interface+'> : '+interface+' {',
           '    '+interface+'* actual;', '    explicit Forward('+interface+'* ptr) : actual(ptr) {}']
    for typed,name,hr_name,arguments in methods:
        result=typed.strip() if typed else 'HRESULT';name=name or hr_name
        arguments=re.sub(r'/\*.*?\*/','',arguments,flags=re.S)
        arguments=re.sub(r'^THIS_?\s*','',arguments.strip())
        names=[];declarations=[]
        for i,arg in enumerate(arguments.split(',') if arguments else []):
            arg=arg.strip()
            if arg.endswith(('*','&')) or re.fullmatch(r'\w+',arg):arg+=' argument'+str(i)
            names.append(re.search(r'(\w+)\s*(?:\[[^]]*\])?$',arg).group(1));declarations.append(arg)
        call='actual->'+name+'('+','.join(names)+')'
        lines.append('    '+result+' STDMETHODCALLTYPE '+name+'('+','.join(declarations)+') override { return '+call+'; }')
    return '\n'.join(lines+['};',''])


def generate(header,out):
    text=header.read_text()
    interfaces={'IDirect3D9':17,'IDirect3DDevice9':119,'IDirect3DVertexBuffer9':14,'IDirect3DStateBlock9':6}
    (out/'Forward.h').write_text('template<class T> struct Forward;\n'+
        ''.join(forwarders(text,name,count) for name,count in interfaces.items()))


def route_exits(mod,out):
    # BtS keys a route by Connections, but checks the rotated ModelConnections
    # of the chosen mesh for bridges. A dash inherits the connection mask.
    import xml.etree.ElementTree as ET
    from MapModels import STYLES, field, turns
    directions='N NE E SE S SW W NW'.split()
    def mask(text,turn):
        return sum(1<<((directions.index(s)+2*turn)%8) for s in text.split() if s!='-')
    exits={style:{} for style in STYLES}
    for node in ET.parse(mod/'XML/Art/CIV4RouteModelInfos.xml').findall('.//{*}RouteModelInfo'):
        row=exits.get(field(node,'RouteType').removeprefix('ROUTE_'))
        if row is None: continue
        for turn in turns(node):
            links=mask(field(node,'Connections'),turn)
            row.setdefault(links,mask(field(node,'ModelConnections') or '-',turn) or links)
    with (out/'RouteExits.h').open('w',encoding='ascii') as f:
        for row in exits.values():
            f.write('{'+','.join(str(row[i]) for i in range(256))+'},\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lab',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--bts',type=Path,help='Build C2CMapModels.bin from a local BtS installation (requires PyFFI)')
    parser.add_argument('--mod',type=Path,help='Override the mod Assets directory')
    a=parser.parse_args()
    kit=Path(__file__).resolve().parent;out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    llvm=a.lab/'PerformanceFinalClang23_2026-11-25/llvm/bin';msvc=a.lab/'OpenCiv4/deps/msvc'
    sdk=msvc/'Windows Kits/10';inc=sdk/'Include/10.0.26100.0'
    generate(inc/'shared/d3d9.h',out)
    # Building just the bridge can use the installed mod without repacking art.
    mod=a.mod or (a.bts/'Mods/Caveman2Cosmos/Assets' if a.bts else kit.parents[1]/'Assets')
    route_exits(mod,out)
    from ImprovementOrigins import write_origins
    write_origins(mod, a.bts, out/'ImprovementOrigins.h')
    fxc=sdk/'bin/10.0.26100.0/x64/fxc.exe'
    if a.bts:
        from MapModels import compile_models
        from MapObjects import compile_objects
        from MapWildlife import compile_wildlife
        from MapImprovements import compile_improvements
        from MapGround import compile_ground
        from MapBorders import compile_borders
        from MapCoast import compile_coast
        from MapCities import compile_cities
        from MapEffects import compile_effects
        from MapFlags import compile_flags
        from MapMarkers import compile_markers
        network=compile_models(a.bts, mod, out/'C2CMapModels.bin')
        compile_objects(a.bts, mod, out/'C2CMapObjects.bin', network)
        compile_wildlife(a.bts, mod, out/'C2CMapObjects.bin', out/'C2CMapWildlife.bin')
        compile_improvements(a.bts, mod, out/'C2CMapImprovements.bin')
        compile_ground(a.bts, mod, out/'C2CMapGround.bin')
        compile_borders(a.bts, mod, out/'C2CMapBorders.bin')
        compile_coast(a.bts, mod, out/'C2CMapCoast.bin')
        compile_cities(a.bts, mod, out/'C2CMapCities.bin')
        compile_effects(a.bts, mod, out/'C2CMapEffects.bin')
        compile_flags(a.bts, mod, out/'C2CMapFlags.bin')
        compile_markers(a.bts, mod, out/'C2CMapMarkers.bin')
    for target,name in [('vs_3_0','surfaceVS'),('ps_3_0','surfacePS'),('vs_3_0','modelsVS'),('vs_3_0','spansVS'),('ps_3_0','modelsPS'),('ps_3_0','networkPS'),('ps_3_0','grovePS'),
                        ('ps_3_0','farmShorePS'),('ps_3_0','fieldsPS'),
                        ('vs_3_0','globeVS'),('vs_3_0','globeSkyVS'),('vs_3_0','globeCapVS'),
                        ('ps_3_0','globeGridPS'),('ps_3_0','globeOverlayPS'),
                        ('vs_3_0','highlightsVS'),('vs_3_0','yieldsVS'),
                        ('vs_3_0','indicatorsVS'),('ps_3_0','indicatorsPS'),
                        # Keep the fixed-function input path for unsupported layers.
                        ('ps_2_0','globePS'),('ps_2_0','globeSinglePS'),
                        ('vs_3_0','groundVS'),('ps_3_0','groundPS'),('vs_3_0','bordersVS'),('ps_3_0','bordersPS'),
                        ('vs_3_0','flagsVS'),('ps_3_0','flagsPS'),
                        ('vs_3_0','flagsHudVS'),('ps_3_0','flagsHudPS'),
                        ('vs_3_0','flagsNativeVS'),('ps_3_0','flagsNativePS'),
                        ('vs_3_0','effectsVS'),('ps_3_0','effectsPS'),
                        ('vs_3_0','citiesVS'),('ps_3_0','citiesPS'),
                        ('vs_3_0','coastVS'),('ps_3_0','coastPS'),('vs_3_0','wavesVS'),('ps_3_0','wavesPS')]:
        shader='Map'+name[:-2].capitalize()+'.hlsl'
        defines=['/D','SURFACE_VERTEX=1'] if target=='vs_3_0' else []
        if name=='farmShorePS':
            shader='MapFields.hlsl'
            defines+=['/D','CHECK_SHORE=1']
        if name in ('globeGridPS','globeOverlayPS','globeSinglePS','globeSkyVS','globeCapVS'):
            shader='MapGlobe.hlsl'
        if name=='globeSkyVS':
            defines+=['/D','GLOBE_SKY=1']
        if name=='globeCapVS':
            defines+=['/D','GLOBE_CAP=1']
        if name in ('globeSinglePS','globeOverlayPS'):
            defines+=['/D','SINGLE_LAYER=1']
        if name=='spansVS':
            shader='MapModels.hlsl'
            defines+=['/D','SPANS=1']
        if name.startswith('flagsHud'):
            shader='MapFlags.hlsl'
            defines+=['/D','HUD_FLAG=1','/D','NATIVE_GROUND=1']
        if name.startswith('flagsNative'):
            shader='MapFlags.hlsl'
            defines+=['/D','NATIVE_GROUND=1']
        subprocess.run([str(fxc),'/nologo','/O3','/T',target,'/E','main','/Vn',name,
                        '/Fh',str(out/(name+'.h'))]+defines+[str(kit/shader)],check=True)
    objects=('groveVS','treeVS','resourceVS','animalVS','objectPS')
    for name in objects+('unitVS','unitPortraitVS','unitPS','unitMarkVS','unitMarkPS','unitRingVS','unitRingPS','unitFxVS','unitFxPS','cityFxVS','improvementVS','wonderVS','machineVS','cropVS','emitterVS','improvementPS'):
        shader='MapUnits.hlsl' if name.startswith('unit') else 'MapCities.hlsl' if name == 'cityFxVS' else 'MapObjects.hlsl' if name in objects else 'MapImprovements.hlsl'
        vertex=name.endswith('VS')
        defines=['/D','SURFACE_VERTEX=1'] if vertex else []
        subprocess.run([str(fxc),'/nologo','/O3','/T','vs_3_0' if vertex else 'ps_3_0','/E',name,
                        '/Vn',name,'/Fh',str(out/(name+'.h'))]+defines+[str(kit/shader)],check=True)
    command=[str(llvm/'clang-cl.exe'),'--target=i686-pc-windows-msvc','/nologo','/c','/O2','/MT','/std:c++17','/EHsc','/GR-','/DWIN32','/D_WIN32_WINNT=0x0601','-Wno-nonportable-include-path','-Wno-ignored-pragma-intrinsic','-Wno-pragma-pack','-Wno-comment','-Wno-microsoft-exception-spec','-Wno-ignored-attributes']
    command+=['/I'+str(msvc/'VC/Tools/MSVC/14.44.35207/include')]+['/I'+str(inc/v) for v in ('shared','um','ucrt')]+['/I'+str(out)]
    command+=[str(kit/'GeometryCache.cpp'),'/Fo'+str(out/'GeometryCache.obj')]
    subprocess.run(command,check=True)
    link=[str(llvm/'lld-link.exe'),'/dll','/machine:x86','/timestamp:0','/def:'+str(kit/'d3d9.def'),'/out:'+str(out/'d3d9.dll'),str(out/'GeometryCache.obj'),'/libpath:'+str(sdk/'Lib/10.0.26100.0/um/x86'),'/libpath:'+str(sdk/'Lib/10.0.26100.0/ucrt/x86'),'/libpath:'+str(a.lab/'CrossCompilerDeterminism/msvc/lib/x86'),'kernel32.lib','user32.lib']
    subprocess.run(link,check=True)
    print('Built',out/'d3d9.dll')


if __name__=='__main__':
    main()
