"""Calibrated in-game projectile ballistics and official VALORANT minimap transforms."""

import math
from typing import Dict, Tuple
from scipy.interpolate import CubicSpline

# Official VALORANT world-to-minimap radar dimensions
# Source-verified from UAresMinimapManager::UpdateWorldToMinimapMatrix (0x146F0B300),
# SMinimapLayout::OnArrangeChildren (0x147AEEF50), and AAresMinimapCamera
# (NewSceneCaptureComponent2D.OrthoWidth = 1024.0 * RootComponent.Scale3D.X)
# in extracted 13.09 map assets (ShooterGame/Content/Maps/**/*.umap):
# Base radar radius (UV = 0.5 at minimap_zoom = 1.0) = OrthoWidth / 2 = 512.0 * Scale3D (UU)
# = (OrthoWidth / 200.0) meters.
MAP_DATA: Dict[str, dict] = {
    'Ascent':   {'radius_m': 71.68, 'ortho_width_uu': 14336.0, 'scale_3d': 14.0,     'display_name': 'Ascent'},
    'Bind':     {'radius_m': 84.48, 'ortho_width_uu': 16896.0, 'scale_3d': 16.5,     'display_name': 'Bind'},
    'Breeze':   {'radius_m': 71.68, 'ortho_width_uu': 14336.0, 'scale_3d': 14.0,     'display_name': 'Breeze'},
    'Fracture': {'radius_m': 64.00, 'ortho_width_uu': 12800.0, 'scale_3d': 12.5,     'display_name': 'Fracture'},
    'Haven':    {'radius_m': 66.56, 'ortho_width_uu': 13312.0, 'scale_3d': 13.0,     'display_name': 'Haven'},
    'Icebox':   {'radius_m': 69.12, 'ortho_width_uu': 13824.0, 'scale_3d': 13.5,     'display_name': 'Icebox'},
    'Lotus':    {'radius_m': 69.12, 'ortho_width_uu': 13824.0, 'scale_3d': 13.5,     'display_name': 'Lotus'},
    'Pearl':    {'radius_m': 64.00, 'ortho_width_uu': 12800.0, 'scale_3d': 12.5,     'display_name': 'Pearl'},
    'Split':    {'radius_m': 64.00, 'ortho_width_uu': 12800.0, 'scale_3d': 12.5,     'display_name': 'Split'},
    'Sunset':   {'radius_m': 64.00, 'ortho_width_uu': 12800.0, 'scale_3d': 12.5,     'display_name': 'Sunset'},
    'Abyss':    {'radius_m': 62.00, 'ortho_width_uu': 12400.0, 'scale_3d': 12.109375,'display_name': 'Abyss'},
    'Corrode':  {'radius_m': 71.68, 'ortho_width_uu': 14336.0, 'scale_3d': 14.0,     'display_name': 'Corrode'},
    'Range':    {'radius_m': 56.32, 'ortho_width_uu': 11264.0, 'scale_3d': 11.0,     'display_name': 'Phòng tập (The Range)'},
    'Summit':   {'radius_m': 67.00, 'ortho_width_uu': 13400.0, 'scale_3d': 13.0859375,'display_name': 'Summit'},
}

VALORANT_AGENT_EYE_HEIGHT = 1.62
VALORANT_STANDARD_GRAVITY = 9.80665
VALORANT_CAMERA_PITCH_MIN = -90.0
VALORANT_CAMERA_PITCH_MAX = 90.0
# Source-verified native APlayerCameraManager::ViewPitchMin (+0x2A7C) and ViewPitchMax (+0x2A80)
# in VALORANT-Win64-Shipping.exe (13.09, APlayerCameraManager ctor 0x14490D440 at 0x14490D632 / 0x14490D63C,
# inherited unchanged by AShooterCamera 0x146C71680 and enforced by LimitViewPitch 0x144913060):
# IEEE-754 float32 0xC2B3CCCD = -89.90000152587890625, 0x42B3CCCD = +89.90000152587890625.
NATIVE_CAMERA_PITCH_MIN = -89.90000152587890625
NATIVE_CAMERA_PITCH_MAX = 89.90000152587890625

