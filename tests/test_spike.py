import numpy as np
import pytest


def test_spike_settings_merge_and_decimal_threshold_validation():
    from core.spike_timer import default_spike_settings, validate_spike_settings
    config = default_spike_settings()
    assert not config['enabled']
    assert config['orange_at'] == 10
    assert config['match_threshold'] == .69
    config['orange_at'] = 7.5
    assert validate_spike_settings(config)['orange_at'] == 7.5
    for changes in [{'red_at': 8}, {'orange_at': 45}, {'red_at': 0}, {'red_at': float('nan')}]:
        with pytest.raises(ValueError):
            validate_spike_settings({**config, **changes})


def arm(timer, at=0):
    for offset in (0, .2, .4, .6):
        timer.observe('clock', at + offset)


def plant(timer, at=1):
    timer.observe('planted', at)
    timer.observe('planted', at + .1)


def test_countdown_starts_at_first_confirmed_frame_and_colors_are_editable():
    from core.spike_timer import SpikeTimer, default_spike_settings
    timer = SpikeTimer(default_spike_settings())
    arm(timer)
    plant(timer)
    assert timer.remaining(1.1) == pytest.approx(44.9)
    assert timer.color(35.99) == 'green'
    assert timer.color(36) == 'orange'
    assert timer.color(42) == 'red'
    timer.configure({**default_spike_settings(), 'orange_at': 7.5})
    assert timer.remaining(10) == 36
    assert timer.color(38) == 'green'
    assert timer.color(38.5) == 'orange'
    assert timer.remaining(100) == 0


def test_flicker_or_continued_icon_never_restarts_timer():
    from core.spike_timer import SpikeTimer, default_spike_settings
    timer = SpikeTimer(default_spike_settings())
    arm(timer)
    plant(timer)
    timer.observe('unknown', 5)
    timer.observe('planted', 5.2)
    timer.observe('planted', 20)
    assert timer.remaining(20) == 26
    timer.observe('planted', 50)
    assert timer.remaining(50) == 0
    assert timer.started_at == 1


def test_first_matching_icon_starts_immediately_without_clock_baseline():
    from core.spike_timer import SpikeTimer, default_spike_settings
    timer = SpikeTimer(default_spike_settings())
    timer.observe('planted', 10)
    assert timer.remaining(10) == 45
    assert timer.remaining(11) == 44
    assert timer.state == 'active'
    arm(timer, 20)
    plant(timer, 21)
    assert timer.remaining(22) == 33


def test_focus_pause_preserves_clock_and_resets_visual_streaks():
    from core.spike_timer import SpikeTimer, default_spike_settings
    timer = SpikeTimer(default_spike_settings())
    arm(timer)
    plant(timer)
    timer.pause_observations()
    assert timer.remaining(10) == 36
    timer.observe('unknown', 10)
    timer.observe('planted', 10.1)
    assert timer.remaining(10.1) == pytest.approx(35.9)
    for at in np.arange(11, 13.3, .2):
        timer.observe('unknown', float(at))
    assert timer.state == 'active'
    assert timer.remaining(14) == 32
    plant(timer, 15)
    assert timer.remaining(16) == 30


def test_clock_cannot_interrupt_cycle_and_rearms_only_after_expiry():
    from core.spike_timer import SpikeTimer, default_spike_settings
    timer = SpikeTimer(default_spike_settings())
    arm(timer)
    plant(timer)
    arm(timer, 20)
    assert timer.remaining(21) == 25
    arm(timer, 47)
    assert timer.remaining(48) == 0
    arm(timer, 52)
    assert timer.remaining(53) is None
    plant(timer, 53)
    assert timer.remaining(54) == 44


def test_real_supplied_images_classify_before_and_after_plant():
    from core.spike_vision import SpikeDetector, load_rgb_image, detection_rect
    from core.spike_timer import default_spike_settings
    from pathlib import Path
    root = Path(__file__).parent / 'fixtures'
    detector = SpikeDetector()
    for filename, expected in [('spike-unplanted.png', 'clock'), ('spike-planted.png', 'planted')]:
        rgb = load_rgb_image(root / filename)
        result = detector.classify(rgb)
        assert result.kind == expected


def test_detection_rejects_red_flash_white_screen_and_tolerates_dim_icon():
    from core.spike_vision import SpikeDetector, load_rgb_image
    from pathlib import Path
    detector = SpikeDetector()
    rgb = load_rgb_image(Path(__file__).parent / 'fixtures' / 'spike-planted.png')
    assert detector.classify((rgb.astype(float) * .65).astype(np.uint8)).kind == 'planted'
    assert detector.classify(np.full_like(rgb, [220, 20, 20])).kind == 'unknown'
    assert detector.classify(np.full_like(rgb, 255)).kind == 'unknown'
    assert detector.classify(np.zeros_like(rgb)).kind == 'unknown'


