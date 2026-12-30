"""Pack GPU buffers and an immutable directory. Plot selection happens in C++."""
import struct
import xml.etree.ElementTree as ET

from MapModels import Assets, N, key, write_tree_cuts
from ImprovementArt import Atlas, geometry


def definitions(mod, assets, refs, factor):
    defaults = {}
    for xml in [mod/'XML/Art/CIV4ArtDefines_Improvement.xml',
                *sorted((mod/'Modules').rglob('*ArtDefines_Improvement*.xml'))]:
        for item in ET.parse(xml).getroot()[0]:
            tag = item.findtext('{*}Type')
            name = item.findtext('{*}NIF')
            shader = key(item.findtext('{*}SHADERNIF') or '')
            if shader.endswith('.nif') and assets.read(shader):
                name = shader
            if tag and name and name.lower().endswith('.nif'):
                kfm = key(item.findtext('{*}KFM') or '')
                defaults[tag] = key(name), kfm, factor*float(item.findtext('{*}fScale') or 1)
                yield tag, key(name), float(item.findtext('{*}fScale') or 1), kfm

    from FarmArt import scalar
    for index, (parent, ref) in enumerate(refs):
        name = key(scalar(ref, 'NIF'))
        kfm = key(scalar(ref, 'KFM'))
        scale = float(scalar(ref, 'fScale', 1))
        if not name and scalar(ref, 'bPlace', '1') != '0' and ref.get('Name').startswith('goal:IMPROVEMENT_'):
            name, default_kfm, scale = defaults.get('ART_DEF_'+ref.get('Name')[5:], ('', '', scale))
            kfm = kfm or default_kfm
        if ref.get('Name').startswith('goal:') and name.endswith('.nif'):
            event = scalar(ref, 'iPlayAnimationID')
            event = int(event) if event else None
            yield '@goal'+str(index), name, float(ref.findtext('Scale') or scale), kfm, event


def references(doc):
    # Keep each ArtRef, even without a mesh. Such goals can own a layout.
    for node in doc.findall('LNode'):
        parent = node.get('Name')
        if parent.startswith('Leaf_Farm_') or parent.startswith('GLeaf_'):
            # Bonus goals can also be used without a farm.
            for ref in node.findall('ArtRef'):
                if ref.get('Name').startswith('goal:BONUS_'):
                    yield parent, ref
            continue
        for ref in node.findall('ArtRef'):
            yield parent, ref


def catalog(doc, refs, library, ids):
    from FarmArt import scalar
    rows = []

    def record(kind, parent, item, idle=0, worked=0, shadow=0):
        columns = [kind, parent, item.get('Name', ''), str(idle), str(worked)]
        if shadow:
            columns.append('@shadow='+str(shadow))
        for child in item:
            if child.tag in ('To', 'ArtRef'):
                continue
            name = child.get('Class', child.tag)
            value = (child.text or '').strip()
            if name == 'Scalar':
                name, _, value = value.partition(':')
            columns.append(name+'='+''.join(value.split()))
        if any('\t' in s or '\n' in s for s in columns):
            raise ValueError('Invalid plot catalogue record')
        rows.append('\t'.join(columns)+'\n')

    for node in doc.findall('LNode'):
        record('N', node.get('Name'), node)
    for rule in doc.findall('LProduction'):
        record('P', rule.get('From'), rule)
        for child in rule.findall('To'):
            record('T', rule.get('From'), child)
    for index, (parent, ref) in enumerate(refs):
        label = '@goal'+str(index)
        idle = ids.get(label, 0)
        worked = idle
        if idle:
            if len(library.entries) > idle and library.entries[idle][0] == b'@worked':
                worked += 1
        elif scalar(ref, 'NIF') and (ref.get('Name').startswith('art:') or '::' in scalar(ref, 'NIF')):
            mode = 3 if scalar(ref, 'bZMode_Ground') == '1' else 2
            idle, worked = (library.model(ref, mode, state) for state in (0, 1))
        shadow = 0
        if label in ids and scalar(ref, 'bHasNoShadow') != '1':
            contour = scalar(ref, 'szForceContourGeometry')
            path = key(scalar(ref, 'NIF'))
            if path and contour.lower() == 'shadow':
                shadow = library.shadow(path, float(ref.findtext('Scale') or 1), contour)
        record('A', parent, ref, idle, worked, shadow)
    data = ''.join(rows).encode('utf-8')
    return struct.pack('<I', len(data))+data+bytes(-len(data)%4)



