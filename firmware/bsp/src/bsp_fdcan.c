#include "bsp_fdcan.h"

#include "main.h"
#include <string.h>

#define RING_N 32u

typedef struct {
    uint32_t id;
    uint8_t data[8];
} can_slot_t;

static volatile can_slot_t s_ring[RING_N];
static volatile uint32_t s_head; /* ISR 写 */
static volatile uint32_t s_tail; /* 任务读 */
static volatile uint32_t s_busoff;
static volatile uint32_t s_drop;

extern FDCAN_HandleTypeDef hfdcan1;

void BspCanInit(void) {
    FDCAN_FilterTypeDef f = {0};
    f.IdType = FDCAN_STANDARD_ID;
    f.FilterIndex = 0u;
    f.FilterType = FDCAN_FILTER_MASK;
    f.FilterConfig = FDCAN_FILTER_TO_RXFIFO0;
    f.FilterID1 = 0x180u; /* 掩掉低 4 位，收 0x180..0x18F */
    f.FilterID2 = 0x7F0u;
    HAL_FDCAN_ConfigFilter(&hfdcan1, &f);

    f.FilterIndex = 1u;
    f.FilterID1 = 0x200u;
    HAL_FDCAN_ConfigFilter(&hfdcan1, &f);

    f.FilterIndex = 2u;
    f.FilterID1 = 0x300u;
    f.FilterID2 = 0x7FFu;
    HAL_FDCAN_ConfigFilter(&hfdcan1, &f);

    HAL_FDCAN_ConfigGlobalFilter(&hfdcan1, FDCAN_REJECT, FDCAN_REJECT,
                                 FDCAN_REJECT_REMOTE, FDCAN_REJECT_REMOTE);
    HAL_FDCAN_Start(&hfdcan1);
    HAL_FDCAN_ActivateNotification(&hfdcan1, FDCAN_IT_RX_FIFO0_NEW_MESSAGE | FDCAN_IT_BUS_OFF, 0u);
    s_head = s_tail = 0u;
}

int BspCanSend(uint32_t id, const uint8_t data[8]) {
    FDCAN_TxHeaderTypeDef tx = {0};
    tx.Identifier = id;
    tx.IdType = FDCAN_STANDARD_ID;
    tx.TxFrameType = FDCAN_DATA_FRAME;
    tx.DataLength = FDCAN_DLC_BYTES_8;
    tx.ErrorStateIndicator = FDCAN_ESI_ACTIVE;
    tx.BitRateSwitch = FDCAN_BRS_OFF;
    tx.FDFormat = FDCAN_CLASSIC_CAN;
    tx.TxEventFifoControl = FDCAN_NO_TX_EVENTS;
    tx.MessageMarker = 0u;
    return (HAL_FDCAN_AddMessageToTxFifoQ(&hfdcan1, &tx, (uint8_t *)data) == HAL_OK) ? 0 : -1;
}

int BspCanPop(uint32_t *id, uint8_t data[8]) {
    if (s_tail == s_head) return -1;
    uint32_t t = s_tail;
    *id = s_ring[t].id;
    memcpy(data, (const void *)s_ring[t].data, 8);
    s_tail = (t + 1u) % RING_N;
    return 0;
}

uint32_t BspCanBusOffCount(void) { return s_busoff; }
uint32_t BspCanRxDropCount(void) { return s_drop; }

/* HAL 回调（弱符号覆盖）：只搬运，不做业务判断。 */
void HAL_FDCAN_RxFifo0Callback(FDCAN_HandleTypeDef *h, uint32_t RxFifo0ITs) {
    if ((RxFifo0ITs & FDCAN_IT_RX_FIFO0_NEW_MESSAGE) == 0u) return;
    FDCAN_RxHeaderTypeDef rx;
    uint8_t buf[8];
    if (HAL_FDCAN_GetRxMessage(h, FDCAN_RX_FIFO0, &rx, buf) != HAL_OK) return;
    if (rx.IdType != FDCAN_STANDARD_ID) return;
    uint32_t h2 = (s_head + 1u) % RING_N;
    if (h2 == s_tail) { s_drop++; return; }
    s_ring[s_head].id = rx.Identifier;
    memcpy((void *)s_ring[s_head].data, buf, 8);
    s_head = h2;
}

void HAL_FDCAN_ErrorStatusCallback(FDCAN_HandleTypeDef *h, uint32_t ErrorStatusITs) {
    if (ErrorStatusITs & FDCAN_IT_BUS_OFF) {
        s_busoff++;
        HAL_FDCAN_Stop(h);
        HAL_FDCAN_Start(h); /* 自动恢复，恢复次数上报给应用层判定 */
    }
}
