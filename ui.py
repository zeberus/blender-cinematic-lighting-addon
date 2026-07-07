"""3D View sidebar UI."""

import bpy
from bpy.types import Panel

from .analysis import effective_mode
from .presets import get_preset


class CINE_PT_MainPanel(Panel):
    bl_label = "Cinematic Lighting"
    bl_idname = "CINE_PT_main_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Cine Light"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.cine_lighting

        analysis_box = layout.box()
        analysis_box.label(text="Sahne Analizi", icon="VIEWZOOM")
        analysis_box.prop(settings, "time_mode", expand=True)
        analysis_box.prop(settings, "use_selection")
        analysis_box.operator("cine_lighting.analyze", icon="VIEWZOOM")

        if settings.has_analysis:
            mode = effective_mode(settings)
            icon = "LIGHT_SUN" if mode == "DAY" else "LIGHT_AREA"
            mode_text = "Gündüz" if mode == "DAY" else "Gece"
            detected = " (algılandı)" if settings.time_mode == "AUTO" else " (elle seçildi)"
            analysis_box.label(text=f"{mode_text}{detected}", icon=icon)
            source = "Seçim" if settings.analysis_used_selection else "Tüm sahne"
            analysis_box.label(
                text=f"{source}: {settings.analysis_object_count} nesne · yarıçap {settings.analysis_radius:.2f} m"
            )

        mode = effective_mode(settings)
        preset_box = layout.box()
        preset_box.label(text="Sinematik Set", icon="LIGHT")
        if mode == "DAY":
            preset_box.prop(settings, "day_preset", text="Preset")
            preset = get_preset(mode, settings.day_preset)
        else:
            preset_box.prop(settings, "night_preset", text="Preset")
            preset = get_preset(mode, settings.night_preset)
        preset_box.label(text=preset["description"], icon="INFO")
        preset_box.prop(settings, "intensity", slider=True)
        preset_box.prop(settings, "key_angle", slider=True)

        options = layout.box()
        options.label(text="Uygulama Seçenekleri", icon="PREFERENCES")
        options.prop(settings, "use_color_management")
        options.prop(settings, "mute_existing_lights")

        apply_row = layout.row()
        apply_row.scale_y = 1.35
        apply_row.operator("cine_lighting.apply", icon="LIGHT")

        remove_row = layout.row()
        remove_row.scale_y = 1.15
        remove_row.enabled = settings.rig_active or settings.rig_collection is not None
        remove_row.operator("cine_lighting.remove", icon="TRASH")

        if settings.rig_active:
            status = layout.box()
            status.label(text=f"Aktif: {settings.active_preset_label}", icon="CHECKMARK")
            status.label(text="CINE_Lighting_Rig koleksiyonunda")


CLASSES = (CINE_PT_MainPanel,)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
