#include "slh_fault.h"
#include <stddef.h>

static const slh_fault_def_t TABLE[] = {
    {1001u, SLH_SEV_CRITICAL, 1u, "E-STOP pressed"},
    {1002u, SLH_SEV_CRITICAL, 1u, "overspeed governor tripped"},
    {1003u, SLH_SEV_CRITICAL, 1u, "rope break / slack beyond limit"},
    {1101u, SLH_SEV_ERROR, 0u, "winch brake not released"},
    {1102u, SLH_SEV_ERROR, 1u, "winch overtemperature"},
    {1103u, SLH_SEV_ERROR, 1u, "tension cell out of range"},
    {1201u, SLH_SEV_ERROR, 1u, "drive motor overcurrent"},
    {1202u, SLH_SEV_WARN, 0u, "motor temperature high, derate"},
    {1301u, SLH_SEV_ERROR, 0u, "battery cell imbalance"},
    {1302u, SLH_SEV_WARN, 0u, "battery low, RTL"},
    {1401u, SLH_SEV_ERROR, 0u, "camera depth frame lost"},
    {1402u, SLH_SEV_WARN, 0u, "RTK fix degraded"},
    {1501u, SLH_SEV_WARN, 0u, "payload near limit"},
    {1502u, SLH_SEV_ERROR, 1u, "payload over limit"},
    {2001u, SLH_SEV_ERROR, 0u, "command heartbeat lost"},
    {2101u, SLH_SEV_ERROR, 0u, "attitude deviation over limit"},
    {2002u, SLH_SEV_ERROR, 0u, "CAN bus-off"},
    {2201u, SLH_SEV_ERROR, 0u, "cabinet overtemperature"},
    {9001u, SLH_SEV_CRITICAL, 1u, "unknown critical fault"},
};

static const size_t TABLE_N = sizeof(TABLE) / sizeof(TABLE[0]);

const slh_fault_def_t *slh_fault_table(size_t *count) {
    if (count) *count = TABLE_N;
    return TABLE;
}

const slh_fault_def_t *slh_fault_find(uint16_t code) {
    for (size_t i = 0; i < TABLE_N; ++i) {
        if (TABLE[i].code == code) return &TABLE[i];
    }
    return NULL;
}

uint32_t slh_fault_code_mask(uint16_t code) {
    for (size_t i = 0; i < TABLE_N; ++i) {
        if (TABLE[i].code == code) return (uint32_t)1u << i;
    }
    return 0u;
}

void slh_fault_raise(slh_fault_reg_t *reg, uint16_t code) {
    if (!reg) return;
    uint32_t mask = slh_fault_code_mask(code);
    if (mask == 0u) mask = slh_fault_code_mask(9001u);
    reg->bits |= mask;
}

bool slh_fault_clear(slh_fault_reg_t *reg, uint16_t code, bool operator_ack) {
    if (!reg) return false;
    const slh_fault_def_t *def = slh_fault_find(code);
    if (!def) return false;
    if (def->latch && !operator_ack) return false;
    reg->bits &= ~slh_fault_code_mask(code);
    return true;
}

int slh_fault_highest(const slh_fault_reg_t *reg) {
    int worst = -1;
    if (!reg) return worst;
    for (size_t i = 0; i < TABLE_N; ++i) {
        if (reg->bits & ((uint32_t)1u << i)) {
            if (worst < (int)TABLE[i].sev) worst = (int)TABLE[i].sev;
        }
    }
    return worst;
}

bool slh_fault_any_critical(const slh_fault_reg_t *reg) {
    return slh_fault_highest(reg) >= (int)SLH_SEV_CRITICAL;
}
