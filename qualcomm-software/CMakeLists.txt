#
# Copyright (c) 2022-2025, Arm Limited and affiliates.
#
# Part of the Arm Toolchain project, under the Apache License v2.0 with LLVM Exceptions.
# See https://llvm.org/LICENSE.txt for license information.
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
#
# Changes from Qualcomm Technologies, Inc. are provided under the following license:
# Copyright (c) Qualcomm Technologies, Inc. and/or its subsidiaries.
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
#

# How to use this file
#
# Recent versions of the following tools are pre-requisites:
# * A toolchain such as gcc & binutils
# * cmake
# * meson
# * ninja
# * python3
# * make and qemu to run tests
#
# Commands to build:
#   mkdir build
#   cd build
#   cmake .. -GNinja -DFETCHCONTENT_QUIET=OFF
#   ninja
#   ninja check-llvm-toolchain
#
# To make it easy to get started, the above command checks out
# the picolibc Git repos automatically.
#
# If the repos are checked out automatically then cmake will fetch the
# latest changes and check them out every time it runs. To disable this
# behaviour run:
#   cmake . -DFETCHCONTENT_FULLY_DISCONNECTED=ON
#
# If you prefer you can check out and patch the repos manually and use those:
#   mkdir repos
#   git -C repos clone https://github.com/picolibc/picolibc.git
#   git -C repos/picolibc am -k $PWD/patches/picolibc/*.patch
#   mkdir build
#   cd build
#   cmake .. -GNinja -DFETCHCONTENT_SOURCE_DIR_PICOLIBC=../repos/picolibc
#   ninja
#   ninja check-llvm-toolchain
#
# To install the toolchain run:
#   cmake . --install-prefix /absolute/path/to/install/directory
#   ninja install-llvm-toolchain
#
#
# This file is designed to be used in a way that will be familiar to
# LLVM developers. Targets like clang and check-all can be built as usual.
# In addition there are targets to build picolibc & runtimes variants.
#
#
# When building the toolchain repeatedly, the most time-consuming part
# can be building the libraries since each one is configured separately.
# To work around this, the variants that get built can be limited using
# the LLVM_TOOLCHAIN_LIBRARY_VARIANTS option e.g.:
#   cmake . '-DLLVM_TOOLCHAIN_LIBRARY_VARIANTS=aarch64;armv6m_soft_nofp'


# CONFIGURE_HANDLED_BY_BUILD was introduced in CMake 3.20 and it
# greatly speeds up incremental builds.
cmake_minimum_required(VERSION 3.20)

option(
    PREBUILT_TARGET_LIBRARIES
    "Target libraries are prebuilt so no need to build them"
)
set(
    PREBUILT_TARGET_LIBRARIES_INFO_DIR
    "${CMAKE_CURRENT_BINARY_DIR}/copied-library-info" CACHE STRING
    "Directory where supplemental information about the prebuilt libraries
    (licenses, revisions) can be found."
)
set(TARGET_LIBRARIES_DIR
    "lib/clang-runtimes" CACHE STRING
    "Directory containing the target libraries."
)
set(LLVM_TOOLCHAIN_MULTILIB_JSON
    "${CMAKE_CURRENT_SOURCE_DIR}/embedded-multilib/json/multilib.json" CACHE STRING
    "JSON file defining the multilib."
)
set(LLVM_TOOLCHAIN_LIBRARY_VARIANTS
    "all" CACHE STRING
    "Build only the specified library variants, or \"all\"."
)
option(
    LIBS_DEPEND_ON_TOOLS
    "Automatically ensure tools like clang are up to date before building libraries.
    Set this to OFF if you're working on the libraries and want to avoid rebuilding
    the tools every time you update llvm-project."
    ON
)
option(
    LIBS_USE_COMPILER_LAUNCHER
    "Pass CMAKE_C_COMPILER_LAUNCHER and CMAKE_CXX_COMPILER_LAUNCHER
    down to the library builds, so that programs such as ccache can
    be used to speed up repeated builds. This is not done by default,
    as it can also make the inital build slower due to the cold cache."
)
option(
    ENABLE_PARALLEL_LIB_CONFIG
    "Run the library variant configuration steps in parallel."
    ON
)
option(
    ENABLE_PARALLEL_LIB_BUILD
    "Run the library variant build steps in parallel."
    OFF
)
set(PARALLEL_LIB_BUILD_LEVELS
    "1" CACHE STRING
    "If ENABLE_PARALLEL_LIB_BUILD is ON, this number of processes will be assigned to each variant built."
)
option(
    ENABLE_QEMU_TESTING
    "Enable tests that use QEMU. This option is ON by default."
    ON
)
set(LLVM_TOOLCHAIN_C_LIBRARY
    "picolibc" CACHE STRING
    "Which C library to use."
)
set_property(CACHE LLVM_TOOLCHAIN_C_LIBRARY
    PROPERTY STRINGS picolibc picolibc-v1812
)

option(
    SHORT_BUILD_PATHS
    "Shorten the lengths of internal build paths, which may help with OS path
    length limits. This replaces the variant suffixes in build directories with
    index numbers, which is shorter but less descriptive."
    OFF
)
option(
    ENABLE_LINUX_LIBRARIES
    "Include additional library variants for use on Linux targets"
    OFF
)
option(
    ENABLE_WINDOWS_LIBRARIES
    "Include additional library variants for use on Windows targets"
    "${CMAKE_HOST_WIN32}"
)
if((ENABLE_LINUX_LIBRARIES AND WIN32) AND NOT PREBUILT_TARGET_LIBRARIES)
    message(FATAL_ERROR "Building Linux libraries from source is not supported on Windows")
endif()
if(ENABLE_WINDOWS_LIBRARIES AND NOT CMAKE_HOST_WIN32)
    message(FATAL_ERROR "Building Windows libraries from source is not supported on Linux")
endif()

option(LLVM_TOOLCHAIN_LIBRARY_OVERLAY_INSTALL
    "Make cpack build an overlay package that can be unpacked over the main toolchain to install a secondary set of libraries."
    ${overlay_install_default})
