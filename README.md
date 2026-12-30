# ToastBot

Experimental 1v1 Rocket League policy training with GigaLearnCPP, LibTorch PPO, and the RocketSim v3 Rust backend.

The published run includes eight complete training checkpoints through **365,017,888 player steps**, with actor, critic, optimizer, and observation statistics. Checkpoints in `GigaLearnCPP-Leak/checkpoints_v3_tiny/` are snapshots of the same training lineage. Keep each checkpoint's files together when resuming.

The policy takes **76 observation floats per player** and outputs **47 masked discrete actions**. It uses two 128-unit SiLU layers with LayerNorm. The current training configuration includes the kickoff proximity reward.

## Windows training

Use Visual Studio 2022 with the C++ toolchain, CMake, Rust 1.95 or later, Python development headers, and CUDA-enabled LibTorch. Supply RocketSim-compatible Soccar collision meshes under `collision_meshes/soccar/`, or set `TOASTBOT_COLLISION_MESHES` to their parent directory.

```powershell
cargo build --manifest-path RocketSim-v3-src/Cargo.toml --release -p v3_bridge
cmake -S GigaLearnCPP-Leak -B GigaLearnCPP-Leak/build -G "Visual Studio 17 2022" -A x64 -DCMAKE_PREFIX_PATH="C:/path/to/libtorch"
cmake --build GigaLearnCPP-Leak/build --config Release
Set-Location GigaLearnCPP-Leak
.\build\Release\GigaLearnBot.exe
```

The trainer loads the newest numbered checkpoint from `checkpoints_v3_tiny`. Set `GGL_MAX_STEPS` to an absolute step limit before launching if you want a bounded run.

## Headless evaluation

Install the selected RLBotPack bot's Python dependencies and RLBot v4. Set `TOASTBOT_RLBOTPACK` to the directory containing `Element` and `Necto`. From the repository root, evaluate a checkpoint with:

```powershell
python tools/milestone_eval.py element GigaLearnCPP-Leak/checkpoints_v3_tiny/365017888 --output logs/element-test.json
```

The evaluator runs ten full matches, five on each side, and runs the opponents' scripted kickoffs at 120 Hz. See `logs/` and `EXPERIMENT_LOG.md` for prior results. The archived Element candidate's original pass was superseded by a retest using that kickoff timing.

The source snapshot is based on GigaLearnCPP-Leak at `86e11c3` and RocketSim v3 Rust at `f126327`, with the local training and bridge changes included.
