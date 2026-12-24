"""Tests for topics, commands and telemetry parsing.

The telemetry shape was captured from a real inverter; the serial number is synthetic.
"""
import json

import pytest

from vguard import protocol

SERIAL = "2300000000001234"

# One telemetry message as the inverter sends it, trimmed to the codes the integration reads
TELEMETRY = json.dumps({"VG029": {
    "VG003": "1234", "VG011": "-59", "VG012": "1.6", "VG014": "253.40", "VG015": "247.80",
    "VG016": "13.13", "VG017": "0", "VG018": "0.20", "VG019": "50.50", "VG020": "1808",
    "VG021": "1", "VG022": "0", "VG023": "0", "VG024": "100", "VG025": "2500", "VG034": "2",
    "VG035": "0", "VG036": "0", "VG050": "63", "VG071": "1100", "VG099": "0",
    "VG109": "Mon Nov  9 23:48:04", "VG132": "a1b2c3d4e5f6", "VG136": "Home Wi-Fi",
    "VG185": "0", "VG195": ",NA", "VG211": "6634", "VG304": "UTC-05:30",
}})


def test_topics():
    inv, ewh = protocol.INVERTER, protocol.WATER_HEATER
    assert protocol.telemetry_topic(inv, "CE01", SERIAL) == f"device/dups/CE01/{SERIAL}"
    assert protocol.lwt_topic(inv, "CE01", SERIAL) == f"device/dups/CE01/lwt/{SERIAL}"
    assert protocol.control_topic(inv, "CE01", SERIAL) == f"apps/dups/CE01/{SERIAL}"
    assert protocol.control_topic(ewh, "3013", SERIAL) == f"apps/smartewh/3013/{SERIAL}"


@pytest.mark.parametrize(("topic", "category", "model", "lwt"), [
    (f"device/dups/CE01/{SERIAL}", "dups", "CE01", False),
    (f"device/dups/CE01/lwt/{SERIAL}", "dups", "CE01", True),
    (f"device/smartewh/3013/{SERIAL}", "smartewh", "3013", False),
    (f"device/smartewh/3013/lwt/{SERIAL}", "smartewh", "3013", True),
])
def test_parse_topic(topic, category, model, lwt):
    assert protocol.parse_topic(topic) == protocol.TopicInfo(category, model, SERIAL, lwt)


@pytest.mark.parametrize("topic", [
    f"apps/dups/CE01/{SERIAL}",  # Our own commands
    f"device/stabilizer/X1/{SERIAL}",  # Not supported
    f"device/dups/CE01/x/{SERIAL}",
    "device/dups/CE01/123",  # Too short for a serial
    "device/dups/CE01/lwt",
    "device/dups/CE01/12345$",
])
def test_parse_topic_rejects_others(topic):
    assert protocol.parse_topic(topic) is None


def test_discovery_topics():
    assert protocol.DISCOVERY_TOPICS == ("device/dups/#", "device/smartewh/#")


def test_parse_telemetry():
    values = protocol.parse_telemetry(TELEMETRY.encode())
    assert values["VG014"] == "253.40"
    assert values["VG136"] == "Home Wi-Fi"
    assert all(isinstance(value, str) for value in values.values())


def test_parse_telemetry_stringifies_and_drops_nulls():
    values = protocol.parse_telemetry('{"VG029": {"VG014": 230.5, "VG015": null}}')
    assert values == {"VG014": "230.5"}


def test_parse_solar_telemetry_values():
    values = protocol.parse_telemetry(
        '{"VG029":{"VG141":1250,"VG174":3.5,"VG088":"2.0","VG089":null}}'
    )
    assert values == {"VG141": "1250", "VG174": "3.5", "VG088": "2.0"}
    assert protocol.number(values["VG141"], 100) == 12.5
    assert protocol.number(values["VG174"]) == 3.5


def test_parse_additional_inverter_telemetry():
    values = protocol.parse_telemetry(
        '{"VG029":{"VG096":73,"VG098":85,"VG104":"200","VG097":"NA",'
        '"VG219":1800,"VG070":"1,0,2","VG069":"12,0,4","VG010":"1.2.3"}}'
    )
    assert values == {
        "VG096": "73", "VG098": "85", "VG104": "200", "VG097": "NA",
        "VG219": "1800", "VG070": "1,0,2", "VG069": "12,0,4", "VG010": "1.2.3",
    }
    assert protocol.number(values["VG096"]) == 73
    assert protocol.number(values["VG219"]) == 1800
    assert protocol.number(values["VG097"]) is None