if(LLVM_TOOLCHAIN_LIBRARY_OVERLAY_INSTALL)
  if(LLVM_TOOLCHAIN_C_LIBRARY STREQUAL "picolibc")
    message(FATAL_ERROR "LLVM_TOOLCHAIN_LIBRARY_OVERLAY_INSTALL is only permitted for C libraries other than the default picolibc")
  endif()
  if(ENABLE_LINUX_LIBRARIES)
    message(FATAL_ERROR "ENABLE_LINUX_LIBRARIES is not permitted with LLVM_TOOLCHAIN_LIBRARY_OVERLAY_INSTALL")
  endif()
endif()

set(BUG_REPORT_URL "https://github.com/qualcomm/cpullvm-toolchain/issues" CACHE STRING "")
set(LLVM_DISTRIBUTION_COMPONENTS
    clang
    clang-format
    clang-headers
    clang-refactor
    clang-resource-headers
    clang-scan-deps
    clang-tidy
    clangd
    ld.eld
    liblldb
    lld
    lldb
    lldb-argdumper
    lldb-dap
    lldb-instr
    lldb-mcp
    lldb-python-scripts
    lldb-server
    llvm-addr2line
    llvm-ar
    llvm-as
    llvm-cat
    llvm-cfi-verify
    llvm-config
    llvm-cov
    llvm-cvtres
    llvm-cxxdump
    llvm-cxxfilt
    llvm-cxxmap
    llvm-debuginfo-analyzer
    llvm-debuginfod
    llvm-debuginfod-find
    llvm-diff
    llvm-dis
    llvm-dlltool
    llvm-dwarfdump
    llvm-dwarfutil
    llvm-dwp
    llvm-extract
    llvm-headers
    llvm-ifs
    llvm-lib
    llvm-ml
    llvm-ml64
    llvm-modextract
    llvm-nm
    llvm-objcopy
    llvm-objdump
    llvm-opt-report
    llvm-pdbutil
    llvm-profdata
    llvm-profgen
    llvm-ranlib
    llvm-rc
    llvm-readelf
    llvm-readobj
    llvm-reduce
    llvm-remarkutil
    llvm-size
    llvm-strings
    llvm-strip
    llvm-symbolizer
    llvm-undname
    llvm-windres
    opt-viewer
    sancov
    sanstats
    scan-build
    scan-build-py
    scan-view
    LTO
    CACHE STRING ""
)
set(LLVM_TOOLCHAIN_DISTRIBUTION_COMPONENTS
    llvm-toolchain-docs
    llvm-toolchain-libs
    llvm-toolchain-samples
    llvm-toolchain-third-party-licenses
    CACHE STRING "Components defined by this CMakeLists that should be
installed by the install-llvm-toolchain target"
)
set(LLVM_ENABLE_PROJECTS clang;lld;polly;clang-tools-extra;lldb CACHE STRING "")
set(LLVM_TARGETS_TO_BUILD AArch64;ARM;RISCV;X86 CACHE STRING "")
# There's test failures when enabling x86 support and testing on native
# AArch64 Linux machines. Just disable x86 in eld until these are
# resolved.
set(ELD_TARGETS_TO_BUILD AArch64;ARM;RISCV CACHE STRING "")
set(ELD_CREATE_SYMLINKS OFF CACHE BOOL "")
set(ELD_INSTALL_LINKER_SCRIPT_TEMPLATES OFF CACHE BOOL "")
set(LLVM_DEFAULT_TARGET_TRIPLE aarch64-unknown-linux-gnu CACHE STRING "")
set(LLVM_BUILD_RUNTIME OFF CACHE BOOL "")
set(LIBCLANG_BUILD_STATIC ON CACHE BOOL "")
set(LLVM_POLLY_LINK_INTO_TOOLS ON CACHE BOOL "")
set(CLANG_DEFAULT_LINKER lld CACHE STRING "")
set(CLANG_ENABLE_CIR OFF CACHE BOOL "")

# Enable python support for LLDB
set(LLDB_ENABLE_PYTHON ON CACHE BOOL "")
set(LLDB_ENABLE_SWIG ON CACHE BOOL "")

# Force-enable libxml2 for XML parsing on all hosts.
set(LLVM_ENABLE_LIBXML2 FORCE_ON CACHE STRING "")
set(LLDB_ENABLE_LIBXML2 ON CACHE STRING "")

if (CMAKE_HOST_WIN32)
  # libedit doesn't exist on Windows. See
  # https://discourse.llvm.org/t/rfc-switching-from-libedit-to-replxx-in-lldb/90720
  set(LLVM_ENABLE_LIBEDIT OFF CACHE STRING "")
  set(LLDB_ENABLE_LIBEDIT OFF CACHE STRING "")

  # Curses doesn't exist on Windows
  set(LLDB_ENABLE_CURSES OFF CACHE STRING "")

  # FIXME: Figure out how to build/install zlib for compressed debug info
  set(LLVM_ENABLE_ZLIB OFF CACHE STRING "")
else ()
  # Allow using any version of Python at runtime.  We don't need to set this
  # on Windows because it uses a different mechanism to allow different
  # Python versions.
  set(LLDB_ENABLE_DYNAMIC_SCRIPTINTERPRETERS ON CACHE BOOL "")
  # FIXME: this can be removed once https://github.com/llvm/llvm-project/issues/222116
  # is resolved.
  list(APPEND LLVM_DISTRIBUTION_COMPONENTS lldbPluginScriptInterpreterPython)

  # Force-enable LIBEDIT for both lldb and clang utilities. (Note "force-on"
  # is spelled differently for LLVM vs. LLDB.)
  set(LLVM_ENABLE_LIBEDIT FORCE_ON CACHE STRING "")
  set(LLDB_ENABLE_LIBEDIT ON CACHE STRING "")

  # Force-enable curses for consistency. Used by LLDB terminal UI; not sure if
  # this is something anyone actually uses.
  set(LLDB_ENABLE_CURSES ON CACHE STRING "")

  # Force-enable zlib for compressed debug info
  set(LLVM_ENABLE_ZLIB FORCE_ON CACHE STRING "")
endif()

# FIXME: Figure out how to build/install zstd/lzma for compressed debug info
set(LLVM_ENABLE_ZSTD OFF CACHE STRING "")
set(LLVM_ENABLE_LZMA OFF CACHE STRING "")

# Misc dependencies we don't need; force off for consistency.
set(LLDB_ENABLE_TREESITTER OFF CACHE STRING "")
set(LLDB_ENABLE_LUA OFF CACHE STRING "")
set(LLVM_ENABLE_Z3_SOLVER OFF CACHE STRING "")
set(LLVM_ENABLE_BINDINGS OFF CACHE BOOL "")

