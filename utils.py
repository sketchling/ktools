import bpy


def set_clipboard(text):
    """Copy text to the system clipboard via Blender."""
    bpy.context.window_manager.clipboard = text


def build_material(name, node_specs, link_specs, settings=None):
    """Create a material from a data-driven specification.

    Args:
        name: Material name.
        node_specs: List of (var_name, node_type, {properties}) tuples.
            Properties can include 'location', 'operation', and 'inputs'
            (a dict of input_name/index -> default_value).
        link_specs: List of (output_ref, input_ref) tuples where refs are
            (var_name, output_name_or_index) pairs.
        settings: Optional dict of extra settings to apply per-node as
            {var_name: {attr: value}}.

    Returns:
        The created material.
    """
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    tree = mat.node_tree
    for node in tree.nodes:
        tree.nodes.remove(node)

    nodes = {}
    for spec in node_specs:
        var_name, node_type, props = spec[0], spec[1], spec[2] if len(spec) > 2 else {}
        node = tree.nodes.new(type=node_type)
        nodes[var_name] = node
        if 'location' in props:
            node.location = props['location']
        if 'operation' in props:
            node.operation = props['operation']
        if 'feature' in props:
            node.feature = props['feature']
        if 'inputs' in props:
            for inp_key, val in props['inputs'].items():
                node.inputs[inp_key].default_value = val
        if 'color_ramp' in props:
            for cr_spec in props['color_ramp']:
                idx, attr, val = cr_spec
                elem = node.color_ramp.elements[idx]
                setattr(elem, attr, val)

    if settings:
        for var_name, attrs in settings.items():
            for attr, val in attrs.items():
                setattr(nodes[var_name], attr, val)

    for out_ref, in_ref in link_specs:
        out_node = nodes[out_ref[0]]
        in_node = nodes[in_ref[0]]
        tree.links.new(out_node.outputs[out_ref[1]], in_node.inputs[in_ref[1]])

    return mat


def get_or_create_material(name, node_specs, link_specs, settings=None):
    """Return existing material by name, or create it via build_material."""
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat, False
    return build_material(name, node_specs, link_specs, settings), True
