#include "GameState.h"

#include "../Math.h"

using namespace RLGC;

static int boostPadIndexMap[CommonValues::BOOST_LOCATIONS_AMOUNT] = {};
static bool boostPadIndexMapBuilt = false;
static std::mutex boostPadIndexMapMutex = {};
void _BuildBoostPadIndexMap(Arena* arena) {
	constexpr const char* ERROR_PREFIX = "_BuildBoostPadIndexMap(): ";
#ifdef RG_VERBOSE
	RG_LOG("Building boost pad index map...");
#endif

	if (arena->_boostPads.size() != CommonValues::BOOST_LOCATIONS_AMOUNT) {
		RG_ERR_CLOSE(
			ERROR_PREFIX << "Arena boost pad count does not match CommonValues::BOOST_LOCATIONS_AMOUNT " <<
			"(" << arena->_boostPads.size() << "/" << CommonValues::BOOST_LOCATIONS_AMOUNT << ")"
		);
	}
	
	bool found[CommonValues::BOOST_LOCATIONS_AMOUNT] = {};
	for (int i = 0; i < CommonValues::BOOST_LOCATIONS_AMOUNT; i++) {
		Vec targetPos = CommonValues::BOOST_LOCATIONS[i];
		for (int j = 0; j < arena->_boostPads.size(); j++) {
			Vec padPos = arena->_boostPads[j]->config.pos;

			if (padPos.DistSq2D(targetPos) < 10) {
				if (!found[i]) {
					found[i] = true;
					boostPadIndexMap[i] = j;
				} else {
					RG_ERR_CLOSE(
						ERROR_PREFIX << "Matched duplicate boost pad at " << targetPos << "=" << padPos
					);
				}
				break;
			}
		}

		if (!found[i])
			RS_ERR_CLOSE(ERROR_PREFIX << "Failed to find matching pad at " << targetPos);
	}

#ifdef RG_VERBOSE
	RG_LOG(" > Done");
#endif
	boostPadIndexMapBuilt = true;
}

void RLGC::GameState::ResetBeforeStep() {
	for (auto& player : players)
		player.ResetBeforeStep();
}

void RLGC::GameState::UpdateFromArena(Arena* arena, const std::vector<Action>& actions, GameState* prev) {
	this->prev = prev;
	if (prev)
		prev->prev = NULL;

	lastArena = arena;
	int tickSkip = RS_MAX(arena->tickCount - lastTickCount, 0);
	deltaTime = tickSkip * (1 / 120.f);

	ball = arena->ball->GetState();

	players.resize(arena->_cars.size());

	auto carItr = arena->_cars.begin();
	for (int i = 0; i < players.size(); i++) {
		auto& player = players[i];
		player.index = i;
		player.UpdateFromCar(*carItr, arena->tickCount, tickSkip, actions[i], prev ? &prev->players[i] : NULL);
		if (player.ballTouchedStep)
			lastTouchCarID = player.carId;

		carItr++;
	}

	if (!boostPadIndexMapBuilt) {
		boostPadIndexMapMutex.lock();
		// Check again? This seems stupid but also makes sense to me
		//	Without this, we could lock as the index map is building, then go build again
		//	I would like to keep the mutex inside the if statement so it is only checked a few times
		if (!boostPadIndexMapBuilt) 
			_BuildBoostPadIndexMap(arena);
		boostPadIndexMapMutex.unlock();
	}

	int numBoostPads = arena->_boostPads.size();
	boostPads.resize(numBoostPads);
	boostPadsInv.resize(numBoostPads);
	boostPadTimers.resize(numBoostPads);
	boostPadTimersInv.resize(numBoostPads);
	for (int i = 0; i < arena->_boostPads.size(); i++) {
		int idx = boostPadIndexMap[i];
		int invIdx = boostPadIndexMap[CommonValues::BOOST_LOCATIONS_AMOUNT - i - 1];

		auto state = arena->_boostPads[idx]->GetState();
		auto stateInv = arena->_boostPads[invIdx]->GetState();

		boostPads[i] = state.isActive;
		boostPadsInv[i] = stateInv.isActive;

		boostPadTimers[i] = state.cooldown;
		boostPadTimersInv[i] = stateInv.cooldown;
	}

	// Update goal scoring
	// If you don't have a GoalScoreCondition then that's not my problem lmao
	goalScored = arena->IsBallScored();

	lastTickCount = arena->tickCount;
}

