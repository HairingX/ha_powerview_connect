"""How well the gateway hears each shade."""

from __future__ import annotations

import dataclasses

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import SIGNAL_STRENGTH_DECIBELS_MILLIWATT, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from powerview_connect.testing import ManualClock, SimulatedGateway
from pytest_homeassistant.common import MockConfigEntry

from custom_components.powerview_connect.const import CONF_IGNORE_WIRED_BATTERY_WARNING
from custom_components.powerview_connect.runtime import PowerViewRuntime

from .conftest import BOTTOM_UP, ON_BATTERY, TDBU, TILT_ONLY, P, state, tick_until, until

KITCHEN = "sensor.living_room_kitchen_window_signal_strength"
PATIO = "sensor.living_room_patio_door_signal_strength"


async def test_the_signal_strength_is_a_diagnostic_disabled_until_asked_for(
    hass: HomeAssistant, loaded: PowerViewRuntime
) -> None:
    entry = er.async_get(hass).async_get(KITCHEN)
    assert entry is not None
    assert entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert entry.entity_category is EntityCategory.DIAGNOSTIC
    assert hass.states.get(KITCHEN) is None


BLIND = "sensor.bedroom_blind_signal_strength"


async def test_a_shade_gets_its_signal_strength_sensor_when_the_gateway_first_gives_one(
    hass: HomeAssistant, every_entity_enabled: None, loaded: PowerViewRuntime, gateway: SimulatedGateway
) -> None:
    await loaded.hub.refresh()
    assert er.async_get(hass).async_get(BLIND) is None
    gateway.shades[TILT_ONLY].signal_strength = -70
    await loaded.hub.refresh()
    await hass.async_block_till_done()
    assert state(hass, BLIND).state == "-70"


async def test_a_shade_added_to_the_home_with_a_signal_strength_gets_its_sensor(
    hass: HomeAssistant, every_entity_enabled: None, loaded: PowerViewRuntime, gateway: SimulatedGateway
) -> None:
    new = "sensor.living_room_new_signal_strength"
    for _ in range(2):
        shade = gateway.add_shade(700, "New", room_id=65)
        await loaded.hub.refresh()
        await hass.async_block_till_done()
        assert state(hass, new).state == "-66"
        del gateway.shades[shade.id]
        await loaded.hub.refresh()
        await loaded.hub.refresh()
        await hass.async_block_till_done()
        assert er.async_get(hass).async_get(new) is None


async def test_the_sensor_of_a_shade_the_gateway_has_lost_is_kept_over_a_restart(
    hass: HomeAssistant, every_entity_enabled: None, config_entry: MockConfigEntry,
    loaded: PowerViewRuntime, gateway: SimulatedGateway,
) -> None:
    """The primary gateway gives none for the shades of an auxiliary gateway it has lost."""
    assert state(hass, PATIO).state == "-66"
    gateway.shades[BOTTOM_UP].signal_strength = None
    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert state(hass, PATIO).state == "unknown"


async def test_the_signal_strength_is_the_gateways_in_dbm(
    hass: HomeAssistant, every_entity_enabled: None, loaded: PowerViewRuntime
) -> None:
    kitchen = state(hass, KITCHEN)
    assert kitchen.state == "-66"
    assert kitchen.attributes["unit_of_measurement"] == SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    assert kitchen.attributes["device_class"] == SensorDeviceClass.SIGNAL_STRENGTH
    assert kitchen.attributes["state_class"] == SensorStateClass.MEASUREMENT


async def test_the_signal_strength_follows_each_read_of_the_home(
    hass: HomeAssistant, every_entity_enabled: None, loaded: PowerViewRuntime,
    gateway: SimulatedGateway, clock: ManualClock,
) -> None:
    gateway.shades[TDBU].signal_strength = -80
    await clock.advance(600)
    await until(lambda: state(hass, KITCHEN).state == "-80")
    assert state(hass, PATIO).state == "-66"