# Movement throw physics states (Standing is primary for commercial release)
THROW_MODES: Dict[str, dict] = {
    'standing': {
        'id': 'standing',
        'name': 'Đứng ném (Standing)',
        'short': 'Đứng ném',
        'icon': '',
        'v_run': 0.0,
        'v_jump': 0.0,
        'description': 'Tư thế đứng yên tiêu chuẩn cho mọi góc ném (chuẩn 100%).'
    },
    'walking': {
        'id': 'walking',
        'name': 'Đi bộ ném (Walking — Shift+W)',
        'short': 'Đi bộ',
        'icon': '',
        'v_run': 3.0,
        'v_jump': 0.0,
        'description': 'Giữ phím Shift + W tiến tới khi ném (+3.0 m/s).'
    },
    'running': {
        'id': 'running',
        'name': 'Chạy ném (Running — W Run-throw)',
        'short': 'Chạy ném',
        'icon': '',
        'v_run': 5.4,
        'v_jump': 0.0,
        'description': 'Chạy thẳng về phía trước (W) khi ném (+5.4 m/s).'
    },
    'jump_throw': {
        'id': 'jump_throw',
        'name': 'Nhảy ném tại chỗ (Jump-Throw)',
        'short': 'Nhảy ném',
        'icon': '',
        'v_run': 0.0,
        'v_jump': 4.8,
        'description': 'Nhảy tại chỗ (Space) rồi ném trong 100ms (+4.8 m/s).'
    },
    'run_jump_throw': {
        'id': 'run_jump_throw',
        'name': 'Chạy nhảy ném (Run + Jump-Throw)',
        'short': 'Chạy nhảy ném',
        'icon': '',
        'v_run': 5.4,
        'v_jump': 4.8,
        'description': 'Chạy đà (W) + Nhảy (Space) rồi ném để đạt tầm xa cực đại.'
    },
}

_ABILITY_V0: Dict[str, float] = {
    'heavy_molly': 27.8,
    'standard_throw': 21.0,
    'deadlock_net': 21.0,
    'cypher_cage': 16.0,
    'kayo_knife': 38.2,
    'sova_arrow_0': 20.8,
    'sova_arrow_1': 27.5,
    'sova_arrow_2': 38.2,
    'sova_arrow_3': 54.0,
    'sova_arrow_4': 54.0,
    'sova_bow': 20.8,
}

