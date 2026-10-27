#pragma once
#include "CvGameCoreDLL.h"

// In-memory stream exercising the real layer's field names, enum remapping,
// optional legacy fields and reconstruction. No game engine is involved.
class CvTaggedSaveFormatWrapper
{
public:
	std::map<std::string, std::vector<int> > fields;
	std::map<int, int> remap;
	template<class T> void write(const char* key, int size, const T* values)
	{
		std::vector<int>& field = fields[key];
		field.clear();
		for (int i = 0; i < size; ++i) field.push_back(values[i]);
	}
	template<class T> void read(const char* key, int size, T* values, bool enums = false)
	{
		std::string normalized(key);
		normalized.erase(std::remove(normalized.begin(), normalized.end(), '&'), normalized.end());
		std::map<std::string, std::vector<int> >::const_iterator field = fields.find(normalized);
		if (field == fields.end()) return;
		assert((int)field->second.size() == size); // match the production wrapper

		for (int i = 0; i < size && i < (int)field->second.size(); ++i)
		{
			int value = field->second[i];
			if (enums && remap.count(value)) value = remap[value];
			values[i] = (T)value;
		}
	}
};
#define WRAPPER_WRITE_CLASS_ENUM_ARRAY(w,c,t,n,v) w.write(c "::" #v,n,v)
#define WRAPPER_READ_CLASS_ENUM_ARRAY_ALLOW_MISSING(w,c,t,n,v) w.read(c "::" #v,n,v,true)
#define WRAPPER_WRITE_ARRAY(w,c,n,v) w.write(c "::" #v,n,v)
#define WRAPPER_READ_ARRAY(w,c,n,v) w.read(c "::" #v,n,v)
#define WRAPPER_WRITE(w,c,v) w.write(c "::" #v,1,&v)
#define WRAPPER_READ(w,c,v) w.read(c "::" #v,1,v)
