#ifndef C2C_LEGACY_COMPILER_CONFIG_H
#define C2C_LEGACY_COMPILER_CONFIG_H

// Preserve the legacy library selections without telling Boost that the
// compiler has VC 7.1's language restrictions.
#include <boost155/config.hpp>
#undef BOOST_155_HAS_STDINT_H
#define PICOJSON_USE_RVALUE_REFERENCE 0
#define C2C_LEGACY_STL 1

#endif