# Empirical ground-truth trajectory knots verified directly from in-game VALORANT simulation
_ABILITY_KNOTS: Dict[str, dict] = {
    'heavy_molly': {
        'name': 'Heavy Molly (Brimstone Q / Viper C / Clove Q / Sage Q / Miks C)',
        'max_range_m': 77.0,
        'description': 'Brimstone Incendiary (Q), Viper Snake Bite (C), Clove Meddle (Q), Sage Slow Orb (Q), Miks M-Pulse (C) (Tối đa 77m)',
        'angles': [-90.0, -70.0, -50.0, -30.0, -20.0, -10.0, 10.0, 30.0, 35.0, 50.0, 60.0, 70.0, 80.0, 84.8],
        'meters': [0.0, 1.5, 2.0, 4.0, 7.0, 13.0, 48.0, 74.5, 77.0, 73.0, 62.0, 45.0, 25.0, 15.0]
    },
    'standard_throw': {
        'name': 'Standard Throw (Killjoy / Viper Q / KAY/O / Gekko / Deadlock / Raze)',
        'max_range_m': 43.5,
        'description': 'Killjoy Nanoswarm, Viper Poison Cloud, Gekko Mosh, KAY/O Frag, Deadlock GravNet, Raze Paint (Tối đa 43.5m)',
        'angles': [-90.0, -70.0, -50.0, -30.0, -20.0, -10.0, 10.0, 30.0, 35.0, 50.0, 60.0, 70.0, 80.0, 84.8],
        'meters': [0.0, 1.0, 2.0, 4.0, 6.0, 10.0, 29.0, 42.0, 43.5, 42.0, 35.5, 25.5, 14.0, 8.0]
    },
    'deadlock_net': {
        'name': 'Deadlock GravNet (Lưới Deadlock)',
        'max_range_m': 43.5,
        'description': 'Lựu đạn lưới trọng lực Deadlock GravNet (Tối đa 43.5m)',
        'angles': [-90.0, -70.0, -50.0, -30.0, -20.0, -10.0, 10.0, 30.0, 35.0, 50.0, 60.0, 70.0, 80.0, 84.8],
        'meters': [0.0, 1.0, 2.0, 4.0, 6.0, 10.0, 29.0, 42.0, 43.5, 42.0, 35.5, 25.5, 14.0, 8.0]
    },
    'cypher_cage': {
        'name': 'Cypher Cyber Cage (Bổng / Nhẹ)',
        'max_range_m': 24.4,
        'description': 'Lồng Cyber Cage của Cypher ném bổng cự ly ngắn (Tối đa 24.4m)',
        'angles': [-90.0, -50.0, -20.0, -10.0, 0.0, 10.0, 20.0, 30.0, 35.0, 50.0, 60.0, 70.0, 80.0, 84.8],
        'meters': [0.0, 2.0, 5.0, 8.0, 13.0, 18.0, 22.0, 24.0, 24.4, 23.0, 20.0, 14.0, 7.0, 0.0]
    },
    'kayo_knife': {
        'name': 'Dao Áp Chế (KAY/O ZERO/point Knife)',
        'max_range_m': 129.0,
        'description': 'Dao trinh sát áp chế của KAY/O (Tối đa 129m, chung sơ tốc cung Sova 2 vạch)',
        'angles': [-90.0, -70.0, -50.0, -30.0, -20.0, -10.0, 10.0, 30.0, 35.0, 50.0, 60.0, 70.0, 80.0, 88.0],
        'meters': [0.0, 1.5, 2.0, 4.0, 5.0, 11.0, 85.0, 129.0, 127.0, 101.0, 74.0, 45.0, 20.0, 4.0]
    },
    'sova_arrow_0': {
        'name': 'Sova Bow (0 Vạch / Tap nhấp chuột)',
        'max_range_m': 42.0,
        'description': 'Cung Sova nhấp nhả chuột trái không tụ lực (< 0.35s, tối đa 42m)',
        'angles': [-90.0, -70.0, -50.0, -30.0, -20.0, -10.0, 10.0, 30.0, 35.0, 50.0, 61.0, 72.0, 81.0, 88.0],
        'meters': [0.0, 1.0, 2.0, 3.5, 5.0, 10.0, 33.0, 42.0, 41.0, 32.0, 23.0, 14.0, 7.0, 1.5]
    },
    'sova_arrow_1': {
        'name': 'Sova Bow (1 Vạch)',
        'max_range_m': 72.0,
        'description': 'Cung Sova nạp 1 vạch lực (0.35s ~ 0.75s, tối đa 72m)',
        'angles': [-90.0, -70.0, -50.0, -30.0, -19.0, -10.0, 10.0, 30.0, 35.0, 50.0, 60.0, 71.0, 81.0, 88.0],
        'meters': [0.0, 1.5, 2.0, 3.4, 5.0, 11.0, 52.0, 72.0, 70.0, 55.0, 40.0, 25.0, 11.0, 3.0]
    },
    'sova_arrow_2': {
        'name': 'Sova Bow (2 Vạch)',
        'max_range_m': 129.0,
        'description': 'Cung Sova nạp 2 vạch lực (0.75s ~ 1.15s, tối đa 129m)',
        'angles': [-90.0, -70.0, -50.0, -30.0, -20.0, -10.0, 10.0, 30.0, 35.0, 50.0, 60.0, 70.0, 80.0, 88.0],
        'meters': [0.0, 1.5, 2.0, 4.0, 5.0, 11.0, 85.0, 129.0, 127.0, 101.0, 74.0, 45.0, 20.0, 4.0]
    },
    'sova_arrow_3': {
        'name': 'Sova Bow (Full lực 3 vạch)',
        'max_range_m': 256.0,
        'description': 'Cung Sova nạp 3 vạch đầy lực (≥ 1.15s, tối đa 256m)',
        'angles': [-90.0, -70.0, -50.0, -30.0, -16.0, -10.0, 10.0, 30.0, 35.0, 50.0, 60.0, 70.0, 78.0, 84.8],
        'meters': [0.0, 1.5, 2.0, 4.0, 5.0, 11.0, 169.0, 256.0, 256.0, 211.0, 155.0, 95.0, 48.0, 8.0]
    },
    'sova_arrow_4': {
        'name': 'Sova Bow (Full lực 3 vạch)',
        'max_range_m': 256.0,
        'description': 'Cung Sova nạp 3 vạch đầy lực (≥ 1.15s, tối đa 256m)',
        'angles': [-90.0, -70.0, -50.0, -30.0, -16.0, -10.0, 10.0, 30.0, 35.0, 50.0, 60.0, 70.0, 78.0, 84.8],
        'meters': [0.0, 1.5, 2.0, 4.0, 5.0, 11.0, 169.0, 256.0, 256.0, 211.0, 155.0, 95.0, 48.0, 8.0]
    },
    'sova_bow': {
        'name': 'Sova Bow (Cung Sova)',
        'max_range_m': 256.0,
        'description': 'Cung Sova trinh sát & sốc điện (tụ lực 0 ~ 3 vạch)',
        'angles': [-90.0, -70.0, -50.0, -30.0, -20.0, -10.0, 10.0, 30.0, 35.0, 50.0, 61.0, 72.0, 81.0, 88.0],
        'meters': [0.0, 1.0, 2.0, 3.5, 5.0, 10.0, 33.0, 42.0, 41.0, 32.0, 23.0, 14.0, 7.0, 1.5]
    }
}

