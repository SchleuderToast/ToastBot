"""RLBot v4 adapter for the frozen Duel PPO policy."""
import json
from math import cos, sin
from pathlib import Path

import numpy as np
import torch
from rlbot.agents.base_agent import BaseAgent, SimpleControllerState


def action_table():
    actions = []
    for throttle in (-1, 0, 1):
        for steer in (-1, 0, 1):
            actions.append((throttle, steer, 0, steer, 0, 0, 0, 0))
            if throttle:
                actions.append((throttle, steer, 0, steer, 0, 0, 0, 1))
            if throttle == 1:
                actions.append((1, steer, 0, steer, 0, 0, 1, 0))
    ground_count = len(actions)
    actions.append((1, 0, 0, 0, 0, 1, 0, 0))
    for pitch in (-1, 0, 1):
        for yaw in (-1, 0, 1):
            actions.extend(((1, yaw, pitch, yaw, 0, 0, 0, 0), (1, yaw, pitch, yaw, 0, 0, 1, 0)))
            if pitch or yaw:
                actions.append((1, yaw, pitch, yaw, 0, 1, 0, 0))
    actions.extend((1, 0, 0, 0, roll, 0, 1, 0) for roll in (-1, 1))
    return actions, ground_count


def vector(value):
    return np.array((value.x, value.y, value.z), dtype=np.float32)


def orientation(rotation):
    p, y, r = rotation.pitch, rotation.yaw, rotation.roll
    forward = (cos(p) * cos(y), cos(p) * sin(y), sin(p))
    up = (-cos(r) * sin(p) * cos(y) - sin(r) * sin(y),
          -cos(r) * sin(p) * sin(y) + sin(r) * cos(y), cos(r) * cos(p))
    return forward, up


class DuelBot(BaseAgent):
    def initialize_agent(self):
        folder = Path(__file__).resolve().parent
        self.net = torch.nn.Sequential(
            torch.nn.Linear(76, 128), torch.nn.LayerNorm(128), torch.nn.SiLU(),
            torch.nn.Linear(128, 128), torch.nn.LayerNorm(128), torch.nn.SiLU(),
            torch.nn.Linear(128, 47),
        )
        self.net.load_state_dict(torch.load(folder / 'policy_weights.pt', map_location='cpu', weights_only=True))
        self.net.eval()
        stats = json.loads((folder / 'checkpoint/RUNNING_STATS.json').read_text())['obs_stat']
        self.mean = np.clip(stats['means'], -3, 3).astype(np.float32)
        self.std = np.maximum(np.sqrt(np.asarray(stats['vars']) / (stats['count'] - 1)), 0.1).astype(np.float32)
        self.actions, self.ground_count = action_table()
        self.invert = np.array((-1, -1, 1) if self.team else (1, 1, 1), dtype=np.float32)
        self.last_frame = None
        self.jump_started = None
        self.controls = SimpleControllerState()

    def observation(self, packet, me, flip):
        pos = vector(me.physics.location) * self.invert
        vel = vector(me.physics.velocity) * self.invert
        ball_pos = vector(packet.game_ball.physics.location) * self.invert
        ball_vel = vector(packet.game_ball.physics.velocity) * self.invert
        forward, up = orientation(me.physics.rotation)
        features = [pos / 5000, vel / 2300, forward * self.invert, up * self.invert,
                    vector(me.physics.angular_velocity) * self.invert / 5.5,
                    (ball_pos - pos) / 5000, (ball_vel - vel) / 2300,
                    ball_pos / 5000, ball_vel / 2300,
                    [me.boost / 100, me.has_wheel_contact, me.is_demolished, flip]]
        opponent = next((car for car in packet.game_cars[:packet.num_cars] if car.team != self.team), None)
        if opponent is None:
            features.append(np.zeros(11))
        else:
            opponent_forward, _ = orientation(opponent.physics.rotation)
            features.extend(((vector(opponent.physics.location) * self.invert - pos) / 5000,
                             (vector(opponent.physics.velocity) * self.invert - vel) / 2300,
                             opponent_forward * self.invert, [opponent.boost / 100, opponent.is_demolished]))
        pads = [bool(pad.is_active) for pad in packet.game_boosts[:34]] if packet.num_boost == 34 else [True] * 34
        features.append(pads[::-1] if self.team else pads)
        return (np.concatenate(features, dtype=np.float32) - self.mean) / self.std

    @torch.inference_mode()
    def get_output(self, packet):
        frame = packet.game_info.frame_num
        me = packet.game_cars[self.index]
        if me.has_wheel_contact or not me.jumped:
            self.jump_started = None
        elif self.jump_started is None:
            self.jump_started = frame
        if self.last_frame is not None and 0 <= frame - self.last_frame < 8:
            return self.controls
        self.last_frame = frame
        # RLBot exposes jump flags, but does not expose RocketSim's airTimeSinceJump.
        flip = me.has_wheel_contact or (not me.double_jumped and
            (self.jump_started is None or frame - self.jump_started < 174))
        scores = self.net(torch.from_numpy(self.observation(packet, me, flip)))
        for i, (_, steer, _, _, _, jump, boost, handbrake) in enumerate(self.actions):
            if ((me.has_wheel_contact and i > self.ground_count)
                    or (not me.has_wheel_contact and i < self.ground_count)
                    or (handbrake and steer == 0) or (jump and not flip) or (boost and me.boost <= 0)):
                scores[i] = -torch.inf
        throttle, steer, pitch, yaw, roll, jump, boost, handbrake = self.actions[int(scores.argmax())]
        self.controls = SimpleControllerState(throttle=throttle, steer=steer, pitch=pitch, yaw=yaw, roll=roll,
                                              jump=bool(jump), boost=bool(boost), handbrake=bool(handbrake))
        return self.controls
