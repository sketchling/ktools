import bpy

from ..utils import get_or_create_material

S = 300  # node spacing


def _mat_to_override(material):
    """Create a shader-override view layer prefixed with SO_."""
    bpy.context.scene.render.engine = 'CYCLES'
    vl_name = 'SO_' + material.name
    # Skip if already exists
    if vl_name in bpy.context.scene.view_layers:
        return
    current_view = bpy.context.view_layer
    new_view = bpy.context.scene.view_layers.new(vl_name)
    new_view.material_override = material
    bpy.context.window.view_layer = current_view


# ---------------------------------------------------------------------------
# Shader definitions (data-driven)
# ---------------------------------------------------------------------------

_BW_LIGHT = dict(
    name='CMAT_JUST_BW_LIGHT',
    node_specs=[
        ('lp', 'ShaderNodeLightPath', {'location': (100, 0)}),
        ('cr', 'ShaderNodeValToRGB', {'location': (S, 0)}),
        ('bsdf', 'ShaderNodeBsdfPrincipled', {'location': (S * 2, 0)}),
        ('out', 'ShaderNodeOutputMaterial', {'location': (S * 3, 0)}),
    ],
    link_specs=[
        (('lp', 2), ('cr', 0)),
        (('cr', 'Color'), ('bsdf', 0)),
        (('bsdf', 'BSDF'), ('out', 'Surface')),
    ],
)

_CHEAP_ID = dict(
    name='CMAT_CHEAP_ID_PASS',
    node_specs=[
        ('info', 'ShaderNodeObjectInfo', {'location': (100, 0)}),
        ('norm', 'ShaderNodeVectorMath', {'location': (S, 0), 'operation': 'NORMALIZE'}),
        ('out', 'ShaderNodeOutputMaterial', {'location': (S * 2 - 100, 0)}),
    ],
    link_specs=[
        (('info', 0), ('norm', 'Vector')),
        (('norm', 'Vector'), ('out', 'Surface')),
    ],
)

_FRESNEL = dict(
    name='CMAT_FRESNEL',
    node_specs=[
        ('lw', 'ShaderNodeLayerWeight', {'location': (100, 0), 'inputs': {0: 0.1}}),
        ('out', 'ShaderNodeOutputMaterial', {'location': (S, 0)}),
    ],
    link_specs=[
        (('lw', 0), ('out', 'Surface')),
    ],
)

_WONKY_EDGES = dict(
    name='CMAT_WONKY_EDGES',
    node_specs=[
        ('geo', 'ShaderNodeNewGeometry', {'location': (0, -20)}),
        ('noise', 'ShaderNodeTexNoise', {
            'location': (S, -S),
            'inputs': {'Scale': 2, 'Detail': 1, 'Roughness': 1},
        }),
        ('cr1', 'ShaderNodeValToRGB', {
            'location': (S * 2, -S),
            'color_ramp': [
                (1, 'color', (0.049, 0.049, 0.049, 1)),
                (0, 'position', 0.236),
            ],
        }),
        ('bevel', 'ShaderNodeBevel', {'location': (S * 3 + 100, -S)}),
        ('dot', 'ShaderNodeVectorMath', {'location': (S * 4, 0), 'operation': 'DOT_PRODUCT'}),
        ('cr2', 'ShaderNodeValToRGB', {
            'location': (S * 5, 0),
            'color_ramp': [
                (0, 'color', (1, 1, 1, 1)),
                (1, 'color', (0, 0, 0, 1)),
            ],
        }),
        ('out', 'ShaderNodeOutputMaterial', {'location': (S * 6 + 100, 0)}),
    ],
    link_specs=[
        (('geo', 'Position'), ('noise', 'Vector')),
        (('geo', 'Normal'), ('dot', 0)),
        (('noise', 'Fac'), ('cr1', 'Fac')),
        (('cr1', 'Color'), ('bevel', 'Radius')),
        (('bevel', 'Normal'), ('dot', 1)),
        (('dot', 'Value'), ('cr2', 'Fac')),
        (('cr2', 'Color'), ('out', 'Surface')),
    ],
)

WS = S + 100  # wide spacing for dirty occlusion

