# Element candidate at 250,018,656 steps

This frozen checkpoint passed the original evaluation, which sampled opponent controls every eight ticks. The corrected evaluation executes the opponents' scripted kickoffs at 120 Hz and supersedes the original result. This candidate does not qualify as a milestone. See `evaluation-kickoff120.json` for the corrected result.

Load `bot.cfg` in RLBot v4 to run the candidate in Rocket League. The adapter uses the same exported policy, observation normalization, and discrete action table. RLBot packets do not expose RocketSim's internal jump timer, so the wrapper estimates flip availability from the packet. Headless milestone evaluation uses the exact native C++ implementation.