# Pre-computed Natural Cubic Spline interpolators matching in-game flight simulation
_INTERPOLATORS: Dict[str, CubicSpline] = {
    key: CubicSpline(info['angles'], info['meters'], bc_type='natural')
    for key, info in _ABILITY_KNOTS.items()
}

ABILITY_PROFILES: Dict[str, dict] = {
    key: {
        'name': info['name'],
        'max_range_m': info['max_range_m'],
        'description': info['description']
    }
    for key, info in _ABILITY_KNOTS.items()
}

# Structured Tactical Ability Groups (Verified Native Lineups)
ABILITY_GROUPS: Dict[str, dict] = {
    'brimstone_molotov_plane': {
        'id': 'brimstone_molotov_plane',
        'name': 'Brimstone Q · Bom Lửa (Incendiary)',
        'agents_text': 'Brimstone (Q — Incendiary) · Ném chặn gỡ Spike & chiếm Site',
        'notes': 'Quỹ đạo ném chuẩn xác, tự động tính các nhịp nảy đến tâm lửa. Thời gian cháy: 7.0s.',
        'ability_key': 'brimstone_molotov_plane',
    },
    'viper_snake_bite_plane': {
        'id': 'viper_snake_bite_plane',
        'name': 'Viper C · Độc Axit (Snake Bite)',
        'agents_text': 'Viper (C — Snake Bite) · Vỡ ngay khi chạm đất',
        'notes': 'Vùng axit gây suy yếu và trừ máu nhanh. Tác dụng tức thì khi tiếp đất.',
        'ability_key': 'viper_snake_bite_plane',
    },
    'viper_poison_cloud_plane': {
        'id': 'viper_poison_cloud_plane',
        'name': 'Viper Q · Cầu Khói Độc (Poison Cloud)',
        'agents_text': 'Viper (Q — Poison Cloud) · Đặt thiết bị khói độc',
        'notes': 'Thiết bị khói kích hoạt từ xa, dừng ngay khi tiếp đất.',
        'ability_key': 'viper_poison_cloud_plane',
    },
    'killjoy_nanoswarm_plane': {
        'id': 'killjoy_nanoswarm_plane',
        'name': 'Killjoy C · Bọ Nano (Nanoswarm)',
        'agents_text': 'Killjoy (C — Nanoswarm) · Lựu đạn bọ nano tàng hình',
        'notes': 'Dừng ngay tại vị trí tiếp đất, sẵn sàng kích hoạt từ xa.',
        'ability_key': 'killjoy_nanoswarm_plane',
    },
    'kayo_fragment_plane': {
        'id': 'kayo_fragment_plane',
        'name': 'KAY/O C · Lựu Đạn Nổ (FRAG/ment)',
        'agents_text': 'KAY/O (C — FRAG/ment) · Kích hoạt nổ 4 nhịp sóng xung',
        'notes': 'Dừng tại điểm chạm sàn và phát nổ 4 xung lực cực mạnh.',
        'ability_key': 'kayo_fragment_plane',
    },
    'kayo_knife_plane': {
        'id': 'kayo_knife_plane',
        'name': 'KAY/O E · Dao Câm Lặng (ZERO/point)',
        'agents_text': 'KAY/O (E — ZERO/point) · Dao trinh sát & áp chế kỹ năng',
        'notes': 'Cắm ngay tại điểm chạm đầu tiên và quét sóng câm lặng diện rộng.',
        'ability_key': 'kayo_knife_plane',
    },
    'gekko_mosh_pit_plane': {
        'id': 'gekko_mosh_pit_plane',
        'name': 'Gekko C · Bãi Mìn Mosh (Mosh Pit)',
        'agents_text': 'Gekko (C — Mosh Pit) · Bung vùng sát thương diện rộng',
        'notes': 'Bung chất nhờn nổ ngay khi chạm đất, gây sát thương chí mạng ở tâm.',
        'ability_key': 'gekko_mosh_pit_plane',
    },
    'phoenix_hot_hands_plane': {
        'id': 'phoenix_hot_hands_plane',
        'name': 'Phoenix E · Cầu Lửa (Hot Hands)',
        'agents_text': 'Phoenix (E — Hot Hands) · Tự rơi thẳng sau 1.5s bay',
        'notes': 'Cầu lửa tự rơi thẳng đứng sau 1.5 giây bay trên không và tạo lửa khi chạm đất.',
        'ability_key': 'phoenix_hot_hands_plane',
    },
    'sova_recon_plane': {
        'id': 'sova_recon_plane',
        'name': 'Sova E/Q · Cung Tên (Recon / Shock Bolt)',
        'agents_text': 'Sova (E/Q — Cung Trinh Sát & Sốc Điện) · (0–3 vạch, 0–2 nảy)',
        'notes': 'Hai kỹ năng dùng chung cơ chế đạn đạo cung: 4 mức tụ lực chuột trái và 0–2 nhịp nảy (Phím tắt: Alt+B).',
        'ability_key': 'sova_recon_plane',
        'is_sova': True,
    },
    'sova_shock_plane': {
        'id': 'sova_shock_plane',
        'name': 'Sova Q · Cung Sốc Điện (Shock Bolt)',
        'agents_text': 'Sova (Q — Shock Bolt) · Mũi tên sốc điện sát thương (0–3 vạch, 0–2 nảy)',
        'notes': 'Dùng chung cơ chế đạn đạo với Sova E.',
        'ability_key': 'sova_shock_plane',
        'is_sova': True,
        'hidden': True,
    },
    'cypher_cage_plane': {
        'id': 'cypher_cage_plane',
        'name': 'Cypher Q · Lồng Khói (Cyber Cage)',
        'agents_text': 'Cypher (Q — Cyber Cage) · Lồng khói bổng cự ly ngắn',
        'notes': 'Dừng ngay tại điểm chạm đất, kích hoạt lồng cản tầm nhìn từ xa.',
        'ability_key': 'cypher_cage_plane',
    },
    'deadlock_gravnet_plane': {
        'id': 'deadlock_gravnet_plane',
        'name': 'Deadlock C · Lưới Trọng Lực (GravNet)',
        'agents_text': 'Deadlock (C — GravNet) · Lưới trói chân & bắt ngồi',
        'notes': 'Bung lưới trọng lực ngay khi chạm đất, buộc kẻ địch phải ngồi xuống.',
        'ability_key': 'deadlock_gravnet_plane',
    },
    'sage_slow_orb_plane': {
        'id': 'sage_slow_orb_plane',
        'name': 'Sage Q · Ngọc Làm Chậm (Slow Orb)',
        'agents_text': 'Sage (Q — Slow Orb) · Vùng băng làm chậm bước chân',
        'notes': 'Vỡ ngay khi chạm đất, tạo vùng băng cản bước di chuyển của địch.',
        'ability_key': 'sage_slow_orb_plane',
    },
    'clove_meddle_plane': {
        'id': 'clove_meddle_plane',
        'name': 'Clove Q · Hạt Hư Vô (Meddle)',
        'agents_text': 'Clove (Q — Meddle) · Vùng suy rữa (Decay)',
        'notes': 'Nổ ngay khi chạm đất, gây suy rữa tức thì 90 HP kẻ địch.',
        'ability_key': 'clove_meddle_plane',
    },
    'vyse_razorvine_plane': {
        'id': 'vyse_razorvine_plane',
        'name': 'Vyse C · Tổ Bẫy Gai (Razorvine)',
        'agents_text': 'Vyse (C — Razorvine) · Bẫy gai cản đường tàng hình',
        'notes': 'Đặt tổ bẫy gai ngay tại điểm tiếp đất, làm chậm và gây sát thương khi kích hoạt.',
        'ability_key': 'vyse_razorvine_plane',
    },
    'fade_haunt_plane': {
        'id': 'fade_haunt_plane',
        'name': 'Fade E/Q · Mắt Soi & Trói Chân (Haunt / Seize)',
        'agents_text': 'Fade (E/Q — Mắt Do Thám & Lưới Trói Chân) · Tự cắm sau 1.5s (Divebomb)',
        'notes': 'Hai kỹ năng dùng chung cơ chế đạn đạo cầu bóng tối: Tự đâm thẳng xuống đất sau 1.5s trên không.',
        'ability_key': 'fade_haunt_plane',
    },
    'fade_seize_plane': {
        'id': 'fade_seize_plane',
        'name': 'Fade Q · Lưới Trói Chân (Seize)',
        'agents_text': 'Fade (Q — Seize) · Tự cắm sau 1.5s / Trói & Điếc',
        'notes': 'Dùng chung cơ chế đạn đạo với Fade E.',
        'ability_key': 'fade_seize_plane',
        'hidden': True,
    },
    'raze_paint_shells_plane': {
        'id': 'raze_paint_shells_plane',
        'name': 'Raze E · Lựu Đạn Chùm (Paint Shells — Chuột trái / Ném xa)',
        'agents_text': 'Raze (E — Paint Shells / Ném xa) · Nổ sau 2.0s',
        'notes': 'Đạn nổ đúng sau 2.0 giây thành 4 lựu đạn con. Ở góc cao tự nổ trên không (Airburst).',
        'ability_key': 'raze_paint_shells_plane',
    },
    'raze_paint_shells_underhand_plane': {
        'id': 'raze_paint_shells_underhand_plane',
        'name': 'Raze E · Lựu Đạn Chùm (Paint Shells — Chuột phải / Ném gần)',
        'agents_text': 'Raze (E — Paint Shells / Ném gần) · Thả nhẹ qua cửa sổ / góc hẹp',
        'notes': 'Ném bổng nhẹ cự ly gần dưới tay, tầm ném ngắn dưới 8 mét.',
        'ability_key': 'raze_paint_shells_underhand_plane',
    },
    'harbor_cove_plane': {
        'id': 'harbor_cove_plane',
        'name': 'Harbor C · Triều Lưu Bão Táp (Storm Surge)',
        'agents_text': 'Harbor (C — Storm Surge) · Áp chế Nearsight & Deafening',
        'notes': 'Chiêu C remake: Ném xoáy nước áp chế bùng nổ, gây giảm tầm nhìn (Nearsight) và làm điếc (Deafening).',
        'ability_key': 'harbor_cove_plane',
    },
    'miks_pulse_plane': {
        'id': 'miks_pulse_plane',
        'name': 'Miks C · Xung Chấn (M-Pulse)',
        'agents_text': 'Miks (C — M-Pulse) · Xung lực đẩy lùi & chấn động',
        'notes': 'Kích hoạt xung chấn ngay khi chạm đất.',
        'ability_key': 'miks_pulse_plane',
    },
    'waylay_c_plane': {
        'id': 'waylay_c_plane',
        'name': 'Waylay C · Bão Hòa (Saturate)',
        'agents_text': 'Waylay (C — Saturate) · Rơi thẳng sau 1.0s trên không (Divebomb)',
        'notes': 'Vận tốc 2900 cm/s, bay tối đa 1.0s trên không rồi rơi thẳng đứng (Divebomb g=2.5), nổ kích hoạt khi chạm sàn.',
        'ability_key': 'waylay_c_plane',
    },
}