# Explicitly enable limited API. This overrides the default on Windows, and
# it ensures we don't accidentally break anything on Linux.
set(LLDB_EMBED_PYTHON_HOME OFF CACHE BOOL "")
set(LLDB_ENABLE_PYTHON_LIMITED_API ON CACHE BOOL "")
# LLDB tests don't work on x86 because clang defaults to AArch64 target triple.
# See https://github.com/llvm/llvm-project/issues/203090 .  Using a clang
# wrapper works around a few of the failures; we don't have any good workaround
# for the rest.
set(LLDB_INCLUDE_TESTS OFF CACHE BOOL "")

# Default to a release build
# (CMAKE_BUILD_TYPE is a special CMake variable so if you want to set
# it then you have to FORCE it).
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release CACHE BOOL "" FORCE)
endif()

# Enable assertions for Release+Asserts builds
set(LLVM_ENABLE_ASSERTIONS ON CACHE BOOL "")

find_package(Python3 REQUIRED COMPONENTS Interpreter)

if(NOT CMAKE_C_COMPILER_LAUNCHER AND NOT CMAKE_CXX_COMPILER_LAUNCHER)
    # If ccache is available then use it by default.
    find_program(CCACHE_EXECUTABLE ccache)
    if(CCACHE_EXECUTABLE)
        set(CMAKE_C_COMPILER_LAUNCHER "${CCACHE_EXECUTABLE}" CACHE FILEPATH "" FORCE)
        set(CMAKE_CXX_COMPILER_LAUNCHER "${CCACHE_EXECUTABLE}" CACHE FILEPATH "" FORCE)
    endif()
endif()

# If lld is available then use it by default.
find_program(LLD_EXECUTABLE lld)
if(LLD_EXECUTABLE)
    set(LLVM_USE_LINKER lld CACHE STRING "")
endif()

# A lot of files get installed which makes the install messages too
# noisy to be useful so default to disabling them.
set(CMAKE_INSTALL_MESSAGE NEVER CACHE STRING "")

include(ExternalProject)
include(FetchContent)
include(ProcessorCount)

include(${CMAKE_CURRENT_SOURCE_DIR}/cmake/fetch_repo.cmake)

# Check out and patch eld
fetch_repo(eld)

# Check out and patch picolibc or musl if required.
#
# If you'd rather check out and patch manually then run cmake with
# -DFETCHCONTENT_SOURCE_DIR_PICOLIBC=/path/to/picolibc
# -DFETCHCONTENT_SOURCE_DIR_MUSL=/path/to/musl
#
# By default check out will be silent but this can be changed by running
# cmake with -DFETCHCONTENT_QUIET=OFF
#
# If you want to stop cmake updating the repos then run
# cmake . -DFETCHCONTENT_FULLY_DISCONNECTED=ON
if(NOT PREBUILT_TARGET_LIBRARIES)
    fetch_repo(${LLVM_TOOLCHAIN_C_LIBRARY})
    if(ENABLE_LINUX_LIBRARIES)
        fetch_repo(musl)
    endif()
else()
    # fetch_repo normally sets `<repo>_URL` which is used elsewhere. Since
    # prebuilt runtimes are used and the repos won't be cloned, set these
    # variables based on the copied runtimes.
    include(${CMAKE_CURRENT_SOURCE_DIR}/cmake/version_txt_utils.cmake)
    get_version_txt_name(${LLVM_TOOLCHAIN_C_LIBRARY} version_txt_name)
    set(version_txt_path "${PREBUILT_TARGET_LIBRARIES_INFO_DIR}/${version_txt_name}")
    get_url_from_version_txt(
        ${version_txt_path}
        ${LLVM_TOOLCHAIN_C_LIBRARY}
        ${LLVM_TOOLCHAIN_C_LIBRARY}_URL
    )
    if(ENABLE_LINUX_LIBRARIES)
        get_url_from_version_txt(${version_txt_path} musl musl_URL)
    endif()
endif()

##################################################################################################
# We set all project properties later, this call is just to enable the
# CMAKE_INSTALL_PREFIX_INITIALIZED_TO_DEFAULT check
project(CPULLVMToolchain)
# We generally want to install to a local directory to see what the
# output will look like rather than install into the system, so change
# the default accordingly.
# See https://cmake.org/cmake/help/latest/variable/CMAKE_INSTALL_PREFIX_INITIALIZED_TO_DEFAULT.html
# Note that THIS CODE ONLY WORKS AFTER THE FIRST CALL TO PROJECT so it
# can't be moved after the add_subdirectory(<llvm>) command below as it will be too late -
# the llvm project will set it to the default system install directory.
if(CMAKE_INSTALL_PREFIX_INITIALIZED_TO_DEFAULT)
    set(CMAKE_INSTALL_PREFIX
        "${CMAKE_BINARY_DIR}/install"
        CACHE PATH "" FORCE
    )
endif()
##################################################################################################

if(NOT LLVM_TOOLCHAIN_C_LIBRARY STREQUAL picolibc)
    # Place <libc>.cfg in the same directory as where clang will end up so that
    # it can be used in builds in the same way as final installs.
    set(
        libc_cfg_path
        ${CMAKE_CURRENT_BINARY_DIR}/llvm/bin/${LLVM_TOOLCHAIN_C_LIBRARY}.cfg
    )

    configure_file(
        ${CMAKE_CURRENT_SOURCE_DIR}/cmake/libc.cfg.in
        ${libc_cfg_path}
        @ONLY
    )

    install(
        FILES
        ${libc_cfg_path}
        DESTINATION bin
        COMPONENT llvm-toolchain-${LLVM_TOOLCHAIN_C_LIBRARY}-configs
    )
endif()

# Include eld
set(LLVM_EXTERNAL_PROJECTS eld)
set(LLVM_EXTERNAL_ELD_SOURCE_DIR "${eld_SOURCE_DIR}")

set(clang_lit_xfails_path "${CMAKE_CURRENT_BINARY_DIR}/clang_lit_xfails.txt")
set(CLANG_TEST_EXTRA_ARGS "@${clang_lit_xfails_path}")

set(llvmproject_src_dir ${CMAKE_CURRENT_SOURCE_DIR}/..)
add_subdirectory(
    ${llvmproject_src_dir}/llvm llvm
)

