"""Non-destructive cinematic rig creation and removal."""

import math

import bpy
from mathutils import Matrix, Vector

from .analysis import RIG_TAG


COLLECTION_NAME = "CINE_Lighting_Rig"
WORLD_NAME = "CINE_Lighting_World"


def _srgb_channel_to_linear(value):
    if value <= 0.04045:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


def srgb_to_linear(color):
    return tuple(_srgb_channel_to_linear(channel) for channel in color)


def _safe_pointer(pointer):
    try:
        return pointer if pointer and pointer.name else None
    except ReferenceError:
        return None


def _remove_collection(scene, collection):
    collection = _safe_pointer(collection)
    if collection is None:
        return

    data_blocks = []
    for obj in list(collection.all_objects):
        if obj.get(RIG_TAG, False):
            if obj.data:
                data_blocks.append(obj.data)
            bpy.data.objects.remove(obj, do_unlink=True)
        elif collection in obj.users_collection and scene.collection not in obj.users_collection:
            # Preserve anything the user may have manually placed in our
            # collection instead of assuming ownership from location alone.
            scene.collection.objects.link(obj)

    for child in list(collection.children):
        if child not in scene.collection.children:
            scene.collection.children.link(child)
    bpy.data.collections.remove(collection)

    for data in data_blocks:
        if data.users:
            continue
        if isinstance(data, bpy.types.Light):
            bpy.data.lights.remove(data)


def _find_tagged_collections(scene):
    descendants = []

    def visit(parent):
        for child in parent.children:
            descendants.append(child)
            visit(child)

    visit(scene.collection)
    return [
        collection
        for collection in bpy.data.collections
        if collection.get(RIG_TAG, False)
        and collection in descendants
    ]


def _restore_muted_lights(settings):
    for item in settings.muted_lights:
        obj = _safe_pointer(item.object)
        if obj:
            obj.hide_render = item.hide_render
            obj.hide_viewport = item.hide_viewport
    settings.muted_lights.clear()


def _restore_color_management(scene, settings):
    if not settings.color_management_changed:
        return
    view = scene.view_settings
    try:
        if settings.saved_view_transform:
            view.view_transform = settings.saved_view_transform
        if settings.saved_look:
            view.look = settings.saved_look
        view.exposure = settings.saved_exposure
        view.gamma = settings.saved_gamma
    except (TypeError, ValueError):
        pass
    settings.color_management_changed = False


def cleanup_generated(scene, settings, restore_scene=True):
    """Delete extension-owned data and optionally restore the pre-rig scene."""
    _restore_muted_lights(settings)

    collections = []
    pointer_collection = _safe_pointer(settings.rig_collection)
    if pointer_collection:
        collections.append(pointer_collection)
    for collection in _find_tagged_collections(scene):
        if collection not in collections:
            collections.append(collection)
    for collection in collections:
        _remove_collection(scene, collection)

    generated_world = _safe_pointer(settings.generated_world)
    if generated_world:
        if scene.world == generated_world:
            scene.world = _safe_pointer(settings.original_world) if restore_scene else None
        if generated_world.users == 0:
            bpy.data.worlds.remove(generated_world)

    if restore_scene:
        # Only restore the original when our generated world was still in use.
        # A world selected manually after applying the rig remains untouched.
        _restore_color_management(scene, settings)
        settings.original_world = None
        settings.rig_active = False
        settings.active_preset_label = ""

    settings.generated_world = None
    settings.rig_collection = None


def _remember_scene_state(scene, settings):
    if settings.rig_active:
        return
    settings.original_world = scene.world
    view = scene.view_settings
    settings.saved_view_transform = view.view_transform
    settings.saved_look = view.look
    settings.saved_exposure = view.exposure
    settings.saved_gamma = view.gamma


def _available_enum_identifiers(rna_owner, property_name):
    try:
        prop = rna_owner.bl_rna.properties[property_name]
        return [item.identifier for item in prop.enum_items]
    except (KeyError, AttributeError):
        return []


def _apply_color_management(scene, settings, preset):
    if not settings.use_color_management:
        # The option may have been disabled between two applications. In that
        # case remove the previous cinematic look immediately, while keeping
        # the originally captured values available for future applications.
        if settings.color_management_changed:
            view = scene.view_settings
            try:
                if settings.saved_view_transform:
                    view.view_transform = settings.saved_view_transform
                if settings.saved_look:
                    view.look = settings.saved_look
                view.exposure = settings.saved_exposure
                view.gamma = settings.saved_gamma
            except (TypeError, ValueError):
                pass
            settings.color_management_changed = False
        return
    view = scene.view_settings
    transforms = _available_enum_identifiers(view, "view_transform")
    if "AgX" in transforms:
        try:
            view.view_transform = "AgX"
        except TypeError:
            pass

    looks = _available_enum_identifiers(view, "look")
    preferred = next(
        (item for item in looks if "Medium High Contrast" in item),
        next((item for item in looks if "Medium High" in item), None),
    )
    if preferred:
        try:
            view.look = preferred
        except TypeError:
            pass
    view.exposure = preset.get("exposure", 0.0)
    settings.color_management_changed = True