def clamp_pitch(pitch_deg: float) -> float:
    """Clamp camera pitch strictly to VALORANT's camera bounds [-90.0, +90.0]."""
    return max(VALORANT_CAMERA_PITCH_MIN, min(VALORANT_CAMERA_PITCH_MAX, float(pitch_deg)))


def kinematic_horizontal_distance(pitch_deg: float, v0: float, g: float = VALORANT_STANDARD_GRAVITY,
                                  delta_z: float = 0.0, eye_height: float = VALORANT_AGENT_EYE_HEIGHT,
                                  v_run: float = 0.0, v_jump: float = 0.0) -> float:
    """Analytical kinematic trajectory distance with optional run/jump velocity boost."""
    pitch = clamp_pitch(pitch_deg)
    theta = math.radians(pitch)
    vx = v0 * math.cos(theta) + float(v_run)
    vz = v0 * math.sin(theta) + float(v_jump)
    h_eff = (float(eye_height) - float(delta_z)) + (0.30 if float(v_jump) > 0.0 else 0.0)
    discriminant = vz * vz + 2.0 * g * h_eff
    if discriminant < 0.0:
        return 0.0
    t = (vz + math.sqrt(discriminant)) / g
    if t <= 0.0:
        return 0.0
    return max(0.0, vx * t)


