/* BSP: FDCAN1 收发（STM32H743 + HAL）。中断只做搬运，解析放到任务里。 */
#ifndef BSP_FDCAN_H
#define BSP_FDCAN_H
#include <stdint.h>

void BspCanInit(void);
int BspCanSend(uint32_t id, const uint8_t data[8]);
int BspCanPop(uint32_t *id, uint8_t data[8]); /* 0 = 取到一帧，-1 = 空 */
uint32_t BspCanBusOffCount(void);
uint32_t BspCanRxDropCount(void);

#endif
