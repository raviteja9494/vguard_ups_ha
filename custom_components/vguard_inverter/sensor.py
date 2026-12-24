"""Sensors for V-Guard inverters and water heaters.

VG codes were matched against a live inverter's telemetry and the V-Guard app.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import protocol
from .device import VGuardConfigEntry
from .entity import VGuardEntity

SOLAR_CODES = {"VG141", "VG174", "VG088", "VG089"}


def _scaled(scale: float, precision: int = 3) -> Callable[[str], float | None]:
    return lambda value: protocol.number(value, scale, precision)


def _first_scaled(scale: float) -> Callable[[str], float | None]:
    return lambda value: protocol.first_number(value, scale)


@dataclass(frozen=True, kw_only=True)
class VGuardSensorDescription(SensorEntityDescription):
    """A sensor read from one VG code."""

    code: str
    convert: Callable[[str], float | str | None] = protocol.number


INVERTER_SENSORS = (
    VGuardSensorDescription(
        key="mains_voltage", translation_key="mains_voltage", code="VG014",
        device_class=SensorDeviceClass.VOLTAGE, state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
    ),
    VGuardSensorDescription(
        key="output_voltage", translation_key="output_voltage", code="VG015",
        device_class=SensorDeviceClass.VOLTAGE, state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
    ),
    VGuardSensorDescription(
        key="output_frequency", translation_key="output_frequency", code="VG019",
        device_class=SensorDeviceClass.FREQUENCY, state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
    ),
    VGuardSensorDescription(
        key="load_current", translation_key="load_current", code="VG017",
        convert=_scaled(10), device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE, icon="mdi:current-ac",
    ),
    VGuardSensorDescription(
        key="battery_voltage", translation_key="battery_voltage", code="VG016",
        device_class=SensorDeviceClass.VOLTAGE, state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
    ),
    VGuardSensorDescription(
        key="charging_current", translation_key="charging_current", code="VG018",
        device_class=SensorDeviceClass.CURRENT, state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
    ),
    VGuardSensorDescription(
        key="temperature", translation_key="temperature", code="VG020",
        convert=_scaled(10), device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.FAHRENHEIT,
    ),
    VGuardSensorDescription(
        key="backup_energy", translation_key="backup_energy", code="VG211",
        device_class=SensorDeviceClass.ENERGY, state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
    ),
    VGuardSensorDescription(
        key="battery_health", translation_key="battery_health", code="VG024",
        icon="mdi:battery-heart-variant", state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
    ),
    VGuardSensorDescription(
        # Reported in tenths of an amp-hour
        key="battery_capacity", translation_key="battery_capacity", code="VG025",
        convert=_scaled(10), icon="mdi:battery-high", native_unit_of_measurement="Ah",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    VGuardSensorDescription(
        key="battery_alarm_raw", translation_key="battery_alarm_raw", code="VG071",
        convert=str, entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False, icon="mdi:numeric",
    ),
    VGuardSensorDescription(
        key="solar_current", translation_key="solar_current", code="VG141",
        convert=_scaled(100), device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        icon="mdi:current-dc",
    ),
    VGuardSensorDescription(
        key="solar_savings_today", translation_key="solar_savings_today", code="VG174",
        convert=_scaled(10_000, 4), device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        icon="mdi:solar-power-variant",
    ),
    VGuardSensorDescription(
        key="solar_savings_yesterday", translation_key="solar_savings_yesterday", code="VG088",
        convert=_scaled(10_000, 4), device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        icon="mdi:solar-power-variant",
    ),
    VGuardSensorDescription(
        key="solar_savings_total", translation_key="solar_savings_total", code="VG089",
        convert=str, icon="mdi:solar-power-variant", entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    VGuardSensorDescription(
        key="load_percentage", translation_key="load_percentage", code="VG096",
        state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=PERCENTAGE,
        icon="mdi:gauge",
    ),
    VGuardSensorDescription(
        key="battery_capacity_raw", translation_key="battery_capacity_raw", code="VG104",
        convert=str, entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        icon="mdi:numeric",
    ),
    VGuardSensorDescription(
        key="battery_remaining_raw", translation_key="battery_remaining_raw", code="VG097",
        convert=str, entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        icon="mdi:numeric",
    ),
    VGuardSensorDescription(
        key="power_cut_duration_today", translation_key="power_cut_duration_today", code="VG069",
        convert=_first_scaled(30), device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.MINUTES, icon="mdi:timer-outline",
    ),
    VGuardSensorDescription(
        key="power_cuts_today", translation_key="power_cuts_today", code="VG070",
        convert=protocol.first_number, icon="mdi:power-plug-off",
    ),
    VGuardSensorDescription(
        key="night_forced_cutoff", translation_key="night_forced_cutoff", code="VG219",
        convert=_scaled(3600),
        device_class=SensorDeviceClass.DURATION, state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.HOURS,
        icon="mdi:timer-outline",
    ),
    VGuardSensorDescription(
        key="forced_cutoff_time_raw", translation_key="forced_cutoff_time_raw", code="VG037",
        convert=str, entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        icon="mdi:timer-outline",
    ),
    VGuardSensorDescription(
        key="alarm_code_raw", translation_key="alarm_code_raw", code="VG033",
        convert=str, entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        icon="mdi:numeric",
    ),
    VGuardSensorDescription(
        key="solar_alarm_raw", translation_key="solar_alarm_raw", code="VG184",
        convert=str, entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        icon="mdi:numeric",
    ),
    VGuardSensorDescription(
        key="backup_mode_raw", translation_key="backup_mode_raw", code="VG095",
        convert=str, entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        icon="mdi:numeric",
    ),
    VGuardSensorDescription(
        key="battery_type_raw", translation_key="battery_type_raw", code="VG022",
        convert=str, entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False, icon="mdi:numeric",
    ),
    VGuardSensorDescription(
        key="charging_mode_raw", translation_key="charging_mode_raw", code="VG023",
        convert=str, entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False, icon="mdi:numeric",
    ),
    VGuardSensorDescription(
        key="load_alarm_raw", translation_key="load_alarm_raw", code="VG050",
        convert=str, entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False, icon="mdi:numeric",
    ),
    VGuardSensorDescription(
        key="battery_count_raw", translation_key="battery_count_raw", code="VG135",
        convert=str, entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        icon="mdi:numeric",
    ),
    VGuardSensorDescription(
        key="power_saver_raw", translation_key="power_saver_raw", code="VG183",
        convert=str, entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        icon="mdi:numeric",
    ),
    VGuardSensorDescription(
        key="extra_backup_raw", translation_key="extra_backup_raw", code="VG072",
        convert=str, entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        icon="mdi:numeric",
    ),
    VGuardSensorDescription(
        key="firmware_version_raw", translation_key="firmware_version_raw", code="VG010",
        convert=str, entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        icon="mdi:numeric",
    ),
)

SOLAR_POWER_DESCRIPTION = VGuardSensorDescription(
    key="solar_power_estimated", translation_key="solar_power_estimated", code="VG141",
    device_class=SensorDeviceClass.POWER, state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=UnitOfPower.WATT, icon="mdi:solar-power",
)

BATTERY_LEVEL_DESCRIPTION = VGuardSensorDescription(
    key="battery_level", translation_key="battery_level", code="VG098",
    device_class=SensorDeviceClass.BATTERY, state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=PERCENTAGE, icon="mdi:battery",
)

OPTIONAL_INVERTER_CODES = SOLAR_CODES | {
    "VG017", "VG020", "VG022", "VG023", "VG050", "VG071", "VG096", "VG098",
    "VG104", "VG097", "VG100", "VG219", "VG038", "VG037", "VG070", "VG069",
    "VG033", "VG184", "VG095", "VG135", "VG183", "VG072", "VG010",
}

WIFI_SENSORS = (
    VGuardSensorDescription(
        key="wifi_signal", translation_key="wifi_signal", code="VG011",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH, state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        entity_category=EntityCategory.DIAGNOSTIC, entity_registry_enabled_default=False,
    ),
    VGuardSensorDescription(
        key="wifi_network", translation_key="wifi_network", code="VG136", convert=str,
        icon="mdi:wifi", entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VGuardConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the device's sensors."""
    device = entry.runtime_data
    descriptions = (INVERTER_SENSORS if device.is_inverter else ()) + WIFI_SENSORS
    async_add_entities(
        VGuardSensor(device, description, description.code)
        for description in descriptions
        if description.code not in OPTIONAL_INVERTER_CODES
    )
    if not device.is_inverter:
        return

    added: set[str] = set()
    solar_power_added = False
    battery_level_added = False

    def add_reported_sensors(codes: set[str]) -> None:
        nonlocal battery_level_added, solar_power_added
        new_codes = codes & OPTIONAL_INVERTER_CODES - added
        if new_codes:
            reported = [description for description in INVERTER_SENSORS
                        if description.code in new_codes]
            async_add_entities(
                VGuardSensor(device, description, description.code) for description in reported
            )
            added.update(new_codes)
        if (not solar_power_added and {"VG141", "VG016"} <= device.values.keys()):
            async_add_entities((VGuardSolarPowerSensor(
                device, SOLAR_POWER_DESCRIPTION, "VG141", "VG016"
            ),))
            solar_power_added = True
        if (not battery_level_added and {"VG098", "VG104"} <= device.values.keys()):
            async_add_entities((VGuardBatteryLevelSensor(
                device, BATTERY_LEVEL_DESCRIPTION, "VG098", "VG104"
            ),))
            battery_level_added = True

    add_reported_sensors(set(device.values))
    entry.async_on_unload(device.async_add_listener(add_reported_sensors))


class VGuardSensor(VGuardEntity, SensorEntity):
    """A reading the device reports."""

    entity_description: VGuardSensorDescription

    @property
    def native_value(self) -> float | str | None:
        if (raw := self.raw) is None:
            return None
        return self.entity_description.convert(raw)


class VGuardSolarPowerSensor(VGuardSensor):
    """Estimated solar power, available only when both source readings are valid."""

    @property
    def available(self) -> bool:
        return self.device.available and self.native_value is not None

    @property
    def native_value(self) -> float | None:
        return protocol.solar_power(
            self.device.values.get("VG141"), self.device.values.get("VG016")
        )


class VGuardBatteryLevelSensor(VGuardSensor):
    """Battery percentage derived from the reported level and capacity."""

    @property
    def available(self) -> bool:
        return self.device.available and self.native_value is not None

    @property
    def native_value(self) -> float | None:
        return protocol.battery_level(
            self.device.values.get("VG098"), self.device.values.get("VG104")
        )
