#pragma once
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct V3Arena V3Arena;
typedef struct V3Phys {
    float pos[3], vel[3], ang_vel[3], forward[3], right[3], up[3];
} V3Phys;
typedef struct V3Car {
    V3Phys phys;
    float boost;
    uint8_t is_on_ground, is_demoed, has_flip_or_jump, team;
    uint8_t has_jumped, has_double_jumped, has_flipped;
    float air_time_since_jump;
} V3Car;
typedef struct V3Pad {
    float pos[3], cooldown;
    uint8_t is_big;
} V3Pad;
int32_t v3_init(const char* mesh_path);
V3Arena* v3_create_soccar(void);
void v3_destroy(V3Arena* arena);
int32_t v3_add_car(V3Arena* arena, uint8_t team);
int32_t v3_reset_kickoff(V3Arena* arena, uint64_t seed);
int32_t v3_reset_curriculum(V3Arena* arena, uint64_t seed, uint8_t mode);
int32_t v3_set_controls(V3Arena* arena, size_t index, const float values[8]);
uint32_t v3_step(V3Arena* arena);
int32_t v3_car(const V3Arena* arena, size_t index, V3Car* out);
int32_t v3_ball(const V3Arena* arena, V3Phys* out);
int32_t v3_pad(const V3Arena* arena, size_t index, V3Pad* out);
uint8_t v3_goal_scored(const V3Arena* arena);
size_t v3_pad_count(const V3Arena* arena);
int32_t v3_step_n(V3Arena* arena, uint32_t ticks, uint32_t* masks, size_t mask_len);
#ifdef __cplusplus
}
#endif
