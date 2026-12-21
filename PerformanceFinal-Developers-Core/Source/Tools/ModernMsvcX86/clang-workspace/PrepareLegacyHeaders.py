"""Make Clang parse local VC 7.1 headers without changing their data layout."""

from pathlib import Path


lab = Path(__file__).resolve().parent
source = lab.parent / 'deps/Microsoft Visual C++ Toolkit 2003/include'
overlay = lab / 'legacy-include'
overlay.mkdir(exist_ok=True)
edits = {
    'xstring': [
        (b'(basic_string<_Elem, _Traits, _Alloc>::size_type)(-1);',
         b'(typename basic_string<_Elem, _Traits, _Alloc>::size_type)(-1);'),
    ],
    'limits.h': [
        (b'#define LLONG_MIN     0x8000000000000000', b'#define LLONG_MIN     (-9223372036854775807LL - 1)'),
    ],
    'stddef.h': [
        (b'#define offsetof(s,m)   (size_t)( (ptrdiff_t)&(((s *)0)->m) )',
         b'#define offsetof(s,m)   __builtin_offsetof(s,m)'),
        (b'#define offsetof(s,m)   (size_t)&(((s *)0)->m)',
         b'#define offsetof(s,m)   __builtin_offsetof(s,m)'),
    ],
    'stdarg.h': [
        (b'#define va_start(ap,v)  ( ap = (va_list)_ADDRESSOF(v) + _INTSIZEOF(v) )\r\n'
         b'#define va_arg(ap,t)    ( *(t *)((ap += _INTSIZEOF(t)) - _INTSIZEOF(t)) )\r\n'
         b'#define va_end(ap)      ( ap = (va_list)0 )\r\n\r\n'
         b'#elif   defined(_M_MRX000)',
         b'#define va_start(ap,v)  __builtin_va_start(ap,v)\r\n'
         b'#define va_arg(ap,t)    __builtin_va_arg(ap,t)\r\n'
         b'#define va_end(ap)      __builtin_va_end(ap)\r\n\r\n'
         b'#elif   defined(_M_MRX000)'),
    ],
}
for filename, replacements in edits.items():
    data = (source / filename).read_bytes()
    for old, new in replacements:
        if data.count(old) != 1:
            raise ValueError(f'Unexpected header anchor in {filename}: {old!r}')
        data = data.replace(old, new)
    (overlay / filename).write_bytes(data)
