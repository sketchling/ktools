import bpy
from bpy.props import (
    StringProperty, PointerProperty, BoolProperty,
    IntProperty, EnumProperty, CollectionProperty,
)


BAKE_SIZE = 4096
MATERIAL_NAME = "KTools_Projection_Stack"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _uv_name(layer_name):
    return f"KProj_{layer_name}"


def _mod_name(layer_name):
    return f"KProj_{layer_name}"


def _layer_update(self, context):
    """Called when any layer property changes."""
    scene = context.scene
    rebuild_projection_material(scene)
    sync_projection_modifiers(scene)


def _member_objects(scene):
    """Yield all mesh objects marked as projection members."""
    for obj in bpy.data.objects:
        if obj.type == 'MESH' and obj.get("ktools_projection_member", False):
            yield obj


def rebuild_projection_material(scene):
    """Clear and rebuild the shared projection stack material."""
    mat = bpy.data.materials.get(MATERIAL_NAME)
    if mat is None:
        mat = bpy.data.materials.new(name=MATERIAL_NAME)
        mat.use_nodes = True
    else:
        mat.use_nodes = True

    tree = mat.node_tree
    tree.nodes.clear()

    enabled_layers = [l for l in scene.ktools_projection_layers
                      if l.enabled and l.image is not None]

    mat_output = tree.nodes.new("ShaderNodeOutputMaterial")
    mat_output.location = (800, 400)

    if not enabled_layers:
        emission = tree.nodes.new("ShaderNodeEmission")
        emission.inputs['Color'].default_value = (0, 0, 0, 1)
        emission.location = (500, 400)
        tree.links.new(emission.outputs['Emission'], mat_output.inputs['Surface'])
        return mat

    prev_shader_output = None

    for i, layer in enumerate(enabled_layers):
        x_base = i * 400
        y_base = 400

        uv_node = tree.nodes.new("ShaderNodeUVMap")
        uv_node.uv_map = _uv_name(layer.name)
        uv_node.location = (x_base - 300, y_base)
        uv_node.label = f"UV {layer.name}"

        tex_node = tree.nodes.new("ShaderNodeTexImage")
        tex_node.image = layer.image
        tex_node.interpolation = 'Linear'
        tex_node.projection = 'FLAT'
        tex_node.extension = 'CLIP'
        tex_node.location = (x_base - 100, y_base)
        tex_node.label = f"Tex {layer.name}"

        emission = tree.nodes.new("ShaderNodeEmission")
        emission.location = (x_base + 150, y_base - 100)
        emission.label = f"Emit {layer.name}"

        tree.links.new(uv_node.outputs['UV'], tex_node.inputs['Vector'])
        tree.links.new(tex_node.outputs['Color'], emission.inputs['Color'])

        mix_shader = tree.nodes.new("ShaderNodeMixShader")
        mix_shader.location = (x_base + 350, y_base)
        mix_shader.label = f"Mix {layer.name}"

        tree.links.new(tex_node.outputs['Alpha'], mix_shader.inputs['Fac'])

        if prev_shader_output is None:
            # Bottom layer: transparent as input 1
            trans = tree.nodes.new("ShaderNodeBsdfTransparent")
            trans.location = (x_base + 150, y_base + 150)
            tree.links.new(trans.outputs['BSDF'], mix_shader.inputs[1])
        else:
            tree.links.new(prev_shader_output, mix_shader.inputs[1])

        tree.links.new(emission.outputs['Emission'], mix_shader.inputs[2])
        prev_shader_output = mix_shader.outputs['Shader']

    # Connect final mix to output
    mat_output.location = (len(enabled_layers) * 400 + 200, 400)
    tree.links.new(prev_shader_output, mat_output.inputs['Surface'])

    return mat


