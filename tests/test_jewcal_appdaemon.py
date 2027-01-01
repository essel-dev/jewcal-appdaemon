"""Unit tests for JewcalAppDaemon."""

from datetime import datetime, timedelta
from typing import Any
from unittest import TestCase
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

from jewcal_appdaemon import JewcalAppDaemon  # noqa: E402

TZ = ZoneInfo('Europe/Brussels')
ANTWERP_ARGS = {'latitude': 51.22047, 'longitude': 4.40026}


class FakeEntity:
    """Minimal in-memory stand-in for an AppDaemon Entity."""

    def __init__(self, state: Any = None) -> None:
        self.state = state
        self.attributes: dict[str, Any] = {}
        self.listeners: list[Any] = []

    def get_state(self) -> Any:
        return self.state

    def is_state(self, value: Any) -> bool:
        return self.state == value

    def set_state(
        self,
        *,
        state: Any = None,
        attributes: dict[str, Any] | None = None,
        replace: bool = False,
    ) -> None:
        if state is not None:
            self.state = state
        if attributes is not None:
            if replace:
                self.attributes = dict(attributes)
            else:
                self.attributes.update(attributes)

    def listen_state(self, callback: Any, **_kwargs: Any) -> None:
        self.listeners.append(callback)


def make_app(
    now: datetime,
    *,
    start_at_plag: bool = False,
    extra_args: dict[str, Any] | None = None,
) -> tuple[Any, dict[str, FakeEntity]]:
    """Create a JewcalAppDaemon instance wired to fake entities and clock."""
    entities: dict[str, FakeEntity] = {
        'input_boolean.jewcal_issur_melacha_starts_plag': FakeEntity(
            'on' if start_at_plag else 'off'
        ),
    }

    def get_entity(entity_id: str) -> FakeEntity:
        return entities.setdefault(entity_id, FakeEntity())

    app: Any = object.__new__(JewcalAppDaemon)
    app.args = dict(ANTWERP_ARGS)
    if extra_args is not None:
        app.args.update(extra_args)
    app.get_entity = get_entity
    app.get_timezone = lambda: 'Europe/Brussels'
    app.get_now = lambda: now
    app.convert_utc = datetime.fromisoformat
    app.log = MagicMock()
    app.run_at = MagicMock(return_value='timer-id')
    app.run_in = MagicMock(return_value='timer-id')
    app.cancel_timer = MagicMock()
    return app, entities


