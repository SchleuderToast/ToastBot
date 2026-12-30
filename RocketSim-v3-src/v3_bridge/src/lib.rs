//! C ABI for Soccar arena stepping and compact state snapshots.
use rocketsim::{Arena, ArenaEvent, CarBodyConfig, CarControls, CarCore,
                GameMode, Mat3A, Team, Vec3A};
use std::ffi::{CStr, c_char};

#[repr(C)]
pub struct V3Phys {
    pub pos: [f32; 3],
    pub vel: [f32; 3],
    pub ang_vel: [f32; 3],
    pub forward: [f32; 3],
    pub right: [f32; 3],
    pub up: [f32; 3],
}

#[repr(C)]
pub struct V3Car {
    pub phys: V3Phys,
    pub boost: f32,
    pub is_on_ground: u8,
    pub is_demoed: u8,
    pub has_flip_or_jump: u8,
    pub team: u8,
    pub has_jumped: u8,
    pub has_double_jumped: u8,
    pub has_flipped: u8,
    pub air_time_since_jump: f32,
}

#[repr(C)]
pub struct V3Pad {
    pub pos: [f32; 3],
    pub cooldown: f32,
    pub is_big: u8,
}

fn phys(p: &rocketsim::PhysState) -> V3Phys {
    V3Phys {
        pos: p.pos.to_array(), vel: p.vel.to_array(), ang_vel: p.ang_vel.to_array(),
        forward: p.rot_mat.x_axis.to_array(), right: p.rot_mat.y_axis.to_array(),
        up: p.rot_mat.z_axis.to_array(),
    }
}

/// Load Soccar meshes once. Return zero on success.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn v3_init(mesh_path: *const c_char) -> i32 {
    if mesh_path.is_null() { return -1; }
    let path = unsafe { CStr::from_ptr(mesh_path) };
    let Ok(path) = path.to_str() else { return -2; };
    if rocketsim::init(path, true).is_ok() { 0 } else { -3 }
}