def sync_projection_modifiers(scene):
    """Sync UV layers and UV Project modifiers on all member objects."""
    layers = scene.ktools_projection_layers

    for obj in _member_objects(scene):
        # Remove all existing KProj_* modifiers
        to_remove = [m for m in obj.modifiers
                     if m.type == 'UV_PROJECT' and m.name.startswith("KProj_")]
        for m in to_remove:
            obj.modifiers.remove(m)

        # Ensure material is assigned
        mat = bpy.data.materials.get(MATERIAL_NAME)
        if mat:
            if mat.name not in [s.name for s in obj.data.materials if s]:
                obj.data.materials.clear()
                obj.data.materials.append(mat)

        # Re-add modifiers in layer order
        for layer in layers:
            if not layer.enabled or layer.camera is None:
                continue

            uv_name = _uv_name(layer.name)

            # Ensure UV layer exists
            if uv_name not in obj.data.uv_layers:
                obj.data.uv_layers.new(name=uv_name)

            mod = obj.modifiers.new(name=_mod_name(layer.name), type='UV_PROJECT')
            mod.uv_layer = uv_name
            mod.projector_count = 1
            mod.projectors[0].object = layer.camera
            mod.aspect_x = scene.render.resolution_x
            mod.aspect_y = scene.render.resolution_y

        # Clean up UV layers for removed layers
        active_uv_names = {_uv_name(l.name) for l in layers}
        stale_uvs = [uv for uv in obj.data.uv_layers
                     if uv.name.startswith("KProj_") and uv.name not in active_uv_names]
        for uv in stale_uvs:
            obj.data.uv_layers.remove(uv)


# ---------------------------------------------------------------------------
# Property Group
# ---------------------------------------------------------------------------

class KTOOLS_ProjectionLayer(bpy.types.PropertyGroup):
    name: StringProperty(name="Name", default="Layer", update=_layer_update)
    camera: PointerProperty(
        name="Camera",
        type=bpy.types.Object,
        poll=lambda self, obj: obj.type == 'CAMERA',
        update=_layer_update,
    )
    image: PointerProperty(
        name="Image",
        type=bpy.types.Image,
        update=_layer_update,
    )
    enabled: BoolProperty(name="Enabled", default=True, update=_layer_update)


# ---------------------------------------------------------------------------
# Operators
# ---------------------------------------------------------------------------

class KTOOLS_OT_add_projection_layer(bpy.types.Operator):
    bl_idname = "ktools.add_projection_layer"
    bl_label = "Add Projection Layer"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        scene = context.scene
        layer = scene.ktools_projection_layers.add()
        # Generate unique name
        idx = len(scene.ktools_projection_layers) - 1
        layer.name = f"Layer_{idx}"
        scene.ktools_projection_layer_index = idx
        rebuild_projection_material(scene)
        sync_projection_modifiers(scene)
        return {"FINISHED"}


class KTOOLS_OT_remove_projection_layer(bpy.types.Operator):
    bl_idname = "ktools.remove_projection_layer"
    bl_label = "Remove Projection Layer"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return len(context.scene.ktools_projection_layers) > 0

    def execute(self, context):
        scene = context.scene
        idx = scene.ktools_projection_layer_index
        layer = scene.ktools_projection_layers[idx]
        uv_name = _uv_name(layer.name)

        # Clean UV layers and modifiers from member objects
        for obj in _member_objects(scene):
            mod = obj.modifiers.get(_mod_name(layer.name))
            if mod:
                obj.modifiers.remove(mod)
            uv = obj.data.uv_layers.get(uv_name)
            if uv:
                obj.data.uv_layers.remove(uv)

        scene.ktools_projection_layers.remove(idx)
        scene.ktools_projection_layer_index = min(
            idx, len(scene.ktools_projection_layers) - 1)

        rebuild_projection_material(scene)
        sync_projection_modifiers(scene)
        return {"FINISHED"}


class KTOOLS_OT_move_projection_layer(bpy.types.Operator):
    bl_idname = "ktools.move_projection_layer"
    bl_label = "Move Projection Layer"
    bl_options = {"REGISTER", "UNDO"}

    direction: EnumProperty(
        items=[('UP', "Up", ""), ('DOWN', "Down", "")],
        default='UP',
    )

    @classmethod
    def poll(cls, context):
        return len(context.scene.ktools_projection_layers) > 1

    def execute(self, context):
        scene = context.scene
        idx = scene.ktools_projection_layer_index
        layers = scene.ktools_projection_layers

        if self.direction == 'UP' and idx > 0:
            layers.move(idx, idx - 1)
            scene.ktools_projection_layer_index = idx - 1
        elif self.direction == 'DOWN' and idx < len(layers) - 1:
            layers.move(idx, idx + 1)
            scene.ktools_projection_layer_index = idx + 1
        else:
            return {"CANCELLED"}

        rebuild_projection_material(scene)
        sync_projection_modifiers(scene)
        return {"FINISHED"}


