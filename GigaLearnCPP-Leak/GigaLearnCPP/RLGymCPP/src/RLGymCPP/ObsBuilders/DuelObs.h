#pragma once
#include "ObsBuilder.h"
#include "../Gamestates/StateUtil.h"

namespace RLGC {
class DuelObs final : public ObsBuilder {
public:
    FList BuildObs(const Player& player, const GameState& state) override;
};
}
