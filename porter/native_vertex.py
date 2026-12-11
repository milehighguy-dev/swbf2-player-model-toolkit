"""Native skinned VBUF layouts used by the PC model compiler."""
import struct

def skin_at(buffer,index):
 count,stride,flags=struct.unpack_from('<III',buffer)
 assert 0<=index<count and flags&4 and len(buffer)>=12+count*stride
 at=12+index*stride;packed=bool(flags&0x1000);blended=bool(flags&8)
 if blended:
  if packed:
   word=struct.unpack_from('<I',buffer,at+8)[0];a=((word>>16)&255)/255;b=((word>>8)&255)/255;offset=12
  else:a,b=struct.unpack_from('<2f',buffer,at+12);offset=20
  weights=[a,b,1-a-b]
 else:weights=[1.0];offset=8 if packed else 12
 word=struct.unpack_from('<I',buffer,at+offset)[0]
 indices=[(word>>16)&255,(word>>8)&255,word&255]
 return indices[:len(weights)],weights

def surface_offsets(flags):
 # Unpacked position, optional two blend weights, indices, normal, optional
 # diffuse colour, then UV. Rigid skin still has one packed bone-index word.
 assert not flags&0x1000 and flags in [550,558,678,686,614,622,742,750],flags
 normal=24 if flags&8 else 16
 return normal,normal+12+(24 if flags&64 else 0)+(4 if flags&128 else 0)
