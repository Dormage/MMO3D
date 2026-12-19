import importlib.util, sys
spec=importlib.util.spec_from_file_location('famnit_build','/home/dormage/code/MMO3D2/art/famnit/build.py')
fam=importlib.util.module_from_spec(spec); spec.loader.exec_module(fam)
print('famnit imported', fam.SCENE.name, fam.MAT.name)
print('base', fam.group, fam.finish, fam.make_arm, fam.scholar_hair)
print('scene objects', [o.name for o in bpy.context.scene.objects])
