"""Offline tests of editable 3MF objects in the plate snapshot."""
from io import BytesIO
import json
import unittest
from zipfile import ZipFile

from paths import snapshot


MESH = """<mesh><vertices>
<vertex x="0" y="0" z="0"/><vertex x="1" y="0" z="0"/>
<vertex x="0" y="1" z="0"/><vertex x="0" y="0" z="1"/>
</vertices><triangles>
<triangle v1="0" v2="2" v3="1"/><triangle v1="0" v2="1" v3="3"/>
<triangle v1="0" v2="3" v3="2"/><triangle v1="1" v2="2" v3="3"/>
</triangles></mesh>"""
PART = f'<object id="1">{MESH}</object>'
REF = '<component objectid="1" p:path="/3D/Objects/part.model"/>'
MODEL = ('<model xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
         'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" unit="millimeter">')
RELS = ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel-1" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
ROOT = (f'{MODEL}<resources><object id="2"><components>{REF}</components></object></resources>'
        '<build><item objectid="2"/></build></model>')
CHILD = f'{MODEL}<resources>{PART}</resources></model>'
CODE = ('M83\nM109 S200\nG1 X0 Y0 Z0.2 F30000\n;LAYER_CHANGE\nG1 X1 E1 F600\n'
        ';LAYER_CHANGE\nG1 Z0.4\nG1 Y0.1 E1\n;LAYER_CHANGE\nG1 Z0.6\nG1 Y0.2 E1\n'
        ';LAYER_CHANGE\nG1 Z0.8\nG1 Y0.3 E1\n'
        ';LAYER_CHANGE\nG1 Z1\nG1 Y1 E1 F600\n')
INSTANCE = ('<model_instance><metadata key="object_id" value="2"/>'
            '<metadata key="instance_id" value="0"/></model_instance>')


def layout(root=ROOT, child=CHILD, nested=None, *, screen=False, number='1', other='',
           parts='', code=CODE, repeat=False, raft=0, nozzle=0.4, rels=RELS, children=None):
    buf = BytesIO()
    with ZipFile(buf, 'w') as z:
        if rels is not None:
            z.writestr('_rels/.rels', rels)
        if children is not None:
            z.writestr('3D/_rels/3dmodel.model.rels', children)
        z.writestr('3D/3dmodel.model', root)
        if child is not None:
            z.writestr('3D/Objects/part.model', child)
        if nested is not None:
            z.writestr('3D/Objects/sub.model', nested)
        z.writestr('Metadata/project_settings.config', json.dumps(dict(
            printable_area=['-5x-5','5x-5','5x5','-5x5'], printable_height='10', layer_height='0.2',
            filament_type=['PLA'], nozzle_temperature=['200'], nozzle_temperature_initial_layer=['200'],
            travel_speed=['500'], raft_layers=str(raft), nozzle_diameter=['0.4'],
            min_layer_height=['0.08'], max_layer_height=['0.28'])))
        instances = INSTANCE
        boxes = [dict(name='solid', bbox=[0,0,1,1])]
        if repeat:
            instances += INSTANCE.replace('value="0"', 'value="1"')
            boxes.append(dict(name='solid', bbox=[3,0,4,1]))
        member = f'Metadata/plate_{number}'
        if screen:
            z.writestr(member+'.gcode', code)
            z.writestr(member+'.json', json.dumps(dict(nozzle_diameter=nozzle, bbox_objects=boxes)))
        mapping = f'<metadata key="gcode_file" value="{member}.gcode"/>' if screen else ''
        z.writestr('Metadata/model_settings.config', f"""
        <config><object id="2"><metadata key="name" value="solid"/>{parts}</object>
        <plate><metadata key="plater_id" value="{number}"/>{mapping}
        {instances}</plate>{other}</config>""")
    return snapshot(buf, number, screen=screen)['layout']


