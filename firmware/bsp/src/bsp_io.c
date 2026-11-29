#include "bsp_io.h"

#include "main.h"
#include <math.h>

#define TENSION_SENSE_OHM 150.0f   /* 4-20 mA 转 0.6-3.0 V 采样电阻 */
#define ADC_VREF 3.3f
#define ADC_FULL 4095.0f
#define TENSION_FS_N 20000.0f
#define ESTOP_DISCREPANCY_MS 20u

static uint32_t s_disagree_ms;

void BspIoInit(void) {
    BspIoSetContactor(false, false);
    BspIoSetBrakeRelease(false);
    BspIoSetBeacon(false);
    s_disagree_ms = 0u;
}

bsp_di_t BspIoReadDi(void) {
    bsp_di_t d;
    d.estop_a = HAL_GPIO_ReadPin(ESTOP_A_GPIO_Port, ESTOP_A_Pin) == GPIO_PIN_SET;
    d.estop_b = HAL_GPIO_ReadPin(ESTOP_B_GPIO_Port, ESTOP_B_Pin) == GPIO_PIN_SET;
    d.limit_up = HAL_GPIO_ReadPin(LIM_UP_GPIO_Port, LIM_UP_Pin) == GPIO_PIN_SET;
    d.limit_down = HAL_GPIO_ReadPin(LIM_DN_GPIO_Port, LIM_DN_Pin) == GPIO_PIN_SET;
    d.door_closed = HAL_GPIO_ReadPin(DOOR_GPIO_Port, DOOR_Pin) == GPIO_PIN_SET;
    return d;
}

bool BspIoEstopDiscrepancy(const bsp_di_t *di, uint32_t window_ms) {
    if (!di) return true;
    if (di->estop_a != di->estop_b) {
        s_disagree_ms += window_ms;
    } else {
        s_disagree_ms = 0u;
    }
    return s_disagree_ms >= ESTOP_DISCREPANCY_MS;
}

static float adc_volts(uint32_t channel) {
    HAL_ADC_Start(&hadc1);
    if (HAL_ADC_PollForConversion(&hadc1, 2u) != HAL_OK) return 0.0f;
    uint32_t raw = HAL_ADC_GetValue(&hadc1);
    return ((float)raw / ADC_FULL) * ADC_VREF;
}

float BspIoReadTensionN(void) {
    float v = adc_volts(ADC_CHANNEL_1);
    float ma = (v / TENSION_SENSE_OHM) * 1000.0f;
    float n = ((ma - 4.0f) / 16.0f) * TENSION_FS_N;
    if (n < 0.0f) n = 0.0f;
    if (n > TENSION_FS_N) n = TENSION_FS_N;
    return n;
}

float BspIoReadMotorTempC(void) {
    /* PT100 三线 + 运放，0..100 ℃ 对应 0..3.0 V，标定点在整定表里改 */
    float v = adc_volts(ADC_CHANNEL_2);
    return v * (100.0f / 3.0f);
}

void BspIoSetContactor(bool k1, bool k2) {
    HAL_GPIO_WritePin(K1_GPIO_Port, K1_Pin, k1 ? GPIO_PIN_SET : GPIO_PIN_RESET);
    HAL_GPIO_WritePin(K2_GPIO_Port, K2_Pin, k2 ? GPIO_PIN_SET : GPIO_PIN_RESET);
}

void BspIoSetBrakeRelease(bool release) {
    HAL_GPIO_WritePin(BRK_GPIO_Port, BRK_Pin, release ? GPIO_PIN_SET : GPIO_PIN_RESET);
}

void BspIoSetBeacon(bool on) {
    HAL_GPIO_WritePin(BEACON_GPIO_Port, BEACON_Pin, on ? GPIO_PIN_SET : GPIO_PIN_RESET);
}