def flight_time(pitch_deg: float, v0: float, delta_z: float = 0.0,
                eye_height: float = VALORANT_AGENT_EYE_HEIGHT,
                gravity: float = VALORANT_STANDARD_GRAVITY) -> float:
    """Analytical projectile flight time in seconds."""
    pitch = clamp_pitch(pitch_deg)
    theta = math.radians(pitch)
    vz = v0 * math.sin(theta)
    h = float(eye_height) - float(delta_z)
    discriminant = vz * vz + 2.0 * gravity * h
    if discriminant < 0.0:
        return 0.0
    return max(0.0, (vz + math.sqrt(discriminant)) / gravity)


def sova_bow_distance(pitch_deg: float, charge_level: int = 0,
                      hold_sec: float = None, bounces: int = 0,
                      delta_z: float = 0.0, eye_height: float = VALORANT_AGENT_EYE_HEIGHT,
                      throw_mode: str = 'standing') -> float:
    """Calculate Sova bow trajectory distance using authentic VALORANT splines and movement dynamics."""
    if hold_sec is not None:
        t = max(0.0, float(hold_sec))
        if t < 0.35:
            key = 'sova_arrow_0'
        elif t < 0.75:
            key = 'sova_arrow_1'
        elif t < 1.15:
            key = 'sova_arrow_2'
        else:
            key = 'sova_arrow_3'
    else:
        bars = max(0, min(3, int(charge_level)))
        key = f'sova_arrow_{bars}'

    return horizontal_distance_meters(pitch_deg, key, delta_z=delta_z, eye_height=eye_height, throw_mode=throw_mode)


