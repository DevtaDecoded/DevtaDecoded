"""Shared render setup."""
import math
import bpy
from mathutils import Vector
import mats


def fresh(width=1920, height=1080, samples=48, exposure=0.0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats.reset()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device = "CPU"
    c.samples = samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.03
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.max_bounces = 6
    c.diffuse_bounces = 2
    c.glossy_bounces = 3
    c.transmission_bounces = 4
    c.transparent_max_bounces = 6
    sc.render.resolution_x = width
    sc.render.resolution_y = height
    sc.render.resolution_percentage = 100
    sc.render.use_persistent_data = True
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = exposure
    return sc


def world(color=None, hdri=None, strength=1.0, rot=0.0):
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    bg.inputs["Strength"].default_value = strength
    if hdri:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0, 0, math.radians(rot))
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(hdri)
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    else:
        bg.inputs["Color"].default_value = mats.lin(color or "#101418")


def sun(direction, energy=4.0, color="#ffd9a8", angle=1.5):
    l = bpy.data.lights.new("sun", "SUN")
    l.energy = energy
    l.color = mats.lin(color)[:3]
    l.angle = math.radians(angle)
    o = bpy.data.objects.new("sun", l)
    bpy.context.scene.collection.objects.link(o)
    o.rotation_euler = Vector(direction).normalized().to_track_quat("Z", "Y").to_euler()
    return o


def area(pos, target, watts, size=1.0, color="#ffffff"):
    l = bpy.data.lights.new("area", "AREA")
    l.energy = watts
    l.size = size
    l.color = mats.lin(color)[:3]
    o = bpy.data.objects.new("area", l)
    bpy.context.scene.collection.objects.link(o)
    o.location = pos
    o.rotation_euler = (Vector(pos) - Vector(target)).to_track_quat("Z", "Y").to_euler()
    return o


class Camera:
    def __init__(self, lens=60, fstop=2.0):
        cam = bpy.data.cameras.new("cam")
        cam.lens = lens
        cam.sensor_width = 36
        cam.dof.use_dof = True
        cam.dof.aperture_fstop = fstop
        cam.dof.aperture_blades = 9
        cam.clip_end = 20000
        self.data = cam
        self.ob = bpy.data.objects.new("cam", cam)
        bpy.context.scene.collection.objects.link(self.ob)
        bpy.context.scene.camera = self.ob

    def look(self, pos, target, focus=None, lens=None):
        pos, target = Vector(pos), Vector(target)
        self.ob.location = pos
        self.ob.rotation_euler = (pos - target).to_track_quat("Z", "Y").to_euler()
        self.data.dof.focus_distance = (Vector(focus) - pos).length if focus is not None else (target - pos).length
        if lens:
            self.data.lens = lens


def ease(t):
    return t * t * (3 - 2 * t)


def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
