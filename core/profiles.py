"""Validated, named measured trajectories with independent surveys."""

import unicodedata
from uuid import uuid4

from core.survey import empty_survey, validate_survey

DEFAULT_SAMPLE_TARGET = 15


def profile_name(value):
    if not isinstance(value, str):
        raise ValueError('Tên profile phải là chuỗi')
    value = unicodedata.normalize('NFC', value.strip())
    if not 1 <= len(value) <= 80 or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError('Tên profile cần 1–80 ký tự và không chứa ký tự điều khiển')
    return value


def new_profile(name, survey=None):
    return {'id': uuid4().hex, 'name': profile_name(name),
            'target_samples': DEFAULT_SAMPLE_TARGET,
            'survey': validate_survey(survey if survey is not None else empty_survey())}


def initial_catalog(survey=None):
    profile = new_profile('Quỹ đạo hiện tại', survey)
    return {'schema_version': 1, 'active_profile_id': profile['id'], 'profiles': [profile]}


def validate_catalog(data):
    if not isinstance(data, dict) or type(data.get('schema_version')) is not int or data['schema_version'] != 1:
        raise ValueError('Không hỗ trợ phiên bản tệp profile này')
    profiles = data.get('profiles')
    if not isinstance(profiles, list) or not 1 <= len(profiles) <= 1000:
        raise ValueError('Cần ít nhất một profile và tối đa 1000 profile')
    clean, ids, names = [], set(), set()
    for profile in profiles:
        if not isinstance(profile, dict):
            raise ValueError('Dữ liệu profile không hợp lệ')
        identifier = profile.get('id')
        if not isinstance(identifier, str) or not identifier or identifier in ids:
            raise ValueError('ID profile bị thiếu hoặc trùng')
        name = profile_name(profile.get('name'))
        if name.casefold() in names:
            raise ValueError('Tên profile đã tồn tại')
        target = profile.get('target_samples', DEFAULT_SAMPLE_TARGET)
        if type(target) is not int or not 5 <= target <= 1000:
            raise ValueError('Mục tiêu khảo sát cần là số nguyên từ 5 đến 1000')
        ids.add(identifier)
        names.add(name.casefold())
        clean.append({'id': identifier, 'name': name, 'target_samples': target,
                      'survey': validate_survey(profile.get('survey'))})
    if not isinstance(data.get('active_profile_id'), str) or data['active_profile_id'] not in ids:
        raise ValueError('Profile đang chọn không tồn tại')
    return {'schema_version': 1, 'active_profile_id': data['active_profile_id'], 'profiles': clean}


def active_profile(catalog):
    return next(profile for profile in catalog['profiles'] if profile['id'] == catalog['active_profile_id'])
