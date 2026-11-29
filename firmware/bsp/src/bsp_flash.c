/* BSP: 参数区读写（H7 Flash 扇区 7，128 KB）。写入前整扇区擦除，写入后回读校验。 */
#include "bsp_flash.h"

#include "main.h"
#include "slh_can.h"
#include "slh_params.h"

#include <string.h>

#define PROG_WORD 32u /* H7 256-bit flash word */
#define PARAM_BUF 64u

int BspParamsLoad(slh_params_t *out) {
    if (!out) return -1;
    const uint8_t *raw = (const uint8_t *)SLH_PARAMS_ADDR;
    return slh_params_unpack(raw, SLH_PARAMS_LEN, out);
}

int BspParamsSave(const slh_params_t *in) {
    if (!in) return -1;
    static uint8_t buf[PARAM_BUF] __attribute__((aligned(32)));
    memset(buf, 0xFF, sizeof(buf));
    if (slh_params_pack(in, buf) != 0) return -1;

    FLASH_EraseInitTypeDef er = {0};
    er.TypeErase = FLASH_TYPEERASE_SECTORS;
    er.Banks = FLASH_BANK_2;
    er.Sector = FLASH_SECTOR_7;
    er.NbSectors = 1u;
    er.VoltageRange = FLASH_VOLTAGE_RANGE_3;

    uint32_t err = 0u;
    HAL_FLASH_Unlock();
    if (HAL_FLASHEx_Erase(&er, &err) != HAL_OK) {
        HAL_FLASH_Lock();
        return -2;
    }
    for (uint32_t off = 0; off < PARAM_BUF; off += PROG_WORD) {
        if (HAL_FLASH_Program(FLASH_TYPEPROGRAM_FLASHWORD, SLH_PARAMS_ADDR + off,
                              (uint32_t)(uintptr_t)(buf + off)) != HAL_OK) {
            HAL_FLASH_Lock();
            return -3;
        }
    }
    HAL_FLASH_Lock();

    slh_params_t chk;
    int rc = BspParamsLoad(&chk);
    if (rc != 0) return -4;
    if (memcmp(&chk, in, sizeof(slh_params_t)) != 0) return -5;
    return 0;
}
