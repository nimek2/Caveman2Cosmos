#pragma once

// Expand one ordered list into the length, values, and assignments of a record.
#define PACKED_SAVE_FIELD_COUNT(type, member) + 1
#define PACKED_SAVE_FIELD_WRITE(type, member) static_cast<int>(member),
#define PACKED_SAVE_FIELD_READ(type, member) member = static_cast<type>(*nextValue++);
