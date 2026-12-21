#include <list>
#include <string>
#include <vector>

class CvMainMenuInfo
{
public:
    __declspec(dllexport) std::string getScene() const;
};

std::string CvMainMenuInfo::getScene() const
{
    return std::string("SNFR");
}

extern "C" __declspec(dllexport) void __cdecl getLayout(unsigned* values)
{
    const std::string text("SNFR");
    values[0] = sizeof(text);
    values[1] = sizeof(std::wstring);
    values[2] = sizeof(std::vector<int>);
    values[3] = sizeof(std::list<int>);
    values[4] = text.c_str() - reinterpret_cast<const char*>(&text);
}
