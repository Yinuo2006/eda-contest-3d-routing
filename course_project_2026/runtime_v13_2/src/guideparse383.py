"""Canonical ASCII fast path; full reference parser handles every other input."""
from pathlib import Path
from collections import defaultdict
import ctypes,hashlib,json,os,struct

_library=None


def library():
    global _library
    if _library is not None:return _library
    root=Path(__file__).resolve().parent
    manifest=root/'native_guide383_manifest.json'
    if not manifest.is_file():return None
    record=json.loads(manifest.read_text(encoding='utf8'))
    binary=root/record['binary'];source=root/'native_helpers/guideparse383.cpp'
    for path,key in ((binary,'sha256'),(source,'source_sha256')):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=record[key]:
            raise ValueError('Guide scanner software identity differs')
    lib=ctypes.CDLL(str(binary))
    lib.guide383_parse.argtypes=[ctypes.c_char_p,ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t),
        ctypes.POINTER(ctypes.c_size_t)]
    lib.guide383_parse.restype=ctypes.c_int
    lib.guide383_free.argtypes=[ctypes.c_void_p];lib.guide383_free.restype=None
    _library=lib;return lib


def parse(path,split_only,rect_type):
    if not split_only:return None
    lib=library()
    if lib is None:return None
    address=ctypes.c_void_p();length=ctypes.c_size_t()
    scanned=ctypes.c_size_t();retained=ctypes.c_size_t()
    code=lib.guide383_parse(os.fsencode(path),ctypes.byref(address),ctypes.byref(length),
        ctypes.byref(scanned),ctypes.byref(retained))
    if code:return None
    try:data=ctypes.string_at(address,length.value)
    finally:lib.guide383_free(address)
    records=defaultdict(list);offset=0;count=0
    while offset<len(data):
        n,=struct.unpack_from('<I',data,offset);offset+=4
        name=data[offset:offset+n].decode('ascii');offset+=n
        n,=struct.unpack_from('<I',data,offset);offset+=4
        layer=data[offset:offset+n].decode('ascii');offset+=n
        x1,y1,x2,y2=struct.unpack_from('<4q',data,offset);offset+=32
        records[name].append(rect_type(layer,x1,y1,x2,y2));count+=1
    if offset!=len(data) or count!=retained.value:
        raise ValueError('Guide scanner protocol differs')
    if os.environ.get('CAL_DIAG'):
        with (Path(os.environ['CAL_DIAG'])/'nativeguide383.jsonl').open('a',encoding='utf8') as f:
            f.write(json.dumps(dict(native=True,scanned_rectangles=scanned.value,
                selected_rectangles=count,selected_nonempty_nets=len(records),
                all_numeric_fields_scanned=True))+'\n')
    return records
