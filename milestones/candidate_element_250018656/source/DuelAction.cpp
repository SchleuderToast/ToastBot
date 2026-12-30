#include "DuelAction.h"

namespace RLGC {
DuelAction::DuelAction() {
    for (float throttle : {-1.f, 0.f, 1.f})
        for (float steer : {-1.f, 0.f, 1.f}) {
            actions.emplace_back(throttle, steer, 0, steer, 0, 0, 0, 0);
            if (throttle != 0) actions.emplace_back(throttle, steer, 0, steer, 0, 0, 0, 1);
            if (throttle == 1) actions.emplace_back(1, steer, 0, steer, 0, 0, 1, 0);
        }
    groundCount = actions.size();
    actions.emplace_back(1, 0, 0, 0, 0, 1, 0, 0);
    for (float pitch : {-1.f, 0.f, 1.f})
        for (float yaw : {-1.f, 0.f, 1.f}) {
            actions.emplace_back(1, yaw, pitch, yaw, 0, 0, 0, 0);
            actions.emplace_back(1, yaw, pitch, yaw, 0, 0, 1, 0);
            if (pitch != 0 || yaw != 0)
                actions.emplace_back(1, yaw, pitch, yaw, 0, 1, 0, 0);
        }
    for (float roll : {-1.f, 1.f})
        actions.emplace_back(1, 0, 0, 0, roll, 0, 1, 0);
}
Action DuelAction::ParseAction(int index, const Player&, const GameState&) {
    return actions.at(size_t(index));
}
std::vector<uint8_t> DuelAction::GetActionMask(const Player& player, const GameState&) {
    std::vector<uint8_t> mask(actions.size(), 1);
    for (size_t i = 0; i < actions.size(); ++i) {
        if (player.isOnGround && i > groundCount) mask[i] = 0;
        if (!player.isOnGround && i < groundCount) mask[i] = 0;
        if (actions[i].handbrake && actions[i].steer == 0) mask[i] = 0;
        if (actions[i].jump && !player.HasFlipOrJump()) mask[i] = 0;
        if (actions[i].boost && player.boost <= 0) mask[i] = 0;
    }
    return mask;
}
}