def resolve_sova_charge_bars(charge_level: int = 0, hold_sec: float | None = None) -> int:
    """Resolve Sova charge bars (0..3) from live left-click hold duration or selected button."""
    if hold_sec is not None and float(hold_sec) > 0.02:
        t = max(0.0, float(hold_sec))
        return 0 if t < 0.35 else (1 if t < 0.75 else (2 if t < 1.15 else 3))
    return max(0, min(3, int(charge_level)))


def horizontal_distance_meters(pitch_deg: float, ability_key_or_v0, delta_z: float = 0.0,
                               eye_height: float = VALORANT_AGENT_EYE_HEIGHT,
                               gravity: float = VALORANT_STANDARD_GRAVITY,
                               sova_charge: int = 0, hold_sec: float = None,
                               bounces: int = 0,
                               throw_mode: str = 'standing') -> float | None:
    """Distance in meters, or None when the selected model cannot predict it."""
    from core.molotov_plane import PLANE_ABILITY_KEYS, predict_ability_plane
    if ability_key_or_v0 in PLANE_ABILITY_KEYS:
        if throw_mode != 'standing':
            return None
        eff_charge = resolve_sova_charge_bars(sova_charge, hold_sec)
        return predict_ability_plane(
            pitch_deg, delta_z, str(ability_key_or_v0),
            sova_charge=eff_charge, bounces=int(bounces),
        ).distance_m
    mode_info = THROW_MODES.get(str(throw_mode), THROW_MODES['standing'])
    v_run = float(mode_info.get('v_run', 0.0))
    v_jump = float(mode_info.get('v_jump', 0.0))

    if isinstance(ability_key_or_v0, (int, float)):
        return kinematic_horizontal_distance(pitch_deg, v0=float(ability_key_or_v0),
                                            g=gravity, delta_z=delta_z, eye_height=eye_height,
                                            v_run=v_run, v_jump=v_jump)

    key = str(ability_key_or_v0)
    if key == 'sova_bow':
        return sova_bow_distance(pitch_deg, charge_level=sova_charge, hold_sec=hold_sec,
                                 bounces=bounces, delta_z=delta_z, eye_height=eye_height,
                                 throw_mode=throw_mode)

    # Use spline interpolator for base standing trajectory
    interp = _INTERPOLATORS.get(key, _INTERPOLATORS['heavy_molly'])
    pitch = clamp_pitch(pitch_deg)
    base_dist = float(interp(pitch))
    base_dist = max(0.0, base_dist)

    # Elevation compensation
    if abs(delta_z) > 1e-4:
        eff_pitch = max(8.0, min(80.0, abs(pitch)))
        cot_val = 1.0 / math.tan(math.radians(eff_pitch))
        adjusted = base_dist - float(delta_z) * cot_val
        base_dist = max(0.0, adjusted)

    # If standing still or looking straight down at feet, return base distance directly
    if (v_run == 0.0 and v_jump == 0.0) or pitch <= -88.0:
        return base_dist

    # Apply velocity and flight-time scaling derived from projectile equations of motion
    v0 = _ABILITY_V0.get(key, 27.8)
    theta = math.radians(pitch)
    vx0 = max(0.1, v0 * math.cos(theta))
    vz0 = v0 * math.sin(theta)
    h = max(0.05, float(eye_height) - float(delta_z))
    disc_base = vz0 * vz0 + 2.0 * gravity * h
    t_base = (vz0 + math.sqrt(max(0.0, disc_base))) / gravity if disc_base >= 0.0 else 0.0

    h_eff = h + (0.30 if v_jump > 0.0 else 0.0)
    vx_new = vx0 + v_run
    vz_new = vz0 + v_jump
    disc_new = vz_new * vz_new + 2.0 * gravity * h_eff
    t_new = (vz_new + math.sqrt(max(0.0, disc_new))) / gravity if disc_new >= 0.0 else 0.0

    if t_base > 0.0 and vx0 > 0.0:
        ratio = (vx_new * t_new) / (vx0 * t_base)
        return max(0.0, base_dist * ratio)
    return max(0.0, vx_new * t_new)


