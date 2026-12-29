"""Procedural physically-based materials for Cycles. All colours are given as sRGB hex."""
import bpy

_cache = {}


def lin(hexstr):
    h = hexstr.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


def _new(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    return m, nt, b


def _noise(nt, scale, detail=4, vec=None):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    if vec is None:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        vec = tc.outputs["Object"]
    nt.links.new(vec, n.inputs["Vector"])
    return n


def _ramp(nt, src, stops):
    r = nt.nodes.new("ShaderNodeValToRGB")
    els = r.color_ramp.elements
    while len(els) < len(stops):
        els.new(0.5)
    for el, (pos, col) in zip(els, stops):
        el.position = pos
        el.color = col
    nt.links.new(src, r.inputs["Fac"])
    return r


def _bump(nt, bsdf, height, strength, distance):
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = distance
    nt.links.new(height, b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    return b


def _mul(col, k):
    return (col[0] * k, col[1] * k, col[2] * k, 1.0)


def cached(fn):
    def wrap(*a):
        key = (fn.__name__,) + a
        if key not in _cache:
            _cache[key] = fn(*a)
        return _cache[key]
    return wrap


def reset():
    _cache.clear()


@cached
def cloth(color, rough=0.82, weave=900.0, accent=None, pattern=None):
    m, nt, b = _new("cloth")
    col = lin(color)
    big = _noise(nt, 9, 3)
    base = _ramp(nt, big.outputs["Fac"], [(0.3, _mul(col, 0.8)), (0.7, _mul(col, 1.12))])
    out = base.outputs["Color"]
    if accent and pattern:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        if pattern == "buti":  # small repeated motifs (block print / brocade flowers)
            v = nt.nodes.new("ShaderNodeTexVoronoi")
            v.inputs["Scale"].default_value = 62
            v.inputs["Randomness"].default_value = 0.0
            nt.links.new(tc.outputs["Object"], v.inputs["Vector"])
            mask = _ramp(nt, v.outputs["Distance"], [(0.2, (1, 1, 1, 1)), (0.26, (0, 0, 0, 1))]).outputs["Color"]
        else:  # stripe
            w = nt.nodes.new("ShaderNodeTexWave")
            w.inputs["Scale"].default_value = 16
            w.bands_direction = "DIAGONAL"
            nt.links.new(tc.outputs["Object"], w.inputs["Vector"])
            mask = _ramp(nt, w.outputs["Fac"], [(0.82, (0, 0, 0, 1)), (0.9, (1, 1, 1, 1))]).outputs["Color"]
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        nt.links.new(mask, mix.inputs["Factor"])
        nt.links.new(out, mix.inputs["A"])
        mix.inputs["B"].default_value = lin(accent)
        out = mix.outputs["Result"]
    nt.links.new(out, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Sheen Weight"].default_value = 0.35
    b.inputs["Sheen Roughness"].default_value = 0.4
    b.inputs["Sheen Tint"].default_value = _mul(col, 2.0)
    fine = _noise(nt, weave, 1)
    _bump(nt, b, fine.outputs["Fac"], 0.35, 0.0015)
    return m


@cached
def metal(color, rough=0.32, engrave=60.0, wear=0.55):
    m, nt, b = _new("metal")
    col = lin(color)
    n = _noise(nt, 14, 6)
    base = _ramp(nt, n.outputs["Fac"], [(0.35, _mul(col, wear)), (0.68, col)])
    nt.links.new(base.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 1.0
    r = nt.nodes.new("ShaderNodeMapRange")
    r.inputs["To Min"].default_value = rough * 0.65
    r.inputs["To Max"].default_value = rough * 1.6
    nt.links.new(n.outputs["Fac"], r.inputs["Value"])
    nt.links.new(r.outputs["Result"], b.inputs["Roughness"])
    if engrave:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        v = nt.nodes.new("ShaderNodeTexVoronoi")
        v.inputs["Scale"].default_value = engrave
        v.feature = "DISTANCE_TO_EDGE"
        nt.links.new(tc.outputs["Object"], v.inputs["Vector"])
        h = _ramp(nt, v.outputs["Distance"], [(0.0, (0, 0, 0, 1)), (0.09, (1, 1, 1, 1))])
        _bump(nt, b, h.outputs["Color"], 0.12, 0.0006)
    return m


@cached
def chainmail():
    m, nt, b = _new("mail")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    v = nt.nodes.new("ShaderNodeTexVoronoi")
    v.inputs["Scale"].default_value = 150
    v.inputs["Randomness"].default_value = 0.25
    nt.links.new(tc.outputs["Object"], v.inputs["Vector"])
    ring = _ramp(nt, v.outputs["Distance"], [(0.18, (0, 0, 0, 1)), (0.34, (1, 1, 1, 1)), (0.52, (0, 0, 0, 1))])
    col = _ramp(nt, ring.outputs["Color"], [(0.0, lin("#1d1c1b")), (1.0, lin("#8d8c88"))])
    nt.links.new(col.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.42
    _bump(nt, b, ring.outputs["Color"], 0.8, 0.0025)
    return m


@cached
def leather(color, rough=0.55):
    m, nt, b = _new("leather")
    col = lin(color)
    n = _noise(nt, 18, 5)
    base = _ramp(nt, n.outputs["Fac"], [(0.35, _mul(col, 0.65)), (0.7, _mul(col, 1.2))])
    nt.links.new(base.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    g = _noise(nt, 240, 2)
    _bump(nt, b, g.outputs["Fac"], 0.5, 0.002)
    return m


@cached
def simple(color, rough=0.5, metallic=0.0):
    m, nt, b = _new("simple")
    b.inputs["Base Color"].default_value = lin(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    return m


@cached
def gem(color):
    m, nt, b = _new("gem")
    b.inputs["Base Color"].default_value = lin(color)
    b.inputs["Roughness"].default_value = 0.05
    b.inputs["Transmission Weight"].default_value = 0.7
    b.inputs["IOR"].default_value = 1.76
    b.inputs["Coat Weight"].default_value = 1.0
    return m


@cached
def pearl():
    m, nt, b = _new("pearl")
    b.inputs["Base Color"].default_value = lin("#e9e2d3")
    b.inputs["Roughness"].default_value = 0.18
    b.inputs["Coat Weight"].default_value = 0.8
    return m


@cached
def hair(color):
    m, nt, b = _new("hair")
    b.inputs["Base Color"].default_value = lin(color)
    b.inputs["Roughness"].default_value = 0.42
    b.inputs["Specular IOR Level"].default_value = 0.3
    return m


def skin(name, color, seed=0):
    """Subsurface skin. Vertex colour attribute 'mask': R = lips, G = stubble, B = flush."""
    m, nt, b = _new("skin_" + name)
    col = lin(color)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (seed * 3.1, seed * 1.7, seed * 0.9)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    n = _noise(nt, 26, 8, mp.outputs["Vector"])
    base = _ramp(nt, n.outputs["Fac"], [(0.32, (col[0] * 0.82, col[1] * 0.76, col[2] * 0.74, 1)), (0.5, col), (0.7, (col[0] * 1.1, col[1] * 1.08, col[2] * 1.05, 1))])
    att = nt.nodes.new("ShaderNodeAttribute")
    att.attribute_name = "mask"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(att.outputs["Color"], sep.inputs["Color"])

    def mix(prev, fac, color_b, k=1.0):
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = k
        nt.links.new(fac, mul.inputs[0])
        nt.links.new(mul.outputs[0], mx.inputs["Factor"])
        nt.links.new(prev, mx.inputs["A"])
        mx.inputs["B"].default_value = color_b
        return mx.outputs["Result"]

    out = mix(base.outputs["Color"], sep.outputs["Red"], (col[0] * 0.78, col[1] * 0.42, col[2] * 0.46, 1), 0.9)
    out = mix(out, sep.outputs["Green"], (col[0] * 0.32, col[1] * 0.33, col[2] * 0.36, 1), 0.55)
    out = mix(out, sep.outputs["Blue"], (col[0] * 1.05, col[1] * 0.62, col[2] * 0.55, 1), 0.45)
    nt.links.new(out, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.46
    b.inputs["Subsurface Weight"].default_value = 1.0
    b.inputs["Subsurface Scale"].default_value = 0.0035
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.45, 0.25)
    pores = _noise(nt, 620, 3, mp.outputs["Vector"])
    _bump(nt, b, pores.outputs["Fac"], 0.22, 0.0016)
    return m


def eye():
    m, nt, b = _new("eye")
    att = nt.nodes.new("ShaderNodeAttribute")
    att.attribute_name = "col"
    nt.links.new(att.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.04
    b.inputs["Coat Weight"].default_value = 0.6
    b.inputs["Coat Roughness"].default_value = 0.02
    return m


def pbr_maps(name, diff, nor, rough, scale, tint=(1, 1, 1)):
    m, nt, b = _new(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    def tex(path, data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(path, check_existing=True)
        if data:
            t.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t

    d = tex(diff, False)
    big = _noise(nt, 0.09, 5)
    var = _ramp(nt, big.outputs["Fac"], [(0.35, (tint[0] * 0.65, tint[1] * 0.58, tint[2] * 0.5, 1)), (0.68, (tint[0] * 1.35, tint[1] * 1.2, tint[2] * 0.95, 1))])
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.blend_type = "MULTIPLY"
    mx.inputs["Factor"].default_value = 1.0
    nt.links.new(d.outputs["Color"], mx.inputs["A"])
    nt.links.new(var.outputs["Color"], mx.inputs["B"])
    nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
    r = tex(rough, True)
    nt.links.new(r.outputs["Color"], b.inputs["Roughness"])
    n = tex(nor, True)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.1
    nt.links.new(n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    return m


@cached
def stone(color, scale=3.0):
    m, nt, b = _new("stone")
    col = lin(color)
    n = _noise(nt, scale, 10)
    base = _ramp(nt, n.outputs["Fac"], [(0.32, _mul(col, 0.6)), (0.5, col), (0.72, _mul(col, 1.35))])
    nt.links.new(base.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.78
    g = _noise(nt, scale * 14, 6)
    _bump(nt, b, g.outputs["Fac"], 0.7, 0.02)
    return m


@cached
def marble(color="#cdbfa6"):
    m, nt, b = _new("marble")
    col = lin(color)
    n = _noise(nt, 1.1, 12)
    n.inputs["Distortion"].default_value = 1.6
    base = _ramp(nt, n.outputs["Fac"], [(0.4, col), (0.49, _mul(col, 0.55)), (0.55, col)])
    nt.links.new(base.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.12
    return m


@cached
def emissive(color, strength):
    m, nt, b = _new("emit")
    b.inputs["Emission Color"].default_value = lin(color)
    b.inputs["Emission Strength"].default_value = strength
    b.inputs["Base Color"].default_value = (0, 0, 0, 1)
    return m
