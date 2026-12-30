#pragma once
#include "ActionParser.h"

namespace RLGC {
class DuelAction final : public ActionParser {
    std::vector<Action> actions;
    size_t groundCount = 0;
public:
    DuelAction();
    Action ParseAction(int index, const Player&, const GameState&) override;
    int GetActionAmount() override { return int(actions.size()); }
    std::vector<uint8_t> GetActionMask(const Player&, const GameState&) override;
};
}