def meters_to_minimap_pixels(distance_m: float, map_name: str, circle_radius_px: float,
                             minimap_zoom: float = 1.0) -> float:
    """
    Convert physical in-game meters to minimap pixels on screen.
    Formula: pixels = (distance_m * circle_radius_px * zoom) / map_radius_m
    """
    map_info = MAP_DATA.get(map_name, MAP_DATA['Ascent'])
    radius_m = map_info['radius_m']
    zoom = max(0.1, float(minimap_zoom))
    if radius_m <= 0:
        return 0.0
    pixels_per_meter = (float(circle_radius_px) * zoom) / radius_m
    return max(0.0, float(distance_m) * pixels_per_meter)


def calculate_lineup(pitch_deg: float, ability_key: str, map_name: str,
                     circle_radius_px: float, delta_z: float = 0.0,
                     minimap_zoom: float = 1.0,
                     sova_charge: int = 0, hold_sec: float = None,
                     bounces: int = 0,
                     throw_mode: str = 'standing') -> Tuple[float | None, float | None]:
    """Return distance and radar pixels; unavailable predictions return (None, None)."""
    dist_m = horizontal_distance_meters(pitch_deg, ability_key, delta_z,
                                        sova_charge=sova_charge, hold_sec=hold_sec,
                                        bounces=bounces, throw_mode=throw_mode)
    if dist_m is None:
        return None, None
    dist_px = meters_to_minimap_pixels(dist_m, map_name, circle_radius_px, minimap_zoom)
    return dist_m, dist_px
