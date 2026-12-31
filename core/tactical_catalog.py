"""Tactical metadata catalog for Agents, Roles, Maps, and Abilities in Para Calculator.

Maps Valorant agents, tactical roles, and ballistic abilities to clean
esports visual identifiers, official colors, and asset references.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Standard 5-tab role structure
ROLES: list[str] = ["ALL", "INITIATOR", "CONTROLLER", "SENTINEL", "DUELIST"]

ROLE_METADATA: dict[str, dict[str, Any]] = {
    "INITIATOR": {
        "color": "#00f5c4",
        "icon_svg": "assets/roles/initiator.svg",
        "label": "Initiator",
    },
    "CONTROLLER": {
        "color": "#38bdf8",
        "icon_svg": "assets/roles/controller.svg",
        "label": "Controller",
    },
    "SENTINEL": {
        "color": "#a855f7",
        "icon_svg": "assets/roles/sentinel.svg",
        "label": "Sentinel",
    },
    "DUELIST": {
        "color": "#f43f5e",
        "icon_svg": "assets/roles/duelist.svg",
        "label": "Duelist",
    },
}


@dataclass
class AgentInfo:
    name: str
    role: str
    accent_color: str
    portrait_asset: str
    background_asset: str
    theme_bg_color: str = "#0c4a6e"


@dataclass
class AbilityTag:
    label: str
    text_color: str
    bg_color: str
    border_color: str


@dataclass
class AbilityInfo:
    key: str
    name_vi: str
    name_en: str
    tactical_tag: str
    agent: str
    icon_asset: str
    description: str = ""
    tags: list[AbilityTag] = field(default_factory=list)
    is_sova: bool = False
    hidden: bool = False


# Supported Agents with Ballistics Physics Implementations and Thematic Colors
AGENT_CATALOG: dict[str, AgentInfo] = {
    "Sova": AgentInfo(
        name="Sova",
        role="INITIATOR",
        accent_color="#00f5c4",
        portrait_asset="assets/agents/sova.png",
        background_asset="assets/agents/sova_bg.png",
        theme_bg_color="#0c4a6e",
    ),
    "Fade": AgentInfo(
        name="Fade",
        role="INITIATOR",
        accent_color="#818cf8",
        portrait_asset="assets/agents/fade.png",
        background_asset="assets/agents/fade_bg.png",
        theme_bg_color="#334155",
    ),
    "KAY/O": AgentInfo(
        name="KAY/O",
        role="INITIATOR",
        accent_color="#06b6d4",
        portrait_asset="assets/agents/kay_o.png",
        background_asset="assets/agents/kay_o_bg.png",
        theme_bg_color="#075985",
    ),
    "Gekko": AgentInfo(
        name="Gekko",
        role="INITIATOR",
        accent_color="#84cc16",
        portrait_asset="assets/agents/gekko.png",
        background_asset="assets/agents/gekko_bg.png",
        theme_bg_color="#365314",
    ),
    "Miks": AgentInfo(
        name="Miks",
        role="INITIATOR",
        accent_color="#c084fc",
        portrait_asset="assets/agents/miks.png",
        background_asset="assets/agents/miks_bg.png",
        theme_bg_color="#4c1d95",
    ),
    "Brimstone": AgentInfo(
        name="Brimstone",
        role="CONTROLLER",
        accent_color="#f59e0b",
        portrait_asset="assets/agents/brimstone.png",
        background_asset="assets/agents/brimstone_bg.png",
        theme_bg_color="#7c2d12",
    ),
    "Viper": AgentInfo(
        name="Viper",
        role="CONTROLLER",
        accent_color="#22c55e",
        portrait_asset="assets/agents/viper.png",
        background_asset="assets/agents/viper_bg.png",
        theme_bg_color="#14532d",
    ),
    "Harbor": AgentInfo(
        name="Harbor",
        role="CONTROLLER",
        accent_color="#0284c7",
        portrait_asset="assets/agents/harbor.png",
        background_asset="assets/agents/harbor_bg.png",
        theme_bg_color="#0369a1",
    ),
    "Clove": AgentInfo(
        name="Clove",
        role="CONTROLLER",
        accent_color="#ec4899",
        portrait_asset="assets/agents/clove.png",
        background_asset="assets/agents/clove_bg.png",
        theme_bg_color="#581c87",
    ),
    "Killjoy": AgentInfo(
        name="Killjoy",
        role="SENTINEL",
        accent_color="#eab308",
        portrait_asset="assets/agents/killjoy.png",
        background_asset="assets/agents/killjoy_bg.png",
        theme_bg_color="#854d0e",
    ),
    "Cypher": AgentInfo(
        name="Cypher",
        role="SENTINEL",
        accent_color="#94a3b8",
        portrait_asset="assets/agents/cypher.png",
        background_asset="assets/agents/cypher_bg.png",
        theme_bg_color="#1e293b",
    ),
    "Deadlock": AgentInfo(
        name="Deadlock",
        role="SENTINEL",
        accent_color="#38bdf8",
        portrait_asset="assets/agents/deadlock.png",
        background_asset="assets/agents/deadlock_bg.png",
        theme_bg_color="#164e63",
    ),
    "Sage": AgentInfo(
        name="Sage",
        role="SENTINEL",
        accent_color="#10b981",
        portrait_asset="assets/agents/sage.png",
        background_asset="assets/agents/sage_bg.png",
        theme_bg_color="#065f46",
    ),
    "Vyse": AgentInfo(
        name="Vyse",
        role="SENTINEL",
        accent_color="#a855f7",
        portrait_asset="assets/agents/vyse.png",
        background_asset="assets/agents/vyse_bg.png",
        theme_bg_color="#312e81",
    ),
    "Raze": AgentInfo(
        name="Raze",
        role="DUELIST",
        accent_color="#ff6b35",
        portrait_asset="assets/agents/raze.png",
        background_asset="assets/agents/raze_bg.png",
        theme_bg_color="#9a3412",
    ),
    "Phoenix": AgentInfo(
        name="Phoenix",
        role="DUELIST",
        accent_color="#f97316",
        portrait_asset="assets/agents/phoenix.png",
        background_asset="assets/agents/phoenix_bg.png",
        theme_bg_color="#991b1b",
    ),
    "Waylay": AgentInfo(
        name="Waylay",
        role="DUELIST",
        accent_color="#ef4444",
        portrait_asset="assets/agents/waylay.png",
        background_asset="assets/agents/waylay_bg.png",
        theme_bg_color="#1e1b4b",
    ),
}

# Detailed metadata for abilities matching Mockup V5
ABILITY_CATALOG: dict[str, AbilityInfo] = {
    # Sova
    "sova_recon_plane": AbilityInfo(
        key="sova_recon_plane",
        name_vi="Cung Tên Trinh Sát",
        name_en="Recon Bolt",
        tactical_tag="[ RECON RADAR ]",
        agent="Sova",
        icon_asset="assets/abilities/sova_recon_bolt.png",
        description="Mũi tên trinh sát quét và làm lộ vị trí kẻ địch trong tầm nhìn quét của radar. 4 mức tụ lực và 0–2 nhịp nảy (Alt+B).",
        tags=[
            AbilityTag("RECON RADAR", "#38bdf8", "rgba(56,189,248,0.12)", "rgba(56,189,248,0.3)"),
            AbilityTag("0–3 CHARGE BARS", "#00f5c4", "rgba(0,245,196,0.12)", "rgba(0,245,196,0.3)"),
            AbilityTag("0–2 BOUNCES", "#94a3b8", "rgba(148,163,184,0.12)", "rgba(148,163,184,0.25)"),
        ],
        is_sova=True,
    ),
    "sova_shock_plane": AbilityInfo(
        key="sova_shock_plane",
        name_vi="Tên Sốc Điện",
        name_en="Shock Bolt",
        tactical_tag="[ SHOCK DAMAGE ]",
        agent="Sova",
        icon_asset="assets/abilities/sova_shock_bolt.png",
        description="Mũi tên sốc điện phát nổ khi va chạm, gây sát thương lớn xuyên giáp kẻ địch trong bán kính nổ.",
        tags=[
            AbilityTag("SHOCK DAMAGE", "#facc15", "rgba(234,179,8,0.12)", "rgba(234,179,8,0.3)"),
            AbilityTag("0–3 CHARGE BARS", "#00f5c4", "rgba(0,245,196,0.12)", "rgba(0,245,196,0.3)"),
            AbilityTag("0–2 BOUNCES", "#94a3b8", "rgba(148,163,184,0.12)", "rgba(148,163,184,0.25)"),
        ],
        is_sova=True,
        hidden=True,
    ),
    # Viper
    "viper_snake_bite_plane": AbilityInfo(
        key="viper_snake_bite_plane",
        name_vi="Độc Axit",
        name_en="Snake Bite",
        tactical_tag="[ ACID VULNERABLE ]",
        agent="Viper",
        icon_asset="assets/abilities/viper_snake_bite.png",
        description="Ống hóa chất vỡ ngay khi tiếp đất, tạo vũng axit gây suy yếu và trừ máu nhanh kẻ địch đứng trong vùng ảnh hưởng.",
        tags=[
            AbilityTag("VULNERABLE & DECAY", "#4ade80", "rgba(34,197,94,0.12)", "rgba(34,197,94,0.3)"),
            AbilityTag("INSTANT IMPACT", "#cbd5e1", "rgba(148,163,184,0.12)", "rgba(148,163,184,0.3)"),
        ],
    ),
    "viper_poison_cloud_plane": AbilityInfo(
        key="viper_poison_cloud_plane",
        name_vi="Cầu Khói Độc",
        name_en="Poison Cloud",
        tactical_tag="[ TOXIC SMOKE ]",
        agent="Viper",
        icon_asset="assets/abilities/viper_poison_cloud.png",
        description="Thiết bị phát khói độc ném theo quỹ đạo bổng, rơi cắm tại điểm tiếp đất và cho phép bật/tắt lồng khói từ xa nhiều lần.",
        tags=[
            AbilityTag("TOXIC SMOKE", "#34d399", "rgba(16,185,129,0.12)", "rgba(16,185,129,0.3)"),
            AbilityTag("REMOTE ACTIVATE", "#00f5c4", "rgba(0,245,196,0.12)", "rgba(0,245,196,0.3)"),
        ],
    ),
    # Brimstone
    "brimstone_molotov_plane": AbilityInfo(
        key="brimstone_molotov_plane",
        name_vi="Bom Lửa Chiếm Site",
        name_en="Incendiary",
        tactical_tag="[ FIRE AREA DENIAL ]",
        agent="Brimstone",
        icon_asset="assets/abilities/brimstone_incendiary.png",
        description="Lựu đạn lửa nảy theo vật cản và vỡ tung thành biển lửa khi tiếp đất, đốt cháy toàn bộ mục tiêu trong 7.0 giây.",
        tags=[
            AbilityTag("AREA DAMAGE", "#fb923c", "rgba(249,115,22,0.12)", "rgba(249,115,22,0.3)"),
            AbilityTag("7.0S DURATION", "#facc15", "rgba(234,179,8,0.12)", "rgba(234,179,8,0.3)"),
            AbilityTag("ANTI-DEFUSE", "#f87171", "rgba(239,68,68,0.12)", "rgba(239,68,68,0.3)"),
        ],
    ),
    # Fade
    "fade_haunt_plane": AbilityInfo(
        key="fade_haunt_plane",
        name_vi="Mắt Do Thám",
        name_en="Haunt",
        tactical_tag="[ REVEAL TERROR ]",
        agent="Fade",
        icon_asset="assets/abilities/fade_haunt.png",
        description="Cầu bóng tối bay theo vòng cung và tự động đâm thẳng vuông góc xuống mặt đất sau 1.5 giây bay (cơ chế Divebomb).",
        tags=[
            AbilityTag("REVEAL & TRAILS", "#a5b4fc", "rgba(129,140,248,0.12)", "rgba(129,140,248,0.3)"),
            AbilityTag("DIVEBOMB 1.5S", "#00f5c4", "rgba(0,245,196,0.12)", "rgba(0,245,196,0.3)"),
        ],
    ),
    "fade_seize_plane": AbilityInfo(
        key="fade_seize_plane",
        name_vi="Lưới Trói Chân",
        name_en="Seize",
        tactical_tag="[ TETHER DECAY ]",
        agent="Fade",
        icon_asset="assets/abilities/fade_seize.png",
        description="Cầu bóng tối ném bổng cắm xuống sàn, tạo vùng bẫy trói chân không cho kẻ địch di chuyển ra ngoài và làm điếc tạm thời.",
        tags=[
            AbilityTag("TETHER & DEAFEN", "#f87171", "rgba(239,68,68,0.12)", "rgba(239,68,68,0.3)"),
            AbilityTag("DIVEBOMB 1.5S", "#00f5c4", "rgba(0,245,196,0.12)", "rgba(0,245,196,0.3)"),
        ],
        hidden=True,
    ),
    # KAY/O
    "kayo_fragment_plane": AbilityInfo(
        key="kayo_fragment_plane",
        name_vi="Lựu Đạn Sóng Xung",
        name_en="FRAG/ment",
        tactical_tag="[ 4-PULSE BURST ]",
        agent="KAY/O",
        icon_asset="assets/abilities/kay_o_frag_ment.png",
        description="Lựu đạn dính chặt vào mặt sàn và phát nổ 4 xung lực mạnh mẽ liên tiếp, dọn sạch kẻ địch ẩn nấp góc hẹp.",
        tags=[
            AbilityTag("4 EXPLOSION PULSES", "#38bdf8", "rgba(56,189,248,0.12)", "rgba(56,189,248,0.3)"),
            AbilityTag("HIGH CENTER DMG", "#fb923c", "rgba(249,115,22,0.12)", "rgba(249,115,22,0.3)"),
        ],
    ),
    "kayo_knife_plane": AbilityInfo(
        key="kayo_knife_plane",
        name_vi="Dao Câm Lặng",
        name_en="ZERO/point",
        tactical_tag="[ SUPPRESS RADAR ]",
        agent="KAY/O",
        icon_asset="assets/abilities/kay_o_zero_point.png",
        description="Dao cắm vào tường hoặc mặt đất đầu tiên nó chạm phải, phát sóng xung kích câm lặng kỹ năng mọi địch trong bán kính.",
        tags=[
            AbilityTag("SUPPRESS ABILITIES", "#93c5fd", "rgba(96,165,250,0.12)", "rgba(96,165,250,0.3)"),
            AbilityTag("DETECTION PULSE", "#00f5c4", "rgba(0,245,196,0.12)", "rgba(0,245,196,0.3)"),
        ],
    ),
    # Gekko
    "gekko_mosh_pit_plane": AbilityInfo(
        key="gekko_mosh_pit_plane",
        name_vi="Bãi Mìn Mosh",
        name_en="Mosh Pit",
        tactical_tag="[ LETHAL EXPLOSION ]",
        agent="Gekko",
        icon_asset="assets/abilities/gekko_mosh_pit.png",
        description="Ném quái vật Mosh bay theo hình parabol, tiếp đất lan rộng ra diện tích lớn và phát nổ sau 3 giây gây sát thương chí mạng.",
        tags=[
            AbilityTag("LETHAL EXPLOSION", "#a3e635", "rgba(163,230,53,0.12)", "rgba(163,230,53,0.3)"),
            AbilityTag("LARGE RADIUS", "#fbbf24", "rgba(251,191,36,0.12)", "rgba(251,191,36,0.3)"),
        ],
    ),
    # Phoenix
    "phoenix_hot_hands_plane": AbilityInfo(
        key="phoenix_hot_hands_plane",
        name_vi="Cầu Lửa",
        name_en="Hot Hands",
        tactical_tag="[ FLAME DROP ]",
        agent="Phoenix",
        icon_asset="assets/abilities/phoenix_hot_hands.png",
        description="Quả cầu lửa rơi xuống sàn hoặc phát nổ sau thời gian trễ cố định, tạo vùng lửa thiêu đốt đối thủ và hồi máu cho Phoenix.",
        tags=[
            AbilityTag("FLAME IMPACT", "#fb923c", "rgba(251,146,60,0.12)", "rgba(251,146,60,0.3)"),
            AbilityTag("HEAL SELF", "#4ade80", "rgba(74,222,128,0.12)", "rgba(74,222,128,0.3)"),
        ],
    ),
    # Killjoy
    "killjoy_nanoswarm_plane": AbilityInfo(
        key="killjoy_nanoswarm_plane",
        name_vi="Bọ Nano Tàng Hình",
        name_en="Nanoswarm",
        tactical_tag="[ SWARM DENIAL ]",
        agent="Killjoy",
        icon_asset="assets/abilities/killjoy_nanoswarm.png",
        description="Lựu đạn bọ nano dừng ngay khi tiếp đất, tàng hình và sẵn sàng kích hoạt từ xa để thiêu đốt kẻ địch gỡ Spike.",
        tags=[
            AbilityTag("SWARM DAMAGE", "#facc15", "rgba(234,179,8,0.12)", "rgba(234,179,8,0.3)"),
            AbilityTag("COVERT STEALTH", "#00f5c4", "rgba(0,245,196,0.12)", "rgba(0,245,196,0.3)"),
        ],
    ),
    # Cypher
    "cypher_cage_plane": AbilityInfo(
        key="cypher_cage_plane",
        name_vi="Lồng Khói Không Gian",
        name_en="Cyber Cage",
        tactical_tag="[ HOLLOW SMOKE ]",
        agent="Cypher",
        icon_asset="assets/abilities/cypher_cyber_cage.png",
        description="Ném bẫy lồng điều khiển từ xa, kích hoạt tạo cột khói chặn tầm nhìn và phát âm thanh cảnh báo khi có kẻ địch đi qua.",
        tags=[
            AbilityTag("HOLLOW SMOKE", "#94a3b8", "rgba(148,163,184,0.12)", "rgba(148,163,184,0.3)"),
            AbilityTag("AUDIO TRIGGER", "#38bdf8", "rgba(56,189,248,0.12)", "rgba(56,189,248,0.3)"),
        ],
    ),
    # Deadlock
    "deadlock_gravnet_plane": AbilityInfo(
        key="deadlock_gravnet_plane",
        name_vi="Lưới Trọng Lực",
        name_en="GravNet",
        tactical_tag="[ CROUCH FORCE ]",
        agent="Deadlock",
        icon_asset="assets/abilities/deadlock_gravnet.png",
        description="Lựu đạn lưới trọng lực biến thành bẫy khi tiếp đất, ép kẻ địch phải cúi người và làm chậm đáng kể chuyển động.",
        tags=[
            AbilityTag("CROUCH FORCE", "#38bdf8", "rgba(56,189,248,0.12)", "rgba(56,189,248,0.3)"),
            AbilityTag("REMOVE TETHER", "#fb7185", "rgba(251,113,133,0.12)", "rgba(251,113,133,0.3)"),
        ],
    ),
    # Sage
    "sage_slow_orb_plane": AbilityInfo(
        key="sage_slow_orb_plane",
        name_vi="Ngọc Làm Chậm",
        name_en="Slow Orb",
        tactical_tag="[ ICE MOVEMENT ]",
        agent="Sage",
        icon_asset="assets/abilities/sage_slow_orb.png",
        description="Quả cầu ngọc nảy qua các vật cản, phát nổ thành vùng băng làm chậm 50% tốc độ di chuyển và gây tiếng bước chân lớn.",
        tags=[
            AbilityTag("50% SLOW ZONE", "#34d399", "rgba(52,211,153,0.12)", "rgba(52,211,153,0.3)"),
            AbilityTag("FOOTSTEP NOISE", "#38bdf8", "rgba(56,189,248,0.12)", "rgba(56,189,248,0.3)"),
        ],
    ),
    # Clove
    "clove_meddle_plane": AbilityInfo(
        key="clove_meddle_plane",
        name_vi="Hạt Hư Vô",
        name_en="Meddle",
        tactical_tag="[ 90HP DECAY ]",
        agent="Clove",
        icon_asset="assets/abilities/clove_meddle.png",
        description="Tung mảnh vỡ tinh chất bất tử, phát nổ sau khoảng trễ ngắn và áp dụng hiệu ứng Suy Ráo (-90 HP tạm thời) lên kẻ địch trúng đòn.",
        tags=[
            AbilityTag("90HP DECAY", "#c084fc", "rgba(192,132,252,0.12)", "rgba(192,132,252,0.3)"),
            AbilityTag("TIMED EXPLOSION", "#f43f5e", "rgba(244,63,94,0.12)", "rgba(244,63,94,0.3)"),
        ],
    ),
    # Vyse
    "vyse_razorvine_plane": AbilityInfo(
        key="vyse_razorvine_plane",
        name_vi="Tổ Bẫy Gai",
        name_en="Razorvine",
        tactical_tag="[ THORNS SLOW ]",
        agent="Vyse",
        icon_asset="assets/abilities/vyse_razorvine.png",
        description="Phóng chùm dây gai tàng hình, kích hoạt tạo vùng gai làm chậm và gây sát thương khi kẻ địch di chuyển qua.",
        tags=[
            AbilityTag("THORNS SLOW", "#c084fc", "rgba(192,132,252,0.12)", "rgba(192,132,252,0.3)"),
            AbilityTag("ACTIVATED BLEED", "#f43f5e", "rgba(244,63,94,0.12)", "rgba(244,63,94,0.3)"),
        ],
    ),
    # Raze
    "raze_paint_shells_plane": AbilityInfo(
        key="raze_paint_shells_plane",
        name_vi="Lựu Đạn Chùm (Ném xa)",
        name_en="Paint Shells (Overhand)",
        tactical_tag="[ AIRBURST CLUSTER ]",
        agent="Raze",
        icon_asset="assets/abilities/raze_paint_shells.png",
        description="Ném xa lực mạnh qua cửa sổ hoặc mái nhà, tự nổ trên không (airburst) hoặc nổ dưới đất thành 4 quả mìn con liên hoàn.",
        tags=[
            AbilityTag("CLUSTER 4 SUB-MUNITIONS", "#fbbf24", "rgba(245,158,11,0.12)", "rgba(245,158,11,0.3)"),
            AbilityTag("2.0S FUSE / AIRBURST", "#f87171", "rgba(239,68,68,0.12)", "rgba(239,68,68,0.3)"),
        ],
    ),
    "raze_paint_shells_underhand_plane": AbilityInfo(
        key="raze_paint_shells_underhand_plane",
        name_vi="Lựu Đạn Chùm (Ném gần)",
        name_en="Paint Shells (Underhand)",
        tactical_tag="[ SHORT LOB ]",
        agent="Raze",
        icon_asset="assets/abilities/raze_paint_shells.png",
        description="Thả nhẹ dưới tay cự ly gần, hoàn hảo để ném qua khe cửa nhỏ hoặc thả từ trên gờ cao xuống đất an toàn.",
        tags=[
            AbilityTag("UNDERHAND LOB", "#fdba74", "rgba(251,146,60,0.12)", "rgba(251,146,60,0.3)"),
            AbilityTag("RANGE < 8M", "#cbd5e1", "rgba(148,163,184,0.12)", "rgba(148,163,184,0.3)"),
        ],
    ),
    # Harbor
    "harbor_cove_plane": AbilityInfo(
        key="harbor_cove_plane",
        name_vi="Triều Lưu Bão Táp",
        name_en="Storm Surge",
        tactical_tag="[ NEARSIGHT & DEAFEN ]",
        agent="Harbor",
        icon_asset="assets/abilities/harbor_storm_surge.png",
        description="Chiêu C sau khi remake: Ném xoáy nước áp chế bùng nổ, gây giảm tầm nhìn (Nearsight) và làm điếc (Deafening) kẻ địch trúng phải trong phạm vi tác dụng.",
        tags=[
            AbilityTag("NEARSIGHT", "#38bdf8", "rgba(56,189,248,0.12)", "rgba(56,189,248,0.3)"),
            AbilityTag("DEAFENING", "#00f5c4", "rgba(0,245,196,0.12)", "rgba(0,245,196,0.3)"),
        ],
    ),
    # Miks
    "miks_pulse_plane": AbilityInfo(
        key="miks_pulse_plane",
        name_vi="Xung Chấn",
        name_en="M-Pulse",
        tactical_tag="[ IMPULSE SHOCK ]",
        agent="Miks",
        icon_asset="assets/abilities/miks_pulse.png",
        description="Ném thiết bị xung chấn sóng âm định hướng, đẩy lùi và hất văng mục tiêu trong vùng nổ.",
        tags=[
            AbilityTag("IMPULSE SHOCK", "#c084fc", "rgba(192,132,252,0.12)", "rgba(192,132,252,0.3)"),
        ],
    ),
    # Waylay
    "waylay_c_plane": AbilityInfo(
        key="waylay_c_plane",
        name_vi="Bão Hòa",
        name_en="Saturate",
        tactical_tag="[ DIVEBOMB DROP ]",
        agent="Waylay",
        icon_asset="assets/abilities/waylay_c.png",
        description="Kỹ năng ném cầu năng lượng bão hòa áp chế không phận mục tiêu.",
        tags=[
            AbilityTag("DIVEBOMB DROP", "#ef4444", "rgba(239,68,68,0.12)", "rgba(239,68,68,0.3)"),
        ],
    ),
}

# Reverse mapping: ability_key -> Agent name
_ABILITY_TO_AGENT: dict[str, str] = {
    key: info.agent for key, info in ABILITY_CATALOG.items()
}


def get_agent_for_ability(ability_key: str) -> str:
    """Return the Agent name for a given ability key, or 'Unknown' if not found."""
    return _ABILITY_TO_AGENT.get(ability_key, "Unknown")


def get_abilities_for_agent(agent_key: str) -> list[AbilityInfo]:
    """Return all abilities (including non-hidden) associated with an agent."""
    norm = agent_key.strip().lower()
    return [
        info
        for info in ABILITY_CATALOG.values()
        if info.agent.lower() == norm and not info.hidden
    ]


def get_agent_info(agent_key: str) -> AgentInfo:
    """Retrieve AgentInfo or return safe fallback with default styling."""
    if agent_key in AGENT_CATALOG:
        return AGENT_CATALOG[agent_key]
    for name, info in AGENT_CATALOG.items():
        if name.lower() == agent_key.strip().lower():
            return info
    return AgentInfo(
        name=agent_key,
        role="INITIATOR",
        accent_color="#00f5c4",
        portrait_asset="",
        background_asset="",
        theme_bg_color="#0c4a6e",
    )
