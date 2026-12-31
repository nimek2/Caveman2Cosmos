"""Read movement marks and promotion emitters independently of the unit mesh catalogue."""
import io
import math
import struct
import xml.etree.ElementTree as ET

from PIL import Image
from MapModels import N, key


def unit_effects(assets):
    xml = ET.fromstring(assets.read('xml/misc/civ4effectinfos.xml'))
    atlas = Image.new('RGBA', (512, 512))
    cells, layers, promotion, bursts = {}, [], [], []

    def tile(name):
        path = key(name).split('/')[-1]
        if path not in cells:
            if len(cells) >= 16:
                raise ValueError('Too many unit effect textures')
            image = Image.open(io.BytesIO(assets.read('art/shared/'+path))).convert('RGBA')
            i = len(cells)
            atlas.paste(image.resize((128, 128), Image.Resampling.LANCZOS), (i%4*128, i//4*128))
            cells[path] = i
        return cells[path]

    def layer(tag, tex, kind, width, height, life, rise=0, spread=0, rate=0, tint=(1, 1, 1, 1)):
        layers.append(struct.pack('<64sII10f', tag.encode('ascii'), tile(tex), kind,
                                  width, height, life, rise, spread, rate, *tint))

    for node in xml.findall('.//{*}EffectInfo'):
        tag = node.findtext('{*}Type', '')
        if not tag.startswith(('EFFECT_FOOTPRINT', 'EFFECT_HORSEPRINT', 'EFFECT_BIGHORSEPRINT',
                               'EFFECT_MECHPRINT', 'EFFECT_PAWPRINT')) and tag not in (
                                   'EFFECT_PROMOTION_UNIT', 'EFFECT_HORSEHOOFDUST', 'EFFECT_PROPELLER_BUBBLES'):
            continue
        scale = float(node.findtext('{*}fScale', '1'))
        model = N.Data()
        model.read(io.BytesIO(assets.read(key(node.findtext('{*}Path')))))
        for obj in model.get_global_iterator():
            if not isinstance(obj, (N.NiTriBasedGeom, N.NiParticleSystem)):
                continue
            particle = isinstance(obj, N.NiParticleSystem)
            if not particle and tag in ('EFFECT_HORSEHOOFDUST', 'EFFECT_PROPELLER_BUBBLES'):
                continue
            texture = next(p.base_texture.source for p in obj.properties if isinstance(p, N.NiTexturingProperty))
            filename = texture.file_name.decode('latin1')
            if particle:
                emitter = next(m for m in obj.modifiers if isinstance(m, N.NiPSysEmitter))
                ramp = next(m for m in obj.modifiers if isinstance(m, N.NiPSysColorModifier)).data.data.keys
                color = max(ramp, key=lambda k: k.value.a).value
                ctl = next(c for c in obj.get_controllers() if isinstance(c, N.NiPSysEmitterCtlr))
                rate = ctl.interpolator.float_value
                if not math.isfinite(rate) or not 0 < rate < 1000:
                    continue
                glow = tag == 'EFFECT_PROMOTION_UNIT'
                # BtS draws the promotion system in world units. Its 17-unit
                # sparkle becomes a 34-unit quad even with fScale set to .6.
                factor = 1 if glow else scale
                transform = emitter.emitter_object.get_transform()
                origin = transform.get_translation()
                grow = next((m.grow_time for m in obj.modifiers if isinstance(m, N.NiPSysGrowFadeModifier)), 0)
                if glow:
                    rotation = next(m for m in obj.modifiers if isinstance(m, N.NiPSysRotationModifier))
                    light = next(p.emissive_color for p in obj.properties if isinstance(p, N.NiMaterialProperty))
                    promotion.append(struct.pack('<12f', origin.z, emitter.height, grow, rotation.initial_rotation_speed,
                                                 2*emitter.radius_variation, emitter.speed_variation, emitter.life_span_variation,
                                                 rotation.initial_rotation_speed_variation, light.r, light.g, light.b,
                                                 ctl.stop_time - ctl.start_time))
                else:
                    # Dust and propeller systems have one finite emission window.
                    visibility = ctl.visibility_interpolator.data.data.keys
                    start = next(k.time for k in visibility if k.value)
                    end = next(k.time for k in visibility if k.time > start and not k.value)
                    count = min(obj.data.num_vertices, round((end-start)*rate))
                    if count < 1:
                        continue
                    axis = transform.get_matrix_33()
                    peak = max(ramp, key=lambda k: k.value.a).time
                    bursts.append(struct.pack('<12f', origin.x*factor, origin.y*factor, origin.z*factor, grow,
                                              axis.m_31, axis.m_32, axis.m_33, peak, start, count,
                                              emitter.speed_variation*factor, emitter.radius_variation*factor))
                size = 2*emitter.initial_radius*factor
                layer(tag, filename, 1 if glow else 2, size, size,
                      emitter.life_span, emitter.speed*factor, getattr(emitter, 'radius', 0)*factor, rate,
                      (color.r, color.g, color.b, color.a))
            else:
                mat = next(p for p in obj.properties if isinstance(p, N.NiMaterialProperty))
                keys = mat.controller.interpolator.data.data.keys
                end = next((k.time for k in keys if k.value == 0), keys[-1].time)
                def span(axis):
                    values = [getattr(v, axis) for v in obj.data.vertices]
                    return (max(values)-min(values))*scale*obj.scale
                layer(tag, filename, 0, span('x'), span('y'), end, tint=(1, 1, 1, keys[0].value))

    for path in ('art/shared/tanktread.dds', 'art/shared/wheeltread.dds'):
        layer(path, path, 3, 1, 1, 1)
    if len(promotion) > 8:
        raise ValueError('Too many promotion emitters')
    if len(bursts) > 16:
        raise ValueError('Too many movement emitters')
    return (struct.pack('<4sI', b'UFX3', len(layers)) + b''.join(layers) + b''.join(promotion) + b''.join(bursts)
            + struct.pack('<4I', 512, 512, 1, 21) + atlas.tobytes('raw', 'BGRA'))
