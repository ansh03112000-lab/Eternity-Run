import array
import asyncio
import json
import math
import os
import random
import sys
import traceback
import pygame

# =============================================================================
# CORE CONFIGURATION
# =============================================================================
TARGET_FPS = 2000
NUM_LANES = 3
Z_FAR = 1.0
Z_NEAR = 0.08
INV_Z_FAR = 1.0 / Z_FAR
INV_Z_NEAR = 1.0 / Z_NEAR
INV_Z_RANGE_RECIP = 1.0 / (INV_Z_NEAR - INV_Z_FAR)

JUMP_DURATION = 0.66
JUMP_COOLDOWN = 0.88
JUMP_PEAK_HEIGHT = 238.0
PLAYER_Z = 0.14
FINAL_STRETCH_RATIO = 0.72  # Final 28% of every sector ramps up difficulty & spawns Warp Gate
SECTOR_START_RAMP_SEC = 2.6  # Gentle slow-start ramp at the start of every sector

CAMERA_MODES = ("PRO 3D", "CINEMATIC", "CLASSIC")

IS_WEB = sys.platform == "emscripten"
BASE_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
SAVE_FILE = os.path.join(BASE_DIR, "ball_run_levels_save.json")

# Imported Background Music File (place bgm.ogg / bgm.mp3 / bgm.wav beside script, or set exact path)
BGM_FILE = ""
BGM_CANDIDATES = (
    "bgm.ogg",
    "bgm.mp3",
    "bgm.wav",
    os.path.join("assets", "bgm.ogg"),
    os.path.join("assets", "bgm.mp3"),
    os.path.join("assets", "bgm.wav"),
)

# 4 Space-Themed Skins / Vessels
SKINS = [
    {
        "id": "quantum_orb",
        "name": "Orbital Probe",
        "style": "space_probe",
        "primary": (164, 188, 218),
        "secondary": (54, 72, 108),
        "accent": (76, 244, 255),
        "glow": (86, 224, 255),
        "unlock_score": 0,
    },
    {
        "id": "nova_starfighter",
        "name": "Nova Starfighter",
        "style": "starfighter",
        "primary": (214, 226, 245),
        "secondary": (36, 48, 82),
        "accent": (76, 244, 255),
        "glow": (95, 195, 255),
        "unlock_score": 20,
    },
    {
        "id": "saturn_nova",
        "name": "Saturn Nova",
        "style": "ringed_planet",
        "primary": (236, 178, 96),
        "secondary": (152, 94, 46),
        "accent": (118, 232, 255),
        "glow": (250, 204, 112),
        "unlock_score": 65,
    },
    {
        "id": "event_horizon",
        "name": "Event Horizon",
        "style": "black_hole",
        "primary": (176, 98, 255),
        "secondary": (10, 8, 22),
        "accent": (255, 210, 118),
        "glow": (212, 124, 255),
        "unlock_score": 140,
    },
]

# 10 Connected Space Sectors (Each sector begins at the exact score where the previous ended!)
_RAW_SECTORS = [
    # (level, name, span_pts, base_spd, max_spd, spawn_iv, bonus_coins, rail_col, aurora_col, glow_col, ring_col)
    (1, "Lunar Orbit", 15, 0.72, 0.98, 0.96, 5, (76, 244, 255), (28, 42, 94), (12, 46, 82), (250, 214, 118)),
    (2, "Asteroid Belt", 22, 0.84, 1.12, 0.88, 8, (255, 176, 68), (64, 38, 26), (62, 34, 20), (255, 198, 96)),
    (3, "Martian Rift", 28, 0.96, 1.26, 0.80, 12, (255, 88, 98), (78, 22, 38), (68, 18, 34), (255, 132, 112)),
    (4, "Jovian Storm", 35, 1.08, 1.40, 0.73, 16, (255, 208, 94), (66, 44, 24), (58, 38, 22), (255, 226, 140)),
    (5, "Titan Rings", 42, 1.20, 1.54, 0.67, 22, (74, 255, 196), (18, 56, 64), (14, 52, 60), (122, 255, 218)),
    (6, "Nebula Drift", 50, 1.32, 1.68, 0.61, 28, (206, 118, 255), (54, 22, 92), (48, 20, 82), (255, 126, 222)),
    (7, "Pulsar Array", 58, 1.44, 1.84, 0.56, 35, (64, 212, 255), (18, 46, 98), (16, 44, 92), (168, 242, 255)),
    (8, "Warp Corridor", 66, 1.56, 2.00, 0.51, 44, (112, 255, 146), (22, 62, 46), (18, 58, 44), (176, 255, 188)),
    (9, "Event Horizon", 74, 1.68, 2.18, 0.47, 55, (236, 92, 255), (68, 18, 86), (62, 16, 78), (255, 168, 255)),
    (10, "Galactic Core", 90, 1.80, 2.38, 0.43, 75, (255, 224, 118), (78, 52, 24), (72, 44, 22), (255, 244, 178)),
]

LEVELS = []
_cum_score = 0
for (lv, name, span, b_spd, m_spd, sp_iv, b_coins, r_col, a_col, g_col, rg_col) in _RAW_SECTORS:
    LEVELS.append({
        "level": lv,
        "name": name,
        "start_score": _cum_score,
        "span_score": span,
        "end_score": _cum_score + span,
        "base_speed": b_spd,
        "max_speed": m_spd,
        "spawn_base": sp_iv,
        "bonus_coins": b_coins,
        "rail_col": r_col,
        "aurora_col": a_col,
        "glow_col": g_col,
        "ring_col": rg_col,
    })
    _cum_score += span

TOTAL_JOURNEY_SCORE = LEVELS[-1]["end_score"]

# Palette
ETERNITY_GOLD = (250, 214, 118)
ETERNITY_GOLD_DIM = (158, 124, 58)
ASTRAL_CYAN = (76, 244, 255)
STELLAR_VIOLET = (182, 114, 255)
NEBULA_ROSE = (255, 58, 152)
NEBULA_ROSE_LIGHT = (255, 178, 224)
SOLAR_AMBER = (255, 148, 44)
SOLAR_AMBER_LIGHT = (255, 224, 152)
LASER_CRIMSON = (255, 42, 82)
EMERALD_PULSE = (92, 255, 176)
STARLIGHT_WHITE = (248, 251, 255)
TEXT_MUTED = (168, 182, 224)


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_col(c1, c2, t):
    return (
        max(0, min(255, int(c1[0] + (c2[0] - c1[0]) * t))),
        max(0, min(255, int(c1[1] + (c2[1] - c1[1]) * t))),
        max(0, min(255, int(c1[2] + (c2[2] - c1[2]) * t))),
    )


def load_font(size, bold=False):
    size = max(10, int(size))
    if not IS_WEB:
        for name in ("segoeui", "trebuchetms", "arial", "dejavusans", "liberation sans", "freesans"):
            try:
                f = pygame.font.SysFont(name, size, bold=bold)
                if f is not None:
                    return f
            except Exception:
                continue
    return pygame.font.Font(None, size)


def resolve_bgm_file():
    if BGM_FILE:
        p = BGM_FILE if os.path.isabs(BGM_FILE) else os.path.join(BASE_DIR, BGM_FILE)
        if os.path.isfile(p):
            return p
    for rel in BGM_CANDIDATES:
        p = rel if os.path.isabs(rel) else os.path.join(BASE_DIR, rel)
        if os.path.isfile(p):
            return p
    return None


