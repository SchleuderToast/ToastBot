# Rocket League 1v1 research

- Framework: `ZealanL/GigaLearnCPP-Leak` cloned with submodules. Its `RLGymCPP/RocketSim` directory is a bundled older RocketSim snapshot (`86e11c3`). The training example uses 256 games, 8 tick skip, and 256-wide layers; these require replacement for the requested setup.
- RocketSim upstream exposes `main` and `v3-rust` branches, with no v3 tag shown by `git ls-remote`. The v3 branch must be inspected for a usable native C++ integration path before treating it as a drop-in replacement.
- Hardware: GeForce GTX 1660 Ti, 6 GiB; Python 3.11 and PyTorch 2.11.0+cu128. Visual Studio 2022 Community includes MSVC and CMake, though they are not on the normal PATH. Python `pybind11` is absent, but the framework has a pybind11 submodule.
- User-provided collision meshes are copied to `collision_meshes/soccar`. Installed Rocket League also contains collision meshes.
- Milestone configs for Element, Necto, and Nexto exist locally. Element is a Python RLBot agent at 120 Hz. A headless adapter must reproduce RLBot packet, field, and controller semantics; no evaluator result is valid before an independent bot-versus-bot sanity match demonstrates goals and controls.
- The framework has `ObsBuilder`, `ActionParser::GetActionMask`, `ZeroSumReward`, and Welford support. Its model activation enum currently lacks SiLU/GELU; that is an explicit framework change.

## Open integration risk

The upstream `v3-rust` branch has a Rust Cargo workspace and no root CMake project. It is not a drop-in C++ API replacement. A filtered sparse clone is in `RocketSim-v3-src`; its core builds with Rust 1.101. A C ABI bridge in `v3_bridge` now drives Soccar, and the GigaLearnCPP `EnvSet` uses that bridge for training. The old RocketSim library remains linked for legacy math and data structures, but the selected training backend steps v3. A full Element versus Necto sanity match passes in v3. No milestone has been beaten yet.
