"""Isolated measured-data files; original map/profile JSON remains untouched."""

import json
from uuid import uuid4

from core.storage import JsonStore
from core.survey import empty_survey, validate_survey
from core.survey_defaults import survey_settings, validate_settings
from core.profiles import initial_catalog, validate_catalog, active_profile


class SurveyStore(JsonStore):
    def _initial_settings(self):
        defaults = survey_settings()
        legacy = self.directory / 'config.json'
        if legacy.exists():
            try:
                old = json.loads(legacy.read_text(encoding='utf-8-sig'))
                if isinstance(old, dict):
                    for field in ('sensitivity', 'center_x', 'center_y', 'circle_radius', 'monitor_name'):
                        if field in old:
                            defaults[field] = old[field]
                return validate_settings(defaults)
            except (OSError, ValueError, TypeError):
                return survey_settings()
        return defaults

    def load_survey(self):
        if (self.directory / 'profiles.json').exists():
            settings, catalog = self.load_profiles()
            return settings, active_profile(catalog)['survey']
        settings = self._read('settings.json', self._initial_settings, validate_settings)
        survey = self._read('survey.json', empty_survey, validate_survey)
        for name, data in [('settings.json', settings), ('survey.json', survey)]:
            if not (self.directory / name).exists():
                self._write(name, data)
        return settings, survey

    def save_settings(self, settings):
        self._write('settings.json', validate_settings(settings))

    def save_survey(self, data):
        data = validate_survey(data)
        if (self.directory / 'profiles.json').exists():
            settings, catalog = self.load_profiles()
            active_profile(catalog)['survey'] = data
            self.save_profiles(catalog)
        else:
            self._write('survey.json', data)

    def load_profiles(self):
        settings = self._read('settings.json', self._initial_settings, validate_settings)
        def migrate():
            survey = self._read('survey.json', empty_survey, validate_survey)
            return initial_catalog(survey)
        catalog = self._read('profiles.json', migrate, validate_catalog)
        # Validate everything before creating missing files; existing sources
        # remain byte-for-byte intact during migration.
        if not (self.directory / 'profiles.json').exists():
            self._write('profiles.json', catalog)
        if not (self.directory / 'settings.json').exists():
            self._write('settings.json', settings)
        return settings, catalog

    def save_profiles(self, catalog):
        self._write('profiles.json', validate_catalog(catalog))

    def archive_profile(self, profile):
        checked = validate_catalog({'schema_version': 1, 'active_profile_id': profile['id'],
                                    'profiles': [profile]})['profiles'][0]
        archive = SurveyStore(self.directory / 'profile-archives')
        archive._write(f'{uuid4().hex}.json', checked)

    def archive(self, data):
        directory = self.directory / 'surveys'
        archive = SurveyStore(directory)
        archive._write(f'{uuid4().hex}.json', validate_survey(data))
