"""Scene inspection utilities for Cinematic Lighting Director."""

import math

import bpy
from mathutils import Vector


RIG_TAG = "cine_lighting_director"
GEOMETRY_TYPES = {"MESH", "CURVE", "SURFACE", "META", "FONT", "VOLUME"}


def _luminance(rgb):
    return (0.2126 * rgb[0]) + (0.7152 * rgb[1]) + (0.0722 * rgb[2])


def _is_generated(obj):
    return bool(obj.get(RIG_TAG, False))


def _eligible_geometry(scene):
    return [
        obj
        for obj in scene.objects
        if obj.type in GEOMETRY_TYPES and not obj.hide_render and not _is_generated(obj)
    ]


def _source_world(scene):
    world = scene.world
    if not world or not world.get(RIG_TAG, False):
        return world
    settings = getattr(scene, "cine_lighting", None)
    if not settings:
        return world
    try:
        return settings.original_world or world
    except ReferenceError:
        return world


def _sample_environment_image(image, sample_count=64):
    """Estimate a loaded HDRI's linear luminance with a tiny fixed sample."""
    if image is None:
        return 0.0
    try:
        pixels = image.pixels
        channels = max(1, image.channels)
        pixel_count = len(pixels) // channels
    except (ReferenceError, RuntimeError):
        return 0.0
    if pixel_count == 0:
        return 0.0

    step = max(1, pixel_count // sample_count)
    total = 0.0
    count = 0
    for pixel_index in range(0, pixel_count, step):
        offset = pixel_index * channels
        if channels == 1:
            total += pixels[offset]
        else:
            total += _luminance((pixels[offset], pixels[offset + 1], pixels[offset + 2]))
        count += 1
        if count >= sample_count:
            break
    return total / max(1, count)


def _linked_environment_score(socket, visited=None):
    """Walk upstream just far enough to find Sky or Environment textures."""
    visited = visited or set()
    best_score = 0.0
    sky_is_day = False
    for link in socket.links:
        node = link.from_node
        marker = node.as_pointer()
        if marker in visited or node.mute:
            continue
        visited.add(marker)
        if node.bl_idname == "ShaderNodeTexSky":
            elevation = getattr(node, "sun_elevation", math.radians(45.0))
            sky_is_day = sky_is_day or elevation >= math.radians(-6.0)
            best_score = max(best_score, 0.35 if sky_is_day else 0.015)
        elif node.bl_idname == "ShaderNodeTexEnvironment":
            best_score = max(best_score, _sample_environment_image(node.image))
        else:
            for input_socket in node.inputs:
                if input_socket.is_linked:
                    score, has_day_sky = _linked_environment_score(input_socket, visited)
                    best_score = max(best_score, score)
                    sky_is_day = sky_is_day or has_day_sky
    return best_score, sky_is_day


def _world_day_score(scene):
    """Estimate environment brightness without evaluating the shader graph."""
    world = _source_world(scene)
    if world is None:
        return 0.0, False

    has_sky = False
    if world.use_nodes and world.node_tree:
        score = 0.0
        for node in world.node_tree.nodes:
            if node.bl_idname != "ShaderNodeBackground" or node.mute:
                continue
            color = node.inputs.get("Color")
            strength = node.inputs.get("Strength")
            if not color or not strength:
                continue
            multiplier = strength.default_value if not strength.is_linked else 1.0
            if color.is_linked:
                linked_score, linked_day_sky = _linked_environment_score(color)
                score = max(score, linked_score * multiplier)
                has_sky = has_sky or linked_day_sky
            else:
                score = max(score, _luminance(color.default_value[:3]) * multiplier)
        return score, has_sky

    return _luminance(world.color), False


def _was_visible_before_rig(scene, obj):
    settings = getattr(scene, "cine_lighting", None)
    if settings and settings.rig_active:
        for item in settings.muted_lights:
            try:
                if item.object == obj:
                    return not item.hide_render
            except ReferenceError:
                continue
    return not obj.hide_render


def _detect_time(scene):
    world_score, has_sky = _world_day_score(scene)
    sun_energy = 0.0
    visible_lights = 0
    for obj in scene.objects:
        if obj.type != "LIGHT" or not _was_visible_before_rig(scene, obj) or _is_generated(obj):
            continue
        visible_lights += 1
        if obj.data.type == "SUN":
            sun_energy += max(0.0, obj.data.energy)

    # A linked Background cannot be evaluated cheaply. A sky texture or an
    # active sun is a strong daytime cue; otherwise environment luminance wins.
    day = has_sky or sun_energy >= 0.35 or world_score >= 0.075
    return ("DAY" if day else "NIGHT"), world_score, sun_energy, visible_lights


def _bounds_for(objects, depsgraph):
    minimum = Vector((float("inf"),) * 3)
    maximum = Vector((float("-inf"),) * 3)
    points = 0

    for original in objects:
        try:
            obj = original.evaluated_get(depsgraph)
            corners = obj.bound_box
            matrix = obj.matrix_world
        except (ReferenceError, RuntimeError, AttributeError):
            continue
        if not corners:
            continue
        for corner in corners:
            point = matrix @ Vector(corner)
            for axis in range(3):
                minimum[axis] = min(minimum[axis], point[axis])
                maximum[axis] = max(maximum[axis], point[axis])
            points += 1

    if not points:
        return Vector((-1.0, -1.0, -1.0)), Vector((1.0, 1.0, 1.0))
    return minimum, maximum


def analyze_scene(context, use_selection=True):
    """Return camera-aware bounds and day/night cues for the current scene."""
    scene = context.scene
    objects = _eligible_geometry(scene)
    selected = [obj for obj in objects if obj.select_get()]
    targets = selected if use_selection and selected else objects
    minimum, maximum = _bounds_for(targets, context.evaluated_depsgraph_get())

    center = (minimum + maximum) * 0.5
    dimensions = maximum - minimum
    radius = max(0.5, dimensions.length * 0.5)

    camera = scene.camera
    if camera:
        toward_camera = camera.matrix_world.translation - center
        toward_camera.z = 0.0
        if toward_camera.length_squared < 1.0e-8:
            toward_camera = Vector((0.0, -1.0, 0.0))
        else:
            toward_camera.normalize()
    else:
        toward_camera = Vector((0.0, -1.0, 0.0))

    mode, world_score, sun_energy, visible_lights = _detect_time(scene)
    return {
        "mode": mode,
        "center": center,
        "dimensions": dimensions,
        "radius": radius,
        "ground_z": minimum.z,
        "toward_camera": toward_camera,
        "object_count": len(targets),
        "used_selection": bool(use_selection and selected),
        "world_score": world_score,
        "sun_energy": sun_energy,
        "visible_lights": visible_lights,
    }


def store_analysis(settings, result):
    settings.detected_mode = result["mode"]
    settings.analysis_center = result["center"]
    settings.analysis_dimensions = result["dimensions"]
    settings.analysis_radius = result["radius"]
    settings.analysis_object_count = result["object_count"]
    settings.analysis_used_selection = result["used_selection"]
    settings.analysis_world_score = result["world_score"]
    settings.analysis_sun_energy = result["sun_energy"]
    settings.has_analysis = True


def effective_mode(settings):
    if settings.time_mode == "AUTO":
        return settings.detected_mode if settings.detected_mode in {"DAY", "NIGHT"} else "DAY"
    return settings.time_mode