#[unsafe(no_mangle)]
pub extern "C" fn v3_create_soccar() -> *mut Arena {
    Box::into_raw(Box::new(Arena::new(GameMode::Soccar)))
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn v3_destroy(arena: *mut Arena) {
    if !arena.is_null() { drop(unsafe { Box::from_raw(arena) }); }
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn v3_add_car(arena: *mut Arena, team: u8) -> i32 {
    let Some(arena) = (unsafe { arena.as_mut() }) else { return -1; };
    let team = if team == 0 { Team::Blue } else { Team::Orange };
    arena.add_car(team, CarBodyConfig::OCTANE) as i32
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn v3_reset_kickoff(arena: *mut Arena, seed: u64) -> i32 {
    let Some(arena) = (unsafe { arena.as_mut() }) else { return -1; };
    arena.reset_to_random_kickoff(Some(seed));
    for i in 0..arena.num_cars() {
        let dx = ((seed.wrapping_mul(17).wrapping_add(i as u64 * 13) % 201) as f32 - 100.) * 0.001;
        arena.edit_car_state(i, |car| car.pos.x += dx);
    }
    0
}

/// Reset to kickoff (0), close striker (1), or urgent save (2).
#[unsafe(no_mangle)]
pub unsafe extern "C" fn v3_reset_curriculum(arena: *mut Arena, seed: u64, mode: u8) -> i32 {
    let Some(arena) = (unsafe { arena.as_mut() }) else { return -1; };
    arena.reset_to_random_kickoff(Some(seed));
    if mode == 0 {
        for i in 0..arena.num_cars() {
            let dx = ((seed.wrapping_mul(17).wrapping_add(i as u64 * 13) % 201) as f32 - 100.) * 0.001;
            arena.edit_car_state(i, |car| car.pos.x += dx);
        }
        return 0;
    }
    if mode > 2 || arena.num_cars() != 2 { return -2; }
    let attacker = (seed & 1) as usize;
    let defender = 1 - attacker;
    let dir = if attacker == 0 { 1. } else { -1. };
    let (ball_y, ball_vy, attacker_y, defender_y) = if mode == 1 {
        (dir * 800., 0., -dir * 1200., dir * 3000.)
    } else {
        (dir * 3200., dir * 700., -dir * 300., dir * 4200.)
    };
    let mut ball = *arena.get_ball_state();
    ball.pos = Vec3A::new(0., ball_y, 93.15);
    ball.vel = Vec3A::new(0., ball_vy, 0.);
    ball.ang_vel = Vec3A::ZERO;
    arena.set_ball_state(ball);
    for (idx, x, y, facing) in [
        (attacker, -300., attacker_y, dir),
        (defender, 300., defender_y, -dir),
    ] {
        let mut phys = arena.get_car_state(idx).phys;
        phys.pos = Vec3A::new(x, y, 17.);
        phys.vel = Vec3A::ZERO;
        phys.ang_vel = Vec3A::ZERO;
        phys.rot_mat = Mat3A::from_rotation_z(facing * std::f32::consts::FRAC_PI_2);
        arena.place_car(idx, CarCore::grounded(phys, 50.));
        arena.refresh_car_contacts(idx);
    }
    arena.clear_persistent_manifolds();
    0
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn v3_set_controls(arena: *mut Arena, index: usize, values: *const f32) -> i32 {
    let Some(arena) = (unsafe { arena.as_mut() }) else { return -1; };
    if values.is_null() || index >= arena.num_cars() { return -2; }
    let values: [f32; 8] = unsafe { std::slice::from_raw_parts(values, 8) }.try_into().unwrap();
    arena.set_car_controls(index, CarControls::from_floats(values, 0.5));
    0
}

/// Step one 120 Hz tick. Return event bits: touch=1, demo=2, boost=4.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn v3_step(arena: *mut Arena) -> u32 {
    let Some(arena) = (unsafe { arena.as_mut() }) else { return 0; };
    let mut bits = 0;
    for event in arena.step_tick() {
        match event {
            ArenaEvent::CarHitBall(_) => bits |= 1,
            ArenaEvent::CarHitCar(e) if e.is_demo => bits |= 2,
            ArenaEvent::CarPickupBoost(_) => bits |= 4,
            _ => {}
        }
    }
    bits
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn v3_car(arena: *const Arena, index: usize, out: *mut V3Car) -> i32 {
    let (Some(arena), Some(out)) = (unsafe { arena.as_ref() }, unsafe { out.as_mut() }) else { return -1; };
    if index >= arena.num_cars() { return -2; }
    let state = arena.get_car_state(index);
    let info = arena.get_car_info(index);
    *out = V3Car { phys: phys(&state.phys), boost: state.boost,
        is_on_ground: state.is_on_ground() as u8, is_demoed: state.is_demoed as u8,
        has_flip_or_jump: state.has_flip_or_jump() as u8,
        team: (info.team == Team::Orange) as u8,
        has_jumped: state.has_jumped as u8,
        has_double_jumped: state.has_double_jumped as u8,
        has_flipped: state.has_flipped as u8,
        air_time_since_jump: state.air_time_since_jump };
    0
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn v3_ball(arena: *const Arena, out: *mut V3Phys) -> i32 {
    let (Some(arena), Some(out)) = (unsafe { arena.as_ref() }, unsafe { out.as_mut() }) else { return -1; };
    *out = phys(&arena.get_ball_state().phys);
    0
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn v3_pad(arena: *const Arena, index: usize, out: *mut V3Pad) -> i32 {
    let (Some(arena), Some(out)) = (unsafe { arena.as_ref() }, unsafe { out.as_mut() }) else { return -1; };
    if index >= arena.num_boost_pads() { return -2; }
    let config = arena.get_boost_pad_config(index);
    let state = arena.get_boost_pad_state(index);
    *out = V3Pad { pos: config.pos.to_array(), cooldown: state.cooldown, is_big: config.is_big as u8 };
    0
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn v3_goal_scored(arena: *const Arena) -> u8 {
    unsafe { arena.as_ref() }.is_some_and(Arena::is_ball_scored) as u8
}

/// Number of active pad slots in this arena.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn v3_pad_count(arena: *const Arena) -> usize {
    unsafe { arena.as_ref() }.map_or(0, Arena::num_boost_pads)
}

/// Step `ticks` at 120 Hz. Each car mask uses touch=1, demo=2, boost=4.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn v3_step_n(arena: *mut Arena, ticks: u32, masks: *mut u32, mask_len: usize) -> i32 {
    let Some(arena) = (unsafe { arena.as_mut() }) else { return -1; };
    if masks.is_null() || mask_len < arena.num_cars() { return -2; }
    let masks = unsafe { std::slice::from_raw_parts_mut(masks, mask_len) };
    masks.fill(0);
    for _ in 0..ticks {
        for event in arena.step_tick() {
            match event {
                ArenaEvent::CarHitBall(e) => masks[e.car_idx] |= 1,
                ArenaEvent::CarHitCar(e) if e.is_demo => masks[e.bumper_car_idx] |= 2,
                ArenaEvent::CarPickupBoost(e) => masks[e.car_idx] |= 4,
                _ => {}
            }
        }
    }
    0
}