class KTOOLS_OT_assign_projection_objects(bpy.types.Operator):
    bl_idname = "ktools.assign_projection_objects"
    bl_label = "Assign Objects to Projection"
    bl_description = "Mark selected meshes as projection members"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return any(obj.type == 'MESH' for obj in context.selected_objects)

    def execute(self, context):
        scene = context.scene
        count = 0
        for obj in context.selected_objects:
            if obj.type == 'MESH':
                obj["ktools_projection_member"] = True
                count += 1

        rebuild_projection_material(scene)
        sync_projection_modifiers(scene)
        self.report({'INFO'}, f"Assigned {count} objects to projection")
        return {"FINISHED"}


class KTOOLS_OT_remove_projection_objects(bpy.types.Operator):
    bl_idname = "ktools.remove_projection_objects"
    bl_label = "Remove Objects from Projection"
    bl_description = "Unmark selected meshes and strip all projection data"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return any(
            obj.type == 'MESH' and obj.get("ktools_projection_member", False)
            for obj in context.selected_objects
        )

    def execute(self, context):
        count = 0
        mat = bpy.data.materials.get(MATERIAL_NAME)
        for obj in context.selected_objects:
            if obj.type != 'MESH' or not obj.get("ktools_projection_member", False):
                continue

            # Remove all KProj_* modifiers
            to_remove = [m for m in obj.modifiers
                         if m.type == 'UV_PROJECT' and m.name.startswith("KProj_")]
            for m in to_remove:
                obj.modifiers.remove(m)

            # Remove all KProj_* UV layers
            stale_uvs = [uv for uv in obj.data.uv_layers
                         if uv.name.startswith("KProj_")]
            for uv in stale_uvs:
                obj.data.uv_layers.remove(uv)

            # Remove projection material
            if mat:
                for i, slot_mat in enumerate(obj.data.materials):
                    if slot_mat == mat:
                        obj.data.materials.pop(index=i)
                        break

            del obj["ktools_projection_member"]
            count += 1

        self.report({'INFO'}, f"Removed {count} objects from projection")
        return {"FINISHED"}


class KTOOLS_OT_setup_projection_shader(bpy.types.Operator):
    bl_idname = "ktools.setup_projection_shader"
    bl_label = "Setup Projection Shader"
    bl_description = "Create a camera projection layer and assign selected meshes"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        scene = context.scene
        selected = context.selected_objects

        # Find or create camera
        cam_obj = None
        meshes = []
        for obj in selected:
            if obj.type == 'CAMERA' and cam_obj is None:
                cam_obj = obj
            elif obj.type == 'MESH':
                meshes.append(obj)

        if not cam_obj:
            cam_data = bpy.data.cameras.new(name='projcam')
            cam_obj = bpy.data.objects.new("projcam", cam_data)
            scene.collection.objects.link(cam_obj)

        # Add a new layer
        layer = scene.ktools_projection_layers.add()
        idx = len(scene.ktools_projection_layers) - 1
        layer.name = f"Layer_{idx}"
        layer.camera = cam_obj
        scene.ktools_projection_layer_index = idx

        # Mark meshes as members
        for obj in meshes:
            obj["ktools_projection_member"] = True

        rebuild_projection_material(scene)
        sync_projection_modifiers(scene)

        self.report({'INFO'},
                    f"Projection layer added with camera '{cam_obj.name}', "
                    f"assigned {len(meshes)} objects")
        return {"FINISHED"}