def crop_stream(farms, entries, vb, ib):
    """Pack one copy of each leaf. The vertex shader expands a farm instance
    into its original rotated crop, corn and shadow triangles on the terrain."""
    start, eras, styles, _, patterns, count = struct.unpack_from('<6I', farms)
    pos = 36 + 64*(eras+styles) + eras*styles*40*8
    leaves = set()
    slots = 0
    for _, first, _, size, _ in struct.iter_unpack('<IIBBH', farms[pos:pos+12*patterns]):
        leaves.update(range(first, first+size))
        slots = max(slots, size)
    pieces = farms[pos+12*patterns:]
    table = bytearray(count*16)
    offsets = {}
    sizes = [0]*3
    for i in sorted(leaves):
        x, y, model, turn, area = struct.unpack_from('<hhHBB', pieces, i*8)
        if model not in offsets:
            moving, base, n, first, _, batches = entries[model-1][1]
            if moving or model < start:
                raise ValueError('Invalid field leaf')
            offsets[model] = len(table)//16
            spans = [0]*6
            table.extend(bytes(32))
            for index, faces, (_, flags, ref, depth) in batches:
                layer = {138:0, 70:1, 5:2}[ref]
                if spans[2*layer+1]:
                    raise ValueError('Unexpected split crop geometry')
                spans[2*layer:2*layer+2] = [len(table)//16, faces*3]
                sizes[layer] = max(sizes[layer], faces*3)
                for j in struct.unpack_from('<%dH' % (3*faces),ib,2*(first+index)):
                    table.extend(vb[(base+j)*24:(base+j+1)*24])
                    table.extend(bytes(8))
            struct.pack_into('<6f', table, offsets[model]*16, *spans)
        struct.pack_into('<4f', table, 16*i, x/16384, y/16384, offsets[model], turn+8*(area>>4))
    table.extend(bytes(-len(table)%16384))
    if len(table)>4096*16384 or not all(sizes) or slots*max(sizes)>65535:
        raise ValueError('Field template does not fit DX9')
    return table, slots, sizes

def compile_improvements(bts, mod, output):
    assets = Assets(bts, mod)
    atlas = Atlas(assets)
    from Wildlife import Wildlife
    atlas.wildlife = Wildlife(assets,mod,key)
    from PlotParticles import PlotParticles
    atlas.particles = PlotParticles(mod,key)
    entries, vb, ib = [], bytearray(), bytearray()
    skinned = bytearray()
    models = {}
    cuts = {}
    improvement_scale = float(ET.parse(mod/'XML/GlobalDefines.xml').findtext(
        ".//{*}Define[{*}DefineName='IMPROVEMENT_SCALE']/{*}fDefineFloatVal", '.9'))
    from FarmArt import FarmArt, xml
    doc = xml(mod/'XML/Buildings/CIV4PlotLSystem.xml')
    refs = list(references(doc))
    ids = {}
    for tag, name, scale, *animation in definitions(mod, assets, refs, improvement_scale):
        if tag.startswith('ART_DEF_'):
            scale *= improvement_scale
        kfm = ''
        event = animation[1] if len(animation)>1 else None
        if name.endswith('.nif'):
            kfm = animation[0] if animation and animation[0].endswith('.kfm') else name[:-4]+'.kfm'
        model_key = (name, scale, kfm, event)
        if model_key not in models:
            clips = None
            if kfm:
                try:
                    clips = atlas.wildlife.load(kfm, improvement=True, event=event)
                except (ValueError, IndexError, AttributeError, OSError, TypeError, struct.error) as exc:
                    print('Keeping static improvement:', name, exc)
            variants = [[], []] if clips else [[]]
            try:
                raw = assets.read(name.partition('::')[0])
                cuts[model_key] = []
                result = geometry(raw,name,scale,atlas,variants,clips,include_root=event is not None, cuts=cuts[model_key])
            except (ValueError, IndexError, AttributeError, OSError, TypeError, struct.error) as exc:
                print('Missing mesh', name, exc)
                continue
            if not result:
                print('Missing mesh', name)
                continue
            v, i = result
            rig = atlas.wildlife.rigs.pop((name,scale), None)
            base = len(skinned)//40 if rig else len(vb)//24
            # Entries in event order reuse the same vertex and index
            # buffers. Drop identical trailing states (often idle == worked).
            if variants:
                while len(variants)>1 and variants[-1] == variants[-2]:
                    variants.pop()
            models[model_key] = [(bool(rig),base,len(v)//24,len(ib)//2,len(i)//6,batches)
                                 for batches in variants or [None]]
            if rig:
                for j in range(len(v)//24):
                    skinned.extend(v[24*j:24*j+24])
                    skinned.extend(rig[16*j:16*j+16])
            else:
                vb.extend(v)
            ib.extend(i)
        if len(tag) < 96:
            for index, variant in enumerate(models[model_key]):
                # Resolve era/style first, then use the adjacent worked entry.
                label = '@worked' if index else tag
                entries.append((label.encode('ascii'),variant))
                ids.setdefault(tag,len(entries))
                atlas.tree_cuts[len(entries)] = cuts[model_key]
    library = FarmArt(mod, atlas, entries, vb, ib, N, skinned)
    farms = library.compile()
    directory = catalog(doc, refs, library, ids)
    from NaturalWonders import compile_wonders
    compile_wonders(mod, atlas, entries, skinned, ib)
    count = len(skinned)//40
    # The last byte of a rig record indexes splash curves from the end.
    rows = atlas.wildlife.rows
    if (len(rows)+len(atlas.wildlife.splashes))%2:
        rows.append(bytes(192*8))
    rows.extend(reversed(atlas.wildlife.splashes))
    if len(rows)>2048:
        raise ValueError('Plot palette too large')
    print('Particle descriptors:',len(atlas.particles.rows),'palette rows:',len(rows))
    print('Plot art:', len(entries), 'definitions,', len(models), 'models,', len(atlas.images),
          'textures,', len(vb)//24+count, 'vertices,', len(ib)//6, 'triangles')
    if len(entries) > 4096:
        raise ValueError('Too many plot model definitions')
    if not entries:
        raise ValueError('No plot art could be read')
    # Keep each model's instance range. Sort its index ranges once, with
    # the original cutout pass first and additive lights over the surfaces.
    draws = []
    for model, entry in enumerate(entries, 1):
        _, _, _, first, faces, batches = entry[1]
        if batches is None:
            draws.append((0, model, first, faces, 0, 0, 0xff))
            continue
        for offset, size, (stage, bits, ref, depth) in batches:
            draws.append((stage, model, first+offset, size, bits, ref, depth))
    # Keep transparency and particle order stable.
    draws.sort(key=lambda d: (d[0], library.batches.get(d[1], '') if not d[4]&1 else ''))

    crops, slots, sizes = crop_stream(farms, entries, vb, ib)
    with output.open('wb') as out:
        out.write(struct.pack('<4s10I', b'IMP2', len(entries),len(farms)+len(directory),
                              len(skinned),len(vb),len(ib),len(rows),len(draws),len(atlas.joints),len(crops)//16384,slots))
        out.write(struct.pack('<3I', *sizes))
        out.write(farms)
        out.write(directory)
        for tag,(moving,base,n,first,faces,_) in entries:
            out.write(struct.pack('<96s3I',tag,base,n,moving))
        for stage, model, first, faces, bits, ref, depth in draws:
            out.write(struct.pack('<IIIHBB', model, first, faces, bits, ref, depth))
        out.writelines(atlas.joints)
        out.writelines(rows)
        out.write(crops)
        out.write(skinned)
        out.write(vb)
        out.write(ib)
        out.write(struct.pack('<III4s',2048,4096,3,b'DXT5'))
        out.writelines(atlas.blocks())
        write_tree_cuts(out, atlas.tree_cuts)
