#pragma once

// Both Boost trees predate clang-cl. It uses standard preprocessing and
// /Zc:wchar_t- keeps the legacy unsigned-short wchar_t representation.
#define BOOST_PP_CONFIG_FLAGS() (BOOST_PP_CONFIG_STRICT())
#define BOOST_155_PP_CONFIG_FLAGS() (BOOST_155_PP_CONFIG_STRICT())
#define BOOST_NO_INTRINSIC_WCHAR_T
#define BOOST_155_NO_INTRINSIC_WCHAR_T

#include "../CrossCompilerDeterminism/LegacyCompilerConfig.h"