class KTOOLS_OT_bake_projection(bpy.types.Operator):
    bl_idname = "ktools.bake_projection"
    bl_label = "Bake Projection to Texture"
    bl_description = ("Bake the projection stack to a 4K texture, removing "
                      "all projection modifiers and replacing the shader")
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return any(
            obj.type == 'MESH'
            and obj.get("ktools_projection_member", False)
            and obj.active_material
            and any(m.type == 'UV_PROJECT' and m.name.startswith("KProj_")
                    for m in obj.modifiers)
            for obj in context.selected_objects
        )

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(
            self, event,
            message="This will flatten the projection stack into a baked texture. Continue?")

    def _bake_object(self, context, obj):
        """Prepare UVs, bake, replace material, and clean up a single object."""
        scene = context.scene
        uv_mode = scene.ktools_bake_uv_mode

        # --- Resolve bake UV layer ----------------------------------------
        if uv_mode == 'PROJECTED':
            # Pick the first KProj_* UV layer and rename it for baking
            bake_uv = None
            for uv in obj.data.uv_layers:
                if uv.name.startswith("KProj_"):
                    bake_uv = uv
                    break
            if bake_uv is None:
                self.report({'WARNING'},
                            f"'{obj.name}': no projection UV found, skipping")
                return False
            # Apply the UV Project modifiers so the projected coords are
            # written into the UV layer, then we can bake from them.
            proj_mods = [m for m in obj.modifiers
                         if m.type == 'UV_PROJECT' and m.name.startswith("KProj_")]
            for m in proj_mods:
                with context.temp_override(object=obj):
                    bpy.ops.object.modifier_apply(modifier=m.name)
            bake_uv.active = True

        elif uv_mode == 'AUTO':
            # Create a fresh smart-projected UV map
            bake_uv = obj.data.uv_layers.get("KTools_BakeUV")
            if bake_uv is None:
                bake_uv = obj.data.uv_layers.new(name="KTools_BakeUV")
            bake_uv.active = True
            context.view_layer.objects.active = obj
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.uv.smart_project(angle_limit=1.15192)
            bpy.ops.object.mode_set(mode='OBJECT')

        else:  # 'EXISTING'
            bake_uv = None
            for uv in obj.data.uv_layers:
                if not uv.name.startswith("KProj_"):
                    bake_uv = uv
                    break
            if bake_uv is None:
                self.report({'WARNING'},
                            f"'{obj.name}': no existing non-projection UV, skipping")
                return False
            bake_uv.active = True

        # --- Bake ----------------------------------------------------------
        img_name = f"{obj.name}_baked_projection"
        bake_img = bpy.data.images.new(
            name=img_name, width=BAKE_SIZE, height=BAKE_SIZE, alpha=True)

        mat = obj.active_material
        tree = mat.node_tree
        bake_node = tree.nodes.new("ShaderNodeTexImage")
        bake_node.image = bake_img
        bake_node.location = (-600, 0)
        bake_node.label = "Bake Target"
        for n in tree.nodes:
            n.select = False
        bake_node.select = True
        tree.nodes.active = bake_node

        context.view_layer.objects.active = obj
        bpy.ops.object.bake(type='EMIT')

        # --- Replace material with baked result ----------------------------
        new_mat = bpy.data.materials.new(name=f"{obj.name}_Baked")
        new_mat.use_nodes = True
        new_tree = new_mat.node_tree
        new_tree.nodes.clear()

        tex_node = new_tree.nodes.new("ShaderNodeTexImage")
        tex_node.image = bake_img
        tex_node.location = (-300, 300)

        emission_node = new_tree.nodes.new("ShaderNodeEmission")
        emission_node.location = (100, 300)

        output_node = new_tree.nodes.new("ShaderNodeOutputMaterial")
        output_node.location = (400, 300)

        new_tree.links.new(tex_node.outputs['Color'], emission_node.inputs['Color'])
        new_tree.links.new(emission_node.outputs['Emission'], output_node.inputs['Surface'])

        obj.data.materials.clear()
        obj.data.materials.append(new_mat)

        # --- Clean up projection artefacts ---------------------------------
        # Remove remaining KProj_* modifiers (PROJECTED mode already applied them)
        remaining_mods = [m for m in obj.modifiers
                          if m.type == 'UV_PROJECT' and m.name.startswith("KProj_")]
        for m in remaining_mods:
            obj.modifiers.remove(m)

        # Remove projection UV layers
        proj_uvs = [uv for uv in obj.data.uv_layers
                    if uv.name.startswith("KProj_")]
        for uv in proj_uvs:
            obj.data.uv_layers.remove(uv)

        if "ktools_projection_member" in obj:
            del obj["ktools_projection_member"]

        return True

    def execute(self, context):
        scene = context.scene
        prev_engine = scene.render.engine
        scene.render.engine = 'CYCLES'

        # Collect projection member meshes from selection
        members = [
            obj for obj in context.selected_objects
            if obj.type == 'MESH'
            and obj.get("ktools_projection_member", False)
            and obj.active_material
            and any(m.type == 'UV_PROJECT' and m.name.startswith("KProj_")
                    for m in obj.modifiers)
        ]

        if not members:
            scene.render.engine = prev_engine
            self.report({'WARNING'}, "No valid projection members selected")
            return {"CANCELLED"}

        # Deselect everything, then select only members
        bpy.ops.object.select_all(action='DESELECT')
        for obj in members:
            obj.select_set(True)
        context.view_layer.objects.active = members[0]

        do_join = scene.ktools_bake_join and len(members) > 1

        if do_join:
            bpy.ops.object.join()
            target = context.view_layer.objects.active
            ok = self._bake_object(context, target)
            scene.render.engine = prev_engine
            if ok:
                self.report({'INFO'},
                            f"Baked projection on '{target.name}' "
                            f"(joined {len(members)} objects)")
            return {"FINISHED"}

        # Bake each object individually
        baked = 0
        for obj in list(members):
            if self._bake_object(context, obj):
                baked += 1

        scene.render.engine = prev_engine
        self.report({'INFO'}, f"Baked projection on {baked} objects")
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

