#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <string.h>

typedef struct ZStream {
    const unsigned char *next_in;
    unsigned avail_in;
    unsigned long total_in;
    unsigned char *next_out;
    unsigned avail_out;
    unsigned long total_out;
    char *msg;
    void *state, *alloc, *release, *opaque;
    int data_type;
    unsigned long adler, reserved;
} ZStream;
typedef int (__cdecl *Init)(ZStream *, int, const char *, int);
typedef int (__cdecl *Deflate)(ZStream *, int);
typedef int (__cdecl *End)(ZStream *);

static Init native_init;
static Deflate native_deflate;
static End native_end;
static int init_backend(void)
{
    if (native_init && native_deflate && native_end) return 1;
    HMODULE backend = GetModuleHandleA("zlib12.dll");
    if (!backend) backend = LoadLibraryA("zlib12.dll");
    if (!backend) return 0;
    native_init = (Init)GetProcAddress(backend, "deflateInit_");
    native_deflate = (Deflate)GetProcAddress(backend, "deflate");
    native_end = (End)GetProcAddress(backend, "deflateEnd");
    return native_init && native_deflate && native_end;
}

/* The native shell hashes this small valid zlib frame. The game body travels
   unchanged through the separate, bounded shared-memory slot. */
static const unsigned char marker[] = { 0x78,0x1,0x0,0xf,0x0,0xf0,0xff,0x43,0x32,0x43,0x2d,0x52,0x41,0x57,0x2d,0x53,0x41,0x56,0x45,0x2d,0x56,0x31,0x0,0x0,0x0,0xff,0xff };
enum { CAPACITY = 256 * 1024 * 1024, HEADER_BYTES = 64, SHARED_MAGIC = 0x31575243 };
enum { SLOT_FREE = 0, SLOT_WRITING = 1, SLOT_READY = 2, SLOT_CONSUMED = 3, SLOT_FAILED = 4 };
typedef struct Shared {
    uint32_t magic;
    volatile LONG state;
    uint32_t turn, length, calls, consumed;
    uint32_t reserved[10];
} Shared;
_Static_assert(sizeof(Shared) == HEADER_BYTES, "unexpected shared header layout");
_Static_assert(sizeof(ZStream) == 56, "unexpected native zlib ABI");
typedef int (__cdecl *InflateInit)(ZStream *, const char *, int);
static InflateInit native_inflate_init;
static Deflate native_inflate;
static End native_inflate_end;

static Shared *save_slot, *load_slot;
static ZStream *save_stream, *load_stream;
static HANDLE save_mapping, load_mapping;
static DWORD save_owner;
static uint32_t write_cursor, read_cursor, write_calls;
static int wrote_marker, write_error, save_streams;

static Shared *open_slot(const char *tag, HANDLE *handle)
{
    *handle = OpenFileMappingA(FILE_MAP_WRITE, FALSE, tag);
    if (!*handle) return NULL;
    Shared *result = (Shared *)MapViewOfFile(*handle, FILE_MAP_WRITE, 0, 0, HEADER_BYTES + CAPACITY);
    if (!result || result->magic != SHARED_MAGIC) {
        DWORD error = result ? ERROR_INVALID_DATA : GetLastError();
        if (result) UnmapViewOfFile(result);
        CloseHandle(*handle);
        *handle = NULL;
        SetLastError(error);
        return NULL;
    }
    return result;
}

int __cdecl capture_begin(const char *tag, uint32_t turn)
{
    if (save_slot) { SetLastError(ERROR_BUSY); return 0; }
    save_slot = open_slot(tag, &save_mapping);
    if (!save_slot) return 0;
    if (InterlockedCompareExchange(&save_slot->state, SLOT_WRITING, SLOT_FREE) != SLOT_FREE) {
        UnmapViewOfFile(save_slot);
        CloseHandle(save_mapping);
        save_slot = NULL;
        SetLastError(ERROR_BUSY);
        return 0;
    }
    save_slot->turn = turn;
    save_slot->length = save_slot->calls = save_slot->consumed = 0;
    write_cursor = write_calls = 0;
    wrote_marker = write_error = save_streams = 0;
    save_stream = NULL;
    save_owner = GetCurrentThreadId();
    memset(save_slot->reserved, 0, sizeof(save_slot->reserved));
    save_slot->reserved[0] = save_owner;
    SetLastError(ERROR_SUCCESS);
    return 1;
}

int __cdecl capture_end(void)
{
    if (!save_slot) return 0;
    save_slot->length = write_cursor;
    save_slot->calls = write_calls;
    save_slot->reserved[3] = write_error;
    save_slot->reserved[4] = save_streams;
    save_slot->reserved[5] = write_cursor;
    save_slot->reserved[6] = wrote_marker;
    save_slot->reserved[7] = GetCurrentThreadId();
    int success = !write_error && wrote_marker && save_streams == 1 && write_cursor != 0;
    InterlockedExchange(&save_slot->state, success ? SLOT_READY : SLOT_FAILED);
    UnmapViewOfFile(save_slot);
    CloseHandle(save_mapping);
    save_slot = NULL;
    save_stream = NULL;
    save_owner = 0;
    return success;
}