static Vec _V3Vec(const float* v) { return Vec(v[0], v[1], v[2]); }
static int _v3PadMap[CommonValues::BOOST_LOCATIONS_AMOUNT] = {};
static std::once_flag _v3PadMapOnce;

void RLGC::GameState::UpdateFromV3(V3Arena* arena, const std::vector<Action>& actions,
	const uint32_t* eventMasks, int tickSkip, GameState* previous) {
	prev = previous;
	if (prev) prev->prev = nullptr;
	lastArena = nullptr;
	deltaTime = tickSkip / 120.f;
	lastTickCount += tickSkip;
	V3Phys ballState = {};
	if (v3_ball(arena, &ballState) != 0) RG_ERR_CLOSE("v3_ball failed");
	ball.pos = _V3Vec(ballState.pos);
	ball.vel = _V3Vec(ballState.vel);
	ball.angVel = _V3Vec(ballState.ang_vel);
	ball.rotMat.forward = _V3Vec(ballState.forward);
	ball.rotMat.right = _V3Vec(ballState.right);
	ball.rotMat.up = _V3Vec(ballState.up);
	players.resize(2);
	for (int i = 0; i < 2; ++i) {
		V3Car car = {};
		if (v3_car(arena, i, &car) != 0) RG_ERR_CLOSE("v3_car failed");
		Player& p = players[i];
		p.index = i;
		p.carId = i;
		p.team = car.team ? Team::ORANGE : Team::BLUE;
		p.pos = _V3Vec(car.phys.pos);
		p.vel = _V3Vec(car.phys.vel);
		p.angVel = _V3Vec(car.phys.ang_vel);
		p.rotMat.forward = _V3Vec(car.phys.forward);
		p.rotMat.right = _V3Vec(car.phys.right);
		p.rotMat.up = _V3Vec(car.phys.up);
		p.boost = car.boost;
		p.isOnGround = car.is_on_ground != 0;
		p.isDemoed = car.is_demoed != 0;
		p.hasJumped = car.has_jumped != 0;
		p.hasDoubleJumped = car.has_double_jumped != 0;
		p.hasFlipped = car.has_flipped != 0;
		p.airTimeSinceJump = car.air_time_since_jump;
		p.ballTouchedStep = (eventMasks && (eventMasks[i] & 1)) != 0;
		p.ballTouchedTick = false;
		p.eventState.demo = (eventMasks && (eventMasks[i] & 2)) != 0;
		p.prevAction = actions[i];
		p.prev = previous ? &previous->players[i] : nullptr;
		if (p.ballTouchedStep) lastTouchCarID = i;
	}
	const int n = int(v3_pad_count(arena));
	if (n != CommonValues::BOOST_LOCATIONS_AMOUNT) RG_ERR_CLOSE("v3 pad count mismatch");
	std::call_once(_v3PadMapOnce, [&]() {
		for (int i = 0; i < n; ++i) {
			const Vec target = CommonValues::BOOST_LOCATIONS[i];
			_v3PadMap[i] = -1;
			for (int j = 0; j < n; ++j) {
				V3Pad pad = {};
				if (v3_pad(arena, j, &pad) != 0) RG_ERR_CLOSE("v3_pad failed");
				if (_V3Vec(pad.pos).DistSq2D(target) < 10.f) { _v3PadMap[i] = j; break; }
			}
			if (_v3PadMap[i] < 0) RG_ERR_CLOSE("v3 pad location mismatch");
		}
	});
	boostPads.resize(n);
	boostPadsInv.resize(n);
	boostPadTimers.resize(n);
	boostPadTimersInv.resize(n);
	for (int i = 0; i < n; ++i) {
		V3Pad pad = {};
		if (v3_pad(arena, _v3PadMap[i], &pad) != 0) RG_ERR_CLOSE("v3_pad failed");
		boostPads[i] = pad.cooldown <= 0;
		boostPadTimers[i] = pad.cooldown;
	}
	for (int i = 0; i < n; ++i) {
		boostPadsInv[i] = boostPads[n - i - 1];
		boostPadTimersInv[i] = boostPadTimers[n - i - 1];
	}
	goalScored = v3_goal_scored(arena) != 0;
}
