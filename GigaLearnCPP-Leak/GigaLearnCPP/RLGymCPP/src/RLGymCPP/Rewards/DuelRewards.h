#pragma once
#include "Reward.h"

namespace RLGC {
class KickoffProximityReward final : public Reward {
    static constexpr float KICKOFF_SECONDS = 3.f;
    static constexpr float DISTANCE_SCALE = 4096.f;

    Vec target = {};
    float elapsed = 0.f;
    bool kickoffActive = false;
    bool rewardThisStep = false;

public:
    void Reset(const GameState& initialState) override {
        target = initialState.ball.pos;
        elapsed = 0.f;
        rewardThisStep = false;
        kickoffActive = std::abs(target.x) < 1.f && std::abs(target.y) < 1.f
            && initialState.ball.vel.Length() < 1.f;
    }

    void PreStep(const GameState& state) override {
        rewardThisStep = kickoffActive && elapsed < KICKOFF_SECONDS;
        if (!rewardThisStep)
            return;

        elapsed += state.deltaTime;
        for (const Player& player : state.players) {
            if (player.ballTouchedStep) {
                kickoffActive = false;
                break;
            }
        }
    }

    float GetReward(const Player& player, const GameState&, bool) override {
        if (!rewardThisStep || !player.prev)
            return 0.f;

        const float previousDistance = (target - player.prev->pos).Length();
        const float currentDistance = (target - player.pos).Length();
        return (previousDistance - currentDistance) / DISTANCE_SCALE;
    }
};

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