add_dependencies(check-all check-eld)

# Update the xfail/xfail-not list before running the tests.
add_custom_target(
    clang-xfail-lit-args
    COMMAND ${Python3_EXECUTABLE}
        ${CMAKE_CURRENT_SOURCE_DIR}/embedded-runtimes/test-support/xfails.py
        --project clang
        --clang ${LLVM_BINARY_DIR}/bin/clang
        --output-args ${clang_lit_xfails_path}
    DEPENDS
        clang
)
add_dependencies(check-clang clang-xfail-lit-args)
add_dependencies(check-all clang-xfail-lit-args)

get_directory_property(LLVM_VERSION_MAJOR DIRECTORY ${llvmproject_src_dir}/llvm DEFINITION LLVM_VERSION_MAJOR)
get_directory_property(LLVM_VERSION_MINOR DIRECTORY ${llvmproject_src_dir}/llvm DEFINITION LLVM_VERSION_MINOR)
get_directory_property(LLVM_VERSION_PATCH DIRECTORY ${llvmproject_src_dir}/llvm DEFINITION LLVM_VERSION_PATCH)

project(
    CPULLVM
    VERSION ${LLVM_VERSION_MAJOR}.${LLVM_VERSION_MINOR}.${LLVM_VERSION_PATCH}
    DESCRIPTION "CPULLVM Toolchain"
    HOMEPAGE_URL "https://github.com/qualcomm/cpullvm-toolchain"
)

# Set package name for shorter archive file name
set(SHORT_PACKAGE_NAME "cpullvm")

# Set directory name containing CFI ignore file
set(TARGET_CFI_DIR
    "lib/clang/${LLVM_VERSION_MAJOR}/share" CACHE STRING
    "Directory containing the CFI ignore file."
)

# Set package name and version.
if(DEFINED LLVM_TOOLCHAIN_PACKAGE_NAME)
    set(PACKAGE_NAME ${LLVM_TOOLCHAIN_PACKAGE_NAME})
else()
    set(PACKAGE_NAME ${SHORT_PACKAGE_NAME})
endif()
set(CPACK_PACKAGE_NAME ${PACKAGE_NAME})
set(PACKAGE_VERSION "${LLVM_VERSION_MAJOR}.${LLVM_VERSION_MINOR}.${LLVM_VERSION_PATCH}")

# Restrict which LLVM components are installed.
if(LLVM_TOOLCHAIN_LIBRARY_OVERLAY_INSTALL)
    set(CPACK_COMPONENTS_ALL
        llvm-toolchain-libs
        llvm-toolchain-${LLVM_TOOLCHAIN_C_LIBRARY}-configs
        llvm-toolchain-third-party-licenses)
else()
    set(CPACK_COMPONENTS_ALL ${LLVM_TOOLCHAIN_DISTRIBUTION_COMPONENTS} ${LLVM_DISTRIBUTION_COMPONENTS})
endif()
# Enable limiting the installed components in TGZ and ZIP packages.
set(CPACK_ARCHIVE_COMPONENT_INSTALL TRUE)
# Don't create a separate archive for each component.
set(CPACK_COMPONENTS_GROUPING ALL_COMPONENTS_IN_ONE)
# When extracting the files put them in an ArmCompiler-.../ directory.
# Exception: the overlay packages do not do this, because they have
# to be able to unpack over the top of an existing installation on all
# platforms, and each platform has a different top-level directory name.
if(LLVM_TOOLCHAIN_LIBRARY_OVERLAY_INSTALL)
    set(CPACK_COMPONENT_INCLUDE_TOPLEVEL_DIRECTORY FALSE)
else()
    set(CPACK_COMPONENT_INCLUDE_TOPLEVEL_DIRECTORY TRUE)
endif()
# Compress package in parallel.
set(CPACK_THREADS 0 CACHE STRING "")

# set processor_name
string(TOLOWER ${CMAKE_SYSTEM_PROCESSOR} processor_name)
string(REGEX MATCH "amd64|x64|x86" x86_match ${processor_name})
if(x86_match)
    set(processor_name "x86_64")
else()
    set(processor_name "AArch64")
endif()

# If a specific system name is supplied, use that instead.
if (PACKAGE_SYSTEM_NAME)
    set(CPACK_SYSTEM_NAME "${PACKAGE_SYSTEM_NAME}-${processor_name}")
else()
    # If building on Ubuntu, append Ubuntu version info to the package name
    execute_process(
        COMMAND lsb_release -irs
        RESULT_VARIABLE lsb_return_val
        OUTPUT_VARIABLE linux_flavor
    )
    if(lsb_return_val EQUAL 0 AND linux_flavor MATCHES "Ubuntu")
        string(REGEX MATCH "^([A-Za-z]+)\n([0-9]+)" _ "${linux_flavor}")
        set(extra_os_information "-${CMAKE_MATCH_1}${CMAKE_MATCH_2}")
    endif()

    set(CPACK_SYSTEM_NAME "${CMAKE_SYSTEM_NAME}-${processor_name}${extra_os_information}")
endif()

set(CPACK_PACKAGE_VERSION ${PACKAGE_VERSION})

if(LLVM_TOOLCHAIN_LIBRARY_OVERLAY_INSTALL)
    set(PACKAGE_FILE_NAME ${PACKAGE_NAME}-${LLVM_TOOLCHAIN_C_LIBRARY}-overlay-${PACKAGE_VERSION})
else()
    if(LLVM_TOOLCHAIN_C_LIBRARY STREQUAL "picolibc")
        set(PACKAGE_FILE_NAME ${PACKAGE_NAME}-${PACKAGE_VERSION}-${CPACK_SYSTEM_NAME})
    else()
        set(PACKAGE_FILE_NAME ${PACKAGE_NAME}_${LLVM_TOOLCHAIN_C_LIBRARY}-${PACKAGE_VERSION}-${CPACK_SYSTEM_NAME})
    endif()
endif()
set(CPACK_PACKAGE_FILE_NAME ${PACKAGE_FILE_NAME})

# Including CPack again after llvm CMakeLists.txt included it
# resets CPACK_PACKAGE_VERSION to the default MAJOR.MINOR.PATCH format.
include(CPack)