def test_roi_tracks_physical_height_and_center_on_multiple_aspect_ratios():
    from core.spike_vision import detection_rect
    from core.spike_timer import default_spike_settings
    config = default_spike_settings()
    for width, height in [(1920,1080), (1280,720), (2560,1440), (2560,1080)]:
        x,y,w,h = detection_rect(width,height,config)
        assert x + w/2 == pytest.approx(width/2, abs=1)
        assert w == pytest.approx(96*height/1080, abs=1)
        assert 0 <= y and y+h <= height


@pytest.mark.parametrize('pause', [True, False])
def test_first_icon_after_pause_or_unknown_starts_without_baseline(pause):
    from core.spike_timer import SpikeTimer
    timer = SpikeTimer()
    arm(timer)
    if pause:
        timer.pause_observations()
    else:
        timer.observe('unknown', 10)
    plant(timer, 30)
    assert timer.remaining(31) == 44
    assert timer.state == 'active'


def test_sparse_observations_do_not_count_as_continuous_evidence():
    from core.spike_timer import SpikeTimer
    timer = SpikeTimer()
    timer.observe('clock', 0)
    timer.observe('clock', 30)
    assert not timer.armed
    arm(timer, 31)
    plant(timer, 32)
    timer.observe('unknown', 33)
    timer.observe('unknown', 40)
    assert timer.remaining(40) == 37


def test_red_round_clock_digits_are_a_valid_preplant_baseline():
    from core.spike_vision import SpikeDetector, load_rgb_image
    from pathlib import Path
    rgb = load_rgb_image(Path(__file__).parent/'fixtures'/'spike-unplanted.png')
    white = (rgb.min(axis=2) > 230) & (rgb.max(axis=2).astype(int)-rgb.min(axis=2).astype(int) < 25)
    rgb[white] = [255, 50, 50]
    assert SpikeDetector().classify(rgb).kind == 'clock'


def test_shifted_spike_never_rearms_as_round_clock():
    from core.spike_vision import SpikeDetector, load_rgb_image
    from pathlib import Path
    rgb = load_rgb_image(Path(__file__).parent/'fixtures'/'spike-planted.png')
    detector = SpikeDetector()
    for dy in range(-6,7):
        for dx in range(-6,7):
            shifted = np.zeros_like(rgb)
            shifted[max(0,dy):min(88,88+dy),max(0,dx):min(96,96+dx)] = rgb[max(0,-dy):min(88,88-dy),max(0,-dx):min(96,96-dx)]
            assert detector.classify(shifted).kind != 'clock', (dx,dy)


def test_adjustable_match_threshold_accepts_shifted_icon_at_69_percent():
    from core.spike_vision import SpikeDetector, load_rgb_image
    from pathlib import Path
    rgb = load_rgb_image(Path(__file__).parent/'fixtures'/'spike-planted.png')
    shifted = np.zeros_like(rgb)
    shifted[3:,5:] = rgb[:-3,:-5]
    detector = SpikeDetector()
    detection = detector.classify(shifted)
    assert .69 <= detection.score < .72
    assert detection.kind == 'planted'
    assert detector.classify(shifted,.72).kind == 'unknown'
    assert detector.classify(shifted,detection.score).kind == 'planted'
    assert detector.classify(shifted,np.nextafter(detection.score,1)).kind != 'planted'


@pytest.mark.parametrize('kind', ['clock', 'unknown', 'planted'])
def test_every_observation_keeps_original_deadline_for_full_45_seconds(kind):
    from core.spike_timer import SpikeTimer
    timer = SpikeTimer()
    timer.observe('planted',100)
    for at in np.arange(100.1,145,.1):
        timer.observe(kind,float(at))
        assert timer.started_at == 100
        assert timer.remaining(float(at)) == pytest.approx(145-at)
    assert timer.remaining(145) == 0
    timer.observe('unknown',150)
    assert timer.remaining(150) is None
    timer.observe('planted',151)
    assert timer.remaining(151) == 45


def test_automatic_reset_after_45_seconds_plus_5_without_observations():
    from core.spike_timer import SpikeTimer
    timer=SpikeTimer()
    timer.observe('planted',100)
    timer.advance(144.9)
    assert timer.remaining(144.9) == pytest.approx(.1)
    timer.advance(145)
    assert timer.remaining(145) == 0
    timer.observe('clock',145.1)
    timer.observe('clock',145.3)
    timer.observe('clock',145.7)
    timer.observe('planted',149.9)
    assert timer.started_at == 100
    timer.advance(150)
    assert timer.started_at is None and timer.state == 'waiting'
    timer.observe('planted',150.1)
    assert timer.remaining(150.1) == 45
