import bpy


GEOMETRY_TYPES = {'MESH', 'CURVE', 'FONT', 'SURFACE'}


class KTOOLS_OT_add_cryptomatte(bpy.types.Operator):
    bl_idname = "ktools.add_cryptomatte"
    bl_label = "Cryptomatte from Selection"
    bl_description = "Create a Cryptomatte node from selected objects"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(context.selected_objects)

    def execute(self, context):
        scene = context.scene
        scene.use_nodes = True
        node_tree = scene.node_tree

        object_names = [obj.name for obj in context.selected_objects
                        if obj.type in GEOMETRY_TYPES]
        if not object_names:
            self.report({'WARNING'}, "No geometry objects selected")
            return {"CANCELLED"}

        node = node_tree.nodes.new('CompositorNodeCryptomatteV2')
        node.matte_id = ','.join(object_names)
        self.report({'INFO'}, f"Cryptomatte created with {len(object_names)} objects")
        return {"FINISHED"}


classes = (
    KTOOLS_OT_add_cryptomatte,
)