class KTOOLS_UL_projection_layers(bpy.types.UIList):
    bl_idname = "KTOOLS_UL_projection_layers"

    def draw_item(self, context, layout, data, item, icon, active_data,
                  active_property, index):
        layer = item
        if self.layout_type in {'DEFAULT', 'COMPACT'}:
            row = layout.row(align=True)
            row.prop(layer, "enabled", text="", icon='CHECKBOX_HLT' if layer.enabled else 'CHECKBOX_DEHLT')
            row.prop(layer, "name", text="", emboss=False)
            if layer.camera:
                row.label(text="", icon='CAMERA_DATA')
        elif self.layout_type == 'GRID':
            layout.alignment = 'CENTER'
            layout.label(text=layer.name)

    def filter_items(self, context, data, propname):
        items = getattr(data, propname)
        count = len(items)
        # No filtering, show all items
        flt_flags = [self.bitflag_filter_item] * count
        # Reverse display order so top layer appears at top of list
        flt_neworder = list(range(count - 1, -1, -1))
        return flt_flags, flt_neworder


class KTOOLS_PT_projection_layers(bpy.types.Panel):
    bl_idname = "KTOOLS_PT_projection_layers"
    bl_label = "Projection Layers"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "KTools"

    def draw(self, context):
        layout = self.layout
        scene = context.scene

        row = layout.row()
        row.template_list(
            "KTOOLS_UL_projection_layers", "",
            scene, "ktools_projection_layers",
            scene, "ktools_projection_layer_index",
            rows=3,
        )

        col = row.column(align=True)
        col.operator("ktools.add_projection_layer", icon='ADD', text="")
        col.operator("ktools.remove_projection_layer", icon='REMOVE', text="")
        col.separator()
        # Arrows are flipped: visual "up" = data "down" due to reversed display
        op = col.operator("ktools.move_projection_layer", icon='TRIA_UP', text="")
        op.direction = 'DOWN'
        op = col.operator("ktools.move_projection_layer", icon='TRIA_DOWN', text="")
        op.direction = 'UP'

        # Active layer details
        if scene.ktools_projection_layers:
            layer = scene.ktools_projection_layers[scene.ktools_projection_layer_index]
            box = layout.box()
            box.prop(layer, "camera")
            box.prop(layer, "image")

        layout.separator()
        row = layout.row(align=True)
        row.operator("ktools.assign_projection_objects", icon='ADD')
        row.operator("ktools.remove_projection_objects", icon='REMOVE')

        layout.separator()
        box = layout.box()
        box.label(text="Bake Settings")
        box.prop(scene, "ktools_bake_join")
        box.prop(scene, "ktools_bake_uv_mode", text="")
        box.operator("ktools.bake_projection", icon='RENDER_STILL')


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

classes = (
    KTOOLS_ProjectionLayer,
    KTOOLS_OT_add_projection_layer,
    KTOOLS_OT_remove_projection_layer,
    KTOOLS_OT_move_projection_layer,
    KTOOLS_OT_assign_projection_objects,
    KTOOLS_OT_remove_projection_objects,
    KTOOLS_OT_setup_projection_shader,
    KTOOLS_OT_bake_projection,
    KTOOLS_UL_projection_layers,
    KTOOLS_PT_projection_layers,
)
