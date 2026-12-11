"""Independent source shader fixtures and native MSH material round trips."""
import tempfile,unittest,json,struct
from pathlib import Path
import numpy as np
from PIL import Image
from standalone.model import Material
from standalone.msh import Scene,read,save
from standalone.materials import prepare,environment,normal_image,cross
from standalone.source_materials import txi_effects,jka_material,bh_effects,goh_effects
from standalone.kotor import tpc

class MaterialTests(unittest.TestCase):
 def images(self,root):
  for name,color in [('diffuse',(100,120,140,64)),('normal',(128,128,255,128)),('mask',(32,64,192,128))]:Image.new('RGBA',(8,8),color).save(root/(name+'.png'))
  return root/'diffuse.png'

 def test_all_msh_fields_and_optional_texture_slot_holes_roundtrip(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'material.msh';m=Material('test',Path('diffuse.tga'),160,26,(2,3),(.2,.4,.6),42.,Path('normal.tga'),None,Path('cube.tga'));save(p,Scene('m',[],{'test':m}));n=read(p).materials['test']
   self.assertEqual((n.flags,n.rendertype,n.data),(160,26,(2,3)));self.assertEqual((n.texture,n.texture1,n.texture2,n.texture3),(m.texture,m.texture1,None,m.texture3));np.testing.assert_allclose(n.specular_color,m.specular_color);self.assertEqual(n.specular_power,42.)

 def test_kotor_inverse_alpha_is_gloss_not_opacity_and_missing_env_is_reported(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);p=self.images(root);e=txi_effects('envmaptexture missing_cube',root);out,mapping,overlay,report=prepare({'body':Material('body',p,effects=e)},root,'t')
   m=out[mapping['body']];self.assertEqual(m.rendertype,4);self.assertTrue(m.flags&128);self.assertFalse(m.flags&(4|16));self.assertEqual(Image.open(root/m.texture).getpixel((0,0))[3],191);self.assertTrue(any('Missing texture' in s for s in report['materials'][0]['approximations']))

 def test_normal_alpha_keeps_gloss_separate_from_opacity(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);p=self.images(root);e=dict(alphaMode='blend',normalMap=str(root/'normal.png'),specularMap=str(root/'mask.png'),specularChannel='a');out,mp,_,_=prepare({'x':Material('x',p,effects=e)},root,'n');m=out[mp['x']]
   self.assertEqual(m.rendertype,28);self.assertTrue(m.flags&4 and m.flags&32 and m.flags&128);self.assertEqual(Image.open(root/m.texture).getpixel((0,0))[3],64);self.assertEqual(Image.open(root/m.texture1).getpixel((0,0))[3],128)

 def test_emission_uses_a_separate_masked_pass_and_preserves_diffuse(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);p=self.images(root);e=dict(emissionColor=[1.,1.,1.],emissionMask=str(root/'mask.png'),emissionChannel='b');out,mp,over,report=prepare({'x':Material('x',p,effects=e)},root,'e');m=out[mp['x']];emit=out[over[mp['x']]]
   self.assertFalse(m.flags&1);self.assertTrue(emit.flags&1 and emit.flags&2 and emit.flags&64);self.assertEqual(Image.open(root/m.texture).getpixel((0,0))[:3],(100,120,140));self.assertEqual(Image.open(root/emit.texture).getpixel((0,0))[:3],(75,90,105))

 def test_height_and_unity_ag_normals_are_normalized(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);self.images(root)
   for height,e in [(True,{}),(False,{'normalEncoding':'unity_ag','normalFlipY':True})]:
    a=normal_image(root/'normal.png',e,(8,8),height);np.testing.assert_allclose(np.linalg.norm(a[...,:3]*2-1,axis=2),1.,atol=1e-6)

 def test_dds_cubemap_preserves_six_distinct_faces(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);colors=['red','green','blue','yellow','cyan','magenta'];blobs=[]
   for i,color in enumerate(colors):
    p=root/(str(i)+'.dds');Image.new('RGBA',(4,4),color).save(p);blobs.append(p.read_bytes())
   header=bytearray(blobs[0][:128]);struct.pack_into('<I',header,112,0xfe00);p=root/'cube.dds';p.write_bytes(header+b''.join(b[128:] for b in blobs));im,_=environment(p)
   for color,(x,y) in zip(colors,[(2,1),(0,1),(1,0),(1,2),(1,1),(3,1)]):self.assertEqual(im.getpixel((x*4,y*4)),Image.new('RGBA',(1,1),color).getpixel((0,0)))

 def test_unity_saved_material_overrides_exported_fbx_specular_defaults(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);self.images(root);e=goh_effects('body',root,{},dict(m_Name='body'),{},dict(specular=True,emissionColor=[1.,1.,1.]))
   self.assertFalse(e.get('specular'));self.assertEqual(e['emissionColor'],[0.,0.,0.])

 def test_bh_sphere_projection_matches_traced_uv_and_image_row_conventions(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);a=np.zeros((64,64,4),dtype=np.uint8);a[...,0]=np.arange(64)[None,:]*4;a[...,1]=np.arange(64)[:,None]*4;a[...,3]=255;p=root/'sphere.png';Image.fromarray(a).save(p)
   e=bh_effects(root,p.name,2);im,_=environment(p,e['environmentLayout'],e['environmentImageYSign'],e['environmentFaceSize']);self.assertEqual(im.size,(1024,768))
   # +Y and -Y face centres must select lower and upper image rows,
   # respectively, after negative Blender UV V becomes positive PIL row Y.
   top=im.getpixel((384,128));bottom=im.getpixel((384,640));self.assertGreater(top[1],180);self.assertLess(bottom[1],75)
   # Independent scalar oracle at a non-central sample on +Z.
   col,row=51,83;x=(col+.5)/256*2-1;y=-((row+.5)/256*2-1);z=1.;length=np.sqrt(x*x+y*y+z*z);x,y,z=x/length,y/length,z/length;den=np.sqrt(2*(1+z));px=(.5+.5*x/den)*64-.5;py=(.5+.5*y/den)*64-.5
   pixel=im.getpixel((256+col,256+row));self.assertLessEqual(abs(pixel[0]-round(px*4)),1);self.assertLessEqual(abs(pixel[1]-round(py*4)),1)

 def test_tpc_cubemap_reads_face_mips_and_cross_positions(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);header=bytearray(128);struct.pack_into('<IfHHBB',header,0,0,1.,2,12,2,2);colors=[(255,0,0),(0,255,0),(0,0,255),(255,255,0),(255,0,255),(0,255,255)];payload=b''.join(bytes(c)*5 for c in colors);p=root/'cube.tpc';p.write_bytes(header+payload+b'cube 1\n')
   with self.assertRaisesRegex(ValueError,'Cubemap'):tpc(p)
   im,txi=tpc(p,cubemap=True);self.assertEqual(im.size,(8,6));self.assertIn('cube',txi)
   for color,(x,y) in zip(colors,[(2,1),(0,1),(1,0),(1,2),(1,1),(3,1)]):self.assertEqual(im.getpixel((x*2,y*2))[:3],color)
   env,_=environment(p,'kotor');self.assertEqual(env.tobytes(),im.tobytes())

 def test_jka_shader_reads_stage_images_reflection_emission_and_cutout(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);self.images(root);(root/'shaders').mkdir();(root/'shaders/test.shader').write_text('test/shader\n{\n cull disable\n { map diffuse.png alphaFunc GE128 }\n { map mask.png tcGen environment blendFunc add }\n { map normal.png blendFunc add glow }\n}')
   p,e=jka_material(root,'test/shader');self.assertEqual(Path(p).name,'diffuse.png');self.assertTrue(e['twoSided']);self.assertEqual(e['alphaMode'],'cutout');self.assertTrue(e['environmentMap'].endswith('mask.png'));self.assertTrue(e['emissionMap'].endswith('normal.png'))

 def test_bh_dispatch_is_used_instead_of_conflicting_mat_label(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)/'textures';root.mkdir();self.images(root);e=bh_effects(root,'diffuse.png',6);self.assertEqual(e['alphaMode'],'additive');self.assertTrue(e['unlit']);e=bh_effects(root,'diffuse.png',3);self.assertTrue(e['invertGloss']);self.assertTrue(e['warnings'])

 def test_jka_opaque_base_and_lighting_specular_use_the_stage_rgb_mask(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);self.images(root);(root/'shaders').mkdir();(root/'shaders/test.shader').write_text('test/head { { map diffuse.png blendFunc GL_ONE GL_ZERO rgbGen lightingDiffuse } { map mask.png blendFunc GL_SRC_ALPHA GL_ONE alphaGen lightingSpecular } }')
   p,e=jka_material(root,'test/head');self.assertEqual(e['alphaMode'],'opaque');self.assertEqual(e['specularChannel'],'luma');self.assertTrue(e['specularMap'].endswith('mask.png'));out,mp,_,_=prepare({'head':Material('head',p,effects=e)},root,'j');m=out[mp['head']];self.assertEqual(m.rendertype,4);self.assertFalse(m.flags&4);self.assertTrue(m.flags&128)
   # RGB (32,64,192) yields about 66; alpha=128 and diffuse alpha=64
   # must not be mistaken for this independently authored specular mask.
   self.assertAlmostEqual(Image.open(root/m.texture).getpixel((0,0))[3],66,delta=1)

 def test_goh_unity_metadata_resolves_texture_ids_and_blue_emission_mask(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);self.images(root);raw=dict(m_ValidKeywords=['_BLUECHANNEL_EMISSIVE','_MATCAPMODE_DUAL'],m_SavedProperties=dict(m_TexEnvs=[['_Mask',dict(m_Texture=dict(m_PathID=1))]],m_Floats=[['_IllumAmt',2.],['_Mode',1.]],m_Colors=[]));inventory=dict(assets=[dict(type='Texture2D',id=1,name='mask')]);e=goh_effects('body',root,{},raw,inventory)
   self.assertEqual(e['emissionChannel'],'b');self.assertEqual(e['emissionColor'],[2.]*3);self.assertEqual(e['alphaMode'],'cutout');self.assertTrue(e['emissionMask'].endswith('mask.png'));self.assertTrue(any('MatCap' in s for s in e['warnings']))

if __name__=='__main__':unittest.main()