# Ensure LLVM tool symlinks are installed.
list(APPEND CMAKE_MODULE_PATH ${llvmproject_src_dir}/llvm/cmake/modules)
llvm_install_symlink(LLVM llvm-dlltool llvm-ar ALWAYS_GENERATE)
llvm_install_symlink(LLVM llvm-lib llvm-ar ALWAYS_GENERATE)
llvm_install_symlink(LLVM llvm-ranlib llvm-ar ALWAYS_GENERATE)
llvm_install_symlink(LLVM llvm-readelf llvm-readobj ALWAYS_GENERATE)
llvm_install_symlink(LLVM llvm-strip llvm-objcopy ALWAYS_GENERATE)

# Generate VERSION.txt
# Use add_custom_target instead of add_custom_command so that the target
# is always considered out-of-date, ensuring that VERSION.txt will be
# updated when the git revision changes.
add_custom_target(
    version_txt
    COMMAND
    "${CMAKE_COMMAND}"
    -DCPULLVMToolchain_VERSION=${CPULLVMToolchain_VERSION}
    -DCPULLVMToolchain_SOURCE_DIR=${CMAKE_CURRENT_SOURCE_DIR}
    -Dllvmproject_src_dir=${llvmproject_src_dir}
    -Deld_SOURCE_DIR=${eld_SOURCE_DIR}
    -Deld_URL=${eld_URL}
    -D${LLVM_TOOLCHAIN_C_LIBRARY}_SOURCE_DIR=${${LLVM_TOOLCHAIN_C_LIBRARY}_SOURCE_DIR}
    -D${LLVM_TOOLCHAIN_C_LIBRARY}_URL=${${LLVM_TOOLCHAIN_C_LIBRARY}_URL}
    -DLLVM_TOOLCHAIN_C_LIBRARY=${LLVM_TOOLCHAIN_C_LIBRARY}
    # Always pass through the Linux library information--the script will
    # determine if it is needed.
    -Dmusl_SOURCE_DIR=${musl_SOURCE_DIR}
    -Dmusl_URL=${musl_URL}
    -DENABLE_LINUX_LIBRARIES=${ENABLE_LINUX_LIBRARIES}
    -DPREBUILT_TARGET_LIBRARIES=${PREBUILT_TARGET_LIBRARIES}
    -DPREBUILT_TARGET_LIBRARIES_INFO_DIR=${PREBUILT_TARGET_LIBRARIES_INFO_DIR}
    -P ${CMAKE_CURRENT_SOURCE_DIR}/cmake/generate_version_txt.cmake
    BYPRODUCTS ${CMAKE_CURRENT_BINARY_DIR}/VERSION.txt
)

include(${CMAKE_CURRENT_SOURCE_DIR}/cmake/version_txt_utils.cmake)
get_version_txt_name(${LLVM_TOOLCHAIN_C_LIBRARY} final_version_txt_name)
install(
    FILES "${CMAKE_CURRENT_BINARY_DIR}/VERSION.txt"
    DESTINATION .
    RENAME ${final_version_txt_name}
    COMPONENT llvm-toolchain-third-party-licenses
)

# Groups all the targets that comprise the toolchain.
add_custom_target(llvm-toolchain ALL)

# Groups all the runtime targets
add_custom_target(llvm-toolchain-runtimes)

add_dependencies(
    llvm-toolchain
    ${LLVM_DISTRIBUTION_COMPONENTS}
)

add_dependencies(
    llvm-toolchain
    llvm-toolchain-runtimes
    version_txt
)

# Set LLVM_DEFAULT_EXTERNAL_LIT to the directory of clang
# which was build in previous step. This path is not exported
# by add_subdirectory of llvm project
set(lit_file_name "llvm-lit")
if (CMAKE_HOST_WIN32)
  set(lit_file_name "${lit_file_name}.py")
endif ()
set(LLVM_DEFAULT_EXTERNAL_LIT "${LLVM_BINARY_DIR}/bin/${lit_file_name}")

add_custom_target(check-llvm-toolchain-runtimes)
add_custom_target(check-${LLVM_TOOLCHAIN_C_LIBRARY})
add_custom_target(check-compiler-rt)
add_custom_target(check-cxx)
add_custom_target(check-cxxabi)
add_custom_target(check-unwind)

