#include <RLGymCPP/Gamestates/GameState.h>
#include <RLGymCPP/ObsBuilders/DuelObs.h>
#include <RLGymCPP/ActionParsers/DuelAction.h>
#include <nlohmann/json.hpp>
#include <torch/torch.h>
#include <fstream>
#include <filesystem>
#include <vector>
#include <algorithm>
#include <cmath>
#include <limits>
#include <memory>

struct V3Policy {
    torch::nn::Sequential model;
    RLGC::DuelObs obsBuilder;
    RLGC::DuelAction actionParser;
    std::vector<float> means, stds;
};

extern "C" __declspec(dllexport) V3Policy* v3_policy_open(const char* checkpointPath) {
    try {
        auto policy = std::make_unique<V3Policy>();
        const int obsSize = 76;
        const int actions = policy->actionParser.GetActionAmount();
        policy->model->push_back(torch::nn::Linear(obsSize, 128));
        policy->model->push_back(torch::nn::LayerNorm(torch::nn::LayerNormOptions({128})));
        policy->model->push_back(torch::nn::SiLU());
        policy->model->push_back(torch::nn::Linear(128, 128));
        policy->model->push_back(torch::nn::LayerNorm(torch::nn::LayerNormOptions({128})));
        policy->model->push_back(torch::nn::SiLU());
        policy->model->push_back(torch::nn::Linear(128, actions));
        const std::filesystem::path folder(checkpointPath);
        std::ifstream weights(folder / "POLICY.lt", std::ios::binary);
        if (!weights.good()) return nullptr;
        torch::load(policy->model, weights, torch::kCPU);
        policy->model->eval();
        std::ifstream stats(folder / "RUNNING_STATS.json");
        if (!stats.good()) return nullptr;
        nlohmann::json j = nlohmann::json::parse(stats);
        auto means = j["obs_stat"]["means"].get<std::vector<double>>();
        auto vars = j["obs_stat"]["vars"].get<std::vector<double>>();
        const double count = j["obs_stat"]["count"].get<double>();
        if (means.size() != obsSize || vars.size() != obsSize || count < 2) return nullptr;
        policy->means.resize(obsSize);
        policy->stds.resize(obsSize);
        for (int i = 0; i < obsSize; ++i) {
            policy->means[i] = float(std::clamp(means[i], -3.0, 3.0));
            policy->stds[i] = float(std::max(std::sqrt(vars[i] / (count - 1)), 0.1));
        }
        return policy.release();
    } catch (...) {
        return nullptr;
    }
}

extern "C" __declspec(dllexport) void v3_policy_close(V3Policy* policy) {
    delete policy;
}

extern "C" __declspec(dllexport) int v3_policy_action(V3Policy* policy, V3Arena* arena, int playerIndex) {
    if (!policy || !arena || playerIndex < 0 || playerIndex > 1) return -1;
    try {
        torch::NoGradGuard noGrad;
        RLGC::GameState state;
        state.UpdateFromV3(arena, std::vector<RLGC::Action>(2), nullptr, 0, nullptr);
        auto obs = policy->obsBuilder.BuildObs(state.players[playerIndex], state);
        auto mask = policy->actionParser.GetActionMask(state.players[playerIndex], state);
        if (obs.size() != policy->means.size() || mask.size() != size_t(policy->actionParser.GetActionAmount())) return -2;
        for (size_t i = 0; i < obs.size(); ++i)
            obs[i] = (obs[i] - policy->means[i]) / policy->stds[i];
        auto input = torch::from_blob(obs.data(), {1, int64_t(obs.size())}, torch::kFloat32);
        auto logits = policy->model->forward(input);
        auto output = logits.contiguous();
        auto* values = output.data_ptr<float>();
        int best = -1;
        float bestValue = -std::numeric_limits<float>::infinity();
        for (int i = 0; i < policy->actionParser.GetActionAmount(); ++i) {
            if (mask[i] && values[i] > bestValue) { bestValue = values[i]; best = i; }
        }
        return best;
    } catch (...) {
        return -3;
    }
}

extern "C" __declspec(dllexport) int v3_policy_controls(V3Policy* policy, V3Arena* arena,
    int playerIndex, float* outControls) {
    if (!outControls) return -1;
    const int actionIndex = v3_policy_action(policy, arena, playerIndex);
    if (actionIndex < 0) return actionIndex;
    RLGC::GameState state;
    state.UpdateFromV3(arena, std::vector<RLGC::Action>(2), nullptr, 0, nullptr);
    const auto action = policy->actionParser.ParseAction(actionIndex, state.players[playerIndex], state);
    for (int i = 0; i < 8; ++i) outControls[i] = action[i];
    return actionIndex;
}

extern "C" __declspec(dllexport) int v3_policy_debug(V3Policy* policy, V3Arena* arena,
    int playerIndex, float* outObs, float* outLogits, uint8_t* outMask) {
    if (!policy || !arena || !outObs || !outLogits || !outMask || playerIndex < 0 || playerIndex > 1)
        return -1;
    try {
        torch::NoGradGuard noGrad;
        RLGC::GameState state;
        state.UpdateFromV3(arena, std::vector<RLGC::Action>(2), nullptr, 0, nullptr);
        auto obs = policy->obsBuilder.BuildObs(state.players[playerIndex], state);
        auto mask = policy->actionParser.GetActionMask(state.players[playerIndex], state);
        if (obs.size() != 76 || mask.size() != 47) return -2;
        for (size_t i = 0; i < obs.size(); ++i)
            outObs[i] = (obs[i] - policy->means[i]) / policy->stds[i];
        auto input = torch::from_blob(outObs, {1, 76}, torch::kFloat32);
        auto output = policy->model->forward(input).contiguous();
        std::copy(output.data_ptr<float>(), output.data_ptr<float>() + 47, outLogits);
        std::copy(mask.begin(), mask.end(), outMask);
        return 0;
    } catch (...) {
        return -3;
    }
}