def _build_world(scene, settings, preset, intensity):
    original = _safe_pointer(settings.original_world)
    world = original.copy() if original else bpy.data.worlds.new(WORLD_NAME)
    world.name = WORLD_NAME
    world[RIG_TAG] = True
    settings.generated_world = world
    world.use_nodes = True

    tree = world.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputWorld")
    output.location = (260.0, 0.0)
    background = tree.nodes.new("ShaderNodeBackground")
    background.location = (0.0, 0.0)
    color = srgb_to_linear(preset["world_color"])
    background.inputs["Color"].default_value = (*color, 1.0)
    background.inputs["Strength"].default_value = preset["world_strength"] * math.sqrt(intensity)
    tree.links.new(background.outputs["Background"], output.inputs["Surface"])
    world.color = color
    scene.world = world


def _rotate_horizontal(vector, radians):
    return Matrix.Rotation(radians, 4, "Z") @ vector


def _aim_at(obj, target):
    direction = target - obj.location
    if direction.length_squared > 1.0e-8:
        obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def _scaled_energy(light_type, authored_energy, radius, intensity):
    if light_type == "SUN":
        return authored_energy * intensity
    area_scale = max(0.25, min(radius * radius, 10000.0))
    return authored_energy * area_scale * intensity


def _create_light(collection, root, preset_label, spec, analysis, settings):
    role = spec["role"]
    light_type = spec["type"]
    data = bpy.data.lights.new(f"CINE_{role}_{preset_label}", type=light_type)
    data[RIG_TAG] = True
    data.color = srgb_to_linear(spec["color"])
    data.energy = _scaled_energy(light_type, spec["energy"], analysis["radius"], settings.intensity)
    data.use_shadow = True

    radius = analysis["radius"]
    if light_type == "AREA":
        data.shape = "DISK"
        data.size = max(0.1, radius * spec.get("size", 1.5))
    elif light_type == "SUN":
        data.angle = spec.get("angle", math.radians(6.0))
    elif light_type == "POINT":
        data.shadow_soft_size = max(0.01, radius * spec.get("radius", 0.1))

    obj = bpy.data.objects.new(f"CINE {role.title()} — {preset_label}", data)
    obj[RIG_TAG] = True
    obj["cine_role"] = role
    collection.objects.link(obj)
    obj.parent = root

    # The key-angle control rotates the entire authored layout around camera.
    authored_key = math.radians(35.0)
    azimuth = math.radians(spec.get("azimuth", 0.0)) + settings.key_angle - authored_key
    horizontal = _rotate_horizontal(analysis["toward_camera"], azimuth)
    distance = radius * spec.get("distance", 2.2)
    elevation = radius * spec.get("elevation", 0.8)
    obj.location = analysis["center"] + (horizontal * distance) + Vector((0.0, 0.0, elevation))
    _aim_at(obj, analysis["center"])
    return obj


def _create_collection(scene, analysis, preset_label):
    collection = bpy.data.collections.new(COLLECTION_NAME)
    collection[RIG_TAG] = True
    try:
        collection.color_tag = "COLOR_05"
    except (TypeError, AttributeError):
        pass
    scene.collection.children.link(collection)

    root = bpy.data.objects.new(f"CINE Rig — {preset_label}", None)
    root[RIG_TAG] = True
    root["cine_preset"] = preset_label
    root.empty_display_type = "CIRCLE"
    root.empty_display_size = max(0.2, analysis["radius"] * 0.2)
    root.location = analysis["center"]
    collection.objects.link(root)
    return collection, root


def _mute_existing_lights(scene, settings):
    if not settings.mute_existing_lights:
        return
    for obj in scene.objects:
        if obj.type != "LIGHT" or obj.get(RIG_TAG, False):
            continue
        item = settings.muted_lights.add()
        item.object = obj
        item.hide_render = obj.hide_render
        item.hide_viewport = obj.hide_viewport
        obj.hide_render = True
        obj.hide_viewport = True


def build_rig(scene, settings, analysis, preset):
    """Build a fresh rig while preserving the state that predates the first one."""
    _remember_scene_state(scene, settings)
    cleanup_generated(scene, settings, restore_scene=False)

    preset_label = preset["label"]
    collection, root = _create_collection(scene, analysis, preset_label)
    settings.rig_collection = collection
    _build_world(scene, settings, preset, settings.intensity)

    for spec in preset["lights"]:
        _create_light(collection, root, preset_label, spec, analysis, settings)

    _mute_existing_lights(scene, settings)
    _apply_color_management(scene, settings, preset)
    settings.rig_active = True
    settings.active_preset_label = preset_label
    return len(preset["lights"])