if(NOT PREBUILT_TARGET_LIBRARIES)
    if(LIBS_DEPEND_ON_TOOLS)
        set(lib_tool_dependencies
            clang
            lld
            ld.eld
            llvm-ar
            llvm-config
            llvm-nm
            llvm-ranlib
            llvm-strip
        )
    endif()


    add_dependencies(
        check-llvm-toolchain-runtimes
        check-${LLVM_TOOLCHAIN_C_LIBRARY}
        check-compiler-rt
        check-cxx
        check-cxxabi
        check-unwind
    )

    if(LLVM_TOOLCHAIN_LIBRARY_OVERLAY_INSTALL)
        # If we're building a non-default libc with the intention of
        # installing it as an overlay on the main package archive, then
        # all of its includes, libraries and multilib.yaml go in a
        # subdirectory of lib/clang-runtimes. Configuration files in the
        # bin directory will make it easy to reset the sysroot to point at
        # that subdir.
        set(library_subdir "/${LLVM_TOOLCHAIN_C_LIBRARY}")
    else()
        set(library_subdir "")
    endif()

    if(LIBS_USE_COMPILER_LAUNCHER)
        if(CMAKE_C_COMPILER_LAUNCHER)
            list(APPEND compiler_launcher_cmake_args "-DCMAKE_C_COMPILER_LAUNCHER=${CMAKE_C_COMPILER_LAUNCHER}")
        endif()
        if(CMAKE_CXX_COMPILER_LAUNCHER)
            list(APPEND compiler_launcher_cmake_args "-DCMAKE_CXX_COMPILER_LAUNCHER=${CMAKE_CXX_COMPILER_LAUNCHER}")
        endif()
    endif()

    # ENABLE_VARIANTS expects a semi-colon separated list.
    # To prevent CMake expanding it automatically while passing it
    # down, switch to comma separated. Enabling the ExternalProject
    # LIST_SEPARATOR option will handle switching it back.
    string(REPLACE ";" "," ENABLE_VARIANTS_PASSTHROUGH "${LLVM_TOOLCHAIN_LIBRARY_VARIANTS}")

    set(multilib_prefix ${CMAKE_BINARY_DIR}/multilib-builds)
    string(TOUPPER ${LLVM_TOOLCHAIN_C_LIBRARY} toolchain_c_lib_upper)

    ExternalProject_Add(
        multilib-${LLVM_TOOLCHAIN_C_LIBRARY}
        SOURCE_DIR ${CMAKE_CURRENT_SOURCE_DIR}/embedded-multilib
        STAMP_DIR ${multilib_prefix}/multilib/${LLVM_TOOLCHAIN_C_LIBRARY}-stamp
        BINARY_DIR ${multilib_prefix}/multilib/${LLVM_TOOLCHAIN_C_LIBRARY}-build
        DOWNLOAD_DIR ${multilib_prefix}/multilib/${LLVM_TOOLCHAIN_C_LIBRARY}-dl
        TMP_DIR ${multilib_prefix}/multilib/${LLVM_TOOLCHAIN_C_LIBRARY}-tmp
        INSTALL_DIR ${CMAKE_CURRENT_BINARY_DIR}/llvm/${TARGET_LIBRARIES_DIR}${library_subdir}
        DEPENDS ${lib_tool_dependencies}
        CMAKE_ARGS
        ${compiler_launcher_cmake_args}
        -DC_LIBRARY=${LLVM_TOOLCHAIN_C_LIBRARY}
        -DLLVM_BINARY_DIR=${CMAKE_CURRENT_BINARY_DIR}/llvm
        -DMULTILIB_JSON=${LLVM_TOOLCHAIN_MULTILIB_JSON}
        -DENABLE_VARIANTS=${ENABLE_VARIANTS_PASSTHROUGH}
        -DENABLE_PARALLEL_LIB_CONFIG=${ENABLE_PARALLEL_LIB_CONFIG}
        -DENABLE_PARALLEL_LIB_BUILD=${ENABLE_PARALLEL_LIB_BUILD}
        -DPARALLEL_LIB_BUILD_LEVELS=${PARALLEL_LIB_BUILD_LEVELS}
        -DENABLE_QEMU_TESTING=${ENABLE_QEMU_TESTING}
        -DFETCHCONTENT_SOURCE_DIR_${toolchain_c_lib_upper}=${FETCHCONTENT_SOURCE_DIR_${toolchain_c_lib_upper}}
        -DCMAKE_INSTALL_PREFIX=<INSTALL_DIR>
        -DPROJECT_PREFIX=${multilib_prefix}
        -DNUMERICAL_BUILD_NAMES=${SHORT_BUILD_PATHS}
        -DCMAKE_INSTALL_MESSAGE=${CMAKE_INSTALL_MESSAGE}
        USES_TERMINAL_CONFIGURE TRUE
        USES_TERMINAL_BUILD TRUE
        LIST_SEPARATOR ,
        CONFIGURE_HANDLED_BY_BUILD TRUE
        TEST_EXCLUDE_FROM_MAIN TRUE
        STEP_TARGETS build install
    )

    add_dependencies(
        llvm-toolchain-runtimes
        multilib-${LLVM_TOOLCHAIN_C_LIBRARY}-install
    )

    foreach(check_target check-${LLVM_TOOLCHAIN_C_LIBRARY} check-compiler-rt check-cxx check-cxxabi check-unwind)
        ExternalProject_Add_Step(
            multilib-${LLVM_TOOLCHAIN_C_LIBRARY}
            ${check_target}
            COMMAND "${CMAKE_COMMAND}" --build <BINARY_DIR> --target ${check_target}
            USES_TERMINAL TRUE
            EXCLUDE_FROM_MAIN TRUE
            ALWAYS TRUE
        )
        ExternalProject_Add_StepTargets(multilib-${LLVM_TOOLCHAIN_C_LIBRARY} ${check_target})
        ExternalProject_Add_StepDependencies(
            multilib-${LLVM_TOOLCHAIN_C_LIBRARY}
            ${check_target}
            multilib-${LLVM_TOOLCHAIN_C_LIBRARY}-install
        )
        add_dependencies(${check_target} multilib-${LLVM_TOOLCHAIN_C_LIBRARY}-${check_target})
    endforeach()

    # Read the json to generate variant specific target names for convenience.
    file(READ ${LLVM_TOOLCHAIN_MULTILIB_JSON} multilib_json_str)
    string(JSON multilib_defs GET ${multilib_json_str} "libs")

    string(JSON lib_count LENGTH ${multilib_defs})
    math(EXPR lib_count_dec "${lib_count} - 1")

    foreach(lib_idx RANGE ${lib_count_dec})
        string(JSON lib_def GET ${multilib_defs} ${lib_idx})
        string(JSON variant GET ${lib_def} "variant")
        foreach(check_target check-${LLVM_TOOLCHAIN_C_LIBRARY} check-compiler-rt check-cxx check-cxxabi check-unwind)
            ExternalProject_Add_Step(
                multilib-${LLVM_TOOLCHAIN_C_LIBRARY}
                ${check_target}-${variant}
                COMMAND "${CMAKE_COMMAND}" --build <BINARY_DIR> --target ${check_target}-${variant}
                USES_TERMINAL TRUE
                EXCLUDE_FROM_MAIN TRUE
                ALWAYS TRUE
            )
            ExternalProject_Add_StepTargets(multilib-${LLVM_TOOLCHAIN_C_LIBRARY} ${check_target}-${variant})
            ExternalProject_Add_StepDependencies(
                multilib-${LLVM_TOOLCHAIN_C_LIBRARY}
                ${check_target}-${variant}
                multilib-${LLVM_TOOLCHAIN_C_LIBRARY}-install
            )
            add_custom_target(${check_target}-${variant})
            add_dependencies(${check_target}-${variant} multilib-${LLVM_TOOLCHAIN_C_LIBRARY}-${check_target}-${variant})
        endforeach()
    endforeach()

    # Linux
    if(ENABLE_LINUX_LIBRARIES)
        set(linux_library_prefix ${CMAKE_BINARY_DIR}/linux-library-builds)
        ExternalProject_Add(
            linux-libraries
            STAMP_DIR ${linux_library_prefix}/stamp
            BINARY_DIR ${linux_library_prefix}/build
            DOWNLOAD_DIR ${linux_library_prefix}/dl
            TMP_DIR ${linux_library_prefix}/tmp
            SOURCE_DIR ${CMAKE_CURRENT_SOURCE_DIR}/scripts
            INSTALL_DIR ${CMAKE_CURRENT_BINARY_DIR}/llvm/linux-libraries
            DEPENDS ${lib_tool_dependencies}
            CONFIGURE_COMMAND ""
            BUILD_COMMAND
                <SOURCE_DIR>/build_linux_runtimes.sh
                    --tools-path ${CMAKE_CURRENT_BINARY_DIR}/llvm/bin
                    --base-build-dir <BINARY_DIR>
                    --base-install-dir <INSTALL_DIR>
                    --llvm-src-dir ${llvmproject_src_dir}
                    --musl-src-dir ${musl_SOURCE_DIR}
                    --download-dir <DOWNLOAD_DIR>
            INSTALL_COMMAND ""
            USES_TERMINAL_CONFIGURE TRUE
            USES_TERMINAL_BUILD TRUE
            USES_TERMINAL_INSTALL TRUE
            STEP_TARGETS build install
        )

        add_dependencies(
            llvm-toolchain-runtimes
            linux-libraries-install
        )
    endif()