_DIRTY_OCC = dict(
    name='CMAT_DIRTY_OCCLUSION',
    node_specs=[
        ('tc', 'ShaderNodeTexCoord', {'location': (0, 0)}),
        ('map', 'ShaderNodeMapping', {
            'location': (S, 0),
            'inputs': {'Scale': (12.6, 16.6, 12.6)},
        }),
        ('n1', 'ShaderNodeTexNoise', {
            'location': (S * 2, 0),
            'inputs': {'Scale': 10, 'Detail': 0, 'Roughness': 1, 'Distortion': 9.47},
        }),
        ('n2', 'ShaderNodeTexNoise', {
            'location': (S * 3, 120),
            'inputs': {'Scale': -2.43, 'Detail': 15, 'Roughness': 1, 'Distortion': 3.15},
        }),
        ('vor', 'ShaderNodeTexVoronoi', {
            'location': (S * 4, 120),
            'inputs': {'Scale': -2.71},
            'feature': 'DISTANCE_TO_EDGE',
        }),
        ('mix', 'ShaderNodeMix', {
            'location': (S * 5, 0),
            'inputs': {0: 0.408},
        }),
        ('cr1', 'ShaderNodeValToRGB', {
            'location': (S * 6, 0),
            'color_ramp': [
                (0, 'position', 0.2),
                (1, 'position', 0.3),
            ],
        }),
        ('ao1', 'ShaderNodeAmbientOcclusion', {'location': (WS + S * 6, 0)}),
        ('ao2', 'ShaderNodeAmbientOcclusion', {
            'location': (WS + S * 6, -120),
            'inputs': {'Distance': 1.09},
        }),
        ('mult', 'ShaderNodeMath', {
            'location': (S * 7 + WS, 0),
            'operation': 'MULTIPLY',
        }),
        ('cr2', 'ShaderNodeValToRGB', {
            'location': (S * 8 + WS, 0),
            'color_ramp': [
                (0, 'color', (1, 1, 1, 1)),
                (0, 'position', 0.073),
                (1, 'position', 0.773),
                (1, 'color', (0, 0, 0, 1)),
            ],
        }),
        ('out', 'ShaderNodeOutputMaterial', {'location': (S * 8 + WS * 2, 0)}),
    ],
    link_specs=[
        (('tc', 'Generated'), ('map', 'Vector')),
        (('map', 'Vector'), ('n1', 'Vector')),
        (('n1', 'Fac'), ('mix', 2)),
        (('n1', 'Color'), ('ao2', 'Color')),
        (('n2', 'Fac'), ('vor', 'Vector')),
        (('vor', 'Distance'), ('mix', 'B')),
        (('mix', 'Result'), ('cr1', 'Fac')),
        (('cr1', 'Color'), ('ao1', 'Distance')),
        (('ao1', 'AO'), ('mult', 0)),
        (('ao2', 'AO'), ('mult', 1)),
        (('mult', 'Value'), ('cr2', 'Fac')),
        (('cr2', 'Color'), ('out', 'Surface')),
    ],
)

_ALL_SHADERS = [_BW_LIGHT, _CHEAP_ID, _FRESNEL, _WONKY_EDGES, _DIRTY_OCC]


# ---------------------------------------------------------------------------
# Operators
# ---------------------------------------------------------------------------

class KTOOLS_OT_render_settings(bpy.types.Operator):
    bl_idname = "ktools.render_settings"
    bl_label = "Concept Render Settings"
    bl_description = "Enable useful render passes for concept art"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        view = context.window.view_layer
        view.use_pass_mist = True
        view.use_pass_position = True
        view.use_pass_normal = True
        view.use_pass_diffuse_direct = True
        view.use_pass_glossy_direct = True
        view.use_pass_ambient_occlusion = True
        view.use_pass_transmission_color = True
        self.report({'INFO'}, "Concept render passes enabled")
        return {"FINISHED"}


class KTOOLS_OT_setup_shaders(bpy.types.Operator):
    bl_idname = "ktools.setup_shaders"
    bl_label = "Create Concept Shaders"
    bl_description = "Create concept art shaders with override view layers"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        scene = context.scene
        scene.render.engine = 'CYCLES'
        scene.cycles.device = 'GPU'
        scene.cycles.samples = 8
        scene.cycles.adaptive_threshold = 1
        scene.cycles.use_denoising = True

        view = context.window.view_layer
        view.use_pass_mist = True
        view.use_pass_position = True
        view.use_pass_normal = True
        view.use_pass_diffuse_direct = True
        view.use_pass_diffuse_color = True
        view.use_pass_glossy_direct = True
        view.use_pass_ambient_occlusion = True
        view.use_pass_transmission_color = True

        # Black world background
        world = bpy.data.worlds.get("World")
        if world and world.node_tree:
            bg = world.node_tree.nodes.get("Background")
            if bg:
                bg.inputs[0].default_value = (0, 0, 0, 1)

        created = 0
        skipped = 0
        for shader_def in _ALL_SHADERS:
            mat, was_created = get_or_create_material(
                shader_def['name'],
                shader_def['node_specs'],
                shader_def['link_specs'],
            )
            if was_created:
                _mat_to_override(mat)
                created += 1
            else:
                skipped += 1

        self.report({'INFO'}, f"Shaders: {created} created, {skipped} already existed")
        return {"FINISHED"}


classes = (
    KTOOLS_OT_render_settings,
    KTOOLS_OT_setup_shaders,
)
