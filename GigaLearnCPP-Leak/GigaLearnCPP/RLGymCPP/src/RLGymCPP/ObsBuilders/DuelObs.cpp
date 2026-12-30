#include "DuelObs.h"

namespace RLGC {
FList DuelObs::BuildObs(const Player& player, const GameState& state) {
    const bool invert = player.team == Team::ORANGE;
    const PhysState me = InvertPhys(player, invert);
    const PhysState ball = InvertPhys(state.ball, invert);
    FList obs;
    obs.reserve(80);
    obs += me.pos / 5000.f;
    obs += me.vel / 2300.f;
    obs += me.rotMat.forward;
    obs += me.rotMat.up;
    obs += me.angVel / 5.5f;
    obs += (ball.pos - me.pos) / 5000.f;
    obs += (ball.vel - me.vel) / 2300.f;
    obs += ball.pos / 5000.f;
    obs += ball.vel / 2300.f;
    obs += player.boost / 100.f;
    obs += float(player.isOnGround);
    obs += float(player.isDemoed);
    obs += float(player.HasFlipOrJump());
    const Player* opponent = nullptr;
    for (const Player& other : state.players)
        if (other.team != player.team) { opponent = &other; break; }
    if (opponent) {
        const PhysState them = InvertPhys(*opponent, invert);
        obs += (them.pos - me.pos) / 5000.f;
        obs += (them.vel - me.vel) / 2300.f;
        obs += them.rotMat.forward;
        obs += opponent->boost / 100.f;
        obs += float(opponent->isDemoed);
    } else {
        obs.insert(obs.end(), 11, 0.f);
    }
    const auto& pads = state.GetBoostPads(invert);
    for (bool active : pads) obs += float(active);
    return obs;
}
}
