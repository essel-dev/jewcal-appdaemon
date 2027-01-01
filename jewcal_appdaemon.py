"""Jewcal App."""

from datetime import timedelta
from importlib.metadata import version
from typing import Any

from appdaemon.plugins.hass.hassapi import Hass  # pylint: disable=E0401
from jewcal import JewCal, Location

__version__ = '0.1.0'


class JewcalAppDaemon(Hass):  # pylint: disable=too-many-instance-attributes
    """Jewcal App."""

    def initialize(self):
        """Set sensors and event listeners."""
        jewcal_version = version('jewcal')
        self.log(f'Using jewcal-appdaemon {__version__} (jewcal {jewcal_version})')

        # jewcal entities
        self.version = self.get_entity('sensor.jewcal_version')
        self.version.set_state(
            state=jewcal_version,
            attributes={
                'friendly_name': 'JewCal Version',
                'icon': 'mdi:tag',
                'app_version': __version__,
            },
            replace=True,
        )
        self.jewish_date = self.get_entity('sensor.jewcal_date')
        self.shabbos = self.get_entity('sensor.jewcal_shabbos')
        self.yom_tov = self.get_entity('sensor.jewcal_yom_tov')
        self.action = self.get_entity('sensor.jewcal_action')

        # is erev and is issur melacha
        self.is_erev = self.get_entity('binary_sensor.jewcal_is_erev')
        self.is_issur_melacha = self.get_entity('binary_sensor.jewcal_is_issur_melacha')
        # turn_on_issur_melacha
        self.timer_turn_on_issur_melacha: str | None = None

        # zmanim
        self.plag = self.get_entity('sensor.jewcal_plag_hamincha')
        self.candles = self.get_entity('sensor.jewcal_candle_lighting')
        self.siren = self.get_entity('sensor.jewcal_siren')

        # start issur melacha with plag
        self.start_at_plag = self.get_entity(
            'input_boolean.jewcal_issur_melacha_starts_plag'
        )
        self.start_at_plag.listen_state(self.update_sensors)

        # tzeis
        self.tzeis = self.get_entity('sensor.jewcal_tzeis')
        self.timer_tzeis: str | None = None
        self.tzeis.listen_state(
            self.schedule_next_update, new=lambda x: x not in ['unknown', 'unavailable']
        )

        self.jewcal: JewCal | None = None

        # configuration from apps.yaml
        lat = self.args.get('latitude')
        lon = self.args.get('longitude')
        if lat is None or lon is None:
            raise ValueError('Missing latitude or longitude in apps.yaml')
        self.diaspora: bool = bool(self.args.get('diaspora', True))
        self.siren_minutes: int = int(self.args.get('siren_minutes', 40))
        self.location = Location(
            float(lat),
            float(lon),
            timezone=self.get_timezone(),
            hadlokas_haneiros_minutes=int(
                self.args.get('hadlokas_haneiros_minutes', 18)
            ),
            tzeis_minutes=int(self.args.get('tzeis_minutes', 72)),
            use_tzeis_hakochavim=bool(self.args.get('use_tzeis_hakochavim', True)),
        )
        self.tzeis_method = (
            'tzeis_hakochavim'
            if self.location.use_tzeis_hakochavim
            else f'{self.location.tzeis_minutes} minutes'
        )

        self.update_sensors()
        self.schedule_next_update()

        # setup ready
        self.log('App initialized')

    def schedule_next_update(self, *_args: Any, **_kwargs: Any):
        """Schedule update for JewCal sensors."""
        tzeis = self.tzeis.get_state()

        if isinstance(tzeis, str) and tzeis and tzeis not in ['unavailable', 'unknown']:
            tzeis_dt = self.convert_utc(tzeis)

            self.log(f'Scheduling tzeis at {tzeis_dt.astimezone()}')

            if self.timer_tzeis:
                self.cancel_timer(self.timer_tzeis, silent=True)
            self.timer_tzeis = self.run_at(self.on_tzeis, tzeis_dt)

    def on_tzeis(self, *_args: Any, **_kwargs: Any):
        """It is Tzeis (nightfall)."""
        self.log(f'It is Tzeis ({self.tzeis_method})')

        self.run_in(self.update_sensors, 0)

    def update_sensors(self, *_args: Any, **_kwargs: Any):
        """Update JewCal sensors."""
        self.log('Updating Jewcal sensors')

        if self.timer_turn_on_issur_melacha:
            self.cancel_timer(self.timer_turn_on_issur_melacha, silent=True)

        self.set_jewcal()
        self.set_is_erev()
        self.set_is_issur_melacha()
        self.set_zmanim()

    def set_jewcal(self, *_args: Any, **_kwargs: Any):
        """Set date, Shabbos, Yom Tov and action."""
        jewcal = JewCal(diaspora=self.diaspora, location=self.location)
        self.jewcal = jewcal

        zmanim = jewcal.zmanim
        if zmanim is None:
            raise ValueError('JewCal zmanim is unavailable')

        # tzeis
        self.tzeis.set_state(
            state=zmanim.tzeis.isoformat(),
            attributes={
                'friendly_name': 'Tzeis',
                'icon': 'mdi:weather-night',
                'device_class': 'timestamp',
                'method': self.tzeis_method,
            },
            replace=True,
        )

        # set date
        self.jewish_date.set_state(
            state=str(jewcal.jewish_date),
            attributes={
                'friendly_name': 'Date',
                'icon': 'mdi:calendar',
                'gregorian': jewcal.jewish_date.gregorian_date.isoformat(),
                **jewcal.to_dict(),
                'events': str(jewcal.events),
            },
            replace=True,
        )

        # set shabbos
        self.shabbos.set_state(
            state=jewcal.events.shabbos if jewcal.events.shabbos else 'off',
            attributes={
                'friendly_name': 'Shabbos',
                'icon': 'mdi:candle',
            },
            replace=True,
        )

        # set yom tov
        self.yom_tov.set_state(
            state=jewcal.events.yomtov if jewcal.events.yomtov else 'off',
            attributes={
                'friendly_name': 'Yom Tov',
                'icon': 'mdi:candle',
            },
            replace=True,
        )

        # set action
        self.action.set_state(
            state=jewcal.events.action if jewcal.events.action else 'off',
            attributes={
                'friendly_name': 'Action',
                'icon': 'mdi:candle',
            },
            replace=True,
        )

        self.log(repr(jewcal.jewish_date))
        self.log(repr(jewcal.events))

    def set_is_erev(self, *_args: Any, **_kwargs: Any):
        """Is it erev Shabbos or Yom Tov."""
        if self.jewcal is None:
            return

        self.is_erev.set_state(
            state='on' if self.jewcal.is_erev() else 'off',
            attributes={
                'friendly_name': 'Erev',
                'icon': 'mdi:candle',
            },
            replace=True,
        )

        self.log(
            f'Is Erev Shabbos or Yom Tov: {self.jewcal.is_erev()}',
            level='INFO',
        )

    def set_is_issur_melacha(self, *_args: Any, **_kwargs: Any):
        """Is it issur melacha."""
        if self.jewcal is None:
            return

        is_issur_melacha = self.jewcal.is_issur_melacha_now(
            start_at_plag=self.start_at_plag.is_state('on')
        )
        self.is_issur_melacha.set_state(
            state='on' if is_issur_melacha else 'off',
            attributes={
                'friendly_name': 'Issur Melacha',
                'icon': 'mdi:candle',
            },
            replace=True,
        )

        self.log(f'Is Issur Melacha: {is_issur_melacha}', level='INFO')

    def set_zmanim(self, *_args: Any, **_kwargs: Any):
        """Set plag hamincha, candle lighting and siren times."""
        zmanim = self.jewcal.zmanim if self.jewcal else None
        if zmanim and zmanim.hadlokas_haneiros:
            candles = zmanim.hadlokas_haneiros
            plag = zmanim.plag_hamincha

            is_start_plag = self.start_at_plag.is_state('on')
            starting_time = plag if is_start_plag else candles

            # entities
            if self.jewcal and not self.jewcal.is_issur_melacha():
                siren = starting_time - timedelta(minutes=self.siren_minutes)
                self.siren.set_state(state=siren.isoformat())
            else:
                self.siren.set_state(state='unavailable')

            self.plag.set_state(state=plag.isoformat())
            self.candles.set_state(state=candles.isoformat())

            # scheduler
            now_ = self.get_now().astimezone()
            if now_ < starting_time:
                self.timer_turn_on_issur_melacha = self.run_at(
                    self.set_is_issur_melacha,
                    starting_time + timedelta(seconds=1),
                )
        else:
            self.plag.set_state(state='unavailable')
            self.candles.set_state(state='unavailable')
            self.siren.set_state(state='unavailable')

        #  set attributes
        self.plag.set_state(
            attributes={
                'friendly_name': 'Plag Hamincha',
                'device_class': 'timestamp',
                'icon': 'mdi:candle',
            },
            replace=True,
        )

        self.candles.set_state(
            attributes={
                'friendly_name': 'Candle Lighting',
                'device_class': 'timestamp',
                'icon': 'mdi:candle',
            },
            replace=True,
        )

        self.siren.set_state(
            attributes={
                'friendly_name': 'Siren',
                'device_class': 'timestamp',
                'icon': 'mdi:bugle',
            },
            replace=True,
        )

        # log
        self.log(f'Siren: {self.siren.get_state()}', level='INFO')
        self.log(f'Plag: {self.plag.get_state()}', level='INFO')
        self.log(f'Candles: {self.candles.get_state()}', level='INFO')
