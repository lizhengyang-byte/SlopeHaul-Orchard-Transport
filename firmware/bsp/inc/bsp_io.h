/* BSP: 开关量/模拟量与功率输出。急停双通道、限位、门限位、张力、温度。 */
#ifndef BSP_IO_H
#define BSP_IO_H
#include <stdbool.h>
#include <stdint.h>

typedef struct {
    bool estop_a;
    bool estop_b;
    bool limit_up;
    bool limit_down;
    bool door_closed;
} bsp_di_t;

void BspIoInit(void);
bsp_di_t BspIoReadDi(void);
float BspIoReadTensionN(void);   /* 4-20 mA 张力传感器，0..20 kN */
float BspIoReadMotorTempC(void);
void BspIoSetContactor(bool k1, bool k2);   /* 主回路双接触器 */
void BspIoSetBrakeRelease(bool release);    /* 48 V 松闸 */
void BspIoSetBeacon(bool on);
bool BspIoEstopDiscrepancy(const bsp_di_t *di, uint32_t window_ms);

#endif
