// Copyright (c) Qualcomm Technologies, Inc. and/or its subsidiaries.
// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

// DEFINE: %{cflags} = -g -O0 -nostdlib -fuse-ld=eld -Wl,-e,main
// DEFINE: %{lldb-inspect} = %lldb --batch \
// DEFINE:   -o "image lookup -n main" \
// DEFINE:   -o "breakpoint set --name add" \
// DEFINE:   -o "disassemble --name add --count 4" \
// DEFINE:   -o "target variable global_value" 
// DEFINE: %{check} = FileCheck %s --implicit-check-not=error: --implicit-check-not="<unknown>" --implicit-check-not="<invalid>"

// RUN: %clang %{target-arm} %{cflags} "%s" -o "%t-arm.elf"
// RUN: %{lldb-inspect} "%t-arm.elf" 2>&1 | %{check}
// RUN: %clang %{target-aarch64} %{cflags} "%s" -o "%t-aarch64.elf"
// RUN: %{lldb-inspect} "%t-aarch64.elf" 2>&1 | %{check}
// RUN: %clang %{target-riscv32} %{cflags} "%s" -o "%t-riscv32.elf"
// RUN: %{lldb-inspect} "%t-riscv32.elf" 2>&1 | %{check}
// RUN: %clang %{target-riscv32-xqci} %{cflags} "%s" -o "%t-riscv32-xqci.elf"
// RUN: %{lldb-inspect} "%t-riscv32-xqci.elf" 2>&1 | %{check}
// RUN: %clang %{target-riscv64} %{cflags} "%s" -o "%t-riscv64.elf"
// RUN: %{lldb-inspect} "%t-riscv64.elf" 2>&1 | %{check}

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
