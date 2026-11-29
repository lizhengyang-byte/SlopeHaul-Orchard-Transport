/* BSP: 标定参数区（Flash 扇区 7）。上电 Load，标定后 Save。 */
#ifndef BSP_FLASH_H
#define BSP_FLASH_H
#include "slh_params.h"

int BspParamsLoad(slh_params_t *out);   /* 0 = 读到有效参数；<0 = 未写过/损坏 */
int BspParamsSave(const slh_params_t *in); /* 0 = 写入并回读一致 */

#endif