async def test_the_signal_strength_follows_the_reads_of_a_moving_shade(
    hass: HomeAssistant, every_entity_enabled: None, loaded: PowerViewRuntime,
    gateway: SimulatedGateway, clock: ManualClock,
) -> None:
    await hass.services.async_call(
        "cover", "open_cover", {"entity_id": "cover.living_room_patio_door"}, blocking=True)
    gateway.shades[BOTTOM_UP].signal_strength = -58
    gateway.move(BOTTOM_UP, {P: 0.5})
    await tick_until(clock, lambda: state(hass, PATIO).state == "-58")


async def test_the_signal_strength_is_unavailable_with_the_gateway(
    hass: HomeAssistant, every_entity_enabled: None, loaded: PowerViewRuntime,
    gateway: SimulatedGateway, clock: ManualClock,
) -> None:
    await gateway.close()
    await tick_until(clock, lambda: state(hass, KITCHEN).state == "unavailable")


BATTERY_LEVEL = "sensor.bedroom_roller_battery_level"
LOW_BATTERY = "binary_sensor.bedroom_roller_battery"


WIRED_WARNING = "binary_sensor.living_room_patio_door_battery_warning"


def _battery_entities(hass: HomeAssistant, entry: MockConfigEntry) -> list[str]:
    return sorted(
        entity.entity_id for entity in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        if entity.unique_id.endswith(("_battery_level", "_battery_low")))


async def test_a_low_battery_reported_for_a_hard_wired_shade_is_a_warning_unless_ignored(
    hass: HomeAssistant, config_entry: MockConfigEntry, loaded: PowerViewRuntime, gateway: SimulatedGateway
) -> None:
    """A gateway was seen to report a low battery for a shade on mains power."""
    gateway.shades[BOTTOM_UP].battery_status = 1
    await loaded.hub.refresh()
    assert state(hass, WIRED_WARNING).state == "on"
    # One warning for each hard-wired shade, and none of them a level.
    assert len(_battery_entities(hass, config_entry)) == len(gateway.shades) - 1 + 2

    for ignored in (True, False):
        hass.config_entries.async_update_entry(
            config_entry, options={CONF_IGNORE_WIRED_BATTERY_WARNING: ignored})
        assert await hass.config_entries.async_reload(config_entry.entry_id)
        await hass.async_block_till_done()
        if ignored:
            assert _battery_entities(hass, config_entry) == [LOW_BATTERY, BATTERY_LEVEL]
    assert state(hass, WIRED_WARNING).state == "on"


async def test_a_shade_that_does_not_say_how_it_is_powered_warns_of_no_battery(loaded: PowerViewRuntime) -> None:
    wired = loaded.hub.shade(BOTTOM_UP).shade
    assert loaded.warns_of_battery(wired)
    assert not loaded.warns_of_battery(dataclasses.replace(wired, power_type=None))


async def test_a_shade_off_mains_power_shows_its_battery_level_and_whether_it_is_low(
    hass: HomeAssistant, loaded: PowerViewRuntime
) -> None:
    level = state(hass, BATTERY_LEVEL)
    assert level.state == "medium"
    assert level.attributes["options"] == ["low", "medium", "high", "plugged_in"]
    entry = er.async_get(hass).async_get(BATTERY_LEVEL)
    assert entry is not None and entry.entity_category is EntityCategory.DIAGNOSTIC
    low = state(hass, LOW_BATTERY)
    assert (low.state, low.attributes["device_class"]) == ("off", "battery")


async def test_a_low_battery_is_shown_at_the_next_read_of_the_home(
    hass: HomeAssistant, loaded: PowerViewRuntime, gateway: SimulatedGateway
) -> None:
    gateway.shades[ON_BATTERY].battery_status = 1
    await loaded.hub.refresh()
    assert state(hass, BATTERY_LEVEL).state == "low"
    assert state(hass, LOW_BATTERY).state == "on"


async def test_a_battery_status_not_known_is_shown_unknown(
    hass: HomeAssistant, loaded: PowerViewRuntime, gateway: SimulatedGateway
) -> None:
    for status in (0, 9):
        gateway.shades[ON_BATTERY].battery_status = status
        await loaded.hub.refresh()
        assert state(hass, BATTERY_LEVEL).state == "unknown"
        assert state(hass, LOW_BATTERY).state == "unknown"
