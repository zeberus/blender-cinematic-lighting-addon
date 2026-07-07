"""Blender operators exposed by the extension UI."""

import bpy
from bpy.types import Operator

from .analysis import analyze_scene, effective_mode, store_analysis
from .presets import get_preset
from .rig import build_rig, cleanup_generated


class CINE_OT_Analyze(Operator):
    bl_idname = "cine_lighting.analyze"
    bl_label = "Sahneyi Analiz Et"
    bl_description = "Sahne sınırlarını, kamerayı ve gündüz/gece ipuçlarını analiz et"
    bl_options = {"REGISTER"}

    def execute(self, context):
        settings = context.scene.cine_lighting
        result = analyze_scene(context, settings.use_selection)
        store_analysis(settings, result)
        mode_label = "Gündüz" if result["mode"] == "DAY" else "Gece"
        source = "seçili nesne" if result["used_selection"] else "sahne nesnesi"
        self.report(
            {"INFO"},
            f"{mode_label}: {result['object_count']} {source} analiz edildi",
        )
        return {"FINISHED"}


class CINE_OT_Apply(Operator):
    bl_idname = "cine_lighting.apply"
    bl_label = "Sinematik Işıklandırmayı Uygula"
    bl_description = "Sahneyi yeniden analiz edip seçili sinematik rig'i uygula"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        scene = context.scene
        settings = scene.cine_lighting
        result = analyze_scene(context, settings.use_selection)
        store_analysis(settings, result)

        mode = effective_mode(settings)
        identifier = settings.day_preset if mode == "DAY" else settings.night_preset
        preset = get_preset(mode, identifier)

        try:
            light_count = build_rig(scene, settings, result, preset)
        except Exception as exc:
            # Keep a half-built rig from leaking into the user's scene.
            try:
                cleanup_generated(scene, settings, restore_scene=True)
            except Exception:
                pass
            self.report({"ERROR"}, f"Rig kurulamadı: {exc}")
            return {"CANCELLED"}

        self.report(
            {"INFO"},
            f"{preset['label']} uygulandı — {light_count} ışık",
        )
        return {"FINISHED"}


class CINE_OT_Remove(Operator):
    bl_idname = "cine_lighting.remove"
    bl_label = "Sinematik Işıklandırmayı Kaldır"
    bl_description = "Eklentinin ışıklarını kaldır ve önceki sahne görünümünü geri yükle"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        settings = context.scene.cine_lighting
        cleanup_generated(context.scene, settings, restore_scene=True)
        self.report({"INFO"}, "Sinematik rig kaldırıldı; sahne ayarları geri yüklendi")
        return {"FINISHED"}


CLASSES = (CINE_OT_Analyze, CINE_OT_Apply, CINE_OT_Remove)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
