#include "PortableGrowthMath.h"
#include <cstdio>
#include <cstring>

static unsigned int digest()
{
    unsigned int result = 2166136261u, random = 3;
    for (int trial = 0; trial < 10000; ++trial)
    {
        float sum = 0;
        for (int step = 0; step < 12; ++step)
        {
            random = random * 1664525u + 1013904223u;
            PortableGrowthMath::change(sum, static_cast<int>((random >> 8) % 151) - 50, true);
            unsigned int bits;
            std::memcpy(&bits, &sum, sizeof(bits));
            result = (result ^ bits) * 16777619u;
            result = (result ^ static_cast<unsigned int>(PortableGrowthMath::percentage(sum))) * 16777619u;
        }
    }
    return result;
}

int main()
{
    const int exact[] = {0, 20, 25, 50, -50, -5};
    unsigned int expected = 0;
    for (int mode = 0; mode < 3; ++mode)
    {
#if defined(_M_IX86)
        const unsigned int modes[] = {_PC_24, _PC_53, _PC_64};
        _controlfp(modes[mode], _MCW_PC);
        const unsigned int before = _controlfp(0, 0) & _MCW_PC;
#else
        if (mode > 0) break;
#endif
        for (int i = 0; i < sizeof(exact) / sizeof(exact[0]); ++i)
        {
            const int actual = PortableGrowthMath::percentage(PortableGrowthMath::logarithm(exact[i]));
            if (actual != exact[i])
            {
                std::printf("Exact modifier failed: mode=%d input=%d actual=%d\n", mode, exact[i], actual);
                PortableGrowthMath::PrecisionScope scope;
                volatile float ratio = (100.0f + static_cast<float>(exact[i])) / 100.0f;
                volatile double logDouble = std::log(static_cast<double>(ratio));
                volatile float logSingle = static_cast<float>(logDouble);
                volatile float factor = static_cast<float>(std::exp(static_cast<double>(logSingle)));
                volatile float scaled = factor * 100.0f;
                float values[] = {ratio, logSingle, factor, scaled};
                for (int v = 0; v < 4; ++v)
                {
                    unsigned int bits;
                    std::memcpy(&bits, &values[v], sizeof(bits));
                    std::printf("value=%d bits=%08X\n", v, bits);
                }
                std::printf("control=%08X\n", _controlfp(0, 0));
                return 1;
            }
        }
        float sum = 0;
        PortableGrowthMath::change(sum, 5, true);
        PortableGrowthMath::change(sum, 5, true);
        if (PortableGrowthMath::percentage(sum) != 10) return 2; // 10.25%, retain truncation.
        sum = 0;
        PortableGrowthMath::change(sum, -5, true);
        PortableGrowthMath::change(sum, -5, true);
        if (PortableGrowthMath::percentage(sum) != -9) return 3; // -9.75%, retain truncation.
        sum = 0;
        PortableGrowthMath::change(sum, 20, true);
        PortableGrowthMath::change(sum, 20, false);
        if (PortableGrowthMath::percentage(sum) != 0) return 4;
        const unsigned int current = digest();
        if (mode == 0) expected = current;
        if (current != expected) return 5;
#if defined(_M_IX86)
        if ((_controlfp(0, 0) & _MCW_PC) != before) return 6;
#endif
        std::printf("Growth math: 120000 operations, mode=%d digest=%08X\n", mode, current);
    }
    return 0;
}
