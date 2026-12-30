"""Exercise the v3 C ABI for one headless Soccar kickoff."""
import ctypes as c
import math
from pathlib import Path

root = Path(__file__).resolve().parents[1]
dll = c.CDLL(str(root / "RocketSim-v3-src/target/release/v3_bridge.dll"))

class Phys(c.Structure):
    _fields_ = [(name, c.c_float * 3) for name in
                ("pos", "vel", "ang_vel", "forward", "right", "up")]

class Car(c.Structure):
    _fields_ = [("phys", Phys), ("boost", c.c_float),
                ("is_on_ground", c.c_uint8), ("is_demoed", c.c_uint8),
                ("has_flip_or_jump", c.c_uint8), ("team", c.c_uint8),
                ("has_jumped", c.c_uint8), ("has_double_jumped", c.c_uint8),
                ("has_flipped", c.c_uint8), ("air_time_since_jump", c.c_float)]

dll.v3_init.argtypes = [c.c_char_p]
dll.v3_create_soccar.restype = c.c_void_p
dll.v3_add_car.argtypes = [c.c_void_p, c.c_uint8]
dll.v3_reset_kickoff.argtypes = [c.c_void_p, c.c_uint64]
dll.v3_set_controls.argtypes = [c.c_void_p, c.c_size_t, c.POINTER(c.c_float)]
dll.v3_step.argtypes = [c.c_void_p]
dll.v3_car.argtypes = [c.c_void_p, c.c_size_t, c.POINTER(Car)]
dll.v3_ball.argtypes = [c.c_void_p, c.POINTER(Phys)]
dll.v3_goal_scored.argtypes = [c.c_void_p]
dll.v3_goal_scored.restype = c.c_uint8
dll.v3_destroy.argtypes = [c.c_void_p]

assert dll.v3_init(str(root / "collision_meshes").encode()) == 0
arena = dll.v3_create_soccar()
assert arena
assert dll.v3_add_car(arena, 0) == 0
assert dll.v3_add_car(arena, 1) == 1
assert dll.v3_reset_kickoff(arena, 7) == 0
blue, orange, ball = Car(), Car(), Phys()
assert dll.v3_car(arena, 0, c.byref(blue)) == 0
start = tuple(blue.phys.pos)
drive = (c.c_float * 8)(1, 0, 0, 0, 0, 0, 1, 0)
assert dll.v3_set_controls(arena, 0, drive) == 0
assert dll.v3_set_controls(arena, 1, drive) == 0
events = 0
for _ in range(1200):
    events |= dll.v3_step(arena)
assert dll.v3_car(arena, 0, c.byref(blue)) == 0
assert dll.v3_car(arena, 1, c.byref(orange)) == 0
assert dll.v3_ball(arena, c.byref(ball)) == 0
assert all(math.isfinite(x) for x in (*blue.phys.pos, *orange.phys.pos, *ball.pos))
assert math.dist(start, blue.phys.pos) > 100
print({"ticks": 1200, "blue_start": start, "blue_end": tuple(blue.phys.pos),
       "ball": tuple(ball.pos), "event_bits": events,
       "goal_scored": bool(dll.v3_goal_scored(arena))})
dll.v3_destroy(arena)
