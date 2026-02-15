import bpy


class KTOOLS_MT_main_pie(bpy.types.Menu):
    bl_idname = "KTOOLS_MT_main_pie"
    bl_label = "Ktools"

    def draw(self, context):
        pie = self.layout.menu_pie()

        col = pie.column(heading='Concept Art Tools')
        col.operator('ktools.render_settings', text='Concept Render Settings', icon='SCENE')
        col.operator('ktools.setup_shaders', text='Create Concept Shaders', icon='SHADING_RENDERED')
        col.separator(factor=2.0)
        col.operator('ktools.setup_render_passes', text='Setup Render Passes', icon='RENDERLAYERS')
        col.separator()
        col.operator('ktools.add_cryptomatte', text='Cryptomatte From Selection', icon='OVERLAY')
        col.operator('ktools.viewlayer_from_shader', text='Viewlayer from Shader', icon='MATERIAL')

        col2 = pie.column(heading='Matte Painting Tools')
        col2.operator('ktools.setup_projection_shader', text='Setup Projection Shader', icon='IMAGE_DATA')
        col2.operator('ktools.bake_projection', text='Bake Projection to Texture', icon='RENDER_STILL')
        col2.separator()
        col2.operator('ktools.export_geo_to_nuke', text='Export Geo and Cams for Nuke', icon='EXPORT')


class KTOOLS_MT_comp_pie(bpy.types.Menu):
    bl_idname = "KTOOLS_MT_comp_pie"
    bl_label = "Ktools Comp"

    def draw(self, context):
        pie = self.layout.menu_pie()
        pie.operator('ktools.setup_render_passes', text='Setup Render Passes', icon='NODE_COMPOSITING')
        pie.operator('ktools.clear_comp_nodes', text='Clear Comp Nodes', icon='PANEL_CLOSE')
        pie.operator('ktools.viewlayer_from_shader', text='Viewlayer from Shader')


classes = (
    KTOOLS_MT_main_pie,
    KTOOLS_MT_comp_pie,
)
