CC ?= gcc
CFLAGS ?= -std=c11 -O2 -Wall -Wextra -Werror -Icore/inc
LDLIBS ?= -lm
CORE_SRC := core/src/slh_can.c core/src/slh_fault.c core/src/slh_supervisor.c core/src/slh_winch.c core/src/slh_params.c
OUT := build

.PHONY: test clean arm

test: $(OUT)/test_core
	./$(OUT)/test_core

$(OUT)/test_core: test/test_core.c $(CORE_SRC) | $(OUT)
	$(CC) $(CFLAGS) $^ -o $@ $(LDLIBS)

$(OUT):
	mkdir -p $(OUT)

# 交叉编译：需 arm-none-eabi-gcc（ST-LINK 烧录，见 docs/ops/P2_固件烧录与台架标定.md）
arm:
	@command -v arm-none-eabi-gcc >/dev/null || { echo "arm-none-eabi-gcc 未安装，跳过"; exit 0; }
	arm-none-eabi-gcc -std=c11 -mcpu=cortex-m7 -mthumb -mfpu=fpv5-d16 -mfloat-abi=hard \
	  -O2 -Wall -Icore/inc -Ibsp/inc -c $(CORE_SRC)

clean:
	rm -rf $(OUT)
