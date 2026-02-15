# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTIBILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <http://www.gnu.org/licenses/>.

bl_info = {
    "name": "Ktools",
    "author": "Kim Taylor",
    "description": "Concept art, matte painting, and compositing tools",
    "blender": (4, 1, 0),
    "version": (4, 0, 0),
    "location": "3D View > K key, Compositor > K key",
    "category": "3D View",
}

import bpy

from .operators import concept_art, compositing, cryptomatte, matte_painting, nuke_export
from . import menus

_all_classes = (
    concept_art.classes
    + compositing.classes
    + cryptomatte.classes
    + matte_painting.classes
    + nuke_export.classes
    + menus.classes
)

_register, _unregister = bpy.utils.register_classes_factory(_all_classes)

addon_keymaps = []


def register():
    _register()
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        km = kc.keymaps.new(name='3D View', space_type='VIEW_3D')
        kmi = km.keymap_items.new('wm.call_menu_pie', 'K', 'PRESS')
        kmi.properties.name = 'KTOOLS_MT_main_pie'
        addon_keymaps.append((km, kmi))

        km = kc.keymaps.new(name='Node Editor', space_type='NODE_EDITOR')
        kmi = km.keymap_items.new('wm.call_menu_pie', 'K', 'PRESS')
        kmi.properties.name = 'KTOOLS_MT_comp_pie'
        addon_keymaps.append((km, kmi))


def unregister():
    for km, kmi in addon_keymaps:
        km.keymap_items.remove(kmi)
    addon_keymaps.clear()
    _unregister()
