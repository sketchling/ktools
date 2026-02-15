import math
import os

import bpy

from ..utils import set_clipboard


class KTOOLS_OT_copy_camera_to_nuke(bpy.types.Operator):
    bl_idname = "ktools.copy_camera_to_nuke"
    bl_label = "Copy Camera to Nuke"
    bl_description = "Copy the active camera to Nuke format on the clipboard"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.scene.camera is not None

    def execute(self, context):
        cam_obj = context.scene.camera
        cam_data = cam_obj.data

        # Read actual camera properties
        haperture = cam_data.sensor_width
        vaperture = cam_data.sensor_height
        focal = cam_data.lens
        fstop = cam_data.dof.aperture_fstop
        near = cam_data.clip_start
        far = cam_data.clip_end

        # Convert rotation from Blender (RHS X-Y-Z) to Nuke (LHS Z-Y-X)
        euler = cam_obj.rotation_euler
        cam_rotation = (
            90 - math.degrees(euler[0]),
            math.degrees(euler[2]),
            math.degrees(euler[1]) * -1,
        )

        cam = (
            'Camera {\n'
            ' translate {'
            f'{cam_obj.location[0]} {cam_obj.location[2]} {cam_obj.location[1] * -1}'
            '}\n'
            ' rot_order XYZ'
            ' rotate {'
            f'{-cam_rotation[0]} {cam_rotation[1]} {cam_rotation[2]}'
            '}\n'
            f' haperture {haperture}\n'
            f' vaperture {vaperture}\n'
            f' focal {focal}\n'
            f' near {near}\n'
            f' far {far}\n'
            f' fstop {fstop}\n'
            f' name {cam_obj.name}\n'
            '}\n'
        )

        set_clipboard(cam)
        self.report({'INFO'}, f"Camera '{cam_obj.name}' copied to clipboard (Nuke format)")
        return {"FINISHED"}


class KTOOLS_OT_export_geo_to_nuke(bpy.types.Operator):
    bl_idname = "ktools.export_geo_to_nuke"
    bl_label = "Export Geo to Nuke"
    bl_description = "Export selected geometry and cameras as Alembic for Nuke"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(context.selected_objects)

    def execute(self, context):
        if not bpy.data.is_saved:
            self.report({'ERROR'}, "File must be saved before exporting")
            return {"CANCELLED"}

        prefix = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
        file_name = prefix + '_proj_cam_and_geo.abc'
        file_path = os.path.join(os.path.dirname(bpy.data.filepath), file_name)

        selected_objects = list(context.selected_objects)
        bpy.ops.object.select_all(action='DESELECT')

        exportable = [obj for obj in selected_objects
                      if obj.type in {'MESH', 'CURVE', 'CAMERA'}]
        for obj in exportable:
            obj.select_set(True)

        bpy.ops.wm.alembic_export(
            filepath=file_path,
            selected=True,
            visible_objects_only=True,
            flatten=True,
            curves_as_mesh=True,
            start=1,
            end=1,
        )

        # Restore selection
        for obj in selected_objects:
            obj.select_set(True)

        set_clipboard(file_path)
        self.report({'INFO'}, f"Exported to {file_path} (path copied)")
        return {"FINISHED"}


classes = (
    KTOOLS_OT_copy_camera_to_nuke,
    KTOOLS_OT_export_geo_to_nuke,
)
