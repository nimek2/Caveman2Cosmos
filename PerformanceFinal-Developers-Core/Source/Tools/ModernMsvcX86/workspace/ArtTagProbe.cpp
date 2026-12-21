#include <string>

class CvString : public std::string {
public:
    CvString(const char* value) { if (value) assign(value); }
    operator const char*() const { return c_str(); }
};

__declspec(noinline) const char* OriginalTag(const CvString* tags) {
    return tags ? tags[0] : NULL;
}

__declspec(noinline) const char* ExplicitTag(const CvString* tags) {
    return tags ? tags[0].c_str() : NULL;
}
