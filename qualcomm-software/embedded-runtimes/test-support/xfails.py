#!/usr/bin/env python3

# SPDX-FileCopyrightText: Copyright 2024-2025 Arm Limited and/or its affiliates <open-source-office@arm.com>
#
# Changes from Qualcomm Technologies, Inc. are provided under the following license:
# Copyright (c) Qualcomm Technologies, Inc. and/or its subsidiaries.
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""This script will generate a list of tests where the expected result in the
source files needs to be overridden via the lit command line or environment
variables.
It can also be used to track where downstream testing diverges from
upstream, and why."""

import argparse
import os
import re
import subprocess

from enum import Enum
from typing import Callable, NamedTuple, List


class NewResult(Enum):
    """Enum storing the potential new result a test."""

    XFAILED = "FAILED"  # Replace a failure with an expected failure.
    PASSED = "PASSED"  # Replace an unexpected pass with a pass.
    EXCLUDE = "EXCLUDE"  # Exclude a test, so that it is not run at all.


class XFail(NamedTuple):
    """Class to collect information about an xfail."""

    name: str  # Name to identify the xfail.
    testnames: List[str]  # The tests to include.
    result: NewResult  # The expected result.
    project: str  # Affected project.
    variants: List[str] = None  # Affected library variants, if applicable.
    conditional: Callable = None  # A function that will test whether an xfail applies.
    issue_link: str = None  # Optional link to a GitHub issue.
    description: str = None  # Optional field for notes.


def main():
    arg_parser = argparse.ArgumentParser(
        prog="xfailgen",
        description="A script that generates lit environment variables to xfail or filter tests.",
    )
    arg_parser.add_argument(
        "--variant",
        help="For library specific projects, the variant being tested.",
    )
    arg_parser.add_argument(
        "--libc",
        help="For library specific projects, the C library that was used.",
    )
    arg_parser.add_argument(
        "--clang",
        help="Path to clang for conditional testing.",
    )
    arg_parser.add_argument(
        "--project",
        required=True,
        help="Project to generate xfails for.",
    )
    arg_parser.add_argument(
        "--output-args",
        help="Write the test lists to a file with --xfail and --xfail-not"
        "parameters, which can be read directly by lit by prefixing with @.",
    )
    args = arg_parser.parse_args()

    # Test whether there is a multilib error from -frwpi
    def check_frwpi_error():
        test_args = [
            args.clang,
            "--print-multi-directory",
            "-target",
            "arm-none-eabi",
            "-frwpi",
        ]
        p = subprocess.run(test_args, capture_output=True, check=False)
        return p.returncode != 0

    # Test whether there is a multilib warning from -mcpu=cortex-r52
    def check_r52_warning():
        test_args = [
            args.clang,
            "--print-multi-directory",
            "-target",
            "arm-none-eabi",
            "-mcpu=cortex-r52",
            "-Werror",
        ]
        p = subprocess.run(test_args, capture_output=True, check=False)
        return p.returncode != 0

    # FIXME: Eventualy it might make more sense to add a `libc` member into
    # `XFail` for more direct use depending on how many libc-specific xfails
    # are needed. But, while supporting multiple picolibc versions is new,
    # using the existing conditionals seems an unobtrusive and flexible way
    # forward.
    # Test whether picolibc is cpullvm's v1.8.12 version.
    def check_picolibc_is_v1812():
        return args.libc == 'picolibc-v1812'

    # Test whether picolibc is cpullvm's "primary" version (currently between
    # v1.8.10 and v1.8.11).
    def check_picolibc_is_primary():
        return args.libc == 'picolibc'

    xfails = [
        XFail(
            name="signal unwind picolibc",
            testnames=[
                "signal_unwind.pass.cpp",
                "unwind_leaffunction.pass.cpp",
            ],
            result=NewResult.XFAILED,
            project="libcxx",
            variants=[
                "aarch64a_tlsie",
                "aarch64a_aligned_tlsie",
                "aarch64a_aligned_nothreads",
                "aarch64a_pacret_bkey_bti_aligned_nothreads",
                "aarch64a_soft_nofp_aligned_nothreads",
                "aarch64a_soft_nofp_pacret_bti_aligned_nothreads",
                "riscv64gc_lp64d_nopic",
                "riscv64gc_lp64_nopic",
                "riscv64gc_zba_zbb_lp64d_nopic",
                "riscv64gc_zba_zbb_lp64_nopic",
                "riscv64imac_lp64_nopic",
                "riscv64imaf_zic_zfa_lp64f",
                "riscv64imc_lp64_nothreads_nopic",
            ],
            description="picolibc semihost defines kill as a stub that calls _exit(128 + sig) "
                "instead of delivering the signal to the registered handler, so signal-based "
                "unwind tests cannot run on bare-metal targets.",
        ),
        XFail(
            name="no frwpi",
            testnames=[
                "Clang :: Driver/ropi-rwpi.c",
                "Clang :: Preprocessor/arm-pic-predefines.c",
            ],
            result=NewResult.XFAILED,
            conditional=check_frwpi_error,
            project="clang",
            description="The multilib built by ATfE will generate a configuration error if -frwpi is used. Will pass if run before the multilib is installed.",
        ),
        XFail(
            name="no r52",
            testnames=[
                "Clang :: Driver/arm-fpu-selection.s",
            ],
            result=NewResult.XFAILED,
            conditional=check_r52_warning,
            project="clang",
            description="If the installed default multilib does not have a library available for -mcpu=cortex-r52, this test will fail.",
        ),
        XFail(
            name="compiler-rt rv32 z_inx extendhftf2",
            testnames=[
                "extendhftf2_test.c",
            ],
            result=NewResult.XFAILED,
            project="compiler-rt",
            variants=[
                "riscv32ima_zinx_xqci_ilp32_nopic",
                "riscv32ima_zinx_xqci_ilp32_exn_rtti_nopic",
            ],
            description="Possible QEMU zhinx bug in fneg.h/fsgnjn.h (not "
                "compiler-rt/clang/picolibc):\n"
                "(1) Only the 4th check, test__extendhftf2(-makeInf16(), "
                "0xffff..), fails. The unary '-' on a _Float16 compiles "
                "(correctly) to fneg.h; on RV32 zhinx QEMU does not flip the "
                "sign bit, so +inf (0x7c00) is used instead of -inf (0xfc00) "
                "and __extendhftf2 returns +inf (0x7fff..) vs expected -inf "
                "(0xffff..). __extendhftf2 itself is bit-correct.\n"
                "(2) Zinx-only: across all riscv32 variants only this "
                "FP-in-GPR (zhinx) one fails; hardware-FP (ilp32f/ilp32d) and "
                "library soft-float (non-zinx, incl. riscv32ima_xqci) all PASS.",
        ),
        XFail(
            name="picolibc rv32/64gc",
            testnames=[
                "math_errhandling.test",
                "test-fma.test",
                # math_errhandling.test was renamed in picolibc v1.8.12
                "test-math-errhandling.test",
            ],
            result=NewResult.XFAILED,
            project="picolibc",
            variants=[
                "riscv32gc_ilp32d",
                "riscv32ima_zinx_xqci_ilp32_nopic",
                "riscv32ima_zinx_xqci_ilp32_exn_rtti_nopic",
                "riscv64gc_lp64d_nopic",
                "riscv64gc_zba_zbb_lp64d_nopic",
                "riscv64gc_lp64_nopic",
                "riscv64gc_zba_zbb_lp64_nopic"
            ],
            description="Disable the tests for now while the issue is being fixed upstream (https://github.com/picolibc/picolibc/pull/1072).",
        ),
        XFail(
            name="picolibc_rv32imafc",
            testnames=[
                "math_errhandling.test",
                "rounding-mode.test",
                "test-fma.test",
                # math_errhandling.test and rounding-mode.test were renamed in
                # picolibc v1.8.12
                "test-math-errhandling.test",
                "test-rounding-mode.test",
            ],
            result=NewResult.XFAILED,
            project="picolibc",
            variants=[
                "riscv32imafc_ilp32f",
                "riscv32imafc_zba_zbb_ilp32f",
                "riscv32imafc_zcb_zcmp_zba_zbb_ilp32f",
                "riscv32imaf_zve32f_zvfh_zba_zbb_ilp32f_nothreads"
            ],
            description="Disable the tests for now while the issue is being fixed upstream (https://github.com/picolibc/picolibc/pull/1072).",
        ),
        XFail(
            name="picolibc_rv64imaf",
            testnames=[
                "math_errhandling.test",
                "rounding-mode.test",
                "test-fma.test",
            ],
            result=NewResult.XFAILED,
            project="picolibc",
            variants=[
                "riscv64imaf_zic_zfa_lp64f",
            ],
            description="Disable the tests for now while the issue is being fixed upstream (https://github.com/picolibc/picolibc/pull/1072).",
        ),
        XFail(
            name="picolibc v1.8.12 hello-raw",
            testnames=[
                "test-hello-raw.test",
                "test-hello-raw-no-flash.test",
            ],
            result=NewResult.EXCLUDE,
            conditional=check_picolibc_is_v1812,
            project="picolibc",
            variants=[
                "aarch64a_tlsie",
                "aarch64a_aligned_tlsie",
                "aarch64a_aligned_nothreads",
                "aarch64a_soft_nofp_tlsie",
                "aarch64a_soft_nofp_aligned_tlsie",
                "aarch64a_soft_nofp_aligned_nothreads",
                "aarch64a_soft_nofp_pacret_bti_aligned_nothreads",
                "aarch64a_pacret_bkey_bti_aligned_nothreads",
            ],
            description="picolibc's `*-raw-*` tests rely on serial port usage "
                        "to exit correctly which our existing wrappers are not "
                        "setup to handle. Exclude them for now as we aren't losing "
                        "any significant test coverage by doing so.",
        ),
        XFail(
            name="simd-unary-compiler-crash-armv7a",
            testnames=[
                "std/experimental/simd/simd.class/simd_unary.pass.cpp",
            ],
            result=NewResult.EXCLUDE,
            project="libcxx",
            variants=[
                "armv7a_soft_neon",
                "armv8_soft_neon",
            ],
            description="simd_unary.pass.cpp triggers a clang assertion failure "
                        "(ScalarizeVecOp_VSETCC: expected v1i1 type) in "
                        "LegalizeVectorTypes.cpp when compiling std::experimental::simd "
                         "on ARMv7-A/ARMv8 with NEON. Compiler bug; exclude until fixed.",
        ),
        XFail(
            name="long-double-picolibc-aarch64-riscv",
            testnames=[
                "std/strings/string.conversions/stold.pass.cpp",
                "std/strings/string.conversions/to_string.pass.cpp",
                "std/localization/locale.categories/category.monetary/locale.money.get/locale.money.get.members/get_long_double_overlong.pass.cpp",
                "std/localization/locale.categories/category.numeric/locale.nm.put/facet.num.put.members/put_long_double.hex.pass.cpp",
                "std/localization/locale.categories/category.numeric/locale.nm.put/facet.num.put.members/put_long_double.pass.cpp",
                "std/input.output/iostream.format/output.streams/ostream.formatted/ostream.inserters.arithmetic/long_double.pass.cpp",
            ],
            result=NewResult.XFAILED,
            project="libcxx",
            variants=[
                "aarch64a_tlsie",
                "aarch64a_aligned_tlsie",
                "aarch64a_aligned_nothreads",
                "aarch64a_pacret_bkey_bti_aligned_nothreads",
                "aarch64a_soft_nofp_aligned_nothreads",
                "aarch64a_soft_nofp_pacret_bti_aligned_nothreads",
                "riscv32imac_ilp32",
                "riscv32imac_ilp32_nopic",
                "riscv32imac_zba_zbb_ilp32",
                "riscv32imac_zba_zbb_ilp32_nopic",
                "riscv32imac_zcb_zcmp_ilp32_nopic",
                "riscv32imac_zcb_zcmp_zba_zbb_ilp32_nopic",
                "riscv32ima_xqci_ilp32_nopic",
                "riscv32ima_xqci_ilp32_exn_rtti_nopic",
                "riscv32ima_zinx_xqci_ilp32_exn_rtti_nopic",
                "riscv32imafc_ilp32f",
                "riscv32imafc_zba_zbb_ilp32f",
                "riscv32imafc_zcb_zcmp_zba_zbb_ilp32f",
                "riscv32gc_ilp32d",
                "riscv64gc_lp64_nopic",
                "riscv64gc_lp64d_nopic",
                "riscv64gc_zba_zbb_lp64_nopic",
                "riscv64gc_zba_zbb_lp64d_nopic",
                "riscv64imac_lp64_nopic",
                "riscv64imaf_zic_zfa_lp64f",
            ],
            description="Long double is 128-bit on AArch64 and conversion between 128-bit "
                        "types and strings is broken. On RISC-V, picolibc does not support "
                        "stdio for long doubles. ARM 32-bit is unaffected (64-bit long double).",
        ),
        XFail(
            name="aeabi-unwind-cpp-pr0-missing-arm",
            testnames=[
                "std/language.support/support.coroutines/end.to.end/",
                "std/language.support/support.coroutines/coroutine.handle/coroutine.handle.noop/",
                "std/language.support/support.coroutines/coroutine.handle/coroutine.handle.prom/",
                "extensions/libcxx/odr_signature.exceptions.sh.cpp",
            ],
            result=NewResult.EXCLUDE,
            project="libcxx",
            variants=[
                "armv8_soft_neon",
                "armv7a_soft_neon",
                "armv7a_soft_neon_aligned_nothreads",
                "armv7a_soft_nofp",
                "armv7a_soft_nofp_aligned",
                "armv7a_soft_nofp_aligned_nothreads",
                "armv7a_hard_vfpv3",
                "armv7a_hard_vfpv3_aligned_nothreads",
                "armv7m_soft_nofp",
                "armv7m_soft_nofp_nopic",
                "armv7m_hard_fpv5_d16_nopic",
            ],
            description="Tests that emit .ARM.exidx unwind tables referencing "
                        "__aeabi_unwind_cpp_pr0, which is absent in the bare-metal "
                        "semihosting runtime. Affects coroutine tests (which emit unwind "
                        "tables even with -fno-exceptions) and odr_signature.exceptions "
                        "(which mixes -fexceptions and -fno-exceptions TUs).",
        ),
        XFail(
            name="at_exit",
            testnames=[
                "std/language.support/support.start.term/quick_exit.pass.cpp",
            ],
            result=NewResult.XFAILED,
            conditional=check_picolibc_is_primary,
            project="libcxx",
            description="quick_exit, at_quick_exit, and __cxa_at_quick_exit were first added "
                        "in picolibc v1.8.12. Older versions fail with undefined symbols.",
        ),
        XFail(
            name="uchar-cuchar-xpass-picolibc",
            testnames=[
                "std/depr/depr.c.headers/uchar_h.compile.pass.cpp",
                "std/strings/c.strings/cuchar.compile.pass.cpp",
            ],
            result=NewResult.PASSED,
            project="libcxx",
            description="uchar_h and cuchar compile tests are XFAIL upstream for picolibc "
                        "(mbrtoc16 not defined), but picolibc does define mbrtoc16/c16rtomb "
                        "so they pass on all our bare-metal variants. Suppress XPASS.",
        ),
        XFail(
            name="cas-non-power-of-2-no-generic-atomic",
            testnames=[
                "std/atomics/atomics.types.generic/cas_non_power_of_2.pass.cpp",
            ],
            result=NewResult.EXCLUDE,
            project="libcxx",
            variants=[
                "armv8_soft_neon",
                "armv7a_soft_neon",
                "armv7a_soft_neon_aligned_nothreads",
                "armv7a_soft_nofp",
                "armv7a_soft_nofp_aligned",
                "armv7a_soft_nofp_aligned_nothreads",
                "armv7a_hard_vfpv3",
                "armv7a_hard_vfpv3_aligned_nothreads",
                "armv7m_soft_nofp",
                "armv7m_soft_nofp_nopic",
                "armv7m_hard_fpv5_d16_nopic",
                "riscv32imac_ilp32",
                "riscv32imac_ilp32_nopic",
                "riscv32imac_zba_zbb_ilp32",
                "riscv32imac_zba_zbb_ilp32_nopic",
                "riscv32imac_zcb_zcmp_ilp32_nopic",
                "riscv32imac_zcb_zcmp_zba_zbb_ilp32_nopic",
                "riscv32imafc_ilp32f",
                "riscv32imafc_zba_zbb_ilp32f",
                "riscv32imafc_zcb_zcmp_zba_zbb_ilp32f",
            ],
            description="cas_non_power_of_2.pass.cpp tests atomic operations on structs of "
                        "sizes 3, 5, and 6 bytes, which require the generic (unsized) libcalls "
                        "__atomic_load / __atomic_compare_exchange.  These lock-based fallbacks "
                        "are not provided by libclang_rt.builtins.a on our bare-metal ARM and "
                        "RISCV32 targets.",
        ),
        XFail(
            name="simd-riscv32",
            testnames=[
                "std/experimental/simd/",
            ],
            result=NewResult.EXCLUDE,
            project="libcxx",
            variants=[
                "riscv32gc_ilp32d",
                "riscv32imac_ilp32",
                "riscv32imac_ilp32_nopic",
                "riscv32imac_zba_zbb_ilp32",
                "riscv32imac_zba_zbb_ilp32_nopic",
                "riscv32imac_zcb_zcmp_ilp32_nopic",
                "riscv32imac_zcb_zcmp_zba_zbb_ilp32_nopic",
                "riscv32ima_xqci_ilp32_nopic",
                "riscv32ima_xqci_ilp32_exn_rtti_nopic",
                "riscv32ima_zinx_xqci_ilp32_exn_rtti_nopic",
                "riscv32imafc_ilp32f",
                "riscv32imafc_zba_zbb_ilp32f",
                "riscv32imafc_zcb_zcmp_zba_zbb_ilp32f",
            ],
            description="std::experimental::simd is not implemented in libc for RISCV32 "
                        "targets. The tests fail to compile because the <experimental/simd> "
                         "header does not provide the required specialisations for RISCV32.",
        ),
        XFail(
            name="cmath-soft-float-precision",
            testnames=[
                "std/numerics/c.math/cmath.pass.cpp",
            ],
            result=NewResult.XFAILED,
            project="libcxx",
            variants=[
                "riscv32imac_ilp32",
                "riscv32imac_ilp32_nopic",
                "riscv32imac_zba_zbb_ilp32",
                "riscv32imac_zba_zbb_ilp32_nopic",
                "riscv32imac_zcb_zcmp_ilp32_nopic",
                "riscv32imac_zcb_zcmp_zba_zbb_ilp32_nopic",
                "riscv32ima_xqci_ilp32_nopic",
                "riscv32ima_xqci_ilp32_exn_rtti_nopic",
                "riscv64imac_lp64_nopic",
                "aarch64a_soft_nofp_aligned_nothreads",
                "aarch64a_soft_nofp_pacret_bti_aligned_nothreads",
            ],
            description="cmath.pass.cpp fails on soft-float builds where std::sqrt(long double) "
                        "gives incorrect results. The 3-argument std::hypot precision assertion "
                        "fails because it relies on sqrt(2) being accurate."
                        "soft-nofp builds and RISC-V variants without the F (single-precision "
                        "float) extension.",
        ),
        XFail(
            name="string-replace-oom-riscv64",
            testnames=[
                "std/strings/basic.string/string.modifiers/string_replace/size_size_string_size_size.pass.cpp",
            ],
            result=NewResult.XFAILED,
            project="libcxx",
            variants=[
                "riscv64gc_lp64_nopic",
                "riscv64gc_lp64d_nopic",
                "riscv64gc_zba_zbb_lp64_nopic",
                "riscv64gc_zba_zbb_lp64d_nopic",
                "riscv64imac_lp64_nopic",
                "riscv64imaf_zic_zfa_lp64f",
            ],
            description="The string replace test exits with code 1 on riscv64 "
                "bare-metal QEMU targets. The cause is unknown; riscv32 variants "
                "pass.",
        ),
        XFail(
            name="no-c8rtomb-verify-picolibc",
            testnames=[
                "std/strings/c.strings/no_c8rtomb_mbrtoc8.verify.cpp",
            ],
            result=NewResult.EXCLUDE,
            project="libcxx",
            description="Picolibc provides c8rtomb/mbrtoc8, so the verify test's expected "
                        "errors ('no member named c8rtomb') do not fire. Exclude since the "
                        "test premise does not apply to picolibc targets.",
        ),
        XFail(
            name="emulated crash signals",
            testnames=[
                "aarch64/emupac.c",
            ],
            result=NewResult.XFAILED,
            project="compiler-rt",
            variants=[
                "aarch64a_tlsie",
                "aarch64a_aligned_tlsie",
                "aarch64a_aligned_nothreads",
                "aarch64a_pacret_bkey_bti_aligned_nothreads",
                "aarch64a_soft_nofp_tlsie",
                "aarch64a_soft_nofp_aligned_tlsie",
                "aarch64a_soft_nofp_aligned_nothreads",
                "aarch64a_soft_nofp_pacret_bti_aligned_nothreads",
            ],
            description="QEMU does not deliver crash signals. The emupac test uses "
                "%expect_crash which requires the OS to deliver a signal back to the "
                "test runner when PAC authentication fails. QEMU semihosting does not "
                "support this capability. This test is also xfailed in the ATfE "
                "toolchain (arm/arm-toolchain) for the same reason.",
        ),
        XFail(
            name="sme-string-test missing cxx headers",
            testnames=[
                "sme-string-test.cpp",
            ],
            result=NewResult.XFAILED,
            project="compiler-rt",
            variants=[
                "aarch64a_soft_nofp_tlsie",
                "aarch64a_soft_nofp_aligned_tlsie",
            ],
            description="The test fails to compile because the 'cassert' header is not "
                "found. This variant has ENABLE_CXX_LIBS=OFF so libcxx headers are not "
                "installed in the sysroot. ATfE does not encounter this failure because "
                "their aarch64a_soft_nofp variant has ENABLE_CXX_LIBS=ON.",
        ),
    ]

    tests_to_xfail = []
    tests_to_upass = []
    tests_to_exclude = []

    for xfail in xfails:
        if args.project != xfail.project:
            continue
        if xfail.variants is not None:
            if args.variant is None:
                raise ValueError(
                    f"--variant must be specified for project {args.project}"
                )
            if args.variant not in xfail.variants:
                continue
        if xfail.conditional is not None:
            if not xfail.conditional():
                continue
        if xfail.result == NewResult.XFAILED:
            tests_to_xfail.extend(xfail.testnames)
        elif xfail.result == NewResult.PASSED:
            tests_to_upass.extend(xfail.testnames)
        elif xfail.result == NewResult.EXCLUDE:
            tests_to_exclude.extend(xfail.testnames)

    tests_to_xfail.sort()
    tests_to_upass.sort()
    tests_to_exclude.sort()

    if args.output_args:
        os.makedirs(os.path.dirname(args.output_args), exist_ok=True)
        with open(args.output_args, "w", encoding="utf-8") as f:
            if len(tests_to_xfail) > 0:
                # --xfail and --xfail-not expect a comma separated list of test names.
                f.write("--xfail=")
                f.write(";".join(tests_to_xfail))
                f.write("\n")
            if len(tests_to_upass) > 0:
                f.write("--xfail-not=")
                f.write(";".join(tests_to_upass))
                f.write("\n")
            if len(tests_to_exclude) > 0:
                # --filter-out expects a regular expression to match any test names.
                escaped_testnames = [
                    re.escape(testname) for testname in tests_to_exclude
                ]
                f.write("--filter-out=")
                f.write("|".join(escaped_testnames))
                f.write("\n")
        print(f"xfail list written to {args.output_args}")
    else:
        if len(tests_to_xfail) > 0:
            print("xfailed tests:")
            for testname in tests_to_xfail:
                print(testname)
        if len(tests_to_upass) > 0:
            print("xfail removed from tests:")
            for testname in tests_to_upass:
                print(testname)
        if len(tests_to_exclude) > 0:
            print("excluded tests:")
            for testname in tests_to_exclude:
                print(testname)


if __name__ == "__main__":
    main()
