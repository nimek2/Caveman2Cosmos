"""Compile Civ4 plot productions into reusable farm placements for AMR."""
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
import heapq
import io
import math
import random
import struct
import xml.etree.ElementTree as ET

# Keep the bridge independent of Python, the XML files and the simulation RNG.
# Each layout lists the buildings first, then crop leaves in budget order.
VARIANTS = 64
BONUSES = ('NO_BONUS', 'BONUS_CORN', 'BONUS_RICE', 'BONUS_WHEAT', 'BONUS_POTATOES')


def xml(path):
    root = ET.parse(path).getroot()
    for node in root.iter():
        node.tag = node.tag.split('}')[-1]
    return root


@lru_cache(None)
def scalar(node, key, default=''):
    return next((a.text.partition(':')[2] for a in node.findall('Attribute')
                 if a.get('Class') == 'Scalar' and (a.text or '').startswith(key+':')), default)


@lru_cache(None)
def matches(node, kind, value):
    attr = node.find("Attribute[@Class='%s']" % kind)
    if attr is None:
        return True
    names = [s.strip() for s in attr.text.split(',')]
    return '!'+value not in names and (value in names or kind.upper()+'_ALL' in names)


@dataclass(frozen=True)
class Node:
    name: str
    x: float = 0
    y: float = 0
    turn: int = 0

    def distance(self):
        return math.hypot(self.x, self.y)

    def children(self, production):
        angle = math.radians(self.turn)
        c, s = round(math.cos(angle)), round(math.sin(angle))
        for child in production.findall('To'):
            x, y = map(float, child.findtext('Translate', '0,0').split(','))
            yield Node(child.get('Name'), self.x+c*x+s*y, self.y-s*x+c*y,
                       (self.turn+int(child.findtext('Rotate', '0')))%360)


