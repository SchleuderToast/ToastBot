#pragma once
#include "Reward.h"

namespace RLGC {
class TouchReward final : public Reward {
public:
    float GetReward(const Player& player, const GameState&, bool) override {
        return player.ballTouchedStep ? 1.f : 0.f;
    }
};

class AlignBallGoalReward final : public Reward {
public:
    float GetReward(const Player& player, const GameState& state, bool) override {
        const Vec goal = player.team == Team::BLUE
            ? CommonValues::ORANGE_GOAL_BACK : CommonValues::BLUE_GOAL_BACK;
        const Vec toBall = (state.ball.pos - player.pos).Normalized();
        const Vec toGoal = (goal - state.ball.pos).Normalized();
        return toBall.Dot(toGoal);
    }
};
}
