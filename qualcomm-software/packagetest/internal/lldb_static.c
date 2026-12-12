// RUN: %clang %{target-arm} -g -O0 -nostdlib -fuse-ld=eld -Wl,-e,main "%s" -o "%t-arm.elf"
// RUN: %lldb --no-lldbinit --batch \
// RUN:   -o 'target create "%t-arm.elf"' \
// RUN:   -o "image lookup -n main" \
// RUN:   -o "breakpoint set --name add" \
// RUN:   -o "disassemble --name add --count 4" \
// RUN:   -o "target variable global_value" \
// RUN:   2>&1 | FileCheck %s --implicit-check-not=error: --implicit-check-not="<unknown>" --implicit-check-not="<invalid>"
// RUN: %clang %{target-aarch64} -g -O0 -nostdlib -fuse-ld=eld -Wl,-e,main "%s" -o "%t-aarch64.elf"
// RUN: %lldb --no-lldbinit --batch \
// RUN:   -o 'target create "%t-aarch64.elf"' \
// RUN:   -o "image lookup -n main" \
// RUN:   -o "breakpoint set --name add" \
// RUN:   -o "disassemble --name add --count 4" \
// RUN:   -o "target variable global_value" \
// RUN:   2>&1 | FileCheck %s --implicit-check-not=error: --implicit-check-not="<unknown>" --implicit-check-not="<invalid>"
// RUN: %clang %{target-riscv32} -g -O0 -nostdlib -fuse-ld=eld -Wl,-e,main "%s" -o "%t-riscv32.elf"
// RUN: %lldb --no-lldbinit --batch \
// RUN:   -o 'target create "%t-riscv32.elf"' \
// RUN:   -o "image lookup -n main" \
// RUN:   -o "breakpoint set --name add" \
// RUN:   -o "disassemble --name add --count 4" \
// RUN:   -o "target variable global_value" \
// RUN:   2>&1 | FileCheck %s --implicit-check-not=error: --implicit-check-not="<unknown>" --implicit-check-not="<invalid>"
// RUN: %clang %{target-riscv32-xqci} -g -O0 -nostdlib -fuse-ld=eld -Wl,-e,main "%s" -o "%t-riscv32-xqci.elf"
// RUN: %lldb --no-lldbinit --batch \
// RUN:   -o 'target create "%t-riscv32-xqci.elf"' \
// RUN:   -o "image lookup -n main" \
// RUN:   -o "breakpoint set --name add" \
// RUN:   -o "disassemble --name add --count 4" \
// RUN:   -o "target variable global_value" \
// RUN:   2>&1 | FileCheck %s --implicit-check-not=error: --implicit-check-not="<unknown>" --implicit-check-not="<invalid>"
// RUN: %clang %{target-riscv64} -g -O0 -nostdlib -fuse-ld=eld -Wl,-e,main "%s" -o "%t-riscv64.elf"
// RUN: %lldb --no-lldbinit --batch \
// RUN:   -o 'target create "%t-riscv64.elf"' \
// RUN:   -o "image lookup -n main" \
// RUN:   -o "breakpoint set --name add" \
// RUN:   -o "disassemble --name add --count 4" \
// RUN:   -o "target variable global_value" \
// RUN:   2>&1 | FileCheck %s --implicit-check-not=error: --implicit-check-not="<unknown>" --implicit-check-not="<invalid>"

// Inspect debug information in an embedded ELF without launching a process.
// This test does not require QEMU, semihosting, or target runtime libraries.

// CHECK: 1 match found
// CHECK: Summary: {{.*}}main
// CHECK: (lldb) breakpoint set --name add
// CHECK-NEXT: Breakpoint 1: where = {{.*}}add{{.*}}, address = 0x{{[0-9a-fA-F]+}}
// CHECK: (lldb) disassemble --name add --count 4
// CHECK-NEXT: {{.*}}`add:
// CHECK-NEXT: {{.*}}[0x{{[0-9a-fA-F]+}}] <+0>: {{[a-z][a-z0-9.]*}}
// CHECK: (lldb) target variable global_value
// CHECK-NEXT: (int) global_value = 42

int global_value = 42;

__attribute__((noinline))
int add(int a, int b)
{
    return a + b;
}

int main(void)
{
    return add(global_value, 20);
}