class FarmArt:
    def __init__(self, mod, atlas, entries, vb, ib, nif, skinned):
        self.atlas, self.entries, self.vb, self.ib, self.nif = atlas, entries, vb, ib, nif
        self.skinned = skinned
        self.first = len(entries)+1
        self.models = {}
        self.batches = {}
        self.patterns, self.pieces = bytearray(), bytearray()
        self.ranges = {}
        self.catalog = {}
        self.shapes = {}
        self.eras = [e.findtext('Type') for e in xml(mod/'XML/GameInfo/CIV4EraInfos.xml').iter('EraInfo')]
        self.styles = [e.text for e in xml(mod/'XML/GlobalTypes.xml').iter('ArtStyleType')]
        # A revealed owner may have NO_ARTSTYLE. Use only unqualified
        # and wildcard ArtRefs for that case, keeping era and work state.
        self.styles.append('')
        defs = xml(mod/'XML/Art/CIV4ArtDefines_Improvement.xml')
        self.fixed = {a.findtext('Type'): a for a in defs.iter('ImprovementArtInfo')}
        defs = xml(mod/'XML/Art/CIV4ArtDefines_Bonus.xml')
        self.bonuses = {a.findtext('Type'): a for a in defs.iter('BonusArtInfo')}
        self.factor = float(xml(mod/'XML/GlobalDefines.xml').findtext(
            ".//Define[DefineName='IMPROVEMENT_SCALE']/fDefineFloatVal", '.9'))
        doc = xml(mod/'XML/Buildings/CIV4PlotLSystem.xml')
        self.art, self.rules = defaultdict(list), defaultdict(list)
        for node in doc.findall('LNode'):
            for ref in node.findall('ArtRef'):
                self.art[node.get('Name'), ref.get('Name')].append(ref)
        for rule in doc.findall('LProduction'):
            self.rules[rule.get('From')].append(rule)
        self.boost = {n.get('Name'): float(scalar(n, 'fPriorityBoost', 0)) for n in doc.findall('LNode')}
        self.regions = {n.get('Name'): n.findtext("Attribute[@Class='RegionTest']", '1')
                        for n in doc.findall('LNode')}
        self.parents = {'Leaf_Farm_4x4'}
        while True:
            before = len(self.parents)
            for parent, rules in self.rules.items():
                if any(t.get('Name') in self.parents for r in rules for t in r.findall('To')):
                    self.parents.add(parent)
            if len(self.parents) == before:
                break

    @lru_cache(None)
    def clips(self, kfm, event):
        try:
            return self.atlas.wildlife.load(kfm, improvement=True, event=event)
        except (ValueError, IndexError, AttributeError, OSError, TypeError, struct.error) as exc:
            print('Keeping static farm:', kfm, exc)

    def model(self, ref, mode, worked):
        if ref.tag == 'ImprovementArtInfo':
            path = ref.findtext('NIF')
            kfm = ref.findtext('KFM', '')
            scale = self.factor*float(ref.findtext('fScale', '1'))
        else:
            path = scalar(ref, 'NIF')
            kfm = scalar(ref, 'KFM', ref.findtext('KFM', ''))
            scale = float(ref.findtext('Scale') or scalar(ref, 'fScale', 1))
        path = path.lower().replace('\\', '/')
        if not scale:
            return 0
        kfm = (kfm or '').strip().lower().replace('\\', '/')
        event = scalar(ref, 'iPlayAnimationID')
        clips = self.clips(kfm, int(event) if event else None) if kfm.endswith('.kfm') else None
        pose = worked if clips and clips[0] is not clips[1] else 0
        no_shadow = scalar(ref, 'bHasNoShadow') == '1'
        contour = scalar(ref, 'szForceContourNode').lower().encode('latin1')
        ground = scalar(ref, 'szForceContourGeometry').lower().encode('latin1')
        flatten = scalar(ref, 'bForceGround') == '1'
        ground_pass = scalar(ref, 'bZMode_Ground') == '1'
        key = path, scale, mode, kfm, event, pose, no_shadow, contour, ground, flatten, ground_pass
        if key not in self.models:
            state = self.atlas.wildlife.switches(clips[pose]) if clips else None
            self.models[key] = self.geometry(path, scale, mode, state, clips, no_shadow, contour, ground, flatten, ground_pass)
        model = self.models[key]
        if model and scalar(ref, 'szBatchGroup'):
            self.batches.setdefault(model, scalar(ref, 'szBatchGroup'))
        return model

    @lru_cache(96)
    def library(self, path):
        raw = self.atlas.assets.read(path)
        if not raw:
            return None
        data = self.nif.Data()
        data.read(io.BytesIO(raw))
        return data

    @lru_cache(None)
    def shadow(self, path, scale, name):
        return self.geometry(path, scale, 1, only=name.lower().encode('latin1'))

    def geometry(self, name, scale, mode, visibility=None, clips=None, no_shadow=False,
                 contour=b'', ground=b'', flatten=False, ground_pass=False, only=b''):
        # Preserve the transform relative to the named NIF root. The ordinary
        # plot baker recentres each mesh, which would move the crop boundaries.
        N = self.nif
        path, _, part = name.partition('::')
        data = self.library(path)
        if not data:
            print('Missing layout model:', name)
            return 0
        root = data.roots[0]
        if part:
            root = next((n for n in root.get_global_iterator() if isinstance(n, N.NiNode)
                         and n.name.decode('latin1').lower() == part), None)
            if root is None:
                print('Missing layout node:', name)
                return 0
        points, indices, batches, skins = [], [], [], []
        for shape in root.get_global_iterator():
            if not isinstance(shape, (N.NiTriShape, N.NiTriStrips)) or not shape.data or not shape.data.uv_sets:
                continue
            chain = root.find_chain(shape)
            if not chain or not all((visibility or {}).get(n.name.lower(), not n.flags & 1)
                                    for n in chain if isinstance(n, N.NiAVObject)):
                continue
            if only and only != shape.name.lower():
                continue
            unlit = contour and any(n.name.lower() == contour for n in chain if isinstance(n, N.NiNode))
            if no_shadow and any(b'shadow' in n.name.lower() for n in chain if hasattr(n, 'name')):
                continue
            # A crop leaf uses only a fraction of an already packed DDS.
            # Give that rectangle a full atlas cell instead of shrinking it twice.
            bounds = None
            if mode == 0:
                us, vs = zip(*[(v.u,v.v) for v in shape.data.uv_sets[0]])
                bounds = max(0,min(us)), max(0,min(vs)), min(1,max(us)), min(1,max(vs))
            material = self.atlas.lookup(path, shape, farm=True, bounds=bounds)
            if material is None:
                continue
            kind = 1 if b'shadow' in shape.name.lower() else mode
            if ground and ground == shape.name.lower() and kind != 1:
                kind = 3
                unlit = True
            transform = shape.get_transform(root)
            m = transform.as_list()
            d = shape.data
            start = len(points)
            if clips:
                skins.append((start, shape, root, transform))
            # Window lights are hidden in the NIF and switched on by the KF.
            # Visible props such as the firepit also have visibility tracks.
            light_plane = clips and any(n.flags & 1 and visibility.get(n.name.lower())
                                         for n in chain if isinstance(n, N.NiAVObject))
            vertices = []
            for j, p in enumerate(d.vertices):
                xyz = [(p.x*m[0][i]+p.y*m[1][i]+p.z*m[2][i]+m[3][i])*scale/180 for i in range(3)]
                if flatten:
                    xyz[2] = 0.
                light = 1.
                if kind == 2 and d.has_normals and not light_plane and not unlit:
                    n = d.normals[j]
                    a,b,c = [n.x*m[0][i]+n.y*m[1][i]+n.z*m[2][i] for i in range(3)]
                    # Building references turn 45 degrees in both farm productions.
                    sun = (.108*a-.713*b+.695*c)/max(.001, math.hypot(a,b,c))
                    light = .48+.56*max(0., min(1., sun))
                uv = d.uv_sets[0][j]
                u,v = uv.u, uv.v
                if bounds:
                    x,y,r,t = bounds
                    u = max(.001,min(.999,(u-x)/(r-x)))
                    v = max(.001,min(.999,(v-y)/(t-y)))
                vertices.append((*xyz, material[0]*8+kind*2+light, u, v))
            offset = len(indices)
            faces = d.get_triangles()
            if kind in (0,1) or (mode == 3 and visibility is not None and len(vertices) <= 80):
                # Sample terrain inside the broad field and shadow triangles.
                edges, refined = {}, []
                def midpoint(i,j):
                    edge = min(i,j), max(i,j)
                    if edge not in edges:
                        edges[edge] = len(vertices)
                        vertices.append(tuple((u+v)*.5 for u,v in zip(vertices[i],vertices[j])))
                    return edges[edge]
                for a,b,c in faces:
                    ab,bc,ca = midpoint(a,b), midpoint(b,c), midpoint(c,a)
                    refined.extend(((a,ab,ca),(ab,b,bc),(ca,bc,c),(ab,bc,ca)))
                faces = refined
            points.extend(vertices)
            for a,b,c in faces:
                indices.extend((start+a, start+b, start+c))
            size = (len(indices)-offset)//3
            if size:
                # The map pass precedes terrain. Cut out the crop edges so
                # they don't blend with the clear colour. Blend shadows over crops.
                flags = 0x200 | (4<<10)
                if kind == 1:
                    flags |= 1 | (6<<1) | (7<<5)
                state = (.5+.1*kind, flags, (138,5,63,70)[kind], 1 if kind == 1 else 3)
                # The bridge submits opaque art before terrain. Ground decals
                # need a depth footprint until the terrain pass has completed.
                if ground_pass and kind in (0,3):
                    state = (.25, flags, state[2], 3)
                if light_plane:
                    alpha = next((p for p in shape.properties if isinstance(p, N.NiAlphaProperty)), None)
                    if alpha and alpha.flags & 1:
                        state = (3, int(alpha.flags), alpha.threshold, 1)
                if batches and batches[-1][2] == state:
                    batches[-1][1] += size
                else:
                    batches.append([offset, size, state])
        rig = None
        if clips:
            origin, factor = (0,0,0), scale/180
            wildlife = self.atlas.wildlife
            if skins:
                wildlife.add(path, scale, points, skins, origin, factor, clips, farm=True)
                rig = wildlife.rigs.pop((path, scale), None)
            # Some farm goals consist solely of a chimney attachment.
            self.atlas.particles.append(data, path, self.atlas, [batches], [visibility],
                                        origin, factor, points, indices)
        if not batches:
            return 0
        if len(points) > 65535:
            raise ValueError('Too many farm vertices: '+name)
        base = len(self.skinned)//40 if rig else len(self.vb)//24
        entry = (bool(rig), base, len(points), len(self.ib)//2, len(indices)//3, batches)
        if rig:
            rig.extend(bytes(16*len(points)-len(rig)))
            for i, vertex in enumerate(points):
                self.skinned.extend(struct.pack('<6f', *vertex))
                self.skinned.extend(rig[16*i:16*i+16])
        else:
            for vertex in points:
                self.vb.extend(struct.pack('<6f', *vertex))
        self.ib.extend(struct.pack('<%dH' % len(indices), *indices))
        self.entries.append((b'@farm', entry))
        if not only:
            from MapModels import tree_cuts
            self.atlas.tree_cuts[len(self.entries)] = list(tree_cuts(root, scale/180))
        return len(self.entries)

    def shape(self, imp, bonus, fixed, extras, crops, seed):
        # A depth-first search places the farm. The remaining branches feed
        # a nearest-first queue, including the ground beneath the house.
        rng = random.Random(seed)
        root = Node('PLOT_ROOT')

        def eligible(rule):
            return matches(rule, 'Improvement', imp) and matches(rule, 'Bonus', bonus)

        def seek(node):
            if node.name == 'Leaf_Farm_4x4':
                return node, []
            options = [p for p in self.rules[node.name] if eligible(p)
                       and any(t.get('Name') in self.parents for t in p.findall('To'))]
            rng.shuffle(options)
            for rule in options:
                children = list(node.children(rule))
                candidates = [n for n in children if n.name in self.parents]
                rng.shuffle(candidates)
                for child in sorted(candidates, key=lambda n: (max(abs(n.x),abs(n.y)), -min(abs(n.x),abs(n.y)))):
                    result = seek(child)
                    if result:
                        house, spare = result
                        return house, spare+[n for n in children if n is not child]

        if fixed:
            house, spare = root, [root]
        else:
            house, spare = seek(root)
        def priority(n):
            return n.distance()-self.boost.get(n.name, 0)

        slots = sorted((n for n in spare if n.name == 'Leaf_Farm_1x1'), key=priority)
        # A vertical farm can request three sets of five extra slots.
        for branch in sorted((n for n in spare if n.name in self.parents), key=priority):
            if len(slots) >= extras:
                break
            result = seek(branch)
            if result:
                spare.remove(branch)
                spare.extend(result[1])
                slots.extend(sorted((n for n in result[1] if n.name == 'Leaf_Farm_1x1'), key=priority))
        yield house
        yield from slots[:extras]
        if not crops:
            return
        queue = []
        def push(n):
            if n.name != 'Leaf_Farm_1x1' and (not n.name.startswith('BLeaf_') or bonus == 'BONUS_CORN'):
                heapq.heappush(queue, (priority(n)+rng.uniform(-.35,.35), rng.random(), n))
        for node in spare:
            push(node)
        while queue:
            node = heapq.heappop(queue)[2]
            if node.name.startswith(('GLeaf_', 'BLeaf_')):
                yield node
                continue
            rules = [r for r in self.rules[node.name] if eligible(r)
                     and all(scalar(r,k) != '1' for k in ('bNotBFS','bGoalOnly','bExtraGoalOnly'))]
            if rules:
                for child in node.children(rng.choice(rules)):
                    push(child)

    def cultivated(self):
        # The general resource renderer fits a centred bounding box and
        # respects the NIF depth flags. A rice paddy needs to write depth in
        # the earlier farm pass. Preserve the authored plot origin and scale.
        for bonus in BONUSES[2:]:
            ref = self.bonuses['ART_DEF_'+bonus]
            path = ref.findtext('NIF').lower().replace('\\', '/')
            scale = self.factor*float(ref.findtext('fScale', '1'))
            states = self.atlas.wildlife.visibility(path)
            for index in (1,2):
                clip = states[index]
                key = path, scale, 3, tuple(sorted(clip.items()))
                if key not in self.models:
                    self.models[key] = self.geometry(path, scale, 3, clip)
                yield self.models[key]

    def compile(self):
        index = bytearray()
        for era in self.eras:
            for style in self.styles:
                for imp in ('IMPROVEMENT_FARM', 'IMPROVEMENT_VERTICAL_FARM'):
                    for bonus in BONUSES:
                        for flags in range(4):
                            index.extend(self.lookup(era, style, imp, bonus, flags))
        names = b''.join(struct.pack('<64s', n.encode('ascii')) for n in self.eras+self.styles)
        overlay = list(self.cultivated())
        print('Farms:', len(self.catalog), 'recipes,', len(self.models), 'models,', len(self.pieces)//8, 'pieces')
        return struct.pack('<6I6H', self.first, len(self.eras), len(self.styles), VARIANTS,
                           len(self.patterns)//12, len(self.pieces)//8, *overlay)+names+index+self.patterns+self.pieces

    def lookup(self, era, style, imp, bonus, flags):
        def choices(node, name):
            return tuple(r for r in self.art[node, name] if matches(r, 'Improvement', imp)
                         and matches(r, 'Bonus', bonus) and matches(r, 'Era', era)
                         and matches(r, 'ArtStyle', style) and matches(r, 'Artstyle', style)
                         and int(scalar(r, 'bImprovementWorkedOnly', flags&1)) == flags&1
                         and int(scalar(r, 'bIrrigatedOnly', flags>>1)) == flags>>1)

        goals = choices('Leaf_Farm_4x4', 'goal:'+imp)
        corn = choices('Leaf_Farm_4x4', 'goal:'+bonus)
        fixed = not goals
        if fixed:
            goals = (self.fixed['ART_DEF_'+imp],)
        rate = sum(int(scalar(r,'iCropAreaMultiplier',0)) for r in goals[:1]+corn)
        refs = {name: choices('Leaf_Farm_1x1', name) for g in goals for name in self.extras(g)}
        for node, tag in self.art:
            if rate and (tag == 'art:crop' or (tag == 'art:corn_crop' and corn)):
                refs[node] = choices(node, tag)
        # A single ArtRef can supply both KFM states even when neither the
        # goal nor its crop leaves have an explicit worked-only condition.
        worked = flags & 1 if any(scalar(r, 'KFM') or r.findtext('KFM') for r in goals) else 0
        key = imp, bonus, goals, rate, tuple(refs.items()), worked
        if key not in self.catalog:
            self.catalog[key] = struct.pack('<II', len(self.patterns)//12, rate)
            for i in range(VARIANTS):
                self.pattern(imp, bonus, goals, corn, fixed, refs, rate, i, worked)
        return self.catalog[key]

    @staticmethod
    def extras(goal):
        return [a.text.split(':',1)[1] for a in goal.findall('Attribute') if (a.text or '').startswith('szExtra:')]

    def store(self, data):
        # Many art styles share the same crops. Conversely all four
        # irrigation/work states usually share the same set of buildings.
        key = bytes(data)
        if key not in self.ranges:
            self.ranges[key] = len(self.pieces)//8
            self.pieces.extend(key)
        return self.ranges[key]

    def pattern(self, imp, bonus, goals, corn, fixed, refs, rate, seed, worked):
        rng = random.Random(seed)
        goal = rng.choice(goals)
        extra = self.extras(goal)
        key = imp, bonus, fixed, len(extra), bool(rate), seed
        if key not in self.shapes:
            self.shapes[key] = list(self.shape(*key))
        twist = -float(scalar(corn[0] if fixed and corn else goal, 'fTwist', 0))
        c,s = math.cos(twist), math.sin(twist)
        buildings, fields, banks = bytearray(), bytearray(), 0
        for i, node in enumerate(self.shapes[key]):
            mode = 2
            if not i:
                ref = goal
                w = h = 4
            else:
                name = extra[i-1] if node.name == 'Leaf_Farm_1x1' else node.name
                options = [r for r in refs[name] if matches(r, 'Rotation', str(node.turn))]
                if not options:
                    if node.name == 'Leaf_Farm_1x1':
                        continue
                    raise ValueError((node, imp, bonus))
                ref = rng.choice(options)
                w = h = 1
                if node.name.startswith(('GLeaf_', 'BLeaf_')):
                    mode = 0 if node.name.startswith('G') else 3
                    w,h = map(int, node.name[6:].split('x'))
                    if node.turn%180:
                        w,h = h,w
            x,y = c*node.x-s*node.y, s*node.x+c*node.y
            dx,dy = (abs(c)*w+abs(s)*h)/2, (abs(s)*w+abs(c)*h)/2
            edges = (y+dy>5) | ((x+dx>5)<<1) | ((dy-y>5)<<2) | ((dx-x>5)<<3)
            if mode == 2:
                banks |= edges
            model = self.model(ref, mode, worked)
            if not model:
                continue
            angle = round(math.degrees(twist))-int(ref.findtext('Rotate', '0'))
            if scalar(ref, 'bApplyRotation') == '1':
                angle -= node.turn
            area = 0 if mode == 2 else w*h
            if mode != 2 and not self.regions.get(node.name, '1').endswith('NW'):
                area |= edges<<4
            data = buildings if mode == 2 else fields
            data.extend(struct.pack('<hhHBB', round(x*16384/12), round(y*16384/12),
                                    model, angle%360//45, area))
        # High byte distinguishes an explicit clear/no-clear from no rule.
        if scalar(goal, 'bCutTrees'):
            radius = min(254, round(float(scalar(goal, 'fCenterCut', 43)))) if int(scalar(goal, 'bCutTrees')) else 0
            banks |= (radius+1)<<8
        self.patterns.extend(struct.pack('<IIBBH', self.store(buildings), self.store(fields),
                                         len(buildings)//8, len(fields)//8, banks))
