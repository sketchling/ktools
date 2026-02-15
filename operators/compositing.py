import bpy


class KTOOLS_OT_setup_render_passes(bpy.types.Operator):
    bl_idname = "ktools.setup_render_passes"
    bl_label = "Setup Render Passes"
    bl_description = "Set up render layer nodes and file output in the compositor"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        scene = context.scene
        scene.use_nodes = True
        node_tree = scene.node_tree

        file_out = node_tree.nodes.new("CompositorNodeOutputFile")

        # Fix render filepath if still at default on a saved file
        if scene.render.filepath == '/tmp\\' and bpy.data.is_saved:
            scene.render.filepath = bpy.path.abspath('//')
        file_out.base_path = scene.render.filepath
        file_out.format.file_format = 'PNG'
        file_out.format.color_depth = '16'
        file_out.format.color_mode = 'RGBA'

        y = 0
        file_out.location.x = 400
        file_out.location.y = 600

        # Remove the default first slot
        file_out.file_slots.remove(file_out.inputs[0])

        for i, view_layer in enumerate(scene.view_layers):
            x_offset = 0
            render_layers = node_tree.nodes.new("CompositorNodeRLayers")
            render_layers.layer = view_layer.name

            for output in render_layers.outputs:
                if not output.enabled:
                    continue
                if any(skip in output.name for skip in ('Crypto', 'Alpha', 'Noisy')):
                    continue

                if 'SO_' in view_layer.name:
                    x_offset = -350
                    if 'Image' in output.name:
                        slot = file_out.file_slots.new(view_layer.name)
                        node_tree.links.new(output, slot)
                else:
                    slot = file_out.file_slots.new(output.name)
                    node_tree.links.new(output, slot)
                    y += 100
                    x_offset = 0

            if i == 1:
                y -= 300
            render_layers.location.x = x_offset
            render_layers.location.y = y
            y -= 50
            if x_offset != 0:
                render_layers.hide = True

        # Hook up existing cryptomatte nodes
        for node in node_tree.nodes:
            if node.name.startswith('Crypto'):
                slot = file_out.file_slots.new(node.name)
                node_tree.links.new(node.outputs[1], slot)

        self.report({'INFO'}, "Render passes set up in compositor")
        return {"FINISHED"}


class KTOOLS_OT_clear_comp_nodes(bpy.types.Operator):
    bl_idname = "ktools.clear_comp_nodes"
    bl_label = "Clear Comp Nodes"
    bl_description = "Remove all compositor nodes except Cryptomatte"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        node_tree = context.scene.node_tree
        if not node_tree:
            self.report({'WARNING'}, "No compositor node tree")
            return {"CANCELLED"}
        removed = 0
        for node in list(node_tree.nodes):
            if not node.name.startswith('Crypto'):
                node_tree.nodes.remove(node)
                removed += 1
        self.report({'INFO'}, f"Removed {removed} compositor nodes")
        return {"FINISHED"}


class KTOOLS_OT_viewlayer_from_shader(bpy.types.Operator):
    bl_idname = "ktools.viewlayer_from_shader"
    bl_label = "Viewlayer from Shader"
    bl_description = "Create a shader-override view layer from the active material"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return (context.selected_objects and
                any(obj.type == "MESH" and obj.active_material
                    for obj in context.selected_objects))

    def execute(self, context):
        for obj in context.selected_objects:
            if obj.type == "MESH" and obj.active_material:
                material = obj.active_material
                new_name = 'C_' + material.name
                vl_name = 'SO_' + new_name

                # Check for existing view layer
                if vl_name in context.scene.view_layers:
                    self.report({'WARNING'}, f"View layer '{vl_name}' already exists")
                    return {"CANCELLED"}

                new_material = material.copy()
                new_material.name = new_name
                new_view = context.scene.view_layers.new(vl_name)
                new_view.material_override = new_material
                self.report({'INFO'}, f"Created view layer '{vl_name}'")
                return {"FINISHED"}

        self.report({'WARNING'}, "No mesh with material selected")
        return {"CANCELLED"}


classes = (
    KTOOLS_OT_setup_render_passes,
    KTOOLS_OT_clear_comp_nodes,
    KTOOLS_OT_viewlayer_from_shader,
)