class JewcalAppDaemonTestCase(TestCase):
    """Test Friday/Shabbos transitions in JewcalAppDaemon."""

    def _run_at_time(
        self,
        now: datetime,
        *,
        start_at_plag: bool = False,
        extra_args: dict[str, Any] | None = None,
    ) -> tuple[Any, dict[str, FakeEntity]]:
        app, entities = make_app(
            now,
            start_at_plag=start_at_plag,
            extra_args=extra_args,
        )
        with (
            patch('jewcal.core.date_today', return_value=now.date()),
            patch('jewcal.core.datetime_now', return_value=now),
            patch('jewcal.models.zmanim.date_today', return_value=now.date()),
            patch('jewcal.models.zmanim.datetime_now', return_value=now),
        ):
            app.initialize()
        return app, entities

    def test_friday_afternoon_schedules_candles_or_plag(self) -> None:
        """Before Plag: Issur Melacha is off and timer is scheduled."""
        # 2024-05-31 Antwerp: plag ~20:06, candles ~21:29, tzeis ~22:58 CEST
        now = datetime(2024, 5, 31, 14, 0, tzinfo=TZ)

        app, entities = self._run_at_time(now, start_at_plag=False)
        self.assertEqual(
            entities['binary_sensor.jewcal_is_issur_melacha'].state,
            'off',
        )
        self.assertEqual(
            entities['sensor.jewcal_tzeis'].attributes['method'],
            'tzeis_hakochavim',
        )
        assert app.jewcal and app.jewcal.zmanim and app.jewcal.zmanim.hadlokas_haneiros
        app.run_at.assert_any_call(
            app.set_is_issur_melacha,
            app.jewcal.zmanim.hadlokas_haneiros + timedelta(seconds=1),
        )

        # With Starts with Plag = on -> scheduled for plag + 1s
        app_plag, entities_plag = self._run_at_time(now, start_at_plag=True)
        self.assertEqual(
            entities_plag['binary_sensor.jewcal_is_issur_melacha'].state,
            'off',
        )
        assert app_plag.jewcal and app_plag.jewcal.zmanim
        app_plag.run_at.assert_any_call(
            app_plag.set_is_issur_melacha,
            app_plag.jewcal.zmanim.plag_hamincha + timedelta(seconds=1),
        )

    def test_friday_between_plag_and_candles(self) -> None:
        """Between Plag (~20:06) and Candles (~21:29): depends on start_at_plag."""
        now = datetime(2024, 5, 31, 20, 30, tzinfo=TZ)

        _, entities_normal = self._run_at_time(now, start_at_plag=False)
        self.assertEqual(
            entities_normal['binary_sensor.jewcal_is_issur_melacha'].state,
            'off',
        )

        app_plag, entities_plag = self._run_at_time(now, start_at_plag=True)
        self.assertEqual(
            entities_plag['binary_sensor.jewcal_is_issur_melacha'].state,
            'on',
        )
        # Only tzeis timer scheduled, no past set_is_issur_melacha timer
        scheduled_callbacks = [call.args[0] for call in app_plag.run_at.call_args_list]
        self.assertNotIn(app_plag.set_is_issur_melacha, scheduled_callbacks)

    def test_friday_between_candles_and_tzeis(self) -> None:
        """After Candles (~21:29) and before Tzeis (~22:58): immediately on."""
        now = datetime(2024, 5, 31, 22, 0, tzinfo=TZ)

        app, entities = self._run_at_time(now, start_at_plag=False)
        self.assertEqual(
            entities['binary_sensor.jewcal_is_issur_melacha'].state,
            'on',
        )
        scheduled_callbacks = [call.args[0] for call in app.run_at.call_args_list]
        self.assertNotIn(app.set_is_issur_melacha, scheduled_callbacks)

    def test_motzaei_shabbos_after_tzeis_rolls_over_to_sunday(self) -> None:
        """After Tzeis on Saturday (~22:59): rolls over to Sunday, Issur Melacha off."""
        now = datetime(2024, 6, 1, 23, 30, tzinfo=TZ)

        _, entities = self._run_at_time(now, start_at_plag=False)
        self.assertEqual(
            entities['binary_sensor.jewcal_is_issur_melacha'].state,
            'off',
        )
        self.assertEqual(
            entities['sensor.jewcal_date'].attributes['gregorian'],
            '2024-06-02',
        )
        self.assertEqual(entities['sensor.jewcal_candle_lighting'].state, 'unavailable')

    def test_missing_coordinates_raises_value_error(self) -> None:
        """Missing latitude or longitude in apps.yaml raises ValueError."""
        now = datetime(2024, 5, 31, 14, 0, tzinfo=TZ)
        app, _ = make_app(now)
        app.args = {}

        with self.assertRaises(ValueError):
            app.initialize()

    def test_custom_apps_yaml_options(self) -> None:
        """Optional apps.yaml args configure diaspora, zmanim, and siren_minutes."""
        now = datetime(2024, 5, 31, 14, 0, tzinfo=TZ)

        _, entities = self._run_at_time(
            now,
            extra_args={
                'diaspora': False,
                'hadlokas_haneiros_minutes': 40,
                'tzeis_minutes': 72,
                'use_tzeis_hakochavim': False,
                'siren_minutes': 30,
            },
        )
        self.assertFalse(entities['sensor.jewcal_date'].attributes['diaspora'])
        self.assertEqual(
            entities['sensor.jewcal_tzeis'].attributes['method'],
            '72 minutes',
        )
        candles = datetime.fromisoformat(
            entities['sensor.jewcal_candle_lighting'].state
        )
        siren = datetime.fromisoformat(entities['sensor.jewcal_siren'].state)
        self.assertEqual(candles - siren, timedelta(minutes=30))

    def test_on_tzeis_and_reschedule_cancels_previous_timers(self) -> None:
        """on_tzeis triggers sensor update; rescheduling cancels prior timers."""
        now = datetime(2024, 5, 31, 14, 0, tzinfo=TZ)
        app, _ = self._run_at_time(now)

        app.on_tzeis()
        app.run_in.assert_called_once_with(app.update_sensors, 0)

        app.schedule_next_update()
        app.cancel_timer.assert_any_call('timer-id', silent=True)

        app.update_sensors()
        self.assertGreaterEqual(app.cancel_timer.call_count, 2)

    def test_yom_tov_with_candle_lighting_marks_siren_unavailable(self) -> None:
        """On a Yom Tov that is also Erev Shabbos, siren is unavailable."""
        # 2024-06-13 is Shavuos II (Diaspora, Thursday) — Issur Melacha;
        # 2024-05-03 / 2024-10-04: Rosh Hashanah II (Friday, Erev Shabbos)
        now = datetime(2024, 10, 4, 14, 0, tzinfo=TZ)

        _, entities = self._run_at_time(now)
        self.assertEqual(entities['binary_sensor.jewcal_is_issur_melacha'].state, 'on')
        self.assertEqual(entities['sensor.jewcal_siren'].state, 'unavailable')
        self.assertNotEqual(
            entities['sensor.jewcal_candle_lighting'].state, 'unavailable'
        )
