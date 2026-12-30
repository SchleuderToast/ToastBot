"""Run local RLBot v4 Python agents in a headless RocketSim v3 Soccar match."""
import argparse
import ctypes as c
import importlib.util
import math
import os
import sys
from pathlib import Path

from rlbot.utils.structures.game_data_struct import FieldInfoPacket, GameTickPacket

ROOT = Path(__file__).resolve().parents[1]
PACK = Path(os.environ.get("TOASTBOT_RLBOTPACK", ROOT / "RLBotPack"))
BOT_DIRS = {
    "element": PACK / "Element",
    "necto": PACK / "Necto/Necto",
    "nexto": PACK / "Necto/Nexto",
}
BOT_CHOICES = (*BOT_DIRS, "ours")


class Phys(c.Structure):
    _fields_ = [(name, c.c_float * 3) for name in
                ("pos", "vel", "ang_vel", "forward", "right", "up")]


class Car(c.Structure):
    _fields_ = [("phys", Phys), ("boost", c.c_float),
                ("is_on_ground", c.c_uint8), ("is_demoed", c.c_uint8),
                ("has_flip_or_jump", c.c_uint8), ("team", c.c_uint8),
                ("has_jumped", c.c_uint8), ("has_double_jumped", c.c_uint8),
                ("has_flipped", c.c_uint8), ("air_time_since_jump", c.c_float)]


class Pad(c.Structure):
    _fields_ = [("pos", c.c_float * 3), ("cooldown", c.c_float),
                ("is_big", c.c_uint8)]


def load_bridge():
    dll = c.CDLL(str(ROOT / "RocketSim-v3-src/target/release/v3_bridge.dll"))
    signatures = {
        "v3_init": ([c.c_char_p], c.c_int32),
        "v3_create_soccar": ([], c.c_void_p),
        "v3_destroy": ([c.c_void_p], None),
        "v3_add_car": ([c.c_void_p, c.c_uint8], c.c_int32),
        "v3_reset_kickoff": ([c.c_void_p, c.c_uint64], c.c_int32),
        "v3_set_controls": ([c.c_void_p, c.c_size_t, c.POINTER(c.c_float)], c.c_int32),
        "v3_step_n": ([c.c_void_p, c.c_uint32, c.POINTER(c.c_uint32), c.c_size_t], c.c_int32),
        "v3_car": ([c.c_void_p, c.c_size_t, c.POINTER(Car)], c.c_int32),
        "v3_ball": ([c.c_void_p, c.POINTER(Phys)], c.c_int32),
        "v3_pad": ([c.c_void_p, c.c_size_t, c.POINTER(Pad)], c.c_int32),
        "v3_pad_count": ([c.c_void_p], c.c_size_t),
        "v3_goal_scored": ([c.c_void_p], c.c_uint8),
    }
    for name, (args, ret) in signatures.items():
        fn = getattr(dll, name)
        fn.argtypes, fn.restype = args, ret
    if dll.v3_init(os.fsencode(os.environ.get("TOASTBOT_COLLISION_MESHES", ROOT / "collision_meshes"))) != 0:
        raise RuntimeError("RocketSim v3 could not load Soccar meshes")
    return dll


