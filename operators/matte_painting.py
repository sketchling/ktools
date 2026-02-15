import bpy


UV_LAYER_NAME = "KTools_Projection"


class KTOOLS_OT_setup_projection_shader(bpy.types.Operator):
    bl_idname = "ktools.setup_projection_shader"
    bl_label = "Setup Projection Shader"
    bl_description = "Create a camera projection shader for matte painting"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        selected_objects = context.selected_objects
        projcam_object = None

        for obj in selected_objects:
            if obj.type == 'CAMERA':
                projcam_object = obj
                break

        if not projcam_object:
            projcam_data = bpy.data.cameras.new(name='projcam')
            projcam_object = bpy.data.objects.new("projcam", projcam_data)
            context.scene.collection.objects.link(projcam_object)

        # Material with a simple Principled BSDF driven by the projected UVs
        mat = bpy.data.materials.new(name="Projection_Shader")
        mat.use_nodes = True
        tree = mat.node_tree
        for node in tree.nodes:
            tree.nodes.remove(node)

        image_texture = tree.nodes.new("ShaderNodeTexImage")
        image_texture.interpolation = 'Linear'
        image_texture.projection = 'FLAT'
        image_texture.extension = 'CLIP'
        image_texture.location = (-300, 300)

        uv_map = tree.nodes.new("ShaderNodeUVMap")
        uv_map.uv_map = UV_LAYER_NAME
        uv_map.location = (-500, 300)

        principled = tree.nodes.new("ShaderNodeBsdfPrincipled")
        principled.location = (100, 300)

        trans_bsdf = tree.nodes.new("ShaderNodeBsdfTransparent")
        trans_bsdf.location = (100, 500)

        mix_shader = tree.nodes.new("ShaderNodeMixShader")
        mix_shader.location = (400, 400)

        mat_output = tree.nodes.new("ShaderNodeOutputMaterial")
        mat_output.location = (600, 400)

        links = [
            (uv_map.outputs['UV'], image_texture.inputs['Vector']),
            (image_texture.outputs['Color'], principled.inputs['Base Color']),
            (image_texture.outputs['Alpha'], mix_shader.inputs['Fac']),
            (trans_bsdf.outputs['BSDF'], mix_shader.inputs[1]),
            (principled.outputs['BSDF'], mix_shader.inputs[2]),
            (mix_shader.outputs['Shader'], mat_output.inputs['Surface']),
        ]
        for link in links:
            tree.links.new(*link)

        # Apply to each selected mesh: add UV layer, UV Project modifier, material
        assigned = 0
        for obj in selected_objects:
            if obj.type != 'MESH':
                continue

            # Ensure the projection UV layer exists
            if UV_LAYER_NAME not in obj.data.uv_layers:
                obj.data.uv_layers.new(name=UV_LAYER_NAME)

            # Add UV Project modifier (or reuse existing one)
            mod = None
            for m in obj.modifiers:
                if m.type == 'UV_PROJECT' and m.name == 'KTools_Projection':
                    mod = m
                    break
            if mod is None:
                mod = obj.modifiers.new(name='KTools_Projection', type='UV_PROJECT')

            mod.uv_layer = UV_LAYER_NAME
            mod.projector_count = 1
            mod.projectors[0].object = projcam_object
            mod.aspect_x = context.scene.render.resolution_x
            mod.aspect_y = context.scene.render.resolution_y

            obj.data.materials.clear()
            obj.data.materials.append(mat)
            assigned += 1

        self.report({'INFO'}, f"Projection shader created, assigned to {assigned} objects")
        return {"FINISHED"}


classes = (
    KTOOLS_OT_setup_projection_shader,
)
