/* CubeMX 生成的 main.c 里填入：MX_* 初始化后调用 AppInit，再启动调度器。 */
#include "app_tasks.h"
#include "main.h"

int main(void) {
    HAL_Init();
    SystemClock_Config();      /* 400 MHz，见 board/cubemx_setup.md */
    MX_GPIO_Init();
    MX_FDCAN1_Init();
    MX_IWDG_Init();
    MX_ADC1_Init();
    MX_USART3_UART_Init();

    AppInit();
    if (AppStart() != 0) {
        Error_Handler();
    }
    for (;;) { }
}
