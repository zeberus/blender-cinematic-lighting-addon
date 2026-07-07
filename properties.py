"""Persistent scene properties used by the extension."""

import math

import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)
from bpy.types import PropertyGroup

from .presets import DAY_PRESETS, NIGHT_PRESETS


def _enum_items(library):
    return [
        (identifier, data["label"], data["description"])
        for identifier, data in library.items()
    ]


class CINE_PG_LightState(PropertyGroup):
    object: PointerProperty(type=bpy.types.Object)
    hide_render: BoolProperty()
    hide_viewport: BoolProperty()


class CINE_PG_Settings(PropertyGroup):
    time_mode: EnumProperty(
        name="Zaman",
        description="Gündüz/geceyi otomatik algıla veya elle belirle",
        items=(
            ("AUTO", "Otomatik", "World ve mevcut güneş ışıklarına göre algıla", "AUTO", 0),
            ("DAY", "Gündüz", "Gündüz presetlerini kullan", "LIGHT_SUN", 1),
            ("NIGHT", "Gece", "Gece presetlerini kullan", "LIGHT_AREA", 2),
        ),
        default="AUTO",
    )
    day_preset: EnumProperty(
        name="Gündüz Preseti",
        items=_enum_items(DAY_PRESETS),
        default="GOLDEN_HOUR",
    )
    night_preset: EnumProperty(
        name="Gece Preseti",
        items=_enum_items(NIGHT_PRESETS),
        default="MOONLIGHT",
    )
    intensity: FloatProperty(
        name="Yoğunluk",
        description="Tüm rig ışıklarının genel çarpanı",
        default=1.0,
        min=0.05,
        max=8.0,
        soft_min=0.25,
        soft_max=3.0,
    )
    key_angle: FloatProperty(
        name="Anahtar Açısı",
        description="Anahtar ışığın kameraya göre yatay açısı",
        subtype="ANGLE",
        default=math.radians(35.0),
        min=math.radians(-180.0),
        max=math.radians(180.0),
    )
    use_selection: BoolProperty(
        name="Seçimi Özne Kabul Et",
        description="Seçili render nesneleri varsa rig'i onların çevresine kur",
        default=True,
    )
    mute_existing_lights: BoolProperty(
        name="Mevcut Işıkları Geçici Kapat",
        description="Sahnedeki diğer ışıkları gizle; kaldırırken önceki durumlarını geri yükle",
        default=False,
    )
    use_color_management: BoolProperty(
        name="Sinematik Renk Görünümü",
        description="AgX ve kontrast görünümünü uygula; kaldırırken eski ayarı geri yükle",
        default=True,
    )

    has_analysis: BoolProperty(default=False, options={"HIDDEN"})
    detected_mode: StringProperty(default="UNANALYZED", options={"HIDDEN"})
    analysis_center: FloatVectorProperty(size=3, subtype="XYZ", options={"HIDDEN"})
    analysis_dimensions: FloatVectorProperty(size=3, subtype="XYZ", options={"HIDDEN"})
    analysis_radius: FloatProperty(default=1.0, options={"HIDDEN"})
    analysis_object_count: IntProperty(default=0, options={"HIDDEN"})
    analysis_used_selection: BoolProperty(default=False, options={"HIDDEN"})
    analysis_world_score: FloatProperty(default=0.0, options={"HIDDEN"})
    analysis_sun_energy: FloatProperty(default=0.0, options={"HIDDEN"})

    rig_active: BoolProperty(default=False, options={"HIDDEN"})
    active_preset_label: StringProperty(default="", options={"HIDDEN"})
    original_world: PointerProperty(type=bpy.types.World)
    generated_world: PointerProperty(type=bpy.types.World)
    rig_collection: PointerProperty(type=bpy.types.Collection)
    muted_lights: CollectionProperty(type=CINE_PG_LightState)

    color_management_changed: BoolProperty(default=False, options={"HIDDEN"})
    saved_view_transform: StringProperty(default="", options={"HIDDEN"})
    saved_look: StringProperty(default="", options={"HIDDEN"})
    saved_exposure: FloatProperty(default=0.0, options={"HIDDEN"})
    saved_gamma: FloatProperty(default=1.0, options={"HIDDEN"})


CLASSES = (CINE_PG_LightState, CINE_PG_Settings)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.cine_lighting = PointerProperty(type=CINE_PG_Settings)


def unregister():
    if hasattr(bpy.types.Scene, "cine_lighting"):
        del bpy.types.Scene.cine_lighting
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
