"""Heating indicator for V-Guard water heaters."""
from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import protocol
from .device import VGuardConfigEntry
from .entity import VGuardEntity

HEATING = BinarySensorEntityDescription(
    key="heating", translation_key="heating", device_class=BinarySensorDeviceClass.HEAT,
)
HOLIDAY_MODE = BinarySensorEntityDescription(
    key="holiday_mode", translation_key="holiday_mode", icon="mdi:palm-tree",
)
MAINS_FORCED_CUTOFF = BinarySensorEntityDescription(
    key="mains_forced_cutoff", translation_key="mains_forced_cutoff",
    icon="mdi:power-plug-off",
)
EXTRA_BACKUP = BinarySensorEntityDescription(
    key="extra_backup", translation_key="extra_backup",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VGuardConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the heating indicator."""
    device = entry.runtime_data
    if not device.is_inverter:
        async_add_entities([VGuardHeating(device, HEATING, protocol.CODE_HEATER_HEATING)])
        return

    descriptions = {
        "VG100": (HOLIDAY_MODE, "1"),
        "VG038": (MAINS_FORCED_CUTOFF, "1"),
        "VG072": (EXTRA_BACKUP, "1000"),
    }
    added: set[str] = set()

    def add_reported(codes: set[str]) -> None:
        new_codes = codes.intersection(descriptions).difference(added)
        if not new_codes:
            return
        async_add_entities(
            VGuardReportedBinarySensor(
                device, descriptions[code][0], code, descriptions[code][1]
            )
            for code in new_codes
        )
        added.update(new_codes)

    add_reported(set(device.values))
    entry.async_on_unload(device.async_add_listener(add_reported))


class VGuardHeating(VGuardEntity, BinarySensorEntity):
    """Whether the heating element is on."""

    @property
    def is_on(self) -> bool | None:
        if (heating := self.raw) is None:
            return None
        return heating == "1"


class VGuardReportedBinarySensor(VGuardEntity, BinarySensorEntity):
    """A binary state the inverter reports without accepting control commands."""

    def __init__(self, device, description, code: str, on_value: str) -> None:
        super().__init__(device, description, code)
        self.on_value = on_value

    @property
    def is_on(self) -> bool | None:
        if self.raw is None or protocol.number(self.raw) is None:
            return None
        return protocol.number(self.raw) == protocol.number(self.on_value)