@pytest.mark.parametrize("value", ["NA", "", "nan", "inf", "not-a-number"])
def test_solar_numeric_values_can_be_invalid(value):
    assert protocol.number(value) is None


def test_estimated_solar_power():
    assert protocol.solar_power("1250", "12.0") == 150
    assert protocol.solar_power(None, "12.0") is None
    assert protocol.solar_power("1250", None) is None


@pytest.mark.parametrize(("current", "voltage"), [
    ("NA", "12.0"), ("1250", "bad"), ("nan", "12.0"), ("1250", "inf"),
])
def test_estimated_solar_power_invalid(current, voltage):
    assert protocol.solar_power(current, voltage) is None


def test_verified_inverter_sensor_conversions():
    assert protocol.number("444", 10_000, 4) == 0.0444
    assert protocol.number("1618", 10) == 161.8
    assert protocol.first_number("162,15707", 30) == 5.4
    assert protocol.first_number("4,5") == 4
    assert protocol.number("397", 100) == 3.97
    assert protocol.number("397", 10) == 39.7
    assert protocol.solar_power("397", "13.27") == pytest.approx(52.7, abs=0.1)


@pytest.mark.parametrize(("level", "capacity"), [
    ("50", "100"),
    ("100", "0"),
    ("NA", "100"),
    ("50", None),
])
def test_battery_level(level, capacity):
    expected = 50 if level == "50" and capacity == "100" else None
    assert protocol.battery_level(level, capacity) == expected


@pytest.mark.parametrize("payload", [
    "start",
    '{"VG029":{"VG011":"-59","VG012":"1.6",',  # Cut off mid-message
    '{"other": {}}',
    '{"VG029": "x"}',
    "[]",
])
def test_parse_telemetry_rejects(payload):
    assert protocol.parse_telemetry(payload) is None


@pytest.mark.parametrize(("payload", "online"), [
    ("online", True), (b"offline", False), (" Online\n", True), ("", None), ("{}", None),
])
def test_parse_lwt(payload, online):
    assert protocol.parse_lwt(payload) is online


def test_set_command():
    assert protocol.set_command("VG099", "1") == "VG099:1"
    assert protocol.COMMAND_START == "start"


@pytest.mark.parametrize(("value", "scale", "expected"), [
    ("253.40", 1, 253.4),
    ("2500", 10, 250.0),  # Battery capacity in tenths of Ah
    ("1100", 100, 11.0),  # Low battery alarm in hundredths of a volt
    ("-59", 1, -59.0),
    ("NA", 1, None),
    ("nan", 1, None),
    (None, 1, None),
])
def test_number(value, scale, expected):
    assert protocol.number(value, scale) == expected


@pytest.mark.parametrize(("value", "expected"), [
    ("a1b2c3d4e5f6", "a1:b2:c3:d4:e5:f6"),
    ("A1B2C3D4E5F6", "a1:b2:c3:d4:e5:f6"),
    ("a1b2c3d4e5", None),
    (None, None),
])
def test_mac_address(value, expected):
    assert protocol.mac_address(value) == expected


# Water heater status as the earlier draft recorded it: 48 °C now, target 50 °C (digits reversed)
HEATER = {"VG007": "480501001000", "VG094": "1", "VG190": "0"}


def test_heater_temperatures_from_status():
    assert protocol.heater_current_temperature(HEATER) == 48
    assert protocol.heater_target_temperature(HEATER) == 50


def test_heater_target_prefers_vg041():
    assert protocol.heater_target_temperature({**HEATER, "VG041": "450"}) == 45
    # Out of range VG041 falls back to the status field
    assert protocol.heater_target_temperature({**HEATER, "VG041": "0"}) == 50


@pytest.mark.parametrize(("values", "current"), [
    ({}, None),
    ({"VG007": "4"}, None),
    ({"VG007": "ab"}, None),
    ({"VG007": "4899"}, 48),  # Target 99 °C is outside the heater's range
])
def test_heater_temperatures_missing(values, current):
    assert protocol.heater_current_temperature(values) == current
    assert protocol.heater_target_temperature(values) is None