endif()

if(ENABLE_WINDOWS_LIBRARIES)
    set(windows_library_prefix ${CMAKE_BINARY_DIR}/windows-library-builds)
    ExternalProject_Add(
        windows-libraries
        STAMP_DIR ${windows_library_prefix}/stamp
        BINARY_DIR ${windows_library_prefix}/build
        TMP_DIR ${windows_library_prefix}/tmp
        SOURCE_DIR ${CMAKE_CURRENT_SOURCE_DIR}/scripts
        INSTALL_DIR ${CMAKE_CURRENT_BINARY_DIR}/llvm/windows-libraries
        DEPENDS ${lib_tool_dependencies}
        CONFIGURE_COMMAND ""
        BUILD_COMMAND
            powershell -ExecutionPolicy Bypass -File "<SOURCE_DIR>/build_windows_runtimes.ps1"
                -ToolsPath ${CMAKE_CURRENT_BINARY_DIR}/llvm/bin
                -BaseBuildDir <BINARY_DIR>
                -BaseInstallDir <INSTALL_DIR>
                -LLVMSrcDir ${llvmproject_src_dir}
        INSTALL_COMMAND ""
        USES_TERMINAL_CONFIGURE TRUE
        USES_TERMINAL_BUILD TRUE
        USES_TERMINAL_INSTALL TRUE
        STEP_TARGETS build install
        LOG_BUILD TRUE
        BUILD_ALWAYS TRUE
    )

    add_dependencies(
        llvm-toolchain-runtimes
        windows-libraries-install
    )
endif()

FILE(WRITE "${CMAKE_BINARY_DIR}/llvm/${TARGET_CFI_DIR}/cfi_ignorelist.txt" "")
install(
    FILES
    ${CMAKE_BINARY_DIR}/llvm/${TARGET_CFI_DIR}/cfi_ignorelist.txt
    DESTINATION ${TARGET_CFI_DIR}
    COMPONENT llvm-toolchain-libs
)

install(
    DIRECTORY ${LLVM_BINARY_DIR}/${TARGET_LIBRARIES_DIR}/.
    DESTINATION ${TARGET_LIBRARIES_DIR}
    COMPONENT llvm-toolchain-libs
)

if(ENABLE_LINUX_LIBRARIES)
    # libc, libc++/libc++abi/libunwind only
    install(
        DIRECTORY ${LLVM_BINARY_DIR}/linux-libraries/.
        DESTINATION .
        COMPONENT llvm-toolchain-libs
        REGEX "resource-dir" EXCLUDE
    )
    # compiler-rt
    install(
        DIRECTORY ${LLVM_BINARY_DIR}/linux-libraries/resource-dir/.
        DESTINATION lib/clang/${LLVM_VERSION_MAJOR}
        COMPONENT llvm-toolchain-libs
    )
endif()

if(ENABLE_WINDOWS_LIBRARIES)
    # compiler-rt
    install(
        DIRECTORY ${LLVM_BINARY_DIR}/windows-libraries/.
        DESTINATION lib/clang/${LLVM_VERSION_MAJOR}
        COMPONENT llvm-toolchain-libs
    )
endif()

install(
    FILES CHANGELOG.md LICENSE.txt README.md ReleaseNotes.md
    DESTINATION .
    COMPONENT llvm-toolchain-docs
)

install(
    DIRECTORY docs
    DESTINATION .
    COMPONENT llvm-toolchain-docs
)

# Install samples
install(
    DIRECTORY samples
    DESTINATION .
    COMPONENT llvm-toolchain-samples
    FILES_MATCHING REGEX "Makefile|.*\\.(c|conf|cpp|h|ld|md|in)"
)

include(${CMAKE_CURRENT_SOURCE_DIR}/cmake/get_libc_license_info.cmake)
set(libc_names_to_process ${LLVM_TOOLCHAIN_C_LIBRARY})
if(ENABLE_LINUX_LIBRARIES)
    list(APPEND libc_names_to_process musl)
endif()
foreach(clib_name IN LISTS libc_names_to_process)
    get_libc_license_display_name(${clib_name} display_name)
    get_libc_license_files(${clib_name} license_file_list)
    set(license_paths "")
    while(license_file_list)
        list(POP_FRONT license_file_list src_file dest_file)
        list(APPEND license_paths "third-party-licenses/${dest_file}")
    endwhile()
    list(JOIN license_paths ", " license_paths_str)
    string(APPEND THIRD_PARTY_LICENSE_SUMMARY " - ${display_name}: ${license_paths_str}\n")
endforeach()

if(CMAKE_HOST_WIN32)
    string(APPEND THIRD_PARTY_LICENSE_SUMMARY " - libxml2: third-party-licenses/libxml2-Copyright.txt\n")
endif()
configure_file(cmake/THIRD-PARTY-LICENSES.txt.in THIRD-PARTY-LICENSES.txt @ONLY)

if(NOT LLVM_TOOLCHAIN_LIBRARY_OVERLAY_INSTALL)
    set(third_party_license_summary_install_dir .)
    set(third_party_license_files_install_dir third-party-licenses)
