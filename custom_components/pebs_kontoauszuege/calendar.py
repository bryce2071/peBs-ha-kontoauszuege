"""Kalender „Zahlungen“: erwartete Abbuchungen und Gutschriften der erkannten Verträge."""

from __future__ import annotations

import datetime as dt
from typing import Any

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN, SIGNAL_NEU
from .hilfen import eur
from .koordinator import Kontoauszuege


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
                            ) -> None:
    async_add_entities([Zahlungen(entry.runtime_data)])


class Zahlungen(CalendarEntity):
    _attr_has_entity_name = True
    _attr_name = "Zahlungen"
    _attr_icon = "mdi:calendar-cash"

    def __init__(self, ka: Kontoauszuege) -> None:
        self.ka = ka
        self._attr_unique_id = f"{DOMAIN}_zahlungen"
        self.entity_id = "calendar.pebs_kontoauszuege_zahlungen"
        self._attr_device_info = ka.geraet_info()

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_NEU, self._neu))

    @callback
    def _neu(self) -> None:
        self.async_write_ha_state()

    def _roh(self) -> list[dict[str, Any]]:
        return (self.ka.ergebnis or {}).get("kalender") or []

    @staticmethod
    def _termin(t: dict[str, Any]) -> CalendarEvent:
        """Ein Termin für Home Assistant. Das Anlegen ist teuer (jeder wird geprüft) – deshalb nur für Termine, die
        wirklich gebraucht werden, nie für die ganze Liste (ab 1.52.2: sonst stand Home Assistant kurz still)."""
        tag = dt.date.fromisoformat(t["datum"])
        vorzeichen = "+" if t["richtung"] == "einnahme" else "−"
        ca = "ca. " if t.get("variabel") else ""
        return CalendarEvent(start=tag, end=tag + dt.timedelta(days=1),
                             summary=f"{vorzeichen}{ca}{eur(t['betrag'])} {t['name']}",
                             description=f"{t['zyklus']} · Konto {t.get('konto') or '–'}"
                                         + (" · erwartet wie zuletzt, kann Plus oder Minus werden"
                                            if t.get("regelbuchung") else "")
                                         + (" · ausgeblieben" if t.get("ausgeblieben") else ""),
                             uid=f"{t['vertrag']}:{t['datum']}")

    @property
    def event(self) -> CalendarEvent | None:
        heute = self.ka._heute()
        t = next((t for t in self._roh() if t["datum"] >= heute), None)
        return self._termin(t) if t else None

    async def async_get_events(self, hass: HomeAssistant, start_date: dt.datetime, end_date: dt.datetime
                               ) -> list[CalendarEvent]:
        von, bis = start_date.date().isoformat(), end_date.date().isoformat()
        return [self._termin(t) for t in self._roh() if von <= t["datum"] <= bis]