int __cdecl capture_active(void)
{
    return save_slot != NULL && GetCurrentThreadId() == save_owner;
}

int __cdecl start_deflate(ZStream *stream, int level, const char *version, int size)
{
    if (save_slot) save_slot->reserved[1] = GetCurrentThreadId();
    if (save_slot && GetCurrentThreadId() == save_owner) {
        if (save_streams || size != sizeof(ZStream) || !version || version[0] != '1') {
            write_error = 1;
            return -2;
        }
        ++save_streams;
        save_stream = stream;
        stream->total_in = stream->total_out = 0;
        stream->msg = NULL;
        return 0;
    }
    return init_backend() ? native_init(stream, level, version, size) : -2;
}
int __cdecl stream_deflate(ZStream *stream, int flush)
{
    if (save_slot) save_slot->reserved[2] = (uint32_t)flush;
    if (stream != save_stream || !save_slot) return init_backend() ? native_deflate(stream, flush) : -2;
    if (write_error || (flush != 0 && flush != 2) || stream->avail_in > CAPACITY - write_cursor ||
        (!wrote_marker && stream->avail_out < sizeof(marker))) {
        write_error = 1;
        stream->avail_in = 0;
        return -2;
    }
    unsigned bytes = stream->avail_in;
    if (bytes) {
        memcpy((unsigned char *)save_slot + HEADER_BYTES + write_cursor, stream->next_in, bytes);
        write_cursor += bytes;
        stream->next_in += bytes;
        stream->total_in += bytes;
        stream->avail_in = 0;
        ++write_calls;
    }
    if (!wrote_marker) {
        memcpy(stream->next_out, marker, sizeof(marker));
        stream->next_out += sizeof(marker);
        stream->avail_out -= sizeof(marker);
        stream->total_out += sizeof(marker);
        wrote_marker = 1;
    }
    return 0;
}
int __cdecl end_deflate(ZStream *stream)
{
    if (save_slot && stream == save_stream) return 0;
    return init_backend() ? native_end(stream) : -2;
}

static int load_backend(void)
{
    if (native_inflate_init && native_inflate && native_inflate_end) return 1;
    if (!init_backend()) return 0;
    HMODULE backend = GetModuleHandleA("zlib12.dll");
    native_inflate_init = (InflateInit)GetProcAddress(backend, "inflateInit_");
    native_inflate = (Deflate)GetProcAddress(backend, "inflate");
    native_inflate_end = (End)GetProcAddress(backend, "inflateEnd");
    return native_inflate_init && native_inflate && native_inflate_end;
}
int __cdecl start_inflate(ZStream *stream, const char *version, int size)
{
    return load_backend() ? native_inflate_init(stream, version, size) : -2;
}

int __cdecl stream_inflate(ZStream *stream, int flush)
{
    if (stream != load_stream) {
        if (stream->avail_in != sizeof(marker) || memcmp(stream->next_in, marker, sizeof(marker)))
            return load_backend() ? native_inflate(stream, flush) : -2;
        if (load_stream) return -3;
        char tag[128];
        DWORD size = GetEnvironmentVariableA("BTS_C2C_RAW_LOAD_TAG", tag, sizeof(tag));
        if (!size || size >= sizeof(tag)) return -3;
        load_slot = open_slot(tag, &load_mapping);
        if (!load_slot) return -3;
        if (load_slot->state != SLOT_READY || !load_slot->length || load_slot->length > CAPACITY) {
            UnmapViewOfFile(load_slot);
            CloseHandle(load_mapping);
            load_slot = NULL;
            return -3;
        }
        load_stream = stream;
        read_cursor = 0;
    }
    const uint32_t left = load_slot->length - read_cursor;
    if (!left) return 1;
    const uint32_t n = stream->avail_out < left ? stream->avail_out : left;
    if (!n) return -5;
    memcpy(stream->next_out, (const unsigned char *)load_slot + HEADER_BYTES + read_cursor, n);
    stream->next_out += n;
    stream->avail_out -= n;
    stream->total_out += n;
    read_cursor += n;
    /* Keep the marker outstanding until the engine finishes its reads. */
    return stream->avail_out ? 1 : 0;
}

int __cdecl end_inflate(ZStream *stream)
{
    if (stream == load_stream) {
        load_slot->consumed = read_cursor;
        InterlockedExchange(&load_slot->state, read_cursor == load_slot->length ? SLOT_CONSUMED : SLOT_FAILED);
        UnmapViewOfFile(load_slot);
        CloseHandle(load_mapping);
        load_slot = NULL;
        load_stream = NULL;
    }
    return load_backend() ? native_inflate_end(stream) : -2;
}