def load_bot(name, team):
    path = BOT_DIRS[name]
    sys.path.insert(0, str(path))
    sys.modules.pop("agent", None)
    spec = importlib.util.spec_from_file_location(f"v3_{name}_{team}", path / "bot.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    cls = {"element": "Element", "necto": "Necto", "nexto": "Nexto"}[name]
    options = {} if name == "element" else {"hardcoded_kickoffs": True}
    bot = getattr(module, cls)(name, team, team, **options)
    bot.sim_scripted_kickoff_ticks = 0
    if name == "element":
        class TrackedSpeedflip(module.Speedflip):
            def get_action(self, *args, **kwargs):
                action = super().get_action(*args, **kwargs)
                bot.sim_scripted_kickoff_ticks += 1
                return action

        module.Speedflip = TrackedSpeedflip
    else:
        original_kickoff = bot.maybe_do_kickoff

        def tracked_kickoff(packet, ticks_elapsed):
            original_kickoff(packet, ticks_elapsed)
            if (packet.game_info.is_kickoff_pause
                    and 0 <= bot.kickoff_index < len(module.KICKOFF_NUMPY)
                    and packet.game_ball.physics.location.y == 0):
                bot.sim_scripted_kickoff_ticks += 1

        bot.maybe_do_kickoff = tracked_kickoff
    sys.path.pop(0)
    return bot


def vector(target, values):
    target.x, target.y, target.z = values


def physics(target, source):
    vector(target.location, source.pos)
    vector(target.velocity, source.vel)
    vector(target.angular_velocity, source.ang_vel)
    f, r, u = source.forward, source.right, source.up
    target.rotation.yaw = math.atan2(f[1], f[0])
    target.rotation.pitch = math.atan2(f[2], math.hypot(f[0], f[1]))
    target.rotation.roll = math.atan2(r[2], u[2])


class MatchSettings:
    def GameMode(self):
        return 0

    def MutatorSettings(self):
        return self


def load_policy(checkpoint):
    os.add_dll_directory(str(ROOT / "GigaLearnCPP-Leak/build/Release"))
    lib = c.CDLL(str(ROOT / "GigaLearnCPP-Leak/build/Release/V3PolicyRunner.dll"))
    lib.v3_policy_open.argtypes = [c.c_char_p]
    lib.v3_policy_open.restype = c.c_void_p
    lib.v3_policy_close.argtypes = [c.c_void_p]
    lib.v3_policy_controls.argtypes = [c.c_void_p, c.c_void_p, c.c_int, c.POINTER(c.c_float)]
    lib.v3_policy_controls.restype = c.c_int
    policy = lib.v3_policy_open(str(checkpoint).encode())
    if not policy:
        raise RuntimeError(f"Could not load LibTorch checkpoint: {checkpoint}")
    return lib, policy


def run_match(blue_name, orange_name, seed, seconds, checkpoint=None):
    dll = load_bridge()
    arena = dll.v3_create_soccar()
    if not arena:
        raise RuntimeError("v3 arena allocation failed")
    try:
        assert dll.v3_add_car(arena, 0) == 0
        assert dll.v3_add_car(arena, 1) == 1
        assert dll.v3_reset_kickoff(arena, seed) == 0
        field = FieldInfoPacket()
        field.num_boosts = dll.v3_pad_count(arena)
        for i in range(field.num_boosts):
            pad = Pad()
            assert dll.v3_pad(arena, i, c.byref(pad)) == 0
            vector(field.boost_pads[i].location, pad.pos)
            field.boost_pads[i].is_full_boost = bool(pad.is_big)
        field.num_goals = 2
        for i, y in enumerate((-5120, 5120)):
            goal = field.goals[i]
            goal.team_num = i
            vector(goal.location, (0, y, 321))
            vector(goal.direction, (0, 1 if i == 0 else -1, 0))
            goal.width, goal.height = 1786, 642
        names = [blue_name, orange_name]
        bots = [load_bot(name, i) if name != "ours" else None for i, name in enumerate(names)]
        policy_lib = policy = None
        if "ours" in names:
            if checkpoint is None:
                raise ValueError("An --checkpoint is required for our model")
            policy_lib, policy = load_policy(checkpoint)
        for bot in bots:
            if bot is None:
                continue
            bot.get_field_info = lambda f=field: f
            bot.get_match_settings = lambda: MatchSettings()
            bot.initialize_agent()
        packet = GameTickPacket()
        packet.num_cars = 2
        packet.num_boost = field.num_boosts
        packet.num_teams = 2
        for i in range(2):
            packet.game_cars[i].team = i
            packet.game_cars[i].is_bot = True
            packet.game_cars[i].name = (blue_name, orange_name)[i]
            packet.teams[i].team_index = i
        packet.game_ball.collision_shape.type = 1
        packet.game_ball.collision_shape.sphere.diameter = 185.7
        packet.game_info.is_round_active = True
        packet.game_info.world_gravity_z = -650
        packet.game_info.game_speed = 1
        score = [0, 0]
        actions = [None, None]
        counts = {"touch": 0, "demo": 0, "boost": 0, "jump": 0,
                  "drive": 0, "goals": 0}
        per_team = [{"touch": 0, "pickup": 0, "boost_use": 0,
                     "jump": 0, "drive": 0, "kickoff_first_touch": 0,
                     "goals_within_five_seconds_of_kickoff": 0} for _ in range(2)]
        our_actions = {}
        kickoff = True
        kickoff_start = 0
        frames = int(seconds * 120)
        frame = 0
        while frame < frames:
            # Give scripted kickoffs every physics tick. Keep policy decisions
            # at their original eight-tick cadence, even across a kickoff.
            step_ticks = 1 if kickoff else min(8 - frame % 8, frames - frame)
            ball = Phys()
            assert dll.v3_ball(arena, c.byref(ball)) == 0
            if not all(math.isfinite(x) for x in (*ball.pos, *ball.vel)):
                raise RuntimeError("Nonfinite ball state")
            physics(packet.game_ball.physics, ball)
            packet.game_info.seconds_elapsed = frame / 120
            packet.game_info.game_time_remaining = max(0, seconds - frame / 120)
            packet.game_info.frame_num = frame
            packet.game_info.is_kickoff_pause = kickoff
            for i in range(2):
                car = Car()
                assert dll.v3_car(arena, i, c.byref(car)) == 0
                if not all(math.isfinite(x) for x in (*car.phys.pos, *car.phys.vel,
                                                      *car.phys.forward, *car.phys.up)):
                    raise RuntimeError("Nonfinite car state")
                player = packet.game_cars[i]
                physics(player.physics, car.phys)
                player.boost = round(car.boost)
                player.is_demolished = bool(car.is_demoed)
                player.has_wheel_contact = bool(car.is_on_ground)
                player.jumped = bool(car.has_jumped)
                player.double_jumped = bool(car.has_double_jumped or car.has_flipped)
            for i in range(field.num_boosts):
                pad = Pad()
                assert dll.v3_pad(arena, i, c.byref(pad)) == 0
                packet.game_boosts[i].is_active = pad.cooldown <= 0
                packet.game_boosts[i].timer = pad.cooldown
            for i, bot in enumerate(bots):
                if bot is None and frame % 8 == 0:
                    actions[i] = (c.c_float * 8)()
                    action_index = policy_lib.v3_policy_controls(policy, arena, i, actions[i])
                    if action_index < 0:
                        raise RuntimeError("C++ policy inference failed")
                    our_actions[action_index] = our_actions.get(action_index, 0) + 1
                elif bot is not None:
                    action = bot.get_output(packet)
                    actions[i] = (c.c_float * 8)(action.throttle, action.steer, action.pitch,
                                                  action.yaw, action.roll, float(action.jump),
                                                  float(action.boost), float(action.handbrake))
                assert dll.v3_set_controls(arena, i, actions[i]) == 0
                counts["jump"] += actions[i][5] > 0.5
                counts["drive"] += abs(actions[i][0]) > 0.1
                per_team[i]["jump"] += actions[i][5] > 0.5
                per_team[i]["drive"] += abs(actions[i][0]) > 0.1
                per_team[i]["boost_use"] += actions[i][6] > 0.5
            masks = (c.c_uint32 * 2)()
            assert dll.v3_step_n(arena, step_ticks, masks, 2) == 0
            frame += step_ticks
            counts["touch"] += sum(bool(m & 1) for m in masks)
            counts["demo"] += sum(bool(m & 2) for m in masks)
            counts["boost"] += sum(bool(m & 4) for m in masks)
            for i, mask in enumerate(masks):
                per_team[i]["touch"] += bool(mask & 1)
                per_team[i]["pickup"] += bool(mask & 4)
                per_team[i]["kickoff_first_touch"] += kickoff and bool(mask & 1)
            if any(m & 1 for m in masks):
                kickoff = False
            if dll.v3_goal_scored(arena):
                assert dll.v3_ball(arena, c.byref(ball)) == 0
                scorer = 0 if ball.pos[1] > 0 else 1
                score[scorer] += 1
                per_team[scorer]["goals_within_five_seconds_of_kickoff"] += frame - kickoff_start <= 600
                packet.teams[scorer].score = score[scorer]
                counts["goals"] += 1
                assert dll.v3_reset_kickoff(arena, seed + counts["goals"]) == 0
                kickoff = True
                kickoff_start = frame
        return {"blue": blue_name, "orange": orange_name, "seed": seed,
                "seconds": seconds, "score": score, "per_team": per_team,
                "scripted_kickoff_ticks": [bot.sim_scripted_kickoff_ticks if bot else 0 for bot in bots],
                "our_top_actions": sorted(our_actions.items(), key=lambda p: -p[1])[:8],
                **counts}
    finally:
        if "policy_lib" in locals() and policy_lib and policy:
            policy_lib.v3_policy_close(policy)
        dll.v3_destroy(arena)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("blue", choices=BOT_CHOICES)
    parser.add_argument("orange", choices=BOT_CHOICES)
    parser.add_argument("--seed", type=int, default=123)
    parser.add_argument("--seconds", type=int, default=300)
    parser.add_argument("--checkpoint", type=Path)
    args = parser.parse_args()
    print(run_match(args.blue, args.orange, args.seed, args.seconds, args.checkpoint))