# =============================================================================
# SAVE / LOAD PROGRESS
# =============================================================================
def load_progress():
    default_data = {
        "best_score": 0,
        "coins": 0,
        "unlocked_level": 1,
        "completed_levels": [],
        "selected_skin": "quantum_orb",
        "unlocked_skins": ["quantum_orb"],
        "upgrades": {"shield": 1, "magnet": 1, "overdrive": 1},
    }
    valid_skin_ids = {s["id"] for s in SKINS}
    try:
        if os.path.exists(SAVE_FILE):
            with open(SAVE_FILE, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                for k, v in default_data.items():
                    if k not in raw:
                        raw[k] = v
                if raw.get("selected_skin") not in valid_skin_ids:
                    raw["selected_skin"] = "quantum_orb"
                raw["unlocked_skins"] = [sid for sid in raw.get("unlocked_skins", []) if sid in valid_skin_ids] or ["quantum_orb"]
                if "quantum_orb" not in raw["unlocked_skins"]:
                    raw["unlocked_skins"].insert(0, "quantum_orb")
                raw["unlocked_level"] = max(1, min(len(LEVELS), int(raw.get("unlocked_level", 1))))
                raw["completed_levels"] = sorted({
                    int(lv) for lv in raw.get("completed_levels", []) if 1 <= int(lv) <= len(LEVELS)
                })
                if not isinstance(raw.get("upgrades"), dict):
                    raw["upgrades"] = dict(default_data["upgrades"])
                for uk, uv in default_data["upgrades"].items():
                    raw["upgrades"][uk] = max(1, min(5, int(raw["upgrades"].get(uk, uv))))
                raw["best_score"] = max(0, int(raw.get("best_score", 0)))
                raw["coins"] = max(0, int(raw.get("coins", 0)))
                for s in SKINS:
                    if raw["best_score"] >= s["unlock_score"] and s["id"] not in raw["unlocked_skins"]:
                        raw["unlocked_skins"].append(s["id"])
                return raw
    except Exception:
        pass
    return default_data


def save_progress(data):
    try:
        with open(SAVE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


# =============================================================================
# 44.1kHz STEREO SFX & IMPORTED BACKGROUND MUSIC LOADER
# =============================================================================
AUDIO_SR = 44100


def _synth_stereo(dur, sample_fn, pan=0.0):
    n = max(1, int(AUDIO_SR * dur))
    buf = array.array("h")
    pan = max(-1.0, min(1.0, pan))
    gain_l = math.sqrt(0.5 * (1.0 - pan))
    gain_r = math.sqrt(0.5 * (1.0 + pan))
    fade_in = max(1, min(int(AUDIO_SR * 0.010), n // 4))
    fade_out = max(1, min(int(AUDIO_SR * 0.045), n // 2))

    for i in range(n):
        t = i / n
        sec = i / AUDIO_SR
        val = sample_fn(t, sec)
        if i < fade_in:
            val *= i / fade_in
        elif i > n - fade_out:
            val *= (n - i) / fade_out
        if val > 0.95:
            val = 0.95
        elif val < -0.95:
            val = -0.95
        buf.append(int(val * gain_l * 32767))
        buf.append(int(val * gain_r * 32767))
    return pygame.mixer.Sound(buffer=buf.tobytes())


def _make_soft_theme_sound(freq=587.33, dur=0.22):
    p_root = 0.0
    p_fifth = 0.0
    two_pi_sr = math.tau / AUDIO_SR

    def fn(t, sec):
        nonlocal p_root, p_fifth
        p_root += freq * two_pi_sr
        p_fifth += (freq * 1.5) * two_pi_sr
        env = math.sin(math.pi * t) ** 1.65
        soft_tone = math.sin(p_root) * 0.76 + math.sin(p_fifth) * 0.24
        return soft_tone * env * 0.18

    return _synth_stereo(dur, fn, pan=0.0)


def _make_fallback_ambient_loop():
    dur = 8.0
    n = int(AUDIO_SR * dur)
    buf = array.array("h")
    chords = (
        (174.61, 220.00, 261.63, 329.63),
        (130.81, 196.00, 246.94, 329.63),
        (110.00, 164.81, 196.00, 261.63),
        (196.00, 246.94, 293.66, 329.63),
    )
    p0 = p1 = p2 = p3 = 0.0
    two_pi_sr = math.tau / AUDIO_SR

    for i in range(n):
        sec = i / AUDIO_SR
        c = chords[min(3, int(sec / 2.0))]
        p0 += c[0] * two_pi_sr
        p1 += c[1] * two_pi_sr
        p2 += c[2] * two_pi_sr
        p3 += c[3] * two_pi_sr
        swell = 0.78 + 0.22 * math.sin(sec * math.tau / 4.0)
        sig = (math.sin(p0) * 0.35 + math.sin(p1) * 0.25 + math.sin(p2) * 0.22 + math.sin(p3) * 0.18) * 0.085 * swell
        if sec > dur - 0.05:
            fade = (dur - sec) / 0.05
            sig *= fade
        s_val = int(max(-0.9, min(0.9, sig)) * 32767)
        buf.append(s_val)
        buf.append(s_val)

    return pygame.mixer.Sound(buffer=buf.tobytes())


def _make_jump_spring():
    p1 = 0.0
    p2 = 0.0
    two_pi_sr = math.tau / AUDIO_SR

    def fn(t, sec):
        nonlocal p1, p2
        f1 = 310.0 + 620.0 * (t ** 0.75)
        f2 = f1 * 1.5
        p1 += f1 * two_pi_sr
        p2 += f2 * two_pi_sr
        env = ((1.0 - t) ** 1.35) * min(1.0, t * 24.0)
        return (math.sin(p1) * 0.72 + math.sin(p2) * 0.28) * env * 0.28

    return _synth_stereo(0.17, fn, pan=0.0)


def _make_land_thud():
    phase = 0.0
    two_pi_sr = math.tau / AUDIO_SR

    def fn(t, sec):
        nonlocal phase
        freq = 135.0 * ((1.0 - t) ** 1.8) + 52.0
        phase += freq * two_pi_sr
        env = (1.0 - t) ** 2.3
        return math.sin(phase) * env * 0.20

    return _synth_stereo(0.09, fn, pan=0.0)


def _make_coin_bell(semitone_offset=0):
    base_freq = 1046.5 * (2.0 ** (semitone_offset / 12.0))
    p1 = 0.0
    p2 = 0.0
    two_pi_sr = math.tau / AUDIO_SR

    def fn(t, sec):
        nonlocal p1, p2
        mult = 1.0 if t < 0.30 else 1.4983
        f = base_freq * mult
        p1 += f * two_pi_sr
        p2 += (f * 2.0) * two_pi_sr
        env = ((1.0 - t) ** 1.8) * min(1.0, t * 40.0)
        return (math.sin(p1) * 0.72 + math.sin(p2) * 0.28) * env * 0.26

    return _synth_stereo(0.16, fn, pan=0.0)


def _make_powerup_fanfare():
    notes = (523.25, 659.25, 783.99, 1046.50)
    p1 = 0.0
    p2 = 0.0
    two_pi_sr = math.tau / AUDIO_SR

    def fn(t, sec):
        nonlocal p1, p2
        idx = min(3, int(t * 4.0))
        local_t = (t * 4.0) - idx
        freq = notes[idx]
        p1 += freq * two_pi_sr
        p2 += (freq * 1.5) * two_pi_sr
        note_env = (1.0 - local_t * 0.4) * ((1.0 - t) ** 0.9)
        return (math.sin(p1) * 0.70 + math.sin(p2) * 0.30) * note_env * 0.28

    return _synth_stereo(0.30, fn, pan=0.0)


def _make_shield_shatter():
    p1 = 0.0
    p2 = 0.0
    two_pi_sr = math.tau / AUDIO_SR

    def fn(t, sec):
        nonlocal p1, p2
        f1 = 680.0 - 320.0 * t
        f2 = 1020.0 - 480.0 * t
        p1 += f1 * two_pi_sr
        p2 += f2 * two_pi_sr
        env = (1.0 - t) ** 1.7
        return (math.sin(p1) * 0.6 + math.sin(p2) * 0.4) * env * 0.30

    return _synth_stereo(0.22, fn, pan=0.0)


def _make_crash_boom():
    phase = 0.0
    two_pi_sr = math.tau / AUDIO_SR

    def fn(t, sec):
        nonlocal phase
        freq = 140.0 * ((1.0 - t) ** 2.2) + 42.0
        phase += freq * two_pi_sr
        env = (1.0 - t) ** 1.5
        return (math.sin(phase) * 0.75 + math.sin(phase * 0.5) * 0.25) * env * 0.40

    return _synth_stereo(0.34, fn, pan=0.0)


def _make_out_buzzer(pan=0.0):
    p1 = 0.0
    p2 = 0.0
    two_pi_sr = math.tau / AUDIO_SR

    def fn(t, sec):
        nonlocal p1, p2
        if t < 0.32:
            f1 = 440.0 * ((1.0 - t / 0.32) ** 0.85) + 165.0
            f2 = f1 * 1.498
        else:
            lt = (t - 0.32) / 0.68
            f1 = 220.0 * ((1.0 - lt) ** 1.25) + 78.0
            f2 = f1 * 0.5
        p1 += f1 * two_pi_sr
        p2 += f2 * two_pi_sr
        env = ((1.0 - t) ** 1.25) * min(1.0, t * 50.0)
        return (math.sin(p1) * 0.72 + math.sin(p2) * 0.28) * env * 0.42

    return _synth_stereo(0.42, fn, pan=pan)


def _make_warp_portal():
    p1 = 0.0
    p2 = 0.0
    p3 = 0.0
    two_pi_sr = math.tau / AUDIO_SR

    def fn(t, sec):
        nonlocal p1, p2, p3
        base = 261.63 + 523.25 * (t ** 1.25)
        p1 += base * two_pi_sr
        p2 += (base * 1.25) * two_pi_sr
        p3 += (base * 1.50) * two_pi_sr
        env = math.sin(math.pi * min(1.0, t * 1.1)) * ((1.0 - t) ** 0.7)
        return (math.sin(p1) * 0.45 + math.sin(p2) * 0.30 + math.sin(p3) * 0.25) * env * 0.30

    return _synth_stereo(0.48, fn, pan=0.0)


def _make_victory_fanfare():
    steps = (
        (0.00, 0.14, 523.25),
        (0.12, 0.26, 659.25),
        (0.24, 0.38, 783.99),
        (0.36, 0.72, 1046.50),
    )
    p_main = 0.0
    p_harm = 0.0
    two_pi_sr = math.tau / AUDIO_SR

    def fn(t, sec):
        nonlocal p_main, p_harm
        freq = 1046.50
        local_e = 1.0
        for s0, s1, f in steps:
            if s0 <= t <= s1:
                freq = f
                lt = (t - s0) / max(1e-5, s1 - s0)
                local_e = (1.0 - lt * 0.35)
                break
        p_main += freq * two_pi_sr
        p_harm += (freq * 0.5) * two_pi_sr
        env = local_e * ((1.0 - t) ** 0.75)
        return (math.sin(p_main) * 0.65 + math.sin(p_harm) * 0.35) * env * 0.34

    return _synth_stereo(0.68, fn, pan=0.0)


def _make_alert_alarm():
    p = 0.0
    two_pi_sr = math.tau / AUDIO_SR

    def fn(t, sec):
        nonlocal p
        pulse_env = 1.0 if (t < 0.36 or 0.52 < t < 0.88) else 0.12
        freq = 660.0 + 110.0 * math.sin(t * math.tau * 2.0)
        p += freq * two_pi_sr
        env = pulse_env * (1.0 - t * 0.45)
        return math.sin(p) * env * 0.18

    return _synth_stereo(0.28, fn, pan=0.0)


def _make_dodge_score_blip():
    p = 0.0
    two_pi_sr = math.tau / AUDIO_SR

    def fn(t, sec):
        nonlocal p
        freq = 740.0 + 280.0 * t
        p += freq * two_pi_sr
        env = (1.0 - t) ** 2.1
        return math.sin(p) * env * 0.12

    return _synth_stereo(0.075, fn, pan=0.0)


class SoundBank:
    def __init__(self):
        self.enabled = False
        self.sounds = {}
        self.out_sounds = []
        self.coin_ladder = []
        self.coin_step = 0
        self.last_coin_time = 0.0
        self.visualizer_energy = 0.0

        self.bgm_muted = False
        self.imported_bgm_path = None
        self.using_music_stream = False
        self.fallback_loop = None
        self.fallback_channel = None
        self.current_vol = -1.0

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=AUDIO_SR, size=-16, channels=2, buffer=512)
            pygame.mixer.set_num_channels(16)
            self.sounds = {
                "soft": _make_soft_theme_sound(freq=587.33, dur=0.22),
                "jump": _make_jump_spring(),
                "land": _make_land_thud(),
                "score": _make_dodge_score_blip(),
                "power": _make_powerup_fanfare(),
                "shield_break": _make_shield_shatter(),
                "hit": _make_crash_boom(),
                "out": _make_out_buzzer(pan=0.0),
                "win": _make_victory_fanfare(),
                "alert": _make_alert_alarm(),
                "warp": _make_warp_portal(),
            }
            self.out_sounds = [
                _make_out_buzzer(pan=-0.55),
                _make_out_buzzer(pan=0.0),
                _make_out_buzzer(pan=0.55),
            ]
            scale_semis = (0, 2, 4, 5, 7, 9, 11, 12)
            self.coin_ladder = [_make_coin_bell(s) for s in scale_semis]
            self.fallback_loop = _make_fallback_ambient_loop()
            self.enabled = True
            self.load_and_play_bgm()
        except Exception:
            self.enabled = False

    def load_and_play_bgm(self):
        if not self.enabled:
            return False
        path = resolve_bgm_file()
        self.imported_bgm_path = path
        if path is not None:
            try:
                pygame.mixer.music.load(path)
                pygame.mixer.music.play(loops=-1)
                self.using_music_stream = True
                self._apply_bgm_volume(0.35)
                return True
            except Exception:
                self.using_music_stream = False

        try:
            if self.fallback_channel is None:
                self.fallback_channel = pygame.mixer.Channel(15)
            self.fallback_channel.play(self.fallback_loop, loops=-1)
            self._apply_bgm_volume(0.28)
        except Exception:
            pass
        return False

    def toggle_mute(self):
        self.bgm_muted = not self.bgm_muted

    def _apply_bgm_volume(self, vol):
        vol = 0.0 if self.bgm_muted else max(0.0, min(1.0, vol))
        if abs(vol - self.current_vol) <= 0.015:
            return
        self.current_vol = vol
        try:
            if self.using_music_stream:
                pygame.mixer.music.set_volume(vol)
            elif self.fallback_channel is not None:
                self.fallback_channel.set_volume(vol)
        except Exception:
            pass

    def play(self, key, energy=0.55, pan=0.0):
        if not self.enabled:
            return
        snd = None
        if key == "out" and self.out_sounds:
            if pan < -0.2:
                snd = self.out_sounds[0]
            elif pan > 0.2:
                snd = self.out_sounds[2]
            else:
                snd = self.out_sounds[1]
        else:
            snd = self.sounds.get(key)
        if snd is not None:
            try:
                snd.play()
                self.visualizer_energy = min(1.0, max(self.visualizer_energy, energy))
            except Exception:
                pass

    def play_coin(self, now_sec):
        if not self.enabled or not self.coin_ladder:
            return
        if now_sec - self.last_coin_time < 0.75:
            self.coin_step = min(len(self.coin_ladder) - 1, self.coin_step + 1)
        else:
            self.coin_step = 0
        self.last_coin_time = now_sec
        try:
            self.coin_ladder[self.coin_step].play()
            self.visualizer_energy = min(1.0, max(self.visualizer_energy, 0.72))
        except Exception:
            pass

    def update(self, dt, active_gameplay=False, paused=False):
        self.visualizer_energy = max(0.0, self.visualizer_energy - dt * 2.8)
        if not self.enabled:
            return
        if paused:
            target_vol = 0.08
        elif active_gameplay:
            target_vol = 0.36 + self.visualizer_energy * 0.08
        else:
            target_vol = 0.25
        self._apply_bgm_volume(target_vol)


# =============================================================================
# DISPLAY & RESOLUTION MANAGEMENT
# =============================================================================
def get_native_resolution():
    if IS_WEB:
        return 1280, 720
    try:
        sizes = pygame.display.get_desktop_sizes()
        if sizes:
            best = max(sizes, key=lambda s: s[0] * s[1])
            if best[0] >= 800 and best[1] >= 600:
                return best
    except Exception:
        pass
    try:
        info = pygame.display.Info()
        if info.current_w >= 800 and info.current_h >= 600:
            return info.current_w, info.current_h
    except Exception:
        pass
    return 1920, 1080


def _set_mode_safe(size, flags):
    try:
        return pygame.display.set_mode(size, flags, vsync=0)
    except TypeError:
        return pygame.display.set_mode(size, flags)


def create_display(fullscreen=True, ultra_native=True, native_size=(1920, 1080)):
    if IS_WEB:
        surf = _set_mode_safe((1280, 720), pygame.RESIZABLE | pygame.DOUBLEBUF)
        return surf, False
    if fullscreen:
        if ultra_native:
            candidates = [
                (native_size, pygame.FULLSCREEN | pygame.DOUBLEBUF),
                ((0, 0), pygame.FULLSCREEN | pygame.DOUBLEBUF),
                ((1920, 1080), pygame.FULLSCREEN | pygame.SCALED | pygame.DOUBLEBUF),
            ]
        else:
            candidates = [
                ((1920, 1080), pygame.FULLSCREEN | pygame.SCALED | pygame.DOUBLEBUF),
                ((1920, 1080), pygame.FULLSCREEN | pygame.DOUBLEBUF),
            ]
        for size, flags in candidates:
            try:
                surf = _set_mode_safe(size, flags)
                if surf is not None:
                    return surf, True
            except Exception:
                continue
    w = min(1600, max(1024, int(native_size[0] * 0.8)))
    h = min(900, max(576, int(native_size[1] * 0.8)))
    surf = _set_mode_safe((w, h), pygame.RESIZABLE | pygame.DOUBLEBUF)
    return surf, False


# =============================================================================
# STABILIZED 3D CAMERA RIG
# =============================================================================
class CameraRig:
    __slots__ = (
        "x_lane",
        "yaw_px",
        "roll",
        "roll_impulse",
        "cos_r",
        "sin_r",
        "pitch_px",
        "lift_px",
        "fov_zoom",
        "shake_x",
        "shake_y",
        "piv_x",
        "piv_y",
    )

    def __init__(self, w, horizon_y, floor_y):
        self.x_lane = 0.0
        self.yaw_px = 0.0
        self.roll = 0.0
        self.roll_impulse = 0.0
        self.cos_r = 1.0
        self.sin_r = 0.0
        self.pitch_px = 0.0
        self.lift_px = 0.0
        self.fov_zoom = 1.0
        self.shake_x = 0.0
        self.shake_y = 0.0
        self.piv_x = w * 0.5
        self.piv_y = horizon_y + (floor_y - horizon_y) * 0.28

    def add_dodge_impulse(self, direction, mode_idx):
        if mode_idx == 2:
            return
        strength = 0.036 if mode_idx == 0 else 0.055
        self.roll_impulse = max(-0.085, min(0.085, self.roll_impulse - direction * strength))

    def update(
        self,
        dt,
        visual_lane,
        target_lane,
        height_lift,
        curve,
        boost_active,
        overdrive_active,
        final_stretch,
        warp_active,
        mode_idx,
        menu_mode,
        elapsed,
        assets,
        shake_x,
        shake_y,
    ):
        self.piv_x = assets.w * 0.5
        self.piv_y = assets.horizon_y + (assets.floor_y - assets.horizon_y) * 0.28
        self.shake_x = shake_x
        self.shake_y = shake_y

        if mode_idx == 2:
            follow_gain = 0.10
            bank_gain = 0.008
            curve_bank = 0.006
            yaw_gain = 26.0
            pitch_gain = 0.08
        elif mode_idx == 1:
            follow_gain = 0.34
            bank_gain = 0.062
            curve_bank = 0.032
            yaw_gain = 88.0
            pitch_gain = 0.18
        else:
            follow_gain = 0.26
            bank_gain = 0.045
            curve_bank = 0.022
            yaw_gain = 68.0
            pitch_gain = 0.14

        if menu_mode:
            target_x = math.sin(elapsed * 0.36) * 0.16
            target_roll = math.cos(elapsed * 0.36) * 0.022 + curve * 0.015
            target_yaw = -target_x * yaw_gain * assets.sx
            target_pitch = math.sin(elapsed * 0.54) * 6.0 * assets.sy
            target_lift = 0.0
            target_fov = 1.0 + math.sin(elapsed * 0.45) * 0.012
        else:
            target_x = visual_lane * follow_gain
            lane_vel = target_lane - visual_lane
            target_roll = (-lane_vel * bank_gain) + (-visual_lane * 0.012) + (curve * curve_bank) + self.roll_impulse
            target_roll = max(-0.095, min(0.095, target_roll))
            target_yaw = (-self.x_lane * yaw_gain - curve * 28.0) * assets.sx
            lift_norm = height_lift / JUMP_PEAK_HEIGHT
            target_pitch = (lift_norm * 24.0 + (6.0 if boost_active else 0.0) + (4.0 if final_stretch else 0.0)) * assets.sy
            target_lift = height_lift * pitch_gain * assets.su
            target_fov = 1.045 if boost_active else (0.975 if overdrive_active else 1.0)
            if final_stretch:
                target_fov += 0.022
            if warp_active:
                target_fov += 0.065
            target_fov += lift_norm * 0.018

        a_pos = 1.0 - math.exp(-12.5 * dt)
        a_roll = 1.0 - math.exp(-13.5 * dt)
        a_fov = 1.0 - math.exp(-9.0 * dt)
        self.roll_impulse *= math.exp(-11.0 * dt)

        self.x_lane += (target_x - self.x_lane) * a_pos
        self.yaw_px += (target_yaw - self.yaw_px) * a_pos
        self.roll += (target_roll - self.roll) * a_roll
        self.pitch_px += (target_pitch - self.pitch_px) * a_pos
        self.lift_px += (target_lift - self.lift_px) * a_pos
        self.fov_zoom += (target_fov - self.fov_zoom) * a_fov

        self.cos_r = math.cos(self.roll)
        self.sin_r = math.sin(self.roll)


# =============================================================================
# FLOATING SPACE ASTEROIDS & FLYING BACKGROUND SPACESHIPS
# =============================================================================
class SpaceAsteroid:
    __slots__ = ("ox", "oy", "vx", "vy", "radius", "angle", "rot_spd", "verts", "craters", "base_col", "lit_col", "depth")

    def __init__(self, w, h, su, rng):
        self.depth = rng.uniform(0.45, 1.0)
        self.ox = rng.uniform(-w * 0.68, w * 0.68)
        self.oy = rng.uniform(-h * 0.36, h * 0.16)
        self.vx = rng.uniform(-14.0, 14.0) * su * self.depth
        if abs(self.vx) < 4.0 * su:
            self.vx = (6.0 if rng.random() < 0.5 else -6.0) * su * self.depth
        self.vy = rng.uniform(-2.5, 2.5) * su * self.depth
        self.radius = rng.uniform(14.0, 44.0) * su * self.depth
        self.angle = rng.uniform(0.0, math.tau)
        self.rot_spd = rng.uniform(-0.55, 0.55)

        n_pts = rng.randint(7, 10)
        self.verts = []
        for i in range(n_pts):
            a = (i / n_pts) * math.tau + rng.uniform(-0.14, 0.14)
            r = self.radius * rng.uniform(0.72, 1.15)
            self.verts.append((math.cos(a) * r, math.sin(a) * r))

        self.craters = []
        for _ in range(rng.randint(2, 4)):
            ca = rng.uniform(0.0, math.tau)
            cd = self.radius * rng.uniform(0.15, 0.48)
            cr = max(2, int(self.radius * rng.uniform(0.12, 0.24)))
            self.craters.append((math.cos(ca) * cd, math.sin(ca) * cd, cr))

        shade = int(42 + 44 * self.depth)
        self.base_col = (shade, shade + 4, shade + 18)
        self.lit_col = (min(210, shade + 48), min(215, shade + 52), min(240, shade + 66))

    def update(self, dt, w, h, warp_mult=1.0):
        self.ox += self.vx * dt * warp_mult
        self.oy += self.vy * dt * warp_mult
        self.angle += self.rot_spd * dt
        lim_x = w * 0.72
        if self.ox > lim_x:
            self.ox = -lim_x
        elif self.ox < -lim_x:
            self.ox = lim_x
        if self.oy > h * 0.20:
            self.oy = -h * 0.36
        elif self.oy < -h * 0.40:
            self.oy = h * 0.18

    def draw(self, surface, assets, cam, hy_eff, curve_amount):
        ux = assets.w * 0.5 + self.ox + cam.yaw_px * (0.25 * self.depth) + curve_amount * 42.0 * assets.sx * self.depth
        uy = hy_eff + self.oy
        ca, sa = math.cos(self.angle), math.sin(self.angle)
        rot = assets.rot_pt

        poly = []
        for vx, vy in self.verts:
            rx = vx * ca - vy * sa
            ry = vx * sa + vy * ca
            poly.append(rot(ux + rx, uy + ry, cam))

        pygame.draw.polygon(surface, self.base_col, poly)
        pygame.draw.lines(surface, self.lit_col, False, poly[: max(3, len(poly) // 2 + 1)], max(1, int(2.0 * assets.su)))
        pygame.draw.polygon(surface, (22, 24, 42), poly, width=1)

        crater_col = (max(12, self.base_col[0] - 18), max(12, self.base_col[1] - 18), max(22, self.base_col[2] - 16))
        for cx, cy, cr in self.craters:
            rx = cx * ca - cy * sa
            ry = cx * sa + cy * ca
            px, py = rot(ux + rx, uy + ry, cam)
            pygame.draw.circle(surface, crater_col, (int(px), int(py)), cr)


class BgSpaceship:
    __slots__ = ("ox", "oy", "speed", "direction", "kind", "scale", "hull_col", "trim_col", "engine_col", "bob_phase", "depth")

    def __init__(self, w, h, su, rng, kind=None):
        self.kind = kind if kind is not None else rng.choice(["cruiser", "interceptor", "freighter"])
        self.depth = rng.uniform(0.45, 1.0)
        self.direction = rng.choice([-1, 1])
        self.ox = rng.uniform(-w * 0.72, w * 0.72)
        self.oy = rng.uniform(-h * 0.28, -h * 0.03)
        base_spd = 72.0 if self.kind == "interceptor" else (38.0 if self.kind == "cruiser" else 28.0)
        self.speed = base_spd * self.depth * su * self.direction
        self.scale = (1.15 if self.kind == "cruiser" else (0.78 if self.kind == "interceptor" else 1.35)) * self.depth * su
        self.hull_col = rng.choice([(135, 152, 186), (112, 134, 174), (168, 176, 198)])
        self.trim_col = rng.choice([ASTRAL_CYAN, ETERNITY_GOLD, STELLAR_VIOLET])
        self.engine_col = rng.choice([ASTRAL_CYAN, (110, 215, 255), SOLAR_AMBER])
        self.bob_phase = rng.uniform(0.0, math.tau)

    def update(self, dt, w, h, rng, warp_mult=1.0):
        self.ox += self.speed * dt * warp_mult
        lim_x = w * 0.78
        if self.direction > 0 and self.ox > lim_x:
            self.ox = -lim_x
            self.oy = rng.uniform(-h * 0.28, -h * 0.03)
        elif self.direction < 0 and self.ox < -lim_x:
            self.ox = lim_x
            self.oy = rng.uniform(-h * 0.28, -h * 0.03)

    def draw(self, surface, assets, cam, hy_eff, curve_amount, elapsed):
        bob = math.sin(elapsed * 1.8 + self.bob_phase) * 2.5 * self.scale
        ux = assets.w * 0.5 + self.ox + cam.yaw_px * (0.30 * self.depth) + curve_amount * 48.0 * assets.sx * self.depth
        uy = hy_eff + self.oy + bob
        d = self.direction
        s = self.scale
        rot = assets.rot_pt

        trail_len = (78.0 if self.kind == "interceptor" else 56.0) * s
        tail_x = ux - d * (26.0 * s)
        p_eng = rot(tail_x, uy, cam)
        p_tr1 = rot(tail_x - d * trail_len, uy - 2.5 * s, cam)
        p_tr2 = rot(tail_x - d * trail_len, uy + 2.5 * s, cam)
        pygame.draw.polygon(surface, self.engine_col, [p_eng, p_tr1, p_tr2])
        pygame.draw.line(surface, STARLIGHT_WHITE, p_eng, rot(tail_x - d * trail_len * 0.45, uy, cam), max(1, int(2 * s)))

        if self.kind == "interceptor":
            pts = [
                rot(ux + d * 28 * s, uy, cam),
                rot(ux - d * 10 * s, uy - 12 * s, cam),
                rot(ux - d * 24 * s, uy - 5 * s, cam),
                rot(ux - d * 20 * s, uy, cam),
                rot(ux - d * 24 * s, uy + 5 * s, cam),
                rot(ux - d * 10 * s, uy + 12 * s, cam),
            ]
            pygame.draw.polygon(surface, self.hull_col, pts)
            pygame.draw.polygon(surface, self.trim_col, pts, width=1)
            cockpit = rot(ux + d * 6 * s, uy - 2 * s, cam)
            pygame.draw.circle(surface, ASTRAL_CYAN, (int(cockpit[0]), int(cockpit[1])), max(2, int(3.5 * s)))
        elif self.kind == "cruiser":
            hull = [
                rot(ux + d * 42 * s, uy + 2 * s, cam),
                rot(ux + d * 14 * s, uy - 11 * s, cam),
                rot(ux - d * 28 * s, uy - 14 * s, cam),
                rot(ux - d * 36 * s, uy - 5 * s, cam),
                rot(ux - d * 36 * s, uy + 8 * s, cam),
                rot(ux + d * 18 * s, uy + 9 * s, cam),
            ]
            bridge = [
                rot(ux - d * 2 * s, uy - 11 * s, cam),
                rot(ux - d * 18 * s, uy - 19 * s, cam),
                rot(ux - d * 24 * s, uy - 12 * s, cam),
            ]
            pygame.draw.polygon(surface, (62, 74, 108), bridge)
            pygame.draw.polygon(surface, self.hull_col, hull)
            pygame.draw.polygon(surface, self.trim_col, hull, width=1)
            pygame.draw.line(surface, ETERNITY_GOLD, rot(ux + d * 22 * s, uy, cam), rot(ux - d * 22 * s, uy - 2 * s, cam), max(1, int(2 * s)))
        else:
            body = [
                rot(ux + d * 34 * s, uy - 6 * s, cam),
                rot(ux - d * 32 * s, uy - 9 * s, cam),
                rot(ux - d * 32 * s, uy + 9 * s, cam),
                rot(ux + d * 34 * s, uy + 6 * s, cam),
            ]
            pygame.draw.polygon(surface, (92, 104, 138), body)
            pygame.draw.polygon(surface, self.trim_col, body, width=1)
            for pod_off in (-16, 0, 14):
                p_c = rot(ux + d * pod_off * s, uy, cam)
                pygame.draw.circle(surface, self.hull_col, (int(p_c[0]), int(p_c[1])), max(2, int(5.5 * s)))

        if math.sin(elapsed * 7.5 + self.bob_phase) > 0.45:
            b_pt = rot(ux + d * 24 * s, uy, cam)
            pygame.draw.circle(surface, LASER_CRIMSON if d > 0 else EMERALD_PULSE, (int(b_pt[0]), int(b_pt[1])), max(2, int(2.6 * s)))


# =============================================================================
# PRE-BAKED DEEP SPACE / ETERNITY ASSETS & PROJECTION ENGINE
# =============================================================================
def draw_diamond(surface, color, cx, cy, r, width=0):
    pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
    pygame.draw.polygon(surface, color, pts, width=width)


def draw_filigree_frame(surface, rect, bg_col, border_col, accent_col, su, border_w=2):
    rad = max(6, int(13 * su))
    pygame.draw.rect(surface, bg_col, rect, border_radius=rad)
    pygame.draw.rect(surface, border_col, rect, width=border_w, border_radius=rad)
    inner = rect.inflate(-max(6, int(7 * su)), -max(6, int(7 * su)))
    if inner.width > 16 and inner.height > 16:
        pygame.draw.rect(surface, accent_col, inner, width=1, border_radius=max(4, rad - 3))
    dr = max(3, int(4.5 * su))
    off = max(4, int(5.5 * su))
    for cx, cy in (
        (rect.left + off, rect.top + off),
        (rect.right - off, rect.top + off),
        (rect.left + off, rect.bottom - off),
        (rect.right - off, rect.bottom - off),
    ):
        draw_diamond(surface, border_col, cx, cy, dr)


class RenderAssets:
    def __init__(self, w, h, ultra_native=True):
        self.w = w
        self.h = h
        self.ultra_native = ultra_native
        self.sx = w / 1920.0
        self.sy = h / 1080.0
        self.su = min(self.sx, self.sy)

        self.horizon_y = int(h * 0.31)
        self.floor_y = int(h * 0.945)

        self.half_w_far = w * 0.135
        self.half_w_near = w * 0.445

        self.font_h1 = load_font(int(50 * self.su), True)
        self.font_h2 = load_font(int(26 * self.su), True)
        self.font_hud = load_font(int(23 * self.su), True)
        self.font_sm = load_font(int(18 * self.su), True)
        self.font_xs = load_font(int(15 * self.su), True)
        self.font_pop = load_font(int(24 * self.su), True)
        self.text_cache = {}

        self.sky_pad_x = int(320 * self.sx)
        self.sky_pad_y = int(140 * self.sy)
        self.space_bg = self._build_space_backdrop(w + self.sky_pad_x * 2, h + self.sky_pad_y * 2).convert()
        self.star_layer = self._build_star_layer(w + self.sky_pad_x * 2, h + self.sky_pad_y * 2).convert_alpha()

        halo_diam = int(680 * self.su)
        self.eternity_halo = self._build_eternity_halo(halo_diam).convert_alpha()

        rng = random.Random(3030)
        self.constellations = [
            [(-0.39 * w, -0.22 * h), (-0.33 * w, -0.26 * h), (-0.27 * w, -0.21 * h), (-0.22 * w, -0.25 * h)],
            [(0.20 * w, -0.20 * h), (0.26 * w, -0.26 * h), (0.33 * w, -0.23 * h), (0.39 * w, -0.27 * h)],
        ]

        self.asteroids = [SpaceAsteroid(w, h, self.su, rng) for _ in range(18)]
        self.bg_ships = [
            BgSpaceship(w, h, self.su, rng, kind="cruiser"),
            BgSpaceship(w, h, self.su, rng, kind="cruiser"),
            BgSpaceship(w, h, self.su, rng, kind="freighter"),
            BgSpaceship(w, h, self.su, rng, kind="interceptor"),
            BgSpaceship(w, h, self.su, rng, kind="interceptor"),
            BgSpaceship(w, h, self.su, rng, kind="interceptor"),
            BgSpaceship(w, h, self.su, rng, kind="freighter"),
        ]

        dummy_cam = CameraRig(w, self.horizon_y, self.floor_y)
        _, _, ball_scale = self.project_raw(0.0, PLAYER_Z, 0.0, dummy_cam, 0.0)
        self.ball_radius = max(14, int(46 * ball_scale))
        glow_diam = int(self.ball_radius * 4.5)
        self.glow_cache = {
            s["id"]: self._build_glow_sprite(s["glow"], glow_diam).convert_alpha()
            for s in SKINS
        }

        self.shield_ring_sprite = self._build_ring_sprite(ASTRAL_CYAN, self.ball_radius + int(10 * self.su), max(2, int(3.8 * self.su))).convert_alpha()
        self.overdrive_ring_sprite = self._build_ring_sprite(STELLAR_VIOLET, self.ball_radius + int(16 * self.su), max(2, int(3.0 * self.su))).convert_alpha()
        self.boost_ring_sprite = self._build_ring_sprite(EMERALD_PULSE, self.ball_radius + int(22 * self.su), max(2, int(3.0 * self.su))).convert_alpha()

        self.hud_panel = self._build_eternity_hud_panel().convert_alpha()
        self.journey_bar_panel = self._build_journey_bar_panel().convert_alpha()
        self.bottom_bar = self._build_bottom_bar().convert_alpha()

        self.pause_overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        self.pause_overlay.fill((4, 6, 20, 178))
        self.pause_overlay = self.pause_overlay.convert_alpha()

        self.menu_overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        self.menu_overlay.fill((3, 5, 18, 208))
        self.menu_overlay = self.menu_overlay.convert_alpha()

        self.res_label = f"{w}x{h} {'WEB' if IS_WEB else ('NATIVE' if ultra_native else 'ULTRA-FPS')}"

    def px(self, x_1080):
        return int(x_1080 * self.sx)

    def py(self, y_1080):
        return int(y_1080 * self.sy)

    def rect_1080(self, x, y, w, h):
        return pygame.Rect(int(x * self.sx), int(y * self.sy), int(w * self.sx), int(h * self.sy))

    def render_text(self, font, text, color):
        key = (id(font), text, color)
        surf = self.text_cache.get(key)
        if surf is None:
            if len(self.text_cache) > 512:
                self.text_cache.clear()
            surf = font.render(text, True, color)
            self.text_cache[key] = surf
        return surf

    def rot_pt(self, ux, uy, cam):
        dx = ux - cam.piv_x
        dy = uy - cam.piv_y
        return (
            cam.piv_x + dx * cam.cos_r - dy * cam.sin_r + cam.shake_x,
            cam.piv_y + dx * cam.sin_r + dy * cam.cos_r + cam.shake_y,
        )

    def project_raw(self, lane_pos, z, world_y, cam, curve_amount):
        inv_z = 1.0 / max(z, Z_NEAR)
        t = (inv_z - INV_Z_FAR) * INV_Z_RANGE_RECIP
        if t < 0.0:
            t = 0.0
        elif t > 1.25:
            t = 1.25

        far_bend = (1.0 - t) ** 1.45 if t < 1.0 else 0.0
        curve_offset_x = curve_amount * (215.0 * self.sx) * far_bend
        horizon_eff = self.horizon_y + cam.pitch_px
        ground_y = horizon_eff + (self.floor_y - self.horizon_y) * (t ** 1.36) + cam.lift_px * (0.28 + 0.55 * t)

        half_w = (self.half_w_far + (self.half_w_near - self.half_w_far) * t) * cam.fov_zoom
        rel_lane = lane_pos - cam.x_lane * (0.30 + 0.70 * t)
        lane_norm = rel_lane * 0.66666667
        vanish_shift = cam.yaw_px * far_bend

        ux = (self.w * 0.5) + vanish_shift + curve_offset_x + lane_norm * half_w
        scale = (0.26 + 1.45 * t) * self.su * cam.fov_zoom
        uy = ground_y - world_y * scale
        return ux, uy, scale

    def project(self, lane_pos, z, world_y, cam, curve_amount):
        ux, uy, scale = self.project_raw(lane_pos, z, world_y, cam, curve_amount)
        rx, ry = self.rot_pt(ux, uy, cam)
        return rx, ry, scale

    def _build_star_layer(self, w, h):
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        rng = random.Random(3030)
        for _ in range(240):
            x = rng.randint(0, w - 1)
            y = rng.randint(0, int(h * 0.72))
            col = rng.choice([
                (248, 252, 255, 235),
                (172, 240, 255, 220),
                (255, 224, 152, 215),
                (214, 170, 255, 210),
                (255, 185, 226, 200),
            ])
            rad = 1 if rng.random() < 0.70 else max(2, int(2.4 * self.su))
            pygame.draw.circle(surf, col, (x, y), rad)
            if rad >= 2 and rng.random() < 0.35:
                pygame.draw.line(surf, (*col[:3], 120), (x - rad * 2, y), (x + rad * 2, y), 1)
                pygame.draw.line(surf, (*col[:3], 120), (x, y - rad * 2), (x, y + rad * 2), 1)
        return surf

    def _build_ring_sprite(self, color, radius, width):
        d = (radius + width + 4) * 2
        surf = pygame.Surface((d, d), pygame.SRCALPHA)
        c = d // 2
        pygame.draw.circle(surf, (*color, 65), (c, c), radius + 2, width=width + 3)
        pygame.draw.circle(surf, (*color, 235), (c, c), radius, width=width)
        return surf

    def _build_space_backdrop(self, w, h):
        surf = pygame.Surface((w, h))
        stops = [
            (0.00, (2, 3, 12)),
            (0.30, (8, 10, 34)),
            (0.55, (18, 12, 54)),
            (0.78, (8, 12, 36)),
            (1.00, (3, 4, 14)),
        ]
        for y in range(h):
            pos = y / max(1, h - 1)
            for idx in range(len(stops) - 1):
                p0, c0 = stops[idx]
                p1, c1 = stops[idx + 1]
                if p0 <= pos <= p1:
                    lt = (pos - p0) / max(1e-6, p1 - p0)
                    col = (
                        int(lerp(c0[0], c1[0], lt)),
                        int(lerp(c0[1], c1[1], lt)),
                        int(lerp(c0[2], c1[2], lt)),
                    )
                    pygame.draw.line(surf, col, (0, y), (w, y))
                    break

        neb = pygame.Surface((w, h), pygame.SRCALPHA)
        rng = random.Random(8888)
        cx_mid = w // 2
        cy_mid = self.horizon_y + self.sky_pad_y
        clouds = [
            (cx_mid - int(480 * self.sx), cy_mid - int(150 * self.sy), int(580 * self.sx), int(210 * self.sy), (125, 42, 224, 28)),
            (cx_mid + int(470 * self.sx), cy_mid - int(115 * self.sy), int(560 * self.sx), int(220 * self.sy), (0, 174, 238, 28)),
            (cx_mid, cy_mid - int(70 * self.sy), int(640 * self.sx), int(220 * self.sy), (195, 118, 62, 20)),
            (cx_mid - int(220 * self.sx), cy_mid - int(250 * self.sy), int(460 * self.sx), int(155 * self.sy), (226, 48, 152, 22)),
            (cx_mid + int(240 * self.sx), cy_mid - int(220 * self.sy), int(420 * self.sx), int(145 * self.sy), (88, 72, 245, 24)),
        ]
        for nx, ny, nrx, nry, ncol in clouds:
            for m, a_mult in ((1.0, 0.55), (0.7, 0.75), (0.42, 1.0)):
                col = (ncol[0], ncol[1], ncol[2], int(ncol[3] * a_mult))
                rx, ry = int(nrx * m), int(nry * m)
                pygame.draw.ellipse(neb, col, (nx - rx, ny - ry, rx * 2, ry * 2))

        for step in range(48):
            t = step / 47.0
            rx = int(lerp(w * 0.06, w * 0.94, t))
            ry = int(lerp(cy_mid - 290 * self.sy, cy_mid - 30 * self.sy, t) + math.sin(t * 5.0) * 38 * self.sy)
            rad_x = int(rng.randint(70, 150) * self.sx)
            rad_y = int(rng.randint(24, 58) * self.sy)
            col = rng.choice([(135, 80, 255, 13), (58, 210, 255, 13), (255, 198, 112, 10)])
            pygame.draw.ellipse(neb, col, (rx - rad_x, ry - rad_y, rad_x * 2, rad_y * 2))

        pl_x = cx_mid - int(660 * self.sx)
        pl_y = cy_mid - int(195 * self.sy)
        pl_r = int(92 * self.su)
        ring_pts_b, ring_pts_f = [], []
        tilt = -0.32
        ct, st_t = math.cos(tilt), math.sin(tilt)
        for k in range(36):
            a = (k / 35.0) * math.pi
            ex_b, ey_b = math.cos(a + math.pi) * (pl_r * 2.15), math.sin(a + math.pi) * (pl_r * 0.46)
            ring_pts_b.append((pl_x + ex_b * ct - ey_b * st_t, pl_y + ex_b * st_t + ey_b * ct))
            ex_f, ey_f = math.cos(a) * (pl_r * 2.15), math.sin(a) * (pl_r * 0.46)
            ring_pts_f.append((pl_x + ex_f * ct - ey_f * st_t, pl_y + ex_f * st_t + ey_f * ct))
        pygame.draw.lines(neb, (185, 224, 255, 115), False, ring_pts_b, max(3, int(9 * self.su)))
        pygame.draw.circle(neb, (42, 62, 118, 235), (pl_x, pl_y), pl_r)
        pygame.draw.circle(neb, (72, 112, 182, 175), (pl_x - int(pl_r * 0.14), pl_y - int(pl_r * 0.14)), int(pl_r * 0.84))
        pygame.draw.circle(neb, (132, 204, 245, 95), (pl_x - int(pl_r * 0.28), pl_y - int(pl_r * 0.26)), int(pl_r * 0.56))
        pygame.draw.circle(neb, (10, 12, 34, 175), (pl_x + int(pl_r * 0.34), pl_y + int(pl_r * 0.24)), int(pl_r * 0.88))
        pygame.draw.lines(neb, (238, 214, 152, 155), False, ring_pts_f, max(3, int(9 * self.su)))

        mn_x = cx_mid + int(680 * self.sx)
        mn_y = cy_mid - int(220 * self.sy)
        mn_r = int(48 * self.su)
        pygame.draw.circle(neb, (158, 178, 216, 195), (mn_x, mn_y), mn_r)
        pygame.draw.circle(neb, (218, 232, 252, 140), (mn_x - int(mn_r * 0.16), mn_y - int(mn_r * 0.16)), int(mn_r * 0.78))
        for dx, dy, cr in ((-0.28, -0.18, 0.18), (0.18, 0.14, 0.22), (-0.08, 0.34, 0.14)):
            pygame.draw.circle(neb, (92, 108, 146, 150), (int(mn_x + dx * mn_r), int(mn_y + dy * mn_r)), max(3, int(cr * mn_r)))
        pygame.draw.circle(neb, (8, 10, 28, 165), (mn_x + int(mn_r * 0.38), mn_y + int(mn_r * 0.20)), int(mn_r * 0.90))

        surf.blit(neb, (0, 0))
        return surf

    def _build_eternity_halo(self, diameter):
        d = max(64, int(diameter))
        surf = pygame.Surface((d, d), pygame.SRCALPHA)
        cx = cy = d // 2
        r = d // 2
        for mult, col in (
            (1.00, (124, 56, 235, 14)),
            (0.80, (54, 194, 255, 22)),
            (0.60, (245, 174, 82, 28)),
            (0.42, (255, 216, 132, 46)),
            (0.26, (255, 242, 200, 88)),
            (0.15, (255, 252, 244, 180)),
            (0.09, (255, 255, 255, 248)),
        ):
            pygame.draw.circle(surf, col, (cx, cy), max(4, int(r * mult)))
        flare_len = int(r * 0.70)
        flare_w = max(2, int(r * 0.042))
        pygame.draw.polygon(
            surf,
            (255, 246, 215, 118),
            [(cx - flare_len, cy), (cx, cy - flare_w), (cx + flare_len, cy), (cx, cy + flare_w)],
        )
        pygame.draw.polygon(
            surf,
            (165, 245, 255, 92),
            [(cx, cy - int(flare_len * 0.72)), (cx + flare_w, cy), (cx, cy + int(flare_len * 0.72)), (cx - flare_w, cy)],
        )
        return surf

    def _build_glow_sprite(self, color, diameter):
        d = max(16, int(diameter))
        surf = pygame.Surface((d, d), pygame.SRCALPHA)
        cx = cy = d // 2
        r = d // 2
        pygame.draw.circle(surf, (*color, 18), (cx, cy), r)
        pygame.draw.circle(surf, (*color, 36), (cx, cy), int(r * 0.72))
        pygame.draw.circle(surf, (*color, 68), (cx, cy), int(r * 0.48))
        pygame.draw.circle(surf, (*color, 98), (cx, cy), int(r * 0.28))
        return surf

    def _build_eternity_hud_panel(self):
        pw = self.w - int(56 * self.sx)
        ph = int(102 * self.sy)
        surf = pygame.Surface((pw, ph), pygame.SRCALPHA)
        rect = pygame.Rect(0, 0, pw, ph)
        rad = max(8, int(18 * self.su))

        pygame.draw.rect(surf, (7, 9, 26, 204), rect, border_radius=rad)
        pygame.draw.rect(surf, (255, 235, 180, 22), (6, 4, pw - 12, ph // 3), border_top_left_radius=rad, border_top_right_radius=rad)
        pygame.draw.rect(surf, (*ETERNITY_GOLD, 185), rect, width=max(1, int(2 * self.su)), border_radius=rad)
        pygame.draw.rect(surf, (*ASTRAL_CYAN, 78), rect.inflate(-8, -8), width=1, border_radius=max(5, rad - 4))

        dr = max(3, int(5 * self.su))
        for cx, cy in ((12, 12), (pw - 12, 12), (12, ph - 12), (pw - 12, ph - 12)):
            draw_diamond(surf, (*ETERNITY_GOLD, 225), cx, cy, dr)

        for frac in (0.31, 0.72):
            dx = int(pw * frac)
            pygame.draw.line(surf, (*ETERNITY_GOLD, 115), (dx, int(16 * self.sy)), (dx, ph - int(16 * self.sy)), max(1, int(1.5 * self.su)))
            draw_diamond(surf, (*ASTRAL_CYAN, 215), dx, ph // 2, max(3, int(4 * self.su)))
        return surf

    def _build_journey_bar_panel(self):
        pw = int(780 * self.sx)
        ph = int(34 * self.sy)
        surf = pygame.Surface((pw, ph), pygame.SRCALPHA)
        rad = max(6, int(14 * self.su))
        pygame.draw.rect(surf, (7, 10, 28, 184), (0, 0, pw, ph), border_radius=rad)
        pygame.draw.rect(surf, (*ETERNITY_GOLD_DIM, 155), (0, 0, pw, ph), width=1, border_radius=rad)
        return surf

    def _build_bottom_bar(self):
        bw = int(1520 * self.sx)
        bh = int(38 * self.sy)
        surf = pygame.Surface((bw, bh), pygame.SRCALPHA)
        rad = max(6, int(14 * self.su))
        pygame.draw.rect(surf, (6, 8, 22, 180), (0, 0, bw, bh), border_radius=rad)
        pygame.draw.rect(surf, (*ETERNITY_GOLD_DIM, 140), (0, 0, bw, bh), width=1, border_radius=rad)
        hint = "A/← LEFT  •  D/→ RIGHT  •  W/↑/J JUMP  •  C CAM  •  B RELOAD BGM  •  M MUTE BGM  •  F9 RES  •  F11 FULL  •  P PAUSE  •  ESC QUIT"
        txt = self.font_xs.render(hint, True, TEXT_MUTED)
        surf.blit(txt, txt.get_rect(center=(bw // 2, bh // 2)))
        return surf


# =============================================================================
# GAME ENTITIES, FLOATING SCORE POPUPS & UPGRADED LASER OBSTACLES
# =============================================================================
class FloatingPopup:
    __slots__ = ("x", "y", "vy", "text", "color", "life", "max_life")

    def __init__(self, x, y, text, color, su, life=0.82):
        self.x = x
        self.y = y
        self.vy = -125.0 * su
        self.text = text
        self.color = color
        self.life = life
        self.max_life = life

    def update(self, dt):
        self.y += self.vy * dt
        self.vy *= math.exp(-2.8 * dt)
        self.life -= dt

    def draw(self, surface, assets):
        if self.life <= 0:
            return
        surf = assets.render_text(assets.font_pop, self.text, self.color)
        shadow = assets.render_text(assets.font_pop, self.text, (6, 8, 24))
        ix = int(self.x - surf.get_width() * 0.5)
        iy = int(self.y - surf.get_height() * 0.5)
        surface.blit(shadow, (ix + 2, iy + 2))
        surface.blit(surf, (ix, iy))


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "color", "radius", "life", "max_life", "gravity")

    def __init__(self, x, y, vx, vy, color, radius, life, gravity=680.0):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.color = color
        self.radius = radius
        self.life = life
        self.max_life = life
        self.gravity = gravity

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += self.gravity * dt
        self.life -= dt

    def draw(self, surface):
        if self.life <= 0:
            return
        ratio = self.life / self.max_life
        r = max(1, int(self.radius * ratio))
        pygame.draw.circle(surface, self.color, (int(self.x), int(self.y)), r)


class ShootingStar:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "col")

    def __init__(self, w, horizon_y):
        self.x = random.uniform(w * 0.08, w * 0.92)
        self.y = random.uniform(14, horizon_y * 0.55)
        ang = random.uniform(0.25, 0.58)
        spd = random.uniform(680, 1180)
        sign = 1 if self.x < w * 0.5 else -1
        self.vx = math.cos(ang) * spd * sign
        self.vy = math.sin(ang) * spd
        self.life = random.uniform(0.32, 0.68)
        self.max_life = self.life
        self.col = random.choice([STARLIGHT_WHITE, ASTRAL_CYAN, ETERNITY_GOLD])

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt

    def draw(self, surface):
        if self.life <= 0:
            return
        ratio = self.life / self.max_life
        tx = self.x - self.vx * 0.065 * ratio
        ty = self.y - self.vy * 0.065 * ratio
        pygame.draw.line(surface, self.col, (int(self.x), int(self.y)), (int(tx), int(ty)), 2)
        pygame.draw.circle(surface, STARLIGHT_WHITE, (int(self.x), int(self.y)), 2)


def draw_laser_beam(surface, p1, p2, outer_col, mid_col, scale, thickness=1.0):
    w_out = max(3, int(14.0 * scale * thickness))
    w_mid = max(2, int(7.5 * scale * thickness))
    w_core = max(1, int(3.0 * scale * thickness))
    pygame.draw.line(surface, outer_col, p1, p2, w_out)
    pygame.draw.line(surface, mid_col, p1, p2, w_mid)
    pygame.draw.line(surface, STARLIGHT_WHITE, p1, p2, w_core)


def draw_sector_warp_gate(surface, assets, cam, portal_z, curve_amount, next_col, elapsed):
    if portal_z <= Z_NEAR * 0.5 or portal_z > Z_FAR:
        return
    ux_l, uy_l, scale = assets.project_raw(-1.55, portal_z, 0.0, cam, curve_amount)
    ux_r, uy_r, _ = assets.project_raw(1.55, portal_z, 0.0, cam, curve_amount)
    arch_h = 330.0 * scale
    col_w = max(8.0, 30.0 * scale)
    rot = assets.rot_pt

    for side_x in (ux_l, ux_r):
        pylon = [
            rot(side_x - col_w * 0.65, uy_l, cam),
            rot(side_x + col_w * 0.65, uy_l, cam),
            rot(side_x + col_w * 0.45, uy_l - arch_h, cam),
            rot(side_x - col_w * 0.45, uy_l - arch_h, cam),
        ]
        pygame.draw.polygon(surface, (22, 26, 62), pylon)
        pygame.draw.polygon(surface, next_col, pylon, width=max(2, int(2.6 * scale)))

    arch_pts = []
    segs = 14
    cx = (ux_l + ux_r) * 0.5
    rx = (ux_r - ux_l) * 0.5
    base_y = uy_l - arch_h * 0.85
    crown_h = arch_h * 0.42
    for k in range(segs + 1):
        a = math.pi * (1.0 - k / segs)
        ax = cx + math.cos(a) * rx
        ay = base_y - math.sin(a) * crown_h
        arch_pts.append(rot(ax, ay, cam))

    pulse = 0.85 + 0.25 * math.sin(elapsed * 14.0)
    pygame.draw.lines(surface, next_col, False, arch_pts, max(4, int(14 * scale * pulse)))
    pygame.draw.lines(surface, STARLIGHT_WHITE, False, arch_pts, max(2, int(4 * scale)))

    inner_pts = []
    for k in range(segs + 1):
        a = math.pi * (1.0 - k / segs)
        ax = cx + math.cos(a) * (rx * 0.86)
        ay = base_y - math.sin(a) * (crown_h * 0.82)
        inner_pts.append(rot(ax, ay, cam))
    pygame.draw.lines(surface, ETERNITY_GOLD, False, inner_pts, max(2, int(4.5 * scale)))

    apex = rot(cx, base_y - crown_h, cam)
    draw_diamond(surface, STARLIGHT_WHITE, int(apex[0]), int(apex[1]), max(4, int(14 * scale * pulse)))


class Obstacle:
    __slots__ = ("base_lane", "lane", "z", "kind", "phase", "passed", "sweep_amp")

    def __init__(self, lane, z=Z_FAR, kind="laser_beam", phase=0.0, sweep_amp=0.82):
        self.base_lane = float(lane)
        self.lane = float(lane)
        self.z = z
        self.kind = kind
        self.phase = phase
        self.passed = False
        self.sweep_amp = sweep_amp

    def obstacle_height_world(self):
        if self.kind == "laser_wall":
            return 235.0
        if self.kind == "laser_spike":
            return 84.0
        if self.kind == "laser_sweep":
            return 90.0
        return 86.0

    def update(self, speed, dt, elapsed):
        self.z -= speed * dt
        if self.kind == "laser_sweep":
            offset = math.sin(elapsed * 4.0 + self.phase) * self.sweep_amp
            self.lane = max(-1.0, min(1.0, self.base_lane + offset))

    def draw(self, surface, assets, cam, elapsed, curve_amount):
        if self.z <= Z_NEAR * 0.5 or self.z > Z_FAR:
            return
        ux, uy, scale = assets.project_raw(self.lane, self.z, 0.0, cam, curve_amount)
        rot = assets.rot_pt
        pulse = 0.85 + 0.25 * math.sin(elapsed * 18.0 + self.phase)

        if self.kind == "laser_wall":
            w = 204.0 * scale
            h = 186.0 * scale
            hw = w * 0.5
            pw = max(6.0, 22.0 * scale)

            pygame.draw.polygon(
                surface,
                (4, 5, 16),
                [rot(ux - hw * 1.12, uy - 4 * scale, cam), rot(ux + hw * 1.12, uy - 4 * scale, cam), rot(ux + hw * 1.04, uy + 10 * scale, cam), rot(ux - hw * 1.04, uy + 10 * scale, cam)],
            )

            for side in (-1, 1):
                tx = ux + side * (hw - pw * 0.5)
                tower = [
                    rot(tx - pw * 0.5, uy - h, cam),
                    rot(tx + pw * 0.5, uy - h, cam),
                    rot(tx + pw * 0.65, uy, cam),
                    rot(tx - pw * 0.65, uy, cam),
                ]
                pygame.draw.polygon(surface, (42, 32, 78), tower)
                pygame.draw.polygon(surface, ETERNITY_GOLD, tower, width=max(1, int(1.8 * scale)))
                top_c = rot(tx, uy - h - 6 * scale, cam)
                draw_diamond(surface, STELLAR_VIOLET, int(top_c[0]), int(top_c[1]), max(3, int(8 * scale)))

            lx = ux - hw + pw * 0.8
            rx = ux + hw - pw * 0.8
            for frac in (0.22, 0.54, 0.86):
                by = uy - h * frac
                draw_laser_beam(surface, rot(lx, by, cam), rot(rx, by, cam), (112, 24, 190), STELLAR_VIOLET, scale, thickness=0.92 * pulse)

            scan_y = uy - h * (0.5 + 0.34 * math.sin(elapsed * 7.0 + self.phase))
            draw_laser_beam(surface, rot(lx, scan_y, cam), rot(rx, scan_y, cam), (168, 96, 18), ETERNITY_GOLD, scale, thickness=0.65)
            return

        if self.kind == "laser_spike":
            w = 178.0 * scale
            h = 98.0 * scale
            hw = w * 0.5
            pad_h = 18.0 * scale

            pad = [
                rot(ux - hw * 0.82, uy - pad_h, cam),
                rot(ux + hw * 0.82, uy - pad_h, cam),
                rot(ux + hw * 0.96, uy + 4 * scale, cam),
                rot(ux - hw * 0.96, uy + 4 * scale, cam),
            ]
            pygame.draw.polygon(surface, (46, 20, 42), pad)
            pygame.draw.polygon(surface, LASER_CRIMSON, pad, width=max(1, int(2 * scale)))

            peak = rot(ux, uy - h - 8 * scale * pulse, cam)
            bl = rot(ux - hw * 0.62, uy - pad_h * 0.6, cam)
            br = rot(ux + hw * 0.62, uy - pad_h * 0.6, cam)
            pygame.draw.polygon(surface, (150, 14, 46), [peak, bl, br])

            il = rot(ux - hw * 0.28, uy - pad_h * 0.6, cam)
            ir = rot(ux + hw * 0.28, uy - pad_h * 0.6, cam)
            pygame.draw.polygon(surface, LASER_CRIMSON, [peak, il, ir])
            draw_laser_beam(surface, rot(ux, uy - pad_h, cam), peak, (180, 18, 52), LASER_CRIMSON, scale, thickness=0.75 * pulse)

            for r_frac in (0.38, 0.66):
                ry = uy - h * r_frac
                rw = hw * (0.48 - r_frac * 0.36)
                pygame.draw.line(surface, (255, 195, 210), rot(ux - rw, ry, cam), rot(ux + rw, ry, cam), max(1, int(2.5 * scale)))
            return

        if self.kind == "laser_sweep":
            w = 218.0 * scale
            h = 88.0 * scale
            hw = w * 0.5
            cy = uy - h * 0.56

            pygame.draw.polygon(
                surface,
                (5, 6, 18),
                [rot(ux - hw, uy - 3 * scale, cam), rot(ux + hw, uy - 3 * scale, cam), rot(ux + hw * 0.9, uy + 8 * scale, cam), rot(ux - hw * 0.9, uy + 8 * scale, cam)],
            )

            p_l = rot(ux - hw, cy, cam)
            p_r = rot(ux + hw, cy, cam)
            draw_laser_beam(surface, p_l, p_r, (168, 68, 12), SOLAR_AMBER, scale, thickness=1.05 * pulse)
            draw_laser_beam(surface, rot(ux - hw * 0.86, uy - h * 0.26, cam), rot(ux + hw * 0.86, uy - h * 0.26, cam), (140, 52, 10), SOLAR_AMBER_LIGHT, scale, thickness=0.55)

            for end_pt in (p_l, p_r):
                draw_diamond(surface, SOLAR_AMBER_LIGHT, int(end_pt[0]), int(end_pt[1]), max(3, int(9 * scale)))

            dc = rot(ux, cy, cam)
            dr = max(6, int(24 * scale))
            pygame.draw.circle(surface, (36, 40, 62), (int(dc[0]), int(dc[1])), dr)
            pygame.draw.circle(surface, SOLAR_AMBER, (int(dc[0]), int(dc[1])), dr, width=max(1, int(2.6 * scale)))
            pygame.draw.circle(surface, STARLIGHT_WHITE, (int(dc[0]), int(dc[1])), max(3, int(dr * 0.42)))
            return

        w = 224.0 * scale
        h = 88.0 * scale
        hw = w * 0.5
        pw = max(6.0, 20.0 * scale)

        pygame.draw.polygon(
            surface,
            (4, 5, 16),
            [rot(ux - hw * 1.08, uy - 3 * scale, cam), rot(ux + hw * 1.08, uy - 3 * scale, cam), rot(ux + hw, uy + 9 * scale, cam), rot(ux - hw, uy + 9 * scale, cam)],
        )

        for side in (-1, 1):
            px = ux + side * (hw - pw * 0.5)
            pod = [
                rot(px - pw * 0.5, uy - h, cam),
                rot(px + pw * 0.5, uy - h, cam),
                rot(px + pw * 0.72, uy, cam),
                rot(px - pw * 0.72, uy, cam),
            ]
            pygame.draw.polygon(surface, (40, 26, 62), pod)
            pygame.draw.polygon(surface, NEBULA_ROSE_LIGHT, pod, width=max(1, int(1.8 * scale)))
            cap = rot(px, uy - h, cam)
            pygame.draw.circle(surface, NEBULA_ROSE, (int(cap[0]), int(cap[1])), max(2, int(6 * scale)))

        lx = ux - hw + pw * 0.85
        rx = ux + hw - pw * 0.85
        draw_laser_beam(surface, rot(lx, uy - h * 0.76, cam), rot(rx, uy - h * 0.76, cam), (156, 16, 86), NEBULA_ROSE, scale, thickness=1.05 * pulse)
        draw_laser_beam(surface, rot(lx, uy - h * 0.34, cam), rot(rx, uy - h * 0.34, cam), (132, 14, 74), NEBULA_ROSE, scale, thickness=0.78 * pulse)
        mid_n = rot(ux, uy - h * 0.76, cam)
        draw_diamond(surface, STARLIGHT_WHITE, int(mid_n[0]), int(mid_n[1]), max(3, int(8 * scale * pulse)))


class Pickup:
    __slots__ = ("lane", "z", "kind", "collected")

    def __init__(self, lane, z, kind="coin"):
        self.lane = float(lane)
        self.z = z
        self.kind = kind
        self.collected = False

    def update(self, speed, dt, magnet_radius, ball_lane, ball_z):
        self.z -= speed * dt
        if self.kind == "coin" and magnet_radius > 0:
            if abs(self.z - ball_z) < magnet_radius and abs(self.lane - ball_lane) < 1.55:
                self.lane += (ball_lane - self.lane) * min(1.0, 9.5 * dt)
                self.z += (ball_z - self.z) * min(1.0, 7.5 * dt)

    def draw(self, surface, assets, cam, elapsed, curve_amount):
        if self.collected or self.z <= Z_NEAR * 0.5 or self.z > Z_FAR:
            return
        bob_world = 42.0 + math.sin(elapsed * 5.2 + self.z * 10.0) * 6.0
        gx, gy, scale = assets.project(self.lane, self.z, 0.0, cam, curve_amount)
        cx, cy, _ = assets.project(self.lane, self.z, bob_world, cam, curve_amount)
        cx_i, cy_i = int(cx), int(cy)

        sh_r = max(4, int(14 * scale))
        pygame.draw.circle(surface, (5, 7, 20), (int(gx), int(gy)), sh_r)

        if self.kind == "coin":
            r = max(7, int(24 * scale))
            spin = 0.36 + 0.64 * abs(math.cos(elapsed * 5.2 + self.z * 9.0))
            w_eff = max(4, int(r * spin))
            outer = pygame.Rect(cx_i - w_eff, cy_i - r, w_eff * 2, r * 2)
            pygame.draw.ellipse(surface, ETERNITY_GOLD_DIM, outer.move(max(1, int(2 * scale)), 0))
            pygame.draw.ellipse(surface, ETERNITY_GOLD, outer)
            draw_diamond(surface, (255, 250, 218), cx_i, cy_i, max(3, int(w_eff * 0.55)), width=max(1, int(2 * scale)))
        else:
            r = max(9, int(27 * scale))
            if self.kind == "boost":
                col, ring = EMERALD_PULSE, (224, 255, 240)
            elif self.kind == "shield":
                col, ring = ASTRAL_CYAN, (220, 253, 255)
            elif self.kind == "magnet":
                col, ring = ETERNITY_GOLD, (255, 246, 206)
            else:
                col, ring = STELLAR_VIOLET, (240, 222, 255)
            pulse = int(3 * scale * math.sin(elapsed * 7.0))
            draw_diamond(surface, col, cx_i, cy_i, r + max(2, pulse), width=max(1, int(2.2 * scale)))
            pygame.draw.circle(surface, col, (cx_i, cy_i), max(4, int(r * 0.72)))
            pygame.draw.circle(surface, ring, (cx_i, cy_i), max(2, int(r * 0.34)))
            pygame.draw.circle(surface, STARLIGHT_WHITE, (cx_i, cy_i), max(4, int(r * 0.72)), width=max(1, int(2 * scale)))


# =============================================================================
# STABILIZED SPACE BACKGROUND & SECTOR-MORPHING TRACK RENDERER
# =============================================================================
def draw_space_background_and_track(
    surface,
    assets,
    cam,
    scroll,
    roll,
    curve_amount,
    elapsed,
    shooting_stars,
    theme_cols,
    target_lane=0,
    boost_active=False,
    overdrive_active=False,
    final_stretch=False,
    warp_active=False,
):
    w = assets.w
    h = assets.h
    su = assets.su
    cos_r = cam.cos_r
    sin_r = cam.sin_r
    piv_x = cam.piv_x
    piv_y = cam.piv_y
    sh_x = cam.shake_x
    sh_y = cam.shake_y

    rail_base, aurora_base, glow_base, ring_base = theme_cols

    bg_x = int(-assets.sky_pad_x + cam.yaw_px * 0.22 + curve_amount * 24 * assets.sx + sh_x * 0.08)
    bg_y = int(-assets.sky_pad_y + cam.pitch_px * 0.28 + sh_y * 0.08)
    surface.blit(assets.space_bg, (bg_x, bg_y))
    surface.blit(assets.star_layer, (int(bg_x * 1.06), int(bg_y * 1.06)))

    hy_eff = assets.horizon_y + cam.pitch_px
    sky_cx = w * 0.5 + cam.yaw_px * 0.32 + curve_amount * 28 * assets.sx
    for const in assets.constellations:
        pts = []
        for ox, oy in const:
            ux = sky_cx + ox
            uy = hy_eff + oy
            dx = ux - piv_x
            dy = uy - piv_y
            pts.append((piv_x + dx * cos_r - dy * sin_r, piv_y + dx * sin_r + dy * cos_r))
        pygame.draw.lines(surface, (52, 98, 152), False, pts, 1)
        for px, py in pts:
            pygame.draw.circle(surface, ETERNITY_GOLD, (int(px), int(py)), max(2, int(2.4 * su)))

    for st in shooting_stars:
        st.draw(surface)

    sun_ux = w * 0.5 + cam.yaw_px * 0.45 + curve_amount * 78 * assets.sx
    sun_uy = hy_eff - 86 * assets.sy
    sdx = sun_ux - piv_x
    sdy = sun_uy - piv_y
    sun_x = piv_x + sdx * cos_r - sdy * sin_r + sh_x * 0.14
    sun_y = piv_y + sdx * sin_r + sdy * cos_r + sh_y * 0.14

    hw_h, hh_h = assets.eternity_halo.get_size()
    surface.blit(assets.eternity_halo, (int(sun_x - hw_h * 0.5), int(sun_y - hh_h * 0.5)))

    ring_col_1 = LASER_CRIMSON if final_stretch else ring_base
    ring_col_2 = ETERNITY_GOLD if final_stretch else rail_base
    spin_mult = 2.0 if warp_active else 1.0
    ring_specs = (
        (208 * su, 68 * su, 0.22 + cam.roll * 0.5, elapsed * 0.55 * spin_mult, ring_col_1, 2),
        (164 * su, 54 * su, -0.34 + cam.roll * 0.5, -elapsed * 0.78 * spin_mult, ring_col_2, 2),
        (120 * su, 116 * su, cam.roll * 0.5, elapsed * 0.32 * spin_mult, (205, 165, 255), 1),
    )
    for rx_r, ry_r, tilt, spin, r_col, r_w in ring_specs:
        ct, st_t = math.cos(tilt), math.sin(tilt)
        r_pts = []
        segs = 28
        for k in range(segs):
            a = (k / segs) * math.tau
            ex = math.cos(a) * rx_r
            ey = math.sin(a) * ry_r
            r_pts.append((sun_x + ex * ct - ey * st_t, sun_y + ex * st_t + ey * ct))
        pygame.draw.polygon(surface, r_col, r_pts, width=max(1, int(r_w * su)))
        for node_off in (0.0, math.pi):
            na = spin + node_off
            ex = math.cos(na) * rx_r
            ey = math.sin(na) * ry_r
            draw_diamond(surface, STARLIGHT_WHITE, int(sun_x + ex * ct - ey * st_t), int(sun_y + ex * st_t + ey * ct), max(3, int(5 * su)))

    for ship in assets.bg_ships:
        ship.draw(surface, assets, cam, hy_eff, curve_amount, elapsed)
    for ast in assets.asteroids:
        ast.draw(surface, assets, cam, hy_eff, curve_amount)

    span_x = w * 0.92
    p_hl = assets.rot_pt(w * 0.5 - span_x, hy_eff, cam)
    p_hr = assets.rot_pt(w * 0.5 + span_x, hy_eff, cam)
    p_br = assets.rot_pt(w * 0.5 + span_x, h + 380 * assets.sy, cam)
    p_bl = assets.rot_pt(w * 0.5 - span_x, h + 380 * assets.sy, cam)
    pygame.draw.polygon(surface, (4, 6, 20), [p_hl, p_hr, p_br, p_bl])

    grid_col = (56, 18, 42) if final_stretch else lerp_col((14, 16, 44), aurora_base, 0.55)
    for gx in (-9, -7, -5, -3, 3, 5, 7, 9):
        pt_top = assets.rot_pt(w * 0.5 + cam.yaw_px + gx * 85 * assets.sx, hy_eff, cam)
        pt_bot = assets.rot_pt(w * 0.5 + gx * 330 * assets.sx, h + 220 * assets.sy, cam)
        pygame.draw.line(surface, grid_col, pt_top, pt_bot, 1)

    aurora_col = (92, 24, 52) if final_stretch else aurora_base
    aurora_h = 18 * assets.sy
    pygame.draw.polygon(
        surface,
        aurora_col,
        [
            assets.rot_pt(w * 0.5 - span_x, hy_eff - aurora_h, cam),
            assets.rot_pt(w * 0.5 + span_x, hy_eff - aurora_h, cam),
            assets.rot_pt(w * 0.5 + span_x, hy_eff + aurora_h, cam),
            assets.rot_pt(w * 0.5 - span_x, hy_eff + aurora_h, cam),
        ],
    )
    pygame.draw.line(surface, LASER_CRIMSON if final_stretch else ring_base, p_hl, p_hr, max(1, int(2 * su)))

    num_segs = 14
    deck_left, deck_right = [], []
    sh_left, sh_right = [], []
    glow_left, glow_right = [], []
    div_left, div_right = [], []
    hl_left, hl_right = [], []

    cx_base = w * 0.5
    dy_span = assets.floor_y - assets.horizon_y
    hw_far = assets.half_w_far * cam.fov_zoom
    hw_span = (assets.half_w_near - assets.half_w_far) * cam.fov_zoom
    curve_px = curve_amount * 215.0 * assets.sx
    yaw_px = cam.yaw_px
    cam_xl = cam.x_lane
    lift_px = cam.lift_px

    hl_l_lane = target_lane - 0.47
    hl_r_lane = target_lane + 0.47

    for i in range(num_segs + 1):
        z_s = Z_FAR - (i / num_segs) * (Z_FAR - Z_NEAR)
        t = ((1.0 / z_s) - INV_Z_FAR) * INV_Z_RANGE_RECIP
        far_bend = (1.0 - t) ** 1.45 if t < 1.0 else 0.0
        cx_road = cx_base + yaw_px * far_bend + curve_px * far_bend
        uy = hy_eff + dy_span * (t ** 1.36) + lift_px * (0.28 + 0.55 * t)
        hw = hw_far + hw_span * t
        sc = (0.26 + 1.45 * t) * su * cam.fov_zoom
        pan_shift = -cam_xl * (0.30 + 0.70 * t) * 0.66666667 * hw

        cx = cx_road + pan_shift
        lx = cx - hw
        rx = cx + hw
        curb_w = max(8.0, 48.0 * sc)
        halo_w = max(14.0, 86.0 * sc)

        dy = uy - piv_y
        dy_sin = dy * sin_r
        dy_cos = dy * cos_r

        def _r(x_val):
            dx = x_val - piv_x
            return (piv_x + dx * cos_r - dy_sin + sh_x, piv_y + dx * sin_r + dy_cos + sh_y)

        deck_left.append(_r(lx))
        deck_right.append(_r(rx))
        sh_left.append(_r(lx - curb_w))
        sh_right.append(_r(rx + curb_w))
        glow_left.append(_r(lx - halo_w))
        glow_right.append(_r(rx + halo_w))
        div_left.append(_r(cx - hw * 0.33333333))
        div_right.append(_r(cx + hw * 0.33333333))
        hl_left.append(_r(cx + hw * (hl_l_lane * 0.66666667)))
        hl_right.append(_r(cx + hw * (hl_r_lane * 0.66666667)))

    edge_glow = (66, 16, 40) if final_stretch else glow_base
    shoulder_col = (36, 14, 42) if final_stretch else lerp_col((14, 16, 44), aurora_base, 0.5)
    pygame.draw.polygon(surface, edge_glow, glow_left + deck_left[::-1])
    pygame.draw.polygon(surface, edge_glow, deck_right + glow_right[::-1])
    pygame.draw.polygon(surface, shoulder_col, sh_left + deck_left[::-1])
    pygame.draw.polygon(surface, shoulder_col, deck_right + sh_right[::-1])
    pygame.draw.polygon(surface, (10, 13, 34), deck_left + deck_right[::-1])

    if warp_active:
        hl_col, rail_col = (38, 62, 92), STARLIGHT_WHITE
    elif boost_active:
        hl_col, rail_col = (18, 56, 62), EMERALD_PULSE
    elif overdrive_active:
        hl_col, rail_col = (36, 26, 74), STELLAR_VIOLET
    elif final_stretch:
        pulse_r = int(205 + 50 * math.sin(elapsed * 12.0))
        hl_col, rail_col = (40, 18, 42), (pulse_r, 48, 86)
    else:
        hl_col, rail_col = lerp_col((12, 18, 44), rail_base, 0.16), rail_base
    pygame.draw.polygon(surface, hl_col, hl_left + hl_right[::-1])

    div_w = max(2, int(3.2 * su))
    rail_w = max(3, int(6.0 * su))
    pygame.draw.lines(surface, ring_base, False, div_left, div_w)
    pygame.draw.lines(surface, ring_base, False, div_right, div_w)
    pygame.draw.lines(surface, rail_col, False, deck_left, rail_w)
    pygame.draw.lines(surface, rail_col, False, deck_right, rail_w)
    pygame.draw.lines(surface, ETERNITY_GOLD_DIM, False, sh_left, max(1, int(2.2 * su)))
    pygame.draw.lines(surface, ETERNITY_GOLD_DIM, False, sh_right, max(1, int(2.2 * su)))
    pygame.draw.line(surface, rail_col, deck_left[-1], deck_right[-1], max(2, int(4 * su)))

    bars = 18
    chev_col = STARLIGHT_WHITE if warp_active else (EMERALD_PULSE if boost_active else (STELLAR_VIOLET if overdrive_active else (LASER_CRIMSON if final_stretch else ring_base)))
    for i in range(bars):
        raw_z = ((i / bars) - scroll) % 1.0
        z = Z_NEAR + raw_z * (Z_FAR - Z_NEAR)
        t = ((1.0 / z) - INV_Z_FAR) * INV_Z_RANGE_RECIP
        far_bend = (1.0 - t) ** 1.45 if t < 1.0 else 0.0
        cx_road = cx_base + yaw_px * far_bend + curve_px * far_bend
        uy = hy_eff + dy_span * (t ** 1.36) + lift_px * (0.28 + 0.55 * t)
        hw = hw_far + hw_span * t
        sc = (0.26 + 1.45 * t) * su * cam.fov_zoom
        pan_shift = -cam_xl * (0.30 + 0.70 * t) * 0.66666667 * hw

        cx = cx_road + pan_shift
        lx = cx - hw
        rx = cx + hw
        fade = 1.0 - raw_z

        p_l = assets.rot_pt(lx, uy, cam)
        p_r = assets.rot_pt(rx, uy, cam)
        if final_stretch:
            col = (int(90 + 150 * fade), int(34 + 60 * fade), int(64 + 80 * fade))
        else:
            col = lerp_col((28, 32, 72), rail_base, 0.45 * fade)
        pygame.draw.line(surface, col, p_l, p_r, 2 if fade > 0.45 else 1)

        if i % 3 == 0 and fade > 0.14:
            chev_h = max(4.0, 15.0 * sc * fade)
            chev_w = max(10.0, 36.0 * sc * fade)
            cw = max(1, int(2.5 * sc))
            for ln in (-1.0, 0.0, 1.0):
                lx_c = cx + hw * (ln * 0.66666667)
                pts_chev = [
                    assets.rot_pt(lx_c - chev_w, uy + chev_h * 0.4, cam),
                    assets.rot_pt(lx_c, uy - chev_h * 0.6, cam),
                    assets.rot_pt(lx_c + chev_w, uy + chev_h * 0.4, cam),
                ]
                pygame.draw.lines(surface, chev_col, False, pts_chev, cw)

        if i % 3 == 0 and raw_z > 0.05:
            post_h = 62.0 * sc
            post_w = max(4.0, 11.0 * sc)
            l_col = LASER_CRIMSON if final_stretch else rail_base
            r_col = ring_base
            for side_x, p_col in ((lx - post_w * 0.5 - 12.0 * sc, l_col), (rx + post_w * 0.5 + 12.0 * sc, r_col)):
                p_bot = assets.rot_pt(side_x, uy, cam)
                p_top = assets.rot_pt(side_x, uy - post_h, cam)
                pygame.draw.line(surface, p_col, p_bot, p_top, max(2, int(post_w * 0.72)))
                draw_diamond(surface, STARLIGHT_WHITE, int(p_top[0]), int(p_top[1]), max(3, int(6.5 * sc)))

    if warp_active or boost_active or overdrive_active or final_stretch:
        if warp_active:
            streak_col, count = rail_base, 22
        elif boost_active:
            streak_col, count = EMERALD_PULSE, 14
        elif overdrive_active:
            streak_col, count = STELLAR_VIOLET, 14
        else:
            streak_col, count = LASER_CRIMSON, 10
        r_in_base = (300 if warp_active else 420) * su
        r_out = 1140 * su
        for s_idx in range(count):
            ang = (s_idx / count) * math.tau + scroll * (8.5 if warp_active else 4.4) + cam.roll
            r_in = r_in_base + (s_idx % 4) * 70 * su
            ca, sa = math.cos(ang), math.sin(ang)
            x1 = piv_x + ca * r_in
            y1 = piv_y + sa * r_in * 0.65
            x2 = piv_x + ca * r_out
            y2 = piv_y + sa * r_out * 0.65
            pygame.draw.line(surface, streak_col, (int(x1), int(y1)), (int(x2), int(y2)), max(1, int((3.0 if warp_active else 2.0) * su)))


# =============================================================================
# SPACE-THEMED BALL / VESSEL SKIN ARTWORK
# =============================================================================
def draw_space_skin(surface, skin, center, radius, roll_angle=0.0, scale=1.0, elapsed=0.0):
    cx, cy = int(center[0]), int(center[1])
    r = max(10, int(radius))
    style = skin.get("style", "space_probe")
    p_col = skin["primary"]
    s_col = skin["secondary"]
    a_col = skin["accent"]

    if style == "starfighter":
        flame = int(r * (0.45 + 0.20 * abs(math.sin(elapsed * 24.0))))
        for ex_off in (-int(r * 0.34), int(r * 0.34)):
            fx = cx + ex_off
            fy = cy + int(r * 0.54)
            pygame.draw.polygon(surface, ASTRAL_CYAN, [(fx - int(r * 0.16), fy), (fx + int(r * 0.16), fy), (fx, fy + flame)])
            pygame.draw.polygon(surface, STARLIGHT_WHITE, [(fx - int(r * 0.08), fy), (fx + int(r * 0.08), fy), (fx, fy + int(flame * 0.62))])

        wings = [
            (cx, cy - int(r * 1.08)),
            (cx + int(r * 1.18), cy + int(r * 0.56)),
            (cx + int(r * 0.42), cy + int(r * 0.38)),
            (cx, cy + int(r * 0.62)),
            (cx - int(r * 0.42), cy + int(r * 0.38)),
            (cx - int(r * 1.18), cy + int(r * 0.56)),
        ]
        pygame.draw.polygon(surface, s_col, wings)
        pygame.draw.polygon(surface, a_col, wings, width=max(1, int(2 * scale)))

        fuselage = [
            (cx, cy - int(r * 1.06)),
            (cx + int(r * 0.38), cy + int(r * 0.48)),
            (cx, cy + int(r * 0.60)),
            (cx - int(r * 0.38), cy + int(r * 0.48)),
        ]
        pygame.draw.polygon(surface, p_col, fuselage)
        for side in (-1, 1):
            wx = cx + side * int(r * 1.12)
            pygame.draw.line(surface, ETERNITY_GOLD, (wx, cy + int(r * 0.54)), (wx, cy + int(r * 0.14)), max(2, int(2.6 * scale)))

        canopy = pygame.Rect(cx - int(r * 0.18), cy - int(r * 0.48), int(r * 0.36), int(r * 0.62))
        pygame.draw.ellipse(surface, (18, 42, 74), canopy)
        pygame.draw.ellipse(surface, a_col, canopy.inflate(-3, -3))
        pygame.draw.ellipse(surface, STARLIGHT_WHITE, (cx - int(r * 0.07), cy - int(r * 0.38), max(3, int(r * 0.12)), max(4, int(r * 0.24))))
        return

    if style == "ringed_planet":
        tilt = -0.34 + math.sin(roll_angle * 0.25) * 0.10
        ct, st_t = math.cos(tilt), math.sin(tilt)
        rx_out, ry_out = r * 1.68, r * 0.44
        back_arc, front_arc = [], []
        for k in range(19):
            a = (k / 18.0) * math.pi
            xb, yb = math.cos(a + math.pi) * rx_out, math.sin(a + math.pi) * ry_out
            back_arc.append((cx + xb * ct - yb * st_t, cy + xb * st_t + yb * ct))
            xf, yf = math.cos(a) * rx_out, math.sin(a) * ry_out
            front_arc.append((cx + xf * ct - yf * st_t, cy + xf * st_t + yf * ct))

        pygame.draw.lines(surface, (124, 186, 224), False, back_arc, max(3, int(6.5 * scale)))
        pygame.draw.circle(surface, s_col, (cx, cy), r)
        pygame.draw.circle(surface, p_col, (cx - max(1, int(r * 0.08)), cy - max(1, int(r * 0.08))), max(4, int(r * 0.90)))
        for band_y, b_col, bh in ((-0.36, (255, 226, 162), 0.15), (0.04, (196, 126, 60), 0.18), (0.40, (144, 84, 46), 0.16)):
            by = cy + int(band_y * r)
            bw = int(math.sqrt(max(0.0, 1.0 - band_y * band_y)) * r * 0.92)
            if bw > 4:
                pygame.draw.line(surface, b_col, (cx - bw, by), (cx + bw, by), max(2, int(r * bh)))

        storm_x = cx + int(math.sin(roll_angle * 0.7) * r * 0.45)
        pygame.draw.ellipse(surface, (255, 138, 72), (storm_x - int(r * 0.18), cy + int(r * 0.10), max(4, int(r * 0.36)), max(3, int(r * 0.18))))
        pygame.draw.circle(surface, (255, 246, 214), (int(cx - r * 0.34), int(cy - r * 0.34)), max(3, int(r * 0.18)))
        pygame.draw.lines(surface, ETERNITY_GOLD, False, front_arc, max(3, int(7.5 * scale)))
        pygame.draw.lines(surface, a_col, False, front_arc, max(1, int(2.6 * scale)))
        return

    if style == "black_hole":
        tilt = 0.28
        ct, st_t = math.cos(tilt), math.sin(tilt)
        for disk_r, disk_h, d_col, d_w in (
            (r * 1.65, r * 0.48, STELLAR_VIOLET, max(2, int(5.5 * scale))),
            (r * 1.38, r * 0.38, a_col, max(2, int(4.0 * scale))),
        ):
            pts = []
            for k in range(24):
                ang = (k / 24.0) * math.tau
                ex, ey = math.cos(ang) * disk_r, math.sin(ang) * disk_h
                pts.append((cx + ex * ct - ey * st_t, cy + ex * st_t + ey * ct))
            pygame.draw.polygon(surface, d_col, pts, width=d_w)

        pygame.draw.circle(surface, p_col, (cx, cy), r, width=max(2, int(4.5 * scale)))
        pygame.draw.circle(surface, a_col, (cx, cy), max(4, int(r * 0.90)), width=max(2, int(3.0 * scale)))
        pygame.draw.circle(surface, STARLIGHT_WHITE, (cx, cy), max(3, int(r * 0.82)), width=max(1, int(1.8 * scale)))
        pygame.draw.circle(surface, s_col, (cx, cy), max(4, int(r * 0.78)))

        for k in range(4):
            ang = roll_angle * 1.4 + k * (math.pi * 0.5)
            ex, ey = math.cos(ang) * (r * 1.46), math.sin(ang) * (r * 0.40)
            draw_diamond(surface, STARLIGHT_WHITE, int(cx + ex * ct - ey * st_t), int(cy + ex * st_t + ey * ct), max(2, int(4.5 * scale)))
        return

    pygame.draw.circle(surface, s_col, (cx, cy), r)
    pygame.draw.circle(surface, p_col, (cx - max(1, int(r * 0.06)), cy - max(1, int(r * 0.06))), max(4, int(r * 0.90)))
    band_w = max(3, int(r * 0.74 * abs(math.cos(roll_angle))))
    pygame.draw.ellipse(surface, (42, 58, 92), (cx - band_w, cy - int(r * 0.84), band_w * 2, int(r * 1.68)), width=max(2, int(3.2 * scale)))
    pygame.draw.line(surface, a_col, (cx - int(r * 0.88), cy), (cx + int(r * 0.88), cy), max(2, int(3.2 * scale)))
    pygame.draw.circle(surface, (18, 36, 68), (cx, cy), max(4, int(r * 0.34)))
    pygame.draw.circle(surface, a_col, (cx, cy), max(3, int(r * 0.24)))
    pygame.draw.circle(surface, STARLIGHT_WHITE, (cx, cy), max(2, int(r * 0.11)))
    pygame.draw.circle(surface, STARLIGHT_WHITE, (int(cx - r * 0.34), int(cy - r * 0.36)), max(2, int(r * 0.14)))


def draw_ball(surface, assets, cam, skin, lane_pos, height_lift, roll_angle, has_shield, overdrive_active, boost_active, curve_amount, elapsed):
    ux_g, uy_g, scale = assets.project_raw(lane_pos, PLAYER_Z, 0.0, cam, curve_amount)
    radius = assets.ball_radius
    lift_ratio = max(0.0, min(1.0, height_lift / JUMP_PEAK_HEIGHT))
    shadow_scale = 1.0 - 0.38 * lift_ratio

    srx = radius * 1.18 * shadow_scale
    sry = max(4.0, 9.0 * scale * shadow_scale)
    sh_pts = [
        assets.rot_pt(ux_g + math.cos(a) * srx, uy_g + math.sin(a) * sry, cam)
        for a in (0.0, 0.785, 1.571, 2.356, 3.142, 3.927, 4.712, 5.498)
    ]
    pygame.draw.polygon(surface, (3, 4, 14), sh_pts)

    cx_f, cy_f = assets.rot_pt(ux_g, uy_g - radius * 0.88 - height_lift * scale, cam)
    center = (int(cx_f), int(cy_f))

    glow_sprite = assets.glow_cache[skin["id"]]
    gw, gh = glow_sprite.get_size()
    surface.blit(glow_sprite, (center[0] - gw // 2, center[1] - gh // 2))

    draw_space_skin(surface, skin, center, radius, roll_angle=roll_angle, scale=scale, elapsed=elapsed)

    if has_shield:
        sr = assets.shield_ring_sprite
        surface.blit(sr, (center[0] - sr.get_width() // 2, center[1] - sr.get_height() // 2))
    if overdrive_active:
        or_s = assets.overdrive_ring_sprite
        surface.blit(or_s, (center[0] - or_s.get_width() // 2, center[1] - or_s.get_height() // 2))
    if boost_active:
        br = assets.boost_ring_sprite
        surface.blit(br, (center[0] - br.get_width() // 2, center[1] - br.get_height() // 2))


# =============================================================================
# DYNAMIC REACTIVE ETERNITY JOURNEY HUD & HANGAR DASHBOARD
# =============================================================================
def draw_celestial_bar(surface, rect, ratio, fill_col, border_col=ETERNITY_GOLD_DIM, surge_tick=None):
    ratio = max(0.0, min(1.0, ratio))
    rad = max(3, rect.height // 2)
    pygame.draw.rect(surface, (14, 18, 44), rect, border_radius=rad)
    fill_w = int(rect.width * ratio)
    if fill_w >= 4:
        pygame.draw.rect(surface, fill_col, (rect.x, rect.y, fill_w, rect.height), border_radius=rad)
        if rect.height >= 8:
            pygame.draw.line(
                surface,
                STARLIGHT_WHITE,
                (rect.x + rad, rect.y + 2),
                (max(rect.x + rad, rect.x + fill_w - rad), rect.y + 2),
                1,
            )
    if surge_tick is not None:
        tx = rect.x + int(rect.width * surge_tick)
        pygame.draw.line(surface, LASER_CRIMSON, (tx, rect.y - 2), (tx, rect.bottom + 2), 2)
    pygame.draw.rect(surface, border_col, rect, width=1, border_radius=rad)


def draw_journey_map_strip(surface, assets, current_lv, sector_progress, elapsed):
    panel = assets.journey_bar_panel
    px = assets.w // 2 - panel.get_width() // 2
    py = assets.py(126)
    surface.blit(panel, (px, py))

    lbl = assets.render_text(assets.font_xs, "JOURNEY", ETERNITY_GOLD)
    surface.blit(lbl, (px + assets.px(16), py + panel.get_height() // 2 - lbl.get_height() // 2))

    start_x = px + assets.px(108)
    end_x = px + panel.get_width() - assets.px(28)
    cy = py + panel.get_height() // 2
    n = len(LEVELS)
    step = (end_x - start_x) / max(1, n - 1)

    pygame.draw.line(surface, (42, 50, 88), (int(start_x), cy), (int(end_x), cy), max(2, int(2.6 * assets.su)))

    cur_idx = current_lv - 1
    lit_end_x = start_x + (cur_idx + max(0.0, min(1.0, sector_progress))) * step
    lit_end_x = min(end_x, lit_end_x)
    pygame.draw.line(surface, ASTRAL_CYAN, (int(start_x), cy), (int(lit_end_x), cy), max(2, int(3.2 * assets.su)))

    r_done = max(4, int(5.5 * assets.su))
    pulse = int(2.5 * assets.su * math.sin(elapsed * 8.0))
    r_cur = max(6, int(8.5 * assets.su) + pulse)
    for i in range(n):
        nx = int(start_x + i * step)
        lv_num = i + 1
        if lv_num < current_lv:
            pygame.draw.circle(surface, EMERALD_PULSE, (nx, cy), r_done)
        elif lv_num == current_lv:
            draw_diamond(surface, ETERNITY_GOLD, nx, cy, r_cur)
            draw_diamond(surface, STARLIGHT_WHITE, nx, cy, max(2, r_cur - 3))
        else:
            pygame.draw.circle(surface, (20, 26, 56), (nx, cy), r_done)
            pygame.draw.circle(surface, (90, 108, 158), (nx, cy), r_done, 1)


def draw_eternity_hud(surface, assets, state, level_spec, progress, skin, effective_speed, fps_text, cam_mode_idx, elapsed, sector_progress, sound_bank):
    hud_bounce_y = int(-state["hud_pop"] * 7.0 * assets.sy)
    surface.blit(assets.hud_panel, (assets.px(28), assets.py(18) + hud_bounce_y))

    crest_col = LASER_CRIMSON if state["final_stretch"] else level_spec["rail_col"]
    draw_diamond(surface, crest_col, assets.px(56), assets.py(42) + hud_bounce_y, max(5, int((8 + state["hud_pop"] * 3) * assets.su)))
    lv_title = f"SECTOR {state['level']}/10  •  {level_spec['name'].upper()}"
    surface.blit(assets.render_text(assets.font_hud, lv_title, STARLIGHT_WHITE), (assets.px(74), assets.py(28) + hud_bounce_y))

    combo_col = EMERALD_PULSE if state["combo"] >= 4 else (ETERNITY_GOLD if state["combo"] >= 2 else ASTRAL_CYAN)
    pop_pad = int(state["combo_pop"] * 5.0 * assets.su)
    combo_rect = assets.rect_1080(474, 28, 102, 30).inflate(pop_pad * 2, pop_pad)
    combo_rect.y += hud_bounce_y
    pygame.draw.rect(surface, (18, 22, 54), combo_rect, border_radius=max(4, int(10 * assets.su)))
    pygame.draw.rect(surface, combo_col, combo_rect, width=max(1, int(1.8 * assets.su)), border_radius=max(4, int(10 * assets.su)))
    ct = assets.render_text(assets.font_xs, f"✦ {state['combo']}x CHAIN", combo_col)
    surface.blit(ct, ct.get_rect(center=combo_rect.center))

    bar_col = LASER_CRIMSON if state["final_stretch"] else level_spec["rail_col"]
    bar_rect = assets.rect_1080(54, 68, 280, 15)
    bar_rect.y += hud_bounce_y
    draw_celestial_bar(surface, bar_rect, sector_progress, bar_col, surge_tick=FINAL_STRETCH_RATIO)
    goal_tag = f"{state['score']}/{level_spec['end_score']}  {'GATE AHEAD!' if state['final_stretch'] else 'PTS'}"
    surface.blit(assets.render_text(assets.font_xs, goal_tag, LASER_CRIMSON if state["final_stretch"] else STARLIGHT_WHITE), (assets.px(344), assets.py(66) + hud_bounce_y))

    draw_diamond(surface, ETERNITY_GOLD, assets.px(58), assets.py(100) + hud_bounce_y, max(4, int((6 + state["coin_pop"] * 3) * assets.su)))
    cb_txt = f"{progress['coins']} COINS   |   BEST: {progress['best_score']}   |   SECTORS: {state['sectors_cleared_run']}"
    surface.blit(assets.render_text(assets.font_xs, cb_txt, ETERNITY_GOLD), (assets.px(74), assets.py(91) + hud_bounce_y))

    if state["jump_air_timer"] > 0.0:
        j_ratio = state["jump_air_timer"] / JUMP_DURATION
        j_col = ETERNITY_GOLD
        j_txt = f"THRUSTING  {state['jump_air_timer']:.2f}s"
    elif state["jump_cooldown_timer"] > 0.0:
        j_ratio = 1.0 - (state["jump_cooldown_timer"] / JUMP_COOLDOWN)
        j_col = NEBULA_ROSE_LIGHT
        j_txt = f"RECHARGING  {state['jump_cooldown_timer']:.2f}s"
    else:
        j_ratio = 1.0
        j_col = EMERALD_PULSE
        j_txt = "✦ JUMP READY  [W / ↑ / J]"

    surface.blit(assets.render_text(assets.font_sm, j_txt, j_col), (assets.px(650), assets.py(28) + hud_bounce_y))
    j_bar = assets.rect_1080(650, 58, 340, 13)
    j_bar.y += hud_bounce_y
    draw_celestial_bar(surface, j_bar, j_ratio, j_col)

    eq_x0 = assets.px(1010)
    eq_base_y = assets.py(71) + hud_bounce_y
    audio_energy = sound_bank.visualizer_energy
    for b_idx in range(7):
        wave = 0.25 + 0.75 * abs(math.sin(elapsed * (9.0 + b_idx * 2.3) + b_idx * 0.9))
        level = min(1.0, (0.18 + audio_energy * 0.85) * wave)
        bh = max(4, int(36 * assets.sy * level))
        bx = eq_x0 + b_idx * assets.px(11)
        b_col = EMERALD_PULSE if sound_bank.using_music_stream else (ETERNITY_GOLD if level > 0.72 else (ASTRAL_CYAN if level > 0.42 else STELLAR_VIOLET))
        pygame.draw.rect(surface, b_col, (bx, eq_base_y - bh, max(3, assets.px(7)), bh), border_radius=2)

    pills = []
    if state["sector_ramp_timer"] > 0.0:
        pills.append(("✦ SLOW LAUNCH", EMERALD_PULSE))
    if sound_bank.bgm_muted:
        pills.append(("♪ BGM MUTED [M]", TEXT_MUTED))
    elif sound_bank.using_music_stream:
        pills.append(("♫ BGM FILE", EMERALD_PULSE))
    else:
        pills.append(("♪ AMBIENT BGM", ASTRAL_CYAN))
    if state["warp_timer"] > 0.0:
        pills.append(("✦ HYPERSPACE WARP", ASTRAL_CYAN))
    elif state["final_stretch"]:
        pills.append(("⚠ FINAL STRETCH", LASER_CRIMSON))
    if state["shield"]:
        pills.append(("◆ SHIELD", ASTRAL_CYAN))
    if state["boost_timer"] > 0:
        pills.append((f"◆ WARP {state['boost_timer']:.1f}s", EMERALD_PULSE))
    if state["magnet_timer"] > 0:
        pills.append((f"◆ MAGNET {state['magnet_timer']:.1f}s", ETERNITY_GOLD))
    if state["overdrive_timer"] > 0:
        pills.append((f"◆ FOCUS {state['overdrive_timer']:.1f}s", STELLAR_VIOLET))

    px_cursor = assets.px(650)
    py_pill = assets.py(82) + hud_bounce_y
    pill_h = assets.py(26)
    if pills:
        for label, col in pills:
            ts = assets.render_text(assets.font_xs, label, col)
            pw = ts.get_width() + assets.px(18)
            pr = pygame.Rect(px_cursor, py_pill, pw, pill_h)
            pygame.draw.rect(surface, (16, 20, 48), pr, border_radius=max(4, int(8 * assets.su)))
            pygame.draw.rect(surface, col, pr, width=1, border_radius=max(4, int(8 * assets.su)))
            surface.blit(ts, ts.get_rect(center=pr.center))
            px_cursor += pw + assets.px(8)
    else:
        idle = assets.render_text(assets.font_xs, "ACTIVE RELICS: NONE   •   [B] RELOAD BGM   •   [M] MUTE BGM", TEXT_MUTED)
        surface.blit(idle, (px_cursor, assets.py(86) + hud_bounce_y))

    spd_ratio = (effective_speed - 0.5) / 2.2
    spd_col = LASER_CRIMSON if state["final_stretch"] else level_spec["rail_col"]
    surface.blit(assets.render_text(assets.font_sm, f"VELOCITY  {effective_speed:.2f}x", spd_col), (assets.px(1414), assets.py(28) + hud_bounce_y))
    v_bar = assets.rect_1080(1414, 57, 210, 12)
    v_bar.y += hud_bounce_y
    draw_celestial_bar(surface, v_bar, spd_ratio, spd_col)
    surface.blit(assets.render_text(assets.font_xs, f"CAM: {CAMERA_MODES[cam_mode_idx]}  [C]", ETERNITY_GOLD), (assets.px(1414), assets.py(82) + hud_bounce_y))

    surface.blit(assets.render_text(assets.font_sm, fps_text, EMERALD_PULSE), (assets.px(1646), assets.py(28) + hud_bounce_y))
    surface.blit(assets.render_text(assets.font_xs, assets.res_label, TEXT_MUTED), (assets.px(1646), assets.py(57) + hud_bounce_y))
    surface.blit(assets.render_text(assets.font_xs, f"CRAFT: {skin['name'].upper()}", STARLIGHT_WHITE), (assets.px(1646), assets.py(82) + hud_bounce_y))

    draw_journey_map_strip(surface, assets, state["level"], sector_progress, elapsed)

    if state["transition_timer"] > 0.0:
        ban_rect = assets.rect_1080(470, 170, 980, 52)
        draw_filigree_frame(surface, ban_rect, (12, 26, 60), level_spec["rail_col"], ETERNITY_GOLD, assets.su, border_w=max(2, int(2.6 * assets.su)))
        bt = assets.render_text(assets.font_hud, state["transition_banner"], ETERNITY_GOLD)
        surface.blit(bt, bt.get_rect(center=ban_rect.center))
    elif state["final_banner_timer"] > 0.0:
        if int(elapsed * 8.0) % 2 == 0 or state["final_banner_timer"] < 1.0:
            ban_rect = assets.rect_1080(520, 170, 880, 50)
            draw_filigree_frame(surface, ban_rect, (44, 10, 26), LASER_CRIMSON, ETERNITY_GOLD, assets.su, border_w=max(2, int(2.5 * assets.su)))
            bt = assets.render_text(assets.font_hud, "⚠  FINAL STRETCH — REACH THE WARP GATE!  ⚠", ETERNITY_GOLD)
            surface.blit(bt, bt.get_rect(center=ban_rect.center))

    surface.blit(assets.bottom_bar, (assets.w // 2 - assets.bottom_bar.get_width() // 2, assets.h - assets.bottom_bar.get_height() - assets.py(10)))


def draw_eternity_dashboard(surface, assets, mode, state, level_spec, progress, elapsed, mouse_pos, cam_mode_idx, sound_bank):
    surface.blit(assets.menu_overlay, (0, 0))
    mx, my = mouse_pos

    if mode == "menu":
        hdr_str = "✦  ETERNITY JOURNEY 3D  —  SEAMLESS SPACE ODYSSEY  ✦"
        hdr_col = ETERNITY_GOLD
        sub_str = f"Continuous 10-Sector Voyage  •  Cinematic Cam ({CAMERA_MODES[cam_mode_idx]})  •  Best: {progress['best_score']}  •  Coins: {progress['coins']}"
        if state["level"] == 1:
            btn_label = f"BEGIN JOURNEY  —  SECTOR 1: {level_spec['name'].upper()}"
        else:
            btn_label = f"CONTINUE JOURNEY  —  SECTOR {state['level']}: {level_spec['name'].upper()} (FROM {level_spec['start_score']} PTS)"
        btn_col = ASTRAL_CYAN
    elif state["outcome"] == "cleared":
        hdr_str = "✦  GALACTIC CORE CONQUERED — FULL 10-SECTOR JOURNEY COMPLETE!  ✦"
        hdr_col = EMERALD_PULSE
        sub_str = f"Final Journey Score: {state['score']}   |   Run Coins: +{state['run_coins']}   |   Total Coins: {progress['coins']}"
        btn_label = "REPLAY FULL JOURNEY FROM SECTOR 1"
        btn_col = ETERNITY_GOLD
    else:
        hdr_str = f"OUT! JOURNEY HALTED IN SECTOR {state['level']} — {level_spec['name'].upper()}"
        hdr_col = NEBULA_ROSE_LIGHT
        sub_str = f"Reached: {state['score']}/{level_spec['end_score']} PTS   |   Sectors Cleared This Run: {state['sectors_cleared_run']}   |   Coins: +{state['run_coins']}"
        btn_label = f"RESUME JOURNEY AT SECTOR {state['level']} CHECKPOINT ({level_spec['start_score']} PTS)"
        btn_col = LASER_CRIMSON

    title_bob = int(math.sin(elapsed * 2.6) * 4.0 * assets.sy)
    title_s = assets.render_text(assets.font_h1, hdr_str, hdr_col)
    sub_s = assets.render_text(assets.font_h2, sub_str, STARLIGHT_WHITE)
    surface.blit(title_s, title_s.get_rect(center=(assets.w // 2, assets.py(52) + title_bob)))
    surface.blit(sub_s, sub_s.get_rect(center=(assets.w // 2, assets.py(100))))

    base_action = assets.rect_1080(360, 126, 860, 54)
    act_hover = base_action.collidepoint(mx, my)
    pulse_w = int((6.0 if act_hover else 2.0 * abs(math.sin(elapsed * 3.5))) * assets.sx)
    action_rect = base_action.inflate(pulse_w * 2, int(pulse_w * 0.6))
    draw_filigree_frame(
        surface,
        action_rect,
        (26, 46, 86) if act_hover else (14, 24, 54),
        btn_col,
        ETERNITY_GOLD if act_hover else (60, 82, 130),
        assets.su,
        border_w=max(2, int(2.6 * assets.su)),
    )
    btn_s = assets.render_text(assets.font_hud, f"{btn_label}   [SPACE]", btn_col)
    surface.blit(btn_s, btn_s.get_rect(center=action_rect.center))

    bgm_btn_rect = assets.rect_1080(1240, 126, 320, 54)
    bgm_hover = bgm_btn_rect.collidepoint(mx, my)
    draw_filigree_frame(
        surface,
        bgm_btn_rect,
        (24, 44, 72) if bgm_hover else (14, 24, 48),
        EMERALD_PULSE if not sound_bank.bgm_muted else TEXT_MUTED,
        ETERNITY_GOLD if bgm_hover else (48, 68, 108),
        assets.su,
        border_w=max(2, int(2.4 * assets.su)),
    )
    if sound_bank.bgm_muted:
        bgm_label = "♪ BGM MUTED [M]"
    elif sound_bank.using_music_stream:
        bgm_label = "♫ BGM FILE ACTIVE [M]"
    else:
        bgm_label = "♪ AMBIENT BGM [M]"
    bgm_s = assets.render_text(assets.font_hud, bgm_label, EMERALD_PULSE if not sound_bank.bgm_muted else TEXT_MUTED)
    surface.blit(bgm_s, bgm_s.get_rect(center=bgm_btn_rect.center))

    level_rects = []
    surface.blit(assets.render_text(assets.font_sm, "◆ SEAMLESS JOURNEY ROUTE (Each Sector Continues Directly Where Previous Ended • Click Any Unlocked Checkpoint)", ETERNITY_GOLD), (assets.px(150), assets.py(196)))
    for idx, lspec in enumerate(LEVELS):
        row = idx // 5
        col = idx % 5
        base_lrect = assets.rect_1080(150 + col * 328, 224 + row * 88, 308, 76)
        lv_unlocked = lspec["level"] <= progress["unlocked_level"]
        lv_active = lspec["level"] == state["level"]
        lv_done = lspec["level"] in progress["completed_levels"]
        hovered = lv_unlocked and base_lrect.collidepoint(mx, my)
        lrect = base_lrect.inflate(int(6 * assets.sx), int(4 * assets.sy)) if hovered else base_lrect
        level_rects.append((lrect, lspec["level"]))

        if col < 4:
            ax1 = base_lrect.right + 2
            ax2 = base_lrect.right + assets.px(18)
            ay = base_lrect.centery
            conn_col = EMERALD_PULSE if lv_done else (ETERNITY_GOLD_DIM if lv_unlocked else (44, 48, 72))
            pygame.draw.line(surface, conn_col, (ax1, ay), (ax2, ay), max(2, int(2.4 * assets.su)))

        l_bg = (32, 42, 86) if hovered else ((18, 24, 58) if lv_unlocked else (11, 13, 28))
        l_bd = lspec["rail_col"] if lv_active else (EMERALD_PULSE if lv_done else (ETERNITY_GOLD if hovered else (ETERNITY_GOLD_DIM if lv_unlocked else (46, 50, 74))))
        draw_filigree_frame(surface, lrect, l_bg, l_bd, (40, 54, 96), assets.su, border_w=max(2, int(2.4 * assets.su)) if (lv_active or hovered) else 1)

        if not lv_unlocked:
            tag, tag_c = f"LOCKED  ({lspec['start_score']}–{lspec['end_score']} PTS)", TEXT_MUTED
        elif lv_done:
            tag, tag_c = f"CLEARED ★  ({lspec['start_score']}➔{lspec['end_score']} PTS)", EMERALD_PULSE
        else:
            tag, tag_c = f"{lspec['start_score']} ➔ {lspec['end_score']} PTS  (+{lspec['bonus_coins']}c)", ETERNITY_GOLD

        surface.blit(assets.render_text(assets.font_sm, f"S.{lspec['level']}  {lspec['name']}", STARLIGHT_WHITE if lv_unlocked else TEXT_MUTED), (lrect.x + assets.px(15), lrect.y + assets.py(11)))
        surface.blit(assets.render_text(assets.font_xs, tag, tag_c), (lrect.x + assets.px(15), lrect.y + assets.py(44)))

    skin_rects = []
    surface.blit(assets.render_text(assets.font_sm, "◆ SPACE SKINS & CRAFTS (Click to Equip / Unlock via Best Journey Score)", ETERNITY_GOLD), (assets.px(150), assets.py(412)))
    for idx, s in enumerate(SKINS):
        base_srect = assets.rect_1080(150 + idx * 410, 440, 390, 134)
        unlocked = s["id"] in progress["unlocked_skins"] or progress["best_score"] >= s["unlock_score"]
        selected = s["id"] == progress["selected_skin"]
        hovered = unlocked and base_srect.collidepoint(mx, my)
        srect = base_srect.inflate(int(6 * assets.sx), int(5 * assets.sy)) if hovered else base_srect
        skin_rects.append((srect, s))

        bg_c = (30, 38, 82) if hovered else ((18, 22, 54) if unlocked else (12, 14, 32))
        bd_c = ETERNITY_GOLD if selected else (ASTRAL_CYAN if hovered else (ETERNITY_GOLD_DIM if unlocked else (52, 56, 80)))
        draw_filigree_frame(surface, srect, bg_c, bd_c, (46, 62, 108), assets.su, border_w=max(2, int(2.6 * assets.su)) if (selected or hovered) else 1)

        bob_y = int(math.sin(elapsed * 3.4 + idx * 1.3) * 4.5 * assets.sy)
        preview_center = (srect.x + assets.px(66), srect.y + srect.height // 2 + bob_y)
        pygame.draw.circle(surface, (42, 58, 104), (srect.x + assets.px(66), srect.y + srect.height // 2), int(38 * assets.su), width=1)
        draw_space_skin(surface, s, preview_center, int(28 * assets.su), roll_angle=elapsed * 1.5, scale=0.82 * assets.su, elapsed=elapsed)
        surface.blit(assets.render_text(assets.font_hud, s["name"], STARLIGHT_WHITE), (srect.x + assets.px(122), srect.y + assets.py(28)))

        if selected:
            sub, sub_c = "✦ EQUIPPED", EMERALD_PULSE
        elif unlocked:
            sub, sub_c = "Click to Equip", ASTRAL_CYAN
        else:
            sub, sub_c = f"Reach {s['unlock_score']} Best Score", TEXT_MUTED
        surface.blit(assets.render_text(assets.font_sm, sub, sub_c), (srect.x + assets.px(122), srect.y + assets.py(76)))

    upgrade_rects = []
    surface.blit(assets.render_text(assets.font_sm, "◆ STARSHIP UPGRADES (Spend Astral Coins • Max Lv.5)", ETERNITY_GOLD), (assets.px(150), assets.py(596)))
    upgrade_specs = [
        ("shield", "Aegis Shield", "Start every journey protected against 1 laser hit (Lv.2+)"),
        ("magnet", "Stellar Magnet", "Wider cosmic coin pull & extended duration"),
        ("overdrive", "Chrono Focus", "Longer slow-motion precision control"),
    ]
    for idx, (ukey, uname, udesc) in enumerate(upgrade_specs):
        base_urect = assets.rect_1080(150 + idx * 548, 624, 526, 166)
        lv = progress["upgrades"][ukey]
        cost = lv * 10
        can_buy = lv < 5 and progress["coins"] >= cost
        hovered = can_buy and base_urect.collidepoint(mx, my)
        urect = base_urect.inflate(int(6 * assets.sx), int(5 * assets.sy)) if hovered else base_urect
        upgrade_rects.append((urect, ukey, cost))

        ubg = (30, 38, 78) if hovered else (16, 20, 48)
        ubd = ETERNITY_GOLD if can_buy else (64, 76, 114)
        draw_filigree_frame(surface, urect, ubg, ubd, (44, 58, 98), assets.su, border_w=max(2, int(2.6 * assets.su)) if (can_buy or hovered) else 1)

        surface.blit(assets.render_text(assets.font_hud, f"{uname}  (Lv.{lv}/5)", STARLIGHT_WHITE), (urect.x + assets.px(24), urect.y + assets.py(16)))
        surface.blit(assets.render_text(assets.font_xs, udesc, TEXT_MUTED), (urect.x + assets.px(24), urect.y + assets.py(52)))

        for pip in range(5):
            pr = pygame.Rect(urect.x + assets.px(24 + pip * 90), urect.y + assets.py(86), assets.px(80), assets.py(13))
            pcol = ETERNITY_GOLD if pip < lv else (32, 38, 72)
            pygame.draw.rect(surface, pcol, pr, border_radius=max(3, int(6 * assets.su)))

        cost_txt = "✦ MAX LEVEL" if lv >= 5 else f"UPGRADE — {cost} COINS"
        cost_col = EMERALD_PULSE if lv >= 5 else (ETERNITY_GOLD if can_buy else NEBULA_ROSE_LIGHT)
        surface.blit(assets.render_text(assets.font_hud, cost_txt, cost_col), (urect.x + assets.px(24), urect.y + assets.py(118)))

    bgm_src_txt = os.path.basename(sound_bank.imported_bgm_path) if sound_bank.imported_bgm_path else "Built-In Ambient (drop bgm.ogg/mp3/wav to import)"
    foot = assets.render_text(
        assets.font_sm,
        f"Display: {assets.res_label}  •  BGM: {bgm_src_txt}  •  [B] Reload BGM  •  [M] Mute  •  [C] Camera  •  [F9] Res  •  [F11] Full  •  [ESC] Quit",
        TEXT_MUTED,
    )
    surface.blit(foot, foot.get_rect(center=(assets.w // 2, assets.py(838))))

    return action_rect, bgm_btn_rect, level_rects, skin_rects, upgrade_rects


# =============================================================================
# UPGRADED LASER WAVE SPAWNER
# =============================================================================
def spawn_laser_wave(obstacles, speed_val, level_num, final_stretch):
    lanes = [-1, 0, 1]
    if final_stretch:
        wave_type = random.choices(
            ["double_laser", "laser_gauntlet", "dual_sweep", "wall_trap"],
            weights=[0.30, 0.30, 0.20, 0.20],
        )[0]
    else:
        wave_type = random.choices(
            ["single", "double_laser", "laser_combo", "sweep_lane"],
            weights=[0.28, 0.30, 0.22, 0.20],
        )[0]

    if wave_type == "single":
        ln = random.choice(lanes)
        kind = random.choice(["laser_beam", "laser_spike", "laser_wall"])
        obstacles.append(Obstacle(lane=ln, z=Z_FAR, kind=kind, phase=random.uniform(0, math.tau)))

    elif wave_type == "double_laser":
        chosen = random.sample(lanes, k=2)
        for idx, ln in enumerate(chosen):
            kind = random.choice(["laser_beam", "laser_spike", "laser_wall"])
            obstacles.append(Obstacle(lane=ln, z=Z_FAR + idx * 0.03, kind=kind, phase=random.uniform(0, math.tau)))

    elif wave_type == "laser_combo":
        seq = random.sample(lanes, k=3)
        obstacles.append(Obstacle(lane=seq[0], z=Z_FAR, kind="laser_beam", phase=random.uniform(0, math.tau)))
        obstacles.append(Obstacle(lane=seq[1], z=Z_FAR + 0.24, kind="laser_spike", phase=random.uniform(0, math.tau)))
        if speed_val > 1.05 or level_num >= 3:
            obstacles.append(Obstacle(lane=seq[2], z=Z_FAR + 0.48, kind="laser_wall", phase=random.uniform(0, math.tau)))

    elif wave_type == "sweep_lane":
        ln = random.choice([-1, 1])
        obstacles.append(Obstacle(lane=ln, z=Z_FAR, kind="laser_sweep", phase=random.uniform(0, math.tau)))

    elif wave_type == "dual_sweep":
        p0 = random.uniform(0, math.tau)
        obstacles.append(Obstacle(lane=-1, z=Z_FAR, kind="laser_sweep", phase=p0, sweep_amp=0.88))
        obstacles.append(Obstacle(lane=1, z=Z_FAR + 0.30, kind="laser_sweep", phase=p0 + math.pi, sweep_amp=0.88))

    elif wave_type == "wall_trap":
        open_ln = random.choice(lanes)
        for ln in lanes:
            if ln == open_ln:
                obstacles.append(Obstacle(lane=ln, z=Z_FAR + 0.02, kind=random.choice(["laser_beam", "laser_spike"]), phase=random.uniform(0, math.tau)))
            else:
                obstacles.append(Obstacle(lane=ln, z=Z_FAR, kind="laser_wall", phase=random.uniform(0, math.tau)))

    else:
        seq = random.sample(lanes, k=3)
        obstacles.append(Obstacle(lane=seq[0], z=Z_FAR, kind="laser_wall", phase=random.uniform(0, math.tau)))
        obstacles.append(Obstacle(lane=seq[1], z=Z_FAR, kind="laser_beam", phase=random.uniform(0, math.tau)))
        obstacles.append(Obstacle(lane=seq[2], z=Z_FAR + 0.22, kind="laser_spike", phase=random.uniform(0, math.tau)))
        obstacles.append(Obstacle(lane=seq[1], z=Z_FAR + 0.44, kind="laser_wall", phase=random.uniform(0, math.tau)))


# =============================================================================
# MAIN GAME LOOP
# =============================================================================
async def run_game():
    pygame.init()
    if not IS_WEB:
        pygame.event.set_allowed([pygame.QUIT, pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN, pygame.VIDEORESIZE])
    native_size = get_native_resolution()
    fullscreen = not IS_WEB
    ultra_native = not IS_WEB

    screen, fullscreen = create_display(fullscreen=fullscreen, ultra_native=ultra_native, native_size=native_size)
    pygame.display.set_caption(f"Eternity Journey 3D — Seamless Space Odyssey ({TARGET_FPS} FPS)")
    assets = RenderAssets(*screen.get_size(), ultra_native=ultra_native)
    cam = CameraRig(assets.w, assets.horizon_y, assets.floor_y)
    cam_mode_idx = 0

    clock = pygame.time.Clock()
    sound_bank = SoundBank()
    progress = load_progress()
    bg_rng = random.Random(5512)

    def get_level_spec(lv_num):
        idx = max(0, min(len(LEVELS) - 1, lv_num - 1))
        return LEVELS[idx]

    def get_current_skin():
        for s in SKINS:
            if s["id"] == progress["selected_skin"]:
                return s
        return SKINS[0]

    def sync_skin_unlocks(score_val):
        changed = False
        for s in SKINS:
            if score_val >= s["unlock_score"] and s["id"] not in progress["unlocked_skins"]:
                progress["unlocked_skins"].append(s["id"])
                changed = True
        if changed:
            save_progress(progress)

    def start_journey_at(lv_num):
        spec = get_level_spec(lv_num)
        shield_lv = progress["upgrades"]["shield"]
        return {
            "level": spec["level"],
            "target_lane": 0,
            "visual_lane": 0.0,
            "base_speed": spec["base_speed"],
            "sector_ramp_timer": SECTOR_START_RAMP_SEC,
            "score": spec["start_score"],
            "combo": 1,
            "streak": 0,
            "run_coins": 0,
            "sectors_cleared_run": 0,
            "obstacles": [],
            "pickups": [],
            "particles": [],
            "popups": [],
            "spawn_timer": 0.65,
            "pickup_timer": 1.25,
            "trail_timer": 0.0,
            "scroll": 0.0,
            "roll": 0.0,
            "curve": 0.0,
            "target_curve": 0.0,
            "curve_timer": 2.6,
            "jump_air_timer": 0.0,
            "jump_cooldown_timer": 0.0,
            "height_lift": 0.0,
            "shield": shield_lv >= 2,
            "magnet_timer": 0.0,
            "overdrive_timer": 0.0,
            "boost_timer": 0.0,
            "shake_timer": 0.0,
            "shake_mag": 0.0,
            "hud_pop": 0.0,
            "coin_pop": 0.0,
            "combo_pop": 0.0,
            "final_stretch": False,
            "final_banner_timer": 0.0,
            "warp_timer": 0.0,
            "transition_timer": 0.0,
            "transition_banner": "",
            "portal_z": Z_FAR + 0.5,
            "paused": False,
            "outcome": None,
        }

    current_level_num = progress["unlocked_level"]
    state = start_journey_at(current_level_num)
    mode = "menu"
    elapsed = 0.0

    init_spec = get_level_spec(current_level_num)
    cur_theme = [
        list(init_spec["rail_col"]),
        list(init_spec["aurora_col"]),
        list(init_spec["glow_col"]),
        list(init_spec["ring_col"]),
    ]

    shooting_stars = []
    star_timer = 1.5

    fps_timer = 0.0
    fps_text = f"FPS: {TARGET_FPS}"

    action_rect = None
    bgm_btn_rect = None
    level_rects = []
    skin_rects = []
    upgrade_rects = []

    def spawn_popup(lane, world_y, text, color):
        if len(state["popups"]) < 14:
            px, py, _ = assets.project(lane, PLAYER_Z, world_y, cam, state["curve"])
            state["popups"].append(FloatingPopup(px, py, text, color, assets.su))

    def reload_bgm_action():
        loaded = sound_bank.load_and_play_bgm()
        sound_bank.play("soft", energy=0.55)
        if mode == "playing":
            msg = "BGM RELOADED" if loaded else "AMBIENT BGM"
            spawn_popup(state["visual_lane"], 115.0, msg, EMERALD_PULSE if loaded else ASTRAL_CYAN)

    def advance_journey_if_ready():
        nonlocal current_level_num
        while state["outcome"] is None:
            spec = get_level_spec(state["level"])
            if state["score"] < spec["end_score"]:
                break

            cleared_lv = state["level"]
            if cleared_lv not in progress["completed_levels"]:
                progress["completed_levels"].append(cleared_lv)
                progress["completed_levels"].sort()
            bonus = spec["bonus_coins"]
            state["run_coins"] += bonus
            progress["coins"] += bonus
            state["sectors_cleared_run"] += 1
            state["hud_pop"] = 1.0
            state["coin_pop"] = 1.0

            if cleared_lv < len(LEVELS):
                next_lv = cleared_lv + 1
                next_spec = get_level_spec(next_lv)
                if progress["unlocked_level"] < next_lv:
                    progress["unlocked_level"] = next_lv
                save_progress(progress)

                current_level_num = next_lv
                state["level"] = next_lv
                state["base_speed"] = next_spec["base_speed"]
                state["sector_ramp_timer"] = SECTOR_START_RAMP_SEC
                state["final_stretch"] = False
                state["final_banner_timer"] = 0.0
                state["warp_timer"] = 1.95
                state["transition_timer"] = 3.2
                state["transition_banner"] = f"✦ SECTOR {cleared_lv} CLEARED (+{bonus}c)  ➔  SECTOR {next_lv}: {next_spec['name'].upper()} ✦"
                state["portal_z"] = Z_FAR + 0.5
                state["shake_timer"] = 0.16
                state["shake_mag"] = 6.0 * assets.su

                spawn_popup(state["visual_lane"], 130.0, f"SECTOR {next_lv}!", next_spec["rail_col"])

                for ob in state["obstacles"]:
                    if Z_NEAR <= ob.z <= Z_FAR:
                        ox, oy, _ = assets.project(ob.lane, ob.z, 40.0, cam, state["curve"])
                        for _ in range(7):
                            state["particles"].append(
                                Particle(
                                    ox,
                                    oy,
                                    random.uniform(-260, 260) * assets.su,
                                    random.uniform(-260, 120) * assets.su,
                                    next_spec["rail_col"],
                                    random.uniform(3.5, 7.5) * assets.su,
                                    random.uniform(0.3, 0.65),
                                    gravity=180.0,
                                )
                            )
                state["obstacles"].clear()
                state["spawn_timer"] = 1.45
                sound_bank.play("warp", energy=0.95)
            else:
                state["outcome"] = "cleared"
                save_progress(progress)
                sound_bank.play("win", energy=1.0)
                break

    def check_final_stretch(spec):
        seg_ratio = (state["score"] - spec["start_score"]) / max(1, spec["span_score"])
        if not state["final_stretch"] and seg_ratio >= FINAL_STRETCH_RATIO:
            state["final_stretch"] = True
            state["final_banner_timer"] = 2.6
            state["shake_timer"] = 0.14
            state["shake_mag"] = 4.5 * assets.su
            sound_bank.play("alert", energy=0.80)

    def launch_action():
        nonlocal current_level_num, state, mode
        if mode == "menu":
            state = start_journey_at(current_level_num)
            mode = "playing"
        elif state["outcome"] == "cleared":
            current_level_num = 1
            state = start_journey_at(1)
            mode = "playing"
        else:
            current_level_num = state["level"]
            state = start_journey_at(current_level_num)
            mode = "playing"
        sound_bank.play("soft", energy=0.55)

    while True:
        raw_dt = clock.tick_busy_loop(TARGET_FPS) / 1000.0
        dt = max(1e-6, min(raw_dt, 0.05))
        elapsed += dt

        level_spec = get_level_spec(state["level"])
        skin = get_current_skin()
        is_ended = state["outcome"] is not None
        dashboard_open = (mode == "menu") or is_ended
        active_play = (mode == "playing") and (not is_ended)
        sound_bank.update(dt, active_gameplay=active_play, paused=state["paused"])

        fps_timer += dt
        if fps_timer >= 0.18:
            fps_timer = 0.0
            fps_text = f"FPS: {clock.get_fps():.0f}  (CAP {TARGET_FPS})"

        color_alpha = 1.0 - math.exp(-2.8 * dt)
        targets = (level_spec["rail_col"], level_spec["aurora_col"], level_spec["glow_col"], level_spec["ring_col"])
        for idx in range(4):
            for ch in range(3):
                cur_theme[idx][ch] += (targets[idx][ch] - cur_theme[idx][ch]) * color_alpha
        theme_cols = tuple((int(c[0]), int(c[1]), int(c[2])) for c in cur_theme)

        # --- EVENTS ---
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                save_progress(progress)
                pygame.quit()
                sys.exit(0)

            if event.type == pygame.VIDEORESIZE and not fullscreen:
                screen = _set_mode_safe((max(800, event.w), max(450, event.h)), pygame.RESIZABLE | pygame.DOUBLEBUF)
                assets = RenderAssets(*screen.get_size(), ultra_native=ultra_native)

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE and not IS_WEB:
                    save_progress(progress)
                    pygame.quit()
                    sys.exit(0)

                elif event.key == pygame.K_F11 and not IS_WEB:
                    fullscreen = not fullscreen
                    screen, fullscreen = create_display(fullscreen=fullscreen, ultra_native=ultra_native, native_size=native_size)
                    assets = RenderAssets(*screen.get_size(), ultra_native=ultra_native)

                elif event.key == pygame.K_F9 and not IS_WEB:
                    ultra_native = not ultra_native
                    if fullscreen:
                        screen, fullscreen = create_display(fullscreen=True, ultra_native=ultra_native, native_size=native_size)
                        assets = RenderAssets(*screen.get_size(), ultra_native=ultra_native)

                elif event.key == pygame.K_c:
                    cam_mode_idx = (cam_mode_idx + 1) % len(CAMERA_MODES)
                    sound_bank.play("soft", energy=0.45)

                elif event.key == pygame.K_b:
                    reload_bgm_action()

                elif event.key == pygame.K_m:
                    sound_bank.toggle_mute()
                    if mode == "playing":
                        msg = "BGM MUTED" if sound_bank.bgm_muted else "BGM ON"
                        spawn_popup(state["visual_lane"], 115.0, msg, TEXT_MUTED if sound_bank.bgm_muted else EMERALD_PULSE)

                elif event.key == pygame.K_p and mode == "playing" and not is_ended:
                    state["paused"] = not state["paused"]

                elif dashboard_open:
                    if event.key in (pygame.K_r, pygame.K_SPACE, pygame.K_RETURN):
                        launch_action()

                elif mode == "playing" and not is_ended and not state["paused"]:
                    prev = state["target_lane"]
                    if event.key in (pygame.K_a, pygame.K_LEFT):
                        state["target_lane"] = max(-1, state["target_lane"] - 1)
                    elif event.key in (pygame.K_d, pygame.K_RIGHT):
                        state["target_lane"] = min(1, state["target_lane"] + 1)
                    elif event.key in (pygame.K_w, pygame.K_UP, pygame.K_j):
                        if state["jump_air_timer"] <= 0.0 and state["jump_cooldown_timer"] <= 0.0:
                            state["jump_air_timer"] = JUMP_DURATION
                            state["jump_cooldown_timer"] = JUMP_COOLDOWN
                            sound_bank.play("jump", energy=0.72)
                            sound_bank.play("soft", energy=0.48)
                    if state["target_lane"] != prev:
                        delta = state["target_lane"] - prev
                        cam.add_dodge_impulse(delta, cam_mode_idx)

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and dashboard_open:
                mx, my = event.pos
                if action_rect is not None and action_rect.collidepoint(mx, my):
                    launch_action()
                    continue

                if bgm_btn_rect is not None and bgm_btn_rect.collidepoint(mx, my):
                    sound_bank.toggle_mute()
                    continue

                clicked_lv = False
                for rect, lv_num in level_rects:
                    if rect.collidepoint(mx, my) and lv_num <= progress["unlocked_level"]:
                        current_level_num = lv_num
                        state = start_journey_at(lv_num)
                        mode = "playing"
                        sound_bank.play("soft", energy=0.55)
                        clicked_lv = True
                        break
                if clicked_lv:
                    continue

                for rect, s in skin_rects:
                    if rect.collidepoint(mx, my):
                        if s["id"] in progress["unlocked_skins"] or progress["best_score"] >= s["unlock_score"]:
                            if s["id"] not in progress["unlocked_skins"]:
                                progress["unlocked_skins"].append(s["id"])
                            progress["selected_skin"] = s["id"]
                            save_progress(progress)
                            sound_bank.play_coin(elapsed)
                            break

                for rect, upg_key, cost in upgrade_rects:
                    if rect.collidepoint(mx, my):
                        cur_lv = progress["upgrades"][upg_key]
                        if cur_lv < 5 and progress["coins"] >= cost:
                            progress["coins"] -= cost
                            progress["upgrades"][upg_key] = cur_lv + 1
                            save_progress(progress)
                            sound_bank.play("power", energy=0.88)
                            break

        warp_active = state["warp_timer"] > 0.0
        warp_bg_mult = 2.1 if warp_active else 1.0

        decay = math.exp(-10.0 * dt)
        state["hud_pop"] *= decay
        state["coin_pop"] *= decay
        state["combo_pop"] *= decay

        if not state["paused"]:
            for ast in assets.asteroids:
                ast.update(dt, assets.w, assets.h, warp_mult=warp_bg_mult)
            for ship in assets.bg_ships:
                ship.update(dt, assets.w, assets.h, bg_rng, warp_mult=warp_bg_mult)

        star_timer -= dt
        if star_timer <= 0.0:
            shooting_stars.append(ShootingStar(assets.w, assets.horizon_y))
            star_timer = random.uniform(2.0, 4.6)
        for st in shooting_stars:
            st.update(dt)
        if shooting_stars:
            shooting_stars = [st for st in shooting_stars if st.life > 0]

        overdrive_active = state["overdrive_timer"] > 0.0
        boost_active = state["boost_timer"] > 0.0
        sector_progress = max(0.0, min(1.0, (state["score"] - level_spec["start_score"]) / max(1, level_spec["span_score"])))

        start_ramp_mult = 1.0
        if state["sector_ramp_timer"] > 0.0:
            ramp_prog = 1.0 - (state["sector_ramp_timer"] / SECTOR_START_RAMP_SEC)
            smooth_prog = ramp_prog * ramp_prog * (3.0 - 2.0 * ramp_prog)
            start_ramp_mult = lerp(0.58, 1.0, smooth_prog)

        surge_mult = 1.0
        if state["final_stretch"]:
            tail_t = max(0.0, (sector_progress - FINAL_STRETCH_RATIO) / (1.0 - FINAL_STRETCH_RATIO))
            surge_mult = 1.14 + 0.10 * tail_t

        warp_speed_mult = 1.28 if warp_active else 1.0
        speed_mult = (0.72 if overdrive_active else (1.24 if boost_active else 1.0)) * start_ramp_mult * surge_mult * warp_speed_mult
        effective_speed = state["base_speed"] * speed_mult
        magnet_lv = progress["upgrades"]["magnet"]
        overdrive_lv = progress["upgrades"]["overdrive"]
        magnet_radius = (0.38 + magnet_lv * 0.15) if state["magnet_timer"] > 0 else 0.0

        if mode == "menu":
            state["scroll"] = (state["scroll"] + 0.42 * dt) % 1.0
            state["roll"] += 3.2 * dt
            state["curve"] = math.sin(elapsed * 0.35) * 0.32

        elif not is_ended and not state["paused"]:
            if state["sector_ramp_timer"] > 0.0:
                state["sector_ramp_timer"] = max(0.0, state["sector_ramp_timer"] - dt)
            if state["final_banner_timer"] > 0.0:
                state["final_banner_timer"] = max(0.0, state["final_banner_timer"] - dt)
            if state["warp_timer"] > 0.0:
                state["warp_timer"] = max(0.0, state["warp_timer"] - dt)
            if state["transition_timer"] > 0.0:
                state["transition_timer"] = max(0.0, state["transition_timer"] - dt)

            state["base_speed"] = min(level_spec["max_speed"], state["base_speed"] + 0.016 * dt)
            state["scroll"] = (state["scroll"] + effective_speed * dt) % 1.0
            state["roll"] += effective_speed * 7.5 * dt

            snap_alpha = 1.0 - math.exp(-34.0 * dt)
            state["visual_lane"] += (state["target_lane"] - state["visual_lane"]) * snap_alpha
            if abs(state["target_lane"] - state["visual_lane"]) < 0.0015:
                state["visual_lane"] = float(state["target_lane"])

            if state["jump_cooldown_timer"] > 0.0:
                state["jump_cooldown_timer"] = max(0.0, state["jump_cooldown_timer"] - dt)
            if state["jump_air_timer"] > 0.0:
                state["jump_air_timer"] = max(0.0, state["jump_air_timer"] - dt)
                if state["jump_air_timer"] <= 0.0:
                    state["height_lift"] = 0.0
                    sound_bank.play("land", energy=0.45)
                else:
                    arc_p = 1.0 - (state["jump_air_timer"] / JUMP_DURATION)
                    state["height_lift"] = JUMP_PEAK_HEIGHT * math.sin(math.pi * arc_p)
            else:
                state["height_lift"] = 0.0

            if state["final_stretch"]:
                gate_t = max(0.0, min(1.0, (sector_progress - FINAL_STRETCH_RATIO) / (1.0 - FINAL_STRETCH_RATIO)))
                target_pz = lerp(Z_FAR, PLAYER_Z + 0.03, gate_t)
                if state["portal_z"] > Z_FAR:
                    state["portal_z"] = Z_FAR
                state["portal_z"] += (target_pz - state["portal_z"]) * (1.0 - math.exp(-5.0 * dt))
            else:
                state["portal_z"] = Z_FAR + 0.5

            state["curve_timer"] -= dt
            if state["curve_timer"] <= 0:
                if state["final_stretch"]:
                    state["target_curve"] = random.choice([-0.72, -0.48, 0.48, 0.72])
                    state["curve_timer"] = random.uniform(1.8, 2.8)
                else:
                    state["target_curve"] = random.choice([-0.58, -0.35, 0.0, 0.35, 0.58])
                    state["curve_timer"] = random.uniform(2.4, 4.0)
            state["curve"] += (state["target_curve"] - state["curve"]) * min(1.0, 1.8 * dt)

            if state["magnet_timer"] > 0:
                state["magnet_timer"] = max(0.0, state["magnet_timer"] - dt)
            if state["overdrive_timer"] > 0:
                state["overdrive_timer"] = max(0.0, state["overdrive_timer"] - dt)
            if state["boost_timer"] > 0:
                state["boost_timer"] = max(0.0, state["boost_timer"] - dt)

            state["trail_timer"] -= dt
            if state["trail_timer"] <= 0.0 and len(state["particles"]) < 80:
                state["trail_timer"] = 0.018 if warp_active else (0.022 if (boost_active or state["final_stretch"]) else 0.040)
                bx, by, _ = assets.project(state["visual_lane"], PLAYER_Z, state["height_lift"], cam, state["curve"])
                trail_col = STARLIGHT_WHITE if warp_active else (EMERALD_PULSE if boost_active else (STELLAR_VIOLET if overdrive_active else (LASER_CRIMSON if state["final_stretch"] else theme_cols[0])))
                state["particles"].append(
                    Particle(
                        bx + random.uniform(-12, 12) * assets.su,
                        by - 8 * assets.su,
                        random.uniform(-28, 28) * assets.su,
                        random.uniform(115, 230) * assets.su,
                        trail_col,
                        random.uniform(3.2, 6.0) * assets.su,
                        random.uniform(0.18, 0.32),
                        gravity=0.0,
                    )
                )

            if not warp_active:
                state["spawn_timer"] -= dt * speed_mult
                if state["spawn_timer"] <= 0:
                    spawn_laser_wave(state["obstacles"], state["base_speed"], state["level"], state["final_stretch"])
                    base_iv = max(0.36, level_spec["spawn_base"] - (state["base_speed"] - level_spec["base_speed"]) * 0.22)
                    if state["final_stretch"]:
                        base_iv = max(0.32, base_iv * 0.82)
                    state["spawn_timer"] = base_iv * random.uniform(0.90, 1.12)

            state["pickup_timer"] -= dt * speed_mult
            if state["pickup_timer"] <= 0:
                p_lane = random.choice([-1, 0, 1])
                p_kind = random.choices(["coin", "shield", "magnet", "overdrive", "boost"], weights=[0.58, 0.11, 0.10, 0.10, 0.11])[0]
                state["pickups"].append(Pickup(lane=p_lane, z=Z_FAR, kind=p_kind))
                state["pickup_timer"] = random.uniform(1.05, 1.85)

            for pk in state["pickups"]:
                pk.update(effective_speed, dt, magnet_radius, state["visual_lane"], PLAYER_Z)
                if not pk.collected and 0.08 <= pk.z <= 0.21 and abs(state["visual_lane"] - pk.lane) < 0.46:
                    pk.collected = True
                    prev_combo = state["combo"]
                    state["streak"] += 1
                    state["combo"] = min(5, 1 + state["streak"] // 4)
                    if state["combo"] > prev_combo:
                        state["combo_pop"] = 1.0
                    if pk.kind == "coin":
                        state["run_coins"] += 1
                        progress["coins"] += 1
                        pts = 1 * state["combo"]
                        state["score"] += pts
                        state["coin_pop"] = 1.0
                        state["hud_pop"] = 0.55
                        sound_bank.play_coin(elapsed)
                        spawn_popup(pk.lane, 75.0, f"+{pts} ✦", ETERNITY_GOLD)
                    elif pk.kind == "boost":
                        state["boost_timer"] = 3.5
                        pts = 2 * state["combo"]
                        state["score"] += pts
                        state["hud_pop"] = 0.9
                        sound_bank.play("power", energy=0.88)
                        spawn_popup(pk.lane, 85.0, "WARP BOOST!", EMERALD_PULSE)
                    elif pk.kind == "shield":
                        state["shield"] = True
                        state["hud_pop"] = 0.9
                        sound_bank.play("power", energy=0.88)
                        spawn_popup(pk.lane, 85.0, "AEGIS SHIELD!", ASTRAL_CYAN)
                    elif pk.kind == "magnet":
                        state["magnet_timer"] = 5.5 + magnet_lv * 1.2
                        state["hud_pop"] = 0.9
                        sound_bank.play("power", energy=0.88)
                        spawn_popup(pk.lane, 85.0, "COIN MAGNET!", ETERNITY_GOLD)
                    elif pk.kind == "overdrive":
                        state["overdrive_timer"] = 4.0 + overdrive_lv * 0.9
                        state["hud_pop"] = 0.9
                        sound_bank.play("power", energy=0.88)
                        spawn_popup(pk.lane, 85.0, "CHRONO FOCUS!", STELLAR_VIOLET)

                    if state["score"] > progress["best_score"]:
                        progress["best_score"] = state["score"]
                    sync_skin_unlocks(state["score"])
                    advance_journey_if_ready()
                    level_spec = get_level_spec(state["level"])
                    if state["outcome"] is None:
                        check_final_stretch(level_spec)
                    else:
                        break

            state["pickups"] = [p for p in state["pickups"] if not p.collected and p.z > 0.02]

            if state["outcome"] is None:
                for obs in list(state["obstacles"]):
                    obs.update(effective_speed, dt, elapsed)
                    if not obs.passed and obs.z < PLAYER_Z:
                        obs.passed = True
                        prev_combo = state["combo"]
                        state["streak"] += 1
                        state["combo"] = min(5, 1 + state["streak"] // 4)
                        if state["combo"] > prev_combo:
                            state["combo_pop"] = 1.0
                        pts = 1 * state["combo"]
                        state["score"] += pts
                        state["hud_pop"] = 0.45
                        if state["score"] > progress["best_score"]:
                            progress["best_score"] = state["score"]
                        sync_skin_unlocks(state["score"])
                        sound_bank.play("score", energy=0.35)
                        spawn_popup(state["visual_lane"], 68.0, f"+{pts}", STARLIGHT_WHITE)
                        prev_lv = state["level"]
                        advance_journey_if_ready()
                        level_spec = get_level_spec(state["level"])
                        if state["outcome"] is not None or state["level"] != prev_lv:
                            break
                        check_final_stretch(level_spec)

                    if 0.08 <= obs.z <= 0.20 and abs(state["visual_lane"] - obs.lane) < 0.43:
                        if state["height_lift"] > obs.obstacle_height_world():
                            continue
                        if state["shield"]:
                            state["shield"] = False
                            obs.z = -1.0
                            state["shake_timer"] = 0.14
                            state["shake_mag"] = 7.0 * assets.su
                            sound_bank.play("shield_break", energy=0.92)
                            spawn_popup(state["visual_lane"], 105.0, "SHIELD SAVED!", ASTRAL_CYAN)
                            cx, cy, _ = assets.project(state["visual_lane"], PLAYER_Z, 24.0, cam, state["curve"])
                            for _ in range(24):
                                state["particles"].append(
                                    Particle(
                                        cx,
                                        cy,
                                        random.uniform(-340, 340) * assets.su,
                                        random.uniform(-380, 30) * assets.su,
                                        ASTRAL_CYAN,
                                        random.uniform(4, 8) * assets.su,
                                        random.uniform(0.3, 0.6),
                                    )
                                )
                        else:
                            state["outcome"] = "failed"
                            state["combo"] = 1
                            state["streak"] = 0
                            state["shake_timer"] = 0.28
                            state["shake_mag"] = 14.0 * assets.su
                            save_progress(progress)
                            pan_val = max(-1.0, min(1.0, obs.lane * 0.55))
                            sound_bank.play("out", energy=1.0, pan=pan_val)
                            spawn_popup(state["visual_lane"], 105.0, "OUT!", LASER_CRIMSON)
                            cx, cy, _ = assets.project(state["visual_lane"], PLAYER_Z, 28.0, cam, state["curve"])
                            for _ in range(44):
                                col = random.choice([ETERNITY_GOLD, ASTRAL_CYAN, LASER_CRIMSON, STELLAR_VIOLET])
                                state["particles"].append(
                                    Particle(
                                        cx,
                                        cy,
                                        random.uniform(-460, 460) * assets.su,
                                        random.uniform(-480, 40) * assets.su,
                                        col,
                                        random.uniform(4, 9) * assets.su,
                                        random.uniform(0.4, 0.85),
                                    )
                                )
                            break

            state["obstacles"] = [o for o in state["obstacles"] if o.z > 0.02]

        level_spec = get_level_spec(state["level"])
        sector_progress = max(0.0, min(1.0, (state["score"] - level_spec["start_score"]) / max(1, level_spec["span_score"])))

        shake_x = 0.0
        shake_y = 0.0
        if state["shake_timer"] > 0:
            state["shake_timer"] = max(0.0, state["shake_timer"] - dt)
            mag = state["shake_mag"] * (state["shake_timer"] / 0.36)
            shake_x = random.uniform(-mag, mag)
            shake_y = random.uniform(-mag, mag)

        if not state["paused"]:
            cam.update(
                dt,
                state["visual_lane"],
                state["target_lane"],
                state["height_lift"],
                state["curve"],
                boost_active,
                overdrive_active,
                state["final_stretch"],
                warp_active,
                cam_mode_idx,
                mode == "menu",
                elapsed,
                assets,
                shake_x,
                shake_y,
            )
            for p in state["particles"]:
                p.update(dt)
            if state["particles"]:
                state["particles"] = [p for p in state["particles"] if p.life > 0]

            for pop in state["popups"]:
                pop.update(dt)
            if state["popups"]:
                state["popups"] = [pop for pop in state["popups"] if pop.life > 0]

        # --- RENDER ---
        draw_space_background_and_track(
            screen,
            assets,
            cam,
            state["scroll"],
            state["roll"],
            state["curve"],
            elapsed,
            shooting_stars,
            theme_cols,
            target_lane=state["target_lane"],
            boost_active=boost_active,
            overdrive_active=overdrive_active,
            final_stretch=state["final_stretch"],
            warp_active=warp_active,
        )

        if mode == "playing":
            renderables = [(o.z, 0, o) for o in state["obstacles"]]
            renderables.extend((p.z, 1, p) for p in state["pickups"])
            if state["final_stretch"] and Z_NEAR * 0.5 < state["portal_z"] <= Z_FAR:
                renderables.append((state["portal_z"], 2, None))
            renderables.sort(key=lambda item: item[0], reverse=True)

            next_spec_col = get_level_spec(min(len(LEVELS), state["level"] + 1))["rail_col"]
            for z_val, rtype, obj in renderables:
                if rtype == 0:
                    obj.draw(screen, assets, cam, elapsed, state["curve"])
                elif rtype == 1:
                    obj.draw(screen, assets, cam, elapsed, state["curve"])
                else:
                    draw_sector_warp_gate(screen, assets, cam, z_val, state["curve"], next_spec_col, elapsed)

            for p in state["particles"]:
                p.draw(screen)

            draw_ball(
                screen,
                assets,
                cam,
                skin,
                state["visual_lane"],
                state["height_lift"],
                state["roll"],
                state["shield"],
                overdrive_active,
                boost_active,
                state["curve"],
                elapsed,
            )

            for pop in state["popups"]:
                pop.draw(screen, assets)

            draw_eternity_hud(screen, assets, state, level_spec, progress, skin, effective_speed, fps_text, cam_mode_idx, elapsed, sector_progress, sound_bank)

            if state["paused"] and not is_ended:
                screen.blit(assets.pause_overlay, (0, 0))
                p_txt = assets.render_text(assets.font_h1, "✦  JOURNEY PAUSED — PRESS P TO RESUME  ✦", ETERNITY_GOLD)
                screen.blit(p_txt, p_txt.get_rect(center=(assets.w // 2, assets.h // 2)))

        if dashboard_open:
            action_rect, bgm_btn_rect, level_rects, skin_rects, upgrade_rects = draw_eternity_dashboard(
                screen,
                assets,
                mode,
                state,
                level_spec,
                progress,
                elapsed,
                pygame.mouse.get_pos(),
                cam_mode_idx,
                sound_bank,
            )
        else:
            action_rect = None
            bgm_btn_rect = None
            level_rects = []
            skin_rects = []
            upgrade_rects = []

        pygame.display.flip()
        await asyncio.sleep(0)


def main():
    try:
        asyncio.run(run_game())
    except SystemExit:
        raise
    except Exception:
        print("An error occurred while running Eternity Journey 3D:")
        traceback.print_exc()
        if not IS_WEB:
            pygame.quit()
            sys.exit(1)


if __name__ == "__main__":
    main()