class EditableModels(unittest.TestCase):
    def test_start_relationship(self):
        layout(rels=RELS.replace('/3D/3dmodel.model', '3D/3dmodel.model'))
        for rels in (None, RELS.replace('/3D/3dmodel.model', '/3D/missing.model'),
                     RELS.replace('/3D/3dmodel.model', ''), RELS.replace('Id=', 'TargetMode="External" Id='),
                     RELS.replace('</Relationships>', RELS[RELS.index('<Relationship '):])):
            with self.subTest(rels=rels), self.assertRaisesRegex(ValueError,'root'):
                layout(rels=rels)
        with self.assertRaisesRegex(ValueError,'root'):
            layout(root='')

    def test_only_core_geometry_and_production_component_references(self):
        layout(ROOT.replace('xmlns:p=', 'xmlns:q=').replace('p:path=', 'q:path='))
        for name,bad in {
            'foreign': ROOT.replace('p:path=', 'xmlns:q="urn:unrelated" q:path='),
            'unqualified': ROOT.replace('p:path=', 'path='),
            'missing core': ROOT.replace(' xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"', ''),
            'external build': ROOT.replace('<item ', '<item p:path="/3D/missing.model" '),
            'ambiguous ID': ROOT.replace('</resources>',PART.replace('id="1"', 'id="02"')+'</resources>'),
        }.items():
            child=CHILD.replace(' xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"', '') if name=='missing core' else CHILD
            with self.subTest(name=name),self.assertRaises(ValueError):
                layout(bad,child)
        for bad in [CHILD.replace('x="1"', 'x="0_1"'),CHILD.replace('<object ', '<object type="other" ')]:
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                layout(child=bad)

    def test_extension_nodes_cannot_hide_a_core_item_or_resource(self):
        shadow='<q:item xmlns:q="urn:other" objectid="2" transform="1 0 0 0 1 0 0 0 1 4 0 0"/>'
        xml=ROOT.replace('<build>','<build>'+shadow)
        with self.assertRaisesRegex(ValueError,'disabled'):
            layout(xml.replace('<item ', '<item printable="0" '))
        layout(xml,screen=True)
        resource='<q:object xmlns:q="urn:other" id="2"/>'
        xml=xml.replace('<resources>','<resources>'+resource)
        self.assertNotEqual(layout(xml),layout(xml.replace('<object id="2"','<object name="other" id="2"')))
        self.assertNotEqual(layout(xml),layout(xml.replace('<item ', '<item transform="1 0 0 0 1 0 0 0 1 1 0 0" ')))

    def test_non_mm_model_or_part(self):
        for root, child in [(ROOT.replace('millimeter', 'inch'), CHILD),
                            (ROOT, CHILD.replace('millimeter', 'meter'))]:
            with self.subTest(root=root[:170]), self.assertRaises(ValueError):
                layout(root, child)

    def test_conflicting_component_relationships(self):
        rels=RELS.replace('/3D/3dmodel.model','/3D/Objects/part.model')
        layout(children=rels)
        layout(children=rels.replace('/3D/Objects/', 'Objects/'))
        for bad in (rels.replace('part.model','wrong.model'),
                    rels.replace('Id=', 'TargetMode="External" Id=')):
            with self.subTest(bad=bad),self.assertRaisesRegex(ValueError,'relationship'):
                layout(children=bad)

    def test_missing_empty_or_ambiguous_component(self):
        for name, child in dict(missing=None, empty='', blank='<model/>',
                                wrong_id=CHILD.replace('id="1"', 'id="7"'),
                                duplicate=CHILD.replace(PART, PART * 2), absent=CHILD.replace(MESH, ''),
                                empty_refs=CHILD.replace(MESH, '<components/>'),
                                cyclic=CHILD.replace(MESH, '<components><component objectid="1"/></components>')).items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                layout(child=child)
        for extra in ('<item objectid="8"/>', '<item objectid="2" transform="1 0 0 0 1 0 0 0 0 0 0 0"/>'):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                layout(ROOT.replace('</build>', extra + '</build>'))

    def test_invalid_solid(self):
        for old, new in [('x="1"', 'x="nan"'), ('v1="1"', 'v1="-1"'), ('v1="1"', 'v1="4"'),
                         ('v1="1"', 'v1="0_1"'), ('<mesh>', '<mesh xmlns="urn:non-3mf">'),
                         ('v1="1"', 'v1="2"'), ('x="1"', 'x="0"'),
                         ('<triangle v1="0" v2="2" v3="1"/>', ''), (MESH, '<mesh/>')]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                layout(child=CHILD.replace(old, new))

    def test_only_rigid_motion_at_every_reference(self):
        for tag in ('item', 'component'):
            def moved(matrix):
                return ROOT.replace(f'<{tag} ', f'<{tag} transform="{matrix}" ')
            layout(moved('0.707107 0.707107 0 -0.707107 0.707107 0 0 0 1 -5.5 0 7'))
            for matrix in ('', '1 0 0', '0.5 0 0 0 1 0 0 0 1 0 0 0',
                           '1 1 0 0 1 0 0 0 1 0 0 0', '1 0 0 0 0 0 0 0 1 0 0 0',
                           '1 0 0 0 1 0 0 0 -1 0 0 0', '1 0 0 0 1 0 0 0 1 0 inf 0'):
                with self.subTest(tag=tag, matrix=matrix), self.assertRaises(ValueError):
                    layout(moved(matrix))

    def test_reused_inline_objects_affect_layout(self):
        inline = ROOT.replace('<resources>', '<resources>' + PART).replace(REF, '<component objectid="1"/>' * 2)
        self.assertNotEqual(layout(inline, None), layout(inline.replace('x="1"', 'x="2"'), None))

    def test_nested_objects_affect_layout(self):
        child = CHILD.replace(MESH, '<components>' + REF.replace('part.model', 'sub.model') + '</components>')
        self.assertNotEqual(layout(ROOT, child, CHILD), layout(ROOT, child, CHILD.replace('x="1"', 'x="2"')))
        with self.assertRaises(ValueError):
            layout(ROOT, child, CHILD.replace('millimeter', 'inch'))

    def test_mesh_must_cover_footprint_and_match_sliced_height(self):
        layout(screen=True)
        for axis in 'xyz':
            with self.subTest(axis=axis), self.assertRaises(ValueError):
                layout(child=CHILD.replace(f'{axis}="1"', f'{axis}="0.5"'), screen=True)
        rotated = ROOT.replace('<component ', '<component transform="0 1 0 -1 0 0 0 0 1 1 0 0" ')
        layout(rotated, screen=True)
        with self.assertRaises(ValueError):
            layout(rotated.replace(' 1 0 0" ', ' 5 0 0" '), screen=True)

    def test_unused_vertices_cannot_expand_a_solid(self):
        extra = '<vertex x="1" y="0" z="1"/></vertices>'
        child = CHILD.replace('</vertices>', extra)
        layout(child=child, screen=True)
        with self.assertRaises(ValueError):
            layout(child=child.replace('x="1"', 'x="0.5"', 1), screen=True)

    def test_full_projection_bed_and_late_extrusion(self):
        for width in ('4', '100'):
            with self.subTest(width=width), self.assertRaises(ValueError):
                layout(child=CHILD.replace('x="1"', f'x="{width}"'), screen=True)
        with self.assertRaises(ValueError):
            layout(code=CODE.replace('G1 Y1', 'G1 X4 Y4'), screen=True)

    def test_missing_intermediate_markers(self):
        with self.assertRaisesRegex(ValueError,'layer|height'):
            layout(code='M83\nM109 S200\nG1 X0 Y0 Z0.2 F30000\n;LAYER_CHANGE\nG1 X1 E1 F600\n'
                        ';LAYER_CHANGE\nG1 Z1\nG1 Y1 E1 F600\n',screen=True)
        layout(screen=True,code=CODE.replace('G1 Z0.4',';Z:0.45\n;HEIGHT:0.25\nG1 Z0.45'))
        layout(screen=True,code=CODE.replace('G1 Z0.4',';HEIGHT:0.2\nG1 Z0.4\n;TYPE:Internal Bridge\n;HEIGHT:0.4'))
        for bad in (';Z:0.4\nG1 Z0.45',';HEIGHT:0.2\nG1 Z0.45','G1 Z0.21',';Z:nan\nG1 Z0.4'):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                layout(screen=True,code=CODE.replace('G1 Z0.4',bad))

    def test_plate_nozzle_cannot_relax_project_tolerance(self):
        layout(screen=True, nozzle=0.400000006)
        with self.assertRaises(ValueError):
            layout(screen=True, nozzle=5, child=CHILD.replace('x="1"', 'x="4"'))

    def test_raft_and_unresolved_tip_need_manual_review(self):
        with self.subTest(flag='raft'), self.assertRaisesRegex(ValueError, 'raft'):
            layout(screen=True, raft=2)
        with self.subTest(flag='tip'), self.assertRaisesRegex(ValueError, 'tip|Orca'):
            layout(screen=True, child=CHILD.replace('z="1"', 'z="3"'))

    def test_grid_origin_is_independent_of_sliced_position(self):
        empty = '<plate><metadata key="plater_id" value="1"/></plate>'
        for n, xyz, other in [('2', '12 0 0', empty), ('3', '0 -12 0', empty + empty.replace('"1"', '"2"'))]:
            root = ROOT.replace('<item ', f'<item transform="1 0 0 0 1 0 0 0 1 {xyz}" ')
            layout(root, screen=True, number=n, other=other)
            with self.subTest(n=n), self.assertRaises(ValueError):
                layout(root.replace('12 ', '14 '), screen=True, number=n, other=other)

    def test_short_object_cannot_hide_next_to_tall_copy(self):
        second = '<item objectid="2" transform="1 0 0 0 1 0 0 0 1 3 0 0"/>'
        root = ROOT.replace('</build>', second + '</build>')
        code = CODE.replace('G1 X1 E1', 'G1 X1 E1 F600\nG1 Y1 E1\nG1 X3 Y0 F30000\nG1 X4 E1')
        with self.assertRaises(ValueError):
            layout(root, screen=True, repeat=True, code=code)
        layout(root, screen=True, repeat=True, code=code+'G1 X0 Y0 F30000\nG1 X1 E1 F600\n')

    def test_modifier_is_retained_but_cannot_replace_solid_bounds(self):
        aux = REF.replace('objectid="1"', 'objectid="3" transform="2 0 0 0 2 0 0 0 2 0 0 0"')
        root = ROOT.replace(REF, REF + aux)
        child = CHILD.replace(PART, PART + PART.replace('id="1"', 'id="3"'))
        roles = '<part id="1" subtype="normal_part"/><part id="3" subtype="modifier_part"/>'
        for kind in ('modifier_part', 'support_blocker', 'support_enforcer'):
            parts = roles.replace('modifier_part', kind)
            with self.subTest(kind=kind):
                layout(root, child, parts=parts, screen=True)
                with self.assertRaises(ValueError):
                    layout(root, child.replace('x="1"', 'x="0.1"', 1), parts=parts, screen=True)
        for kind in ('negative_part', 'unknown'):
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, 'Orca'):
                layout(root, child, parts=roles.replace('modifier_part', kind), screen=True)

    def test_other_plate_transform_does_not_block_target(self):
        second = '<item objectid="2" transform="2 0 0 0 1 0 0 0 1 12 0 0"/>'
        other = '<plate><metadata key="plater_id" value="2"/>' + INSTANCE.replace('value="0"', 'value="1"') + '</plate>'
        layout(ROOT.replace('</build>', second + '</build>'), screen=True, other=other)


if __name__ == '__main__':
    unittest.main()