else()
    # If we're building an overlay archive, put all the license files
    # one level down in third-party-licenses/<library type>, so that
    # COPYING.NEWLIB doesn't collide with the file of the same name
    # from picolibc, and the LLVM license files are also duplicated
    # (in case the overlay archive is used with a non-matching version
    # of the main toolchain).
    set(third_party_license_summary_install_dir third-party-licenses/${LLVM_TOOLCHAIN_C_LIBRARY})
    set(third_party_license_files_install_dir third-party-licenses/${LLVM_TOOLCHAIN_C_LIBRARY})
endif()

install(
    FILES ${CMAKE_CURRENT_BINARY_DIR}/THIRD-PARTY-LICENSES.txt
    DESTINATION ${third_party_license_summary_install_dir}
    COMPONENT llvm-toolchain-third-party-licenses
)

set(third_party_license_files
    ${llvmproject_src_dir}/llvm/LICENSE.TXT          LLVM-LICENSE.txt
    ${llvmproject_src_dir}/clang/LICENSE.TXT         CLANG-LICENSE.txt
    ${llvmproject_src_dir}/lld/LICENSE.TXT           LLD-LICENSE.txt
    ${llvmproject_src_dir}/compiler-rt/LICENSE.TXT   COMPILER-RT-LICENSE.txt
    ${llvmproject_src_dir}/libcxx/LICENSE.TXT        LIBCXX-LICENSE.txt
    ${llvmproject_src_dir}/libcxxabi/LICENSE.TXT     LIBCXXABI-LICENSE.txt
    ${llvmproject_src_dir}/libunwind/LICENSE.TXT     LIBUNWIND-LICENSE.txt
)

list(APPEND third_party_license_files ${eld_SOURCE_DIR}/LICENSE eld-LICENSE.txt)
list(APPEND third_party_license_files
    ${CMAKE_CURRENT_LIST_DIR}/ATfE-LICENSE.txt ATfE-LICENSE.txt
)

if(CMAKE_HOST_WIN32)
    list(APPEND third_party_license_files
        ${CMAKE_BINARY_DIR}/libxml2-build/install/Copyright libxml2-Copyright.txt)
endif()
while(third_party_license_files)
    list(POP_FRONT third_party_license_files source_file destination_name)
    install(
        FILES ${source_file}
        DESTINATION ${third_party_license_files_install_dir}
        COMPONENT llvm-toolchain-third-party-licenses
        RENAME ${destination_name}
    )
endwhile()

# Handle C library licenses separately. These need to be handled differently as
# the licenses should either be copied from the repo or from a separate location
# depending on whether they were built from source or copied.
foreach(clib_name IN LISTS libc_names_to_process)
    if(PREBUILT_TARGET_LIBRARIES)
        set(license_src_dir ${PREBUILT_TARGET_LIBRARIES_INFO_DIR}/third-party-licenses)
    else()
        set(license_src_dir ${${clib_name}_SOURCE_DIR})
    endif()
    get_libc_license_files(${clib_name} license_file_list)
    while(license_file_list)
        list(POP_FRONT license_file_list src_file dest_file)
        # Licenses copied from a distribution will already have been renamed.
        if(PREBUILT_TARGET_LIBRARIES)
            set(src_file ${dest_file})
        endif()
        install(
            FILES ${license_src_dir}/${src_file}
            DESTINATION ${third_party_license_files_install_dir}
            COMPONENT llvm-toolchain-third-party-licenses
            RENAME ${dest_file}
        )
    endwhile()
endforeach()

# LLVM-style install
# To use it:
#   ninja install-llvm-toolchain
add_custom_target(
    install-llvm-toolchain
)
foreach(component ${LLVM_TOOLCHAIN_DISTRIBUTION_COMPONENTS})
    add_custom_target(
        install-${component}
        COMMAND
            "${CMAKE_COMMAND}"
            --install ${CMAKE_BINARY_DIR}
            --component ${component}
        USES_TERMINAL
    )
    add_dependencies(
        install-${component}
        llvm-toolchain
    )
    add_dependencies(
        install-llvm-toolchain
        install-${component}
    )
endforeach()
# Also run install-distribution to install the LLVM
# binaries.
add_dependencies(
    install-llvm-toolchain
    install-distribution
)

# package-llvm-toolchain - target to create package
if(WIN32)
    set(cpack_generator ZIP)
    set(package_filename_extension ".zip")
else()
    set(cpack_generator TXZ)
    set(package_filename_extension ".tar.xz")
endif()
set(package_filepath ${CMAKE_BINARY_DIR}/${PACKAGE_FILE_NAME}${package_filename_extension})
add_custom_command(
    OUTPUT ${package_filepath}
    COMMAND "${CMAKE_COMMAND}" -E rm -f ${package_filepath}
    COMMAND cpack -G ${cpack_generator}
    DEPENDS llvm-toolchain
    USES_TERMINAL
    WORKING_DIRECTORY ${CMAKE_BINARY_DIR}
)
add_custom_target(
    package-llvm-toolchain
    DEPENDS ${package_filepath}
)
set(unpack_directory ${CMAKE_CURRENT_BINARY_DIR}/unpack/${PACKAGE_FILE_NAME})
add_custom_target(
    clear-unpack-directory
    COMMAND "${CMAKE_COMMAND}" -E rm -rf unpack
    COMMAND "${CMAKE_COMMAND}" -E make_directory unpack
)
add_custom_target(
    unpack-llvm-toolchain
    COMMAND "${CMAKE_COMMAND}" -E tar x ${package_filepath}
    DEPENDS ${package_filepath}
    USES_TERMINAL
    WORKING_DIRECTORY unpack
)
add_dependencies(
    unpack-llvm-toolchain
    clear-unpack-directory
)

add_custom_target(check-llvm-toolchain)
add_dependencies(check-llvm-toolchain check-${LLVM_TOOLCHAIN_C_LIBRARY})
add_dependencies(check-llvm-toolchain check-compiler-rt)
add_subdirectory(test)
add_dependencies(check-llvm-toolchain check-llvm-toolchain-lit)
# Overlay packages do not contain the tools, so cannot be tested on their own.
if(NOT LLVM_TOOLCHAIN_LIBRARY_OVERLAY_INSTALL)
    add_subdirectory(packagetest)
endif()

add_custom_target(check-all-llvm-toolchain)

add_dependencies(
    check-all-llvm-toolchain
    check-all
    check-llvm-toolchain
    check-llvm-toolchain-runtimes
)
