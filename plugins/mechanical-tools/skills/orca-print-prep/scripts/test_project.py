"""Small end-to-end projects for copy, paths and verify. No GUI or printer."""
from hashlib import md5, sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import check
import orca
import semantic_gate
from paths import draw
from test_preflight import binary, tetrahedron
from test_geometry import ROOT, CHILD, RELS, layout


def meta(**kw):
    return ''.join(f'<metadata key="{k}" value="{v}"/>' for k,v in kw.items())


def project(path, *, plates=(1,), embedded=(1,), speed=500, first=250, temp=245,
            code=None, other='', model=CHILD, extras=None, overrides='', assembly='', footprint=None,
            settings=None, plate_fields=None, bed='test', slice_nozzles=None, shift=0):
    config = dict(printer_settings_id='test', print_settings_id='test', filament_settings_id=['A'],
                  nozzle_diameter=['0.4'], filament_type=['PLA'], filament_density=['1.2'],
                  curr_bed_type=bed, printable_height='10', printable_area=['-5x-5','5x-5','5x5','-5x5'],
                  nozzle_temperature=[str(temp)], nozzle_temperature_initial_layer=[str(first)],
                  travel_speed=[str(speed)], **dict.fromkeys(orca.PROCESS_KEYS, '1'))
    config['layer_height']='0.5'
    config.update(enable_support='0',brim_type='no_brim')
    footer = ''.join(f'; {k} = {v[0] if isinstance(v,list) else v}\n' for k,v in config.items()
                     if k not in ('printable_area', 'printable_height'))
    config.update(settings or {})
    layout = '<config><object id="2">' + meta(name='tetra') + overrides + '</object>'
    slices = '<config>'
    items = ''
    with ZipFile(path,'w') as z:
        z.writestr('_rels/.rels',RELS)
        for name,data in (extras or {}).items():
            z.writestr('Metadata/'+name,data)
        for index,n in enumerate(plates):
            items += f'<item objectid="2" transform="1 0 0 0 1 0 0 0 1 {shift if n==1 else 12*(n-1)} 0 0"/>'
            layout += '<plate>' + meta(plater_id=n,**(plate_fields or {}))
            if n in embedded:
                member = f'Metadata/plate_{n}.gcode'
                layout += meta(gcode_file=member)
                plate_nozzle=filament_nozzle=nozzle=''
                if slice_nozzles:
                    a,b,c=slice_nozzles
                    plate_nozzle=meta(nozzle_diameters=a)
                    filament_nozzle=f' nozzle_diameter="{b}"'
                    nozzle=f'<nozzle id="0" nozzle_diameter="{c}"/>'
                slices += ('<plate>' + meta(index=n, weight=1, prediction=12, outside='false') + plate_nozzle +
                           f'<filament id="1" used_g="1" type="PLA"{filament_nozzle}/>{nozzle}' +
                           f'<object identify_id="{n}" skipped="false"/></plate>')
                body = (code if n==1 and code is not None else GCODE) + (other if n==2 else '')
                raw = (body + '; total filament used [g] = 1\n; total layers count = 2\n' + footer).encode()
                z.writestr(member,raw)
                z.writestr(member+'.md5',md5(raw,usedforsecurity=False).hexdigest())
            layout += '<model_instance>' + meta(object_id=2,instance_id=index,identify_id=n) + '</model_instance></plate>'
            x=shift if n==1 else 0
            box = dict(name='tetra',bbox=[x-.5,-.5,x+.5,.5])
            data=dict(bbox_objects=[box],bed_type=bed,nozzle_diameter=[.4],first_layer_time=1)
            z.writestr(f'Metadata/plate_{n}.json',json.dumps(data | (footprint or {})))
        root=ROOT.replace('<component ', '<component transform="1 0 0 0 1 0 0 0 1 -0.5 -0.5 0" ')
        z.writestr('3D/3dmodel.model',root.replace('<item objectid="2"/>',items))
        z.writestr('3D/Objects/part.model',model)
        z.writestr('Metadata/project_settings.config',json.dumps(config))
        z.writestr('Metadata/model_settings.config',layout+assembly+'</config>')
        if embedded:
            z.writestr('Metadata/slice_info.config',slices+'</config>')
    return path


GCODE = """G90
M83
M109 S250
G1 X0 Y0 Z0.5
;LAYER_CHANGE
G1 F30000
G1 X-0.5 Y-0.5
G1 X0.5 E1 F600
G1 X-0.5 Y0.5 E1
;LAYER_CHANGE
M104 S245
G1 Z1
G1 X0 F30000
G1 Y0 E1 F600
M104 S0
"""


class Projects(unittest.TestCase):
    def test_orphan_or_disabled_instance(self):
        for item in ('<item objectid="2"/><item objectid="2"/>','<item objectid="2" printable="0"/>'):
            with self.subTest(item=item),self.assertRaises(ValueError):
                layout(ROOT.replace('<item objectid="2"/>',item))

    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir=Path(temp.name).resolve()
        self.index=0

    def test_unreviewed_paths_cannot_write_delivery(self):
        out=self.dir/'out'
        with self.assertRaisesRegex(ValueError,'plan'):
            check.run(SimpleNamespace(project=project(self.dir/'in.3mf'),action='paths',out=out,
                                      plate='1',revision='A',baseline=None,approved=None,mcp=None,layers=[]))
        self.assertFalse(out.exists())

    def reviewed(self, folder, baseline=None, whole=False, **options):
        folder.mkdir()
        if baseline:
            source=Path(json.loads(baseline.read_bytes())['source'])
        else:
            source=folder/'tetra.stl'
            source.write_bytes(binary(tetrahedron(1)))
        settings=dict(printer_settings_id='test',print_settings_id='test',filament_settings_id=['A'],
                      nozzle_diameter=['0.4'],filament_type=['PLA'],curr_bed_type=options.get('bed','test'),
                      nozzle_temperature=[str(options.get('temp',245))],
                      nozzle_temperature_initial_layer=[str(options.get('first',250))],
                      travel_speed=[str(options.get('speed',500))],layer_height='0.5',wall_loops='1',
                      sparse_infill_density='1',sparse_infill_pattern='1',enable_support='0',
                      top_shell_layers='1',bottom_shell_layers='1',brim_type='no_brim')
        settings.update(options.get('settings') or {})
        plates={str(n):dict(objects=['tetra'],local_settings={}) for n in (options['plates'] if whole else (1,))}
        plan=dict(revision='A',mode='prepare',origin='external',scope='selective' if baseline else 'whole' if whole else 'single',
                  inputs={str(source):sha256(source.read_bytes()).hexdigest()},plates=plates,settings=settings)
        (folder/'request.txt').write_text('本版 A，仅预览。',encoding='utf8')
        self.review(folder,plan)
        return plan

    def review(self,folder,plan):
        (folder/'print.json').write_text(json.dumps(plan))
        record=dict(candidate_sha256=semantic_gate.fingerprint(folder,'print'),status='pass',findings=[],
                    author='fixture-author',reviewer='fixture-reviewer',
                    coverage={'1':dict(fields=['/print/revision'],note='fixture')})
        (folder/'semantic.json').write_text(json.dumps(record))

    def run_check(self, baseline=None, approved=None, mcp=None, action='paths', whole=False, plan=None,
                  local=None, **options):
        self.index+=1
        out=self.dir/str(self.index)
        path=project(out.with_suffix('.3mf'), **options)
        if action=='paths' and plan is None:
            plan=out.with_suffix('.plan')
            values=self.reviewed(plan,baseline,whole,**options)
            if local:
                values['plates']['1']['local_settings']=local
                self.review(plan,values)
        check.run(SimpleNamespace(project=path, action=action, out=out, plate='1', revision='A',
                                  baseline=baseline, approved=approved, all_plates=whole, mcp=mcp, layers=[],plan=plan))
        receipt=out/'evidence.json'
        check.verify(receipt, 'A', action, '1')
        return receipt

    def test_print_handoff_rejects_replaced_review_with_same_author(self):
        folder=self.dir/'plan'
        self.reviewed(folder)
        file=folder/'semantic.json'
        info=json.loads(file.read_bytes())
        expected=[info['candidate_sha256'],check.digest(file),info['author'],info['reviewer']]
        semantic_gate.handoff(folder,'print',*expected)
        with self.assertRaises(ValueError):
            semantic_gate.handoff(folder,'print',*expected,signed='0'*64)
        info['coverage']['1']['note']='replaced'
        file.write_text(json.dumps(info))
        with self.assertRaises(ValueError):
            semantic_gate.handoff(folder,'print',*expected)

    def test_missing_or_stale_review_blocks_paths(self):
        folder=self.dir/'plan'
        self.reviewed(folder)
        (folder/'request.txt').write_text('new request')
        with self.assertRaisesRegex(ValueError,'stale'):
            self.run_check(plan=folder)
        (folder/'semantic.json').unlink()
        with self.assertRaisesRegex(ValueError,'semantic.json'):
            self.run_check(plan=folder)

    def test_reviewed_settings_objects_and_scope_bind_output(self):
        folder=self.dir/'plan'
        values=self.reviewed(folder)
        for edit in [dict(revision='B'),dict(scope='whole'),
                     dict(plates={'2':values['plates']['1']}),
                     dict(plates={'1':dict(objects=['tetra','tetra'],local_settings={})}),
                     dict(settings=values['settings']|dict(wall_loops='3')),
                     dict(settings=values['settings']|dict(outer_wall_speed='50'))]:
            self.review(folder,values|edit)
            with self.subTest(edit=edit), self.assertRaisesRegex(ValueError,'plan'):
                self.run_check(plan=folder)
        self.review(folder,values)
        with self.assertRaisesRegex(ValueError,'local'):
            self.run_check(plan=folder,overrides=meta(wall_loops=4))

    def test_replay_rechecks_review_and_raw_input(self):
        folder=self.dir/'plan'
        values=self.reviewed(folder)
        receipt=self.run_check(plan=folder)
        for path in [folder/'semantic.json',folder/'request.txt',folder/'print.json',folder/'tetra.stl']:
            raw=path.read_bytes()
            path.write_bytes(raw+b' ')
            with self.subTest(file=path),self.assertRaises(ValueError):
                check.verify(receipt,'A','paths','1')
            path.write_bytes(raw)
        self.review(folder,values|dict(revision='B'))
        proof=json.loads(receipt.read_bytes())
        for path in (folder/'print.json',folder/'semantic.json'):
            proof['files'][str(path)]=check.digest(path)
        receipt.write_text(json.dumps(proof))
        with self.assertRaises(ValueError):
            check.verify(receipt,'A','paths','1')

    def test_preflight_rejects_invalid_plan_or_wrong_input(self):
        folder=self.dir/'plan'
        values=self.reviewed(folder)
        def preflight():
            return check.run(SimpleNamespace(action='print-plan',plan=folder))
        self.assertEqual(preflight()['revision'],'A')
        for edit in [dict(inputs={}),dict(plates={}),dict(mode='print'),dict(settings={}),
                     dict(settings=values['settings']|dict(layer_height='nan')),
                     dict(settings=values['settings']|dict(wall_loops='0'))]:
            self.review(folder,values|edit)
            with self.subTest(edit=edit),self.assertRaises(ValueError):
                preflight()
        self.review(folder,values)
        (folder/'tetra.stl').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'input'):
            preflight()

    def test_design_origin_cannot_use_a_legacy_receipt_of_the_same_revision(self):
        folder=self.dir/'plan'
        plan=self.reviewed(folder)
        plan.pop('origin')
        self.review(folder,plan)
        with self.assertRaisesRegex(ValueError,'origin'):
            orca.print_plan.read(folder)
        receipt=self.dir/'evidence.json'
        proof=dict(action='part',revision='A',format=3,spec=str(self.dir/'spec.json'),files={})
        for name in ('approval.json','semantic.json'):
            proof['files'][str(self.dir/name)]=check.digest(folder/'semantic.json')
            (self.dir/name).write_bytes((folder/'semantic.json').read_bytes())
            receipt.write_text(json.dumps(proof))
            plan['origin']={str(receipt):check.digest(receipt)}
            self.review(folder,plan)
            if name=='approval.json':
                with self.assertRaisesRegex(ValueError,'design'):
                    orca.print_plan.read(folder)
        self.assertIn(str(receipt),orca.print_plan.read(folder)[2])
        stl=next(iter(plan['inputs']))
        for listed,ok in ((str(self.dir/'semantic.json'),False),(stl,True)):    # a test piece receipt covers its own STL only
            receipt.write_text(json.dumps(proof|dict(action='trial',function={},revision=plan['revision'],stl=listed,files=proof['files']|{listed:check.digest(listed)})))
            plan['origin']={str(receipt):check.digest(receipt)}
            self.review(folder,plan)
            if ok:
                self.assertIn(str(receipt),orca.print_plan.read(folder)[2])
            else:
                with self.assertRaisesRegex(ValueError,'does not cover'):
                    orca.print_plan.read(folder)
        (self.dir/'semantic.json').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'design'):
            orca.print_plan.read(folder)

    def test_selective_edit_binds_replacement_stl_too(self):
        base=self.run_check(action='copy')
        folder=self.dir/'plan'
        plan=self.reviewed(folder,base)
        source=self.dir/'tetra.stl'
        source.write_bytes(binary(tetrahedron(1)))
        plan['inputs']={str(source):check.digest(source),**plan['inputs']}
        self.review(folder,plan)
        receipt=self.run_check(plan=folder,baseline=base)
        source.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'input'):
            check.verify(receipt,'A','paths','1')

    def test_whole_job_can_reuse_existing_3mf(self):
        opts=dict(plates=(1,2),embedded=(1,2))
        folder=self.dir/'plan'
        plan=self.reviewed(folder,whole=True,**opts)
        source=project(self.dir/'original.3mf',speed=450,**opts)
        plan['inputs']={str(source):check.digest(source)}
        self.review(folder,plan)
        receipt=self.run_check(plan=folder,whole=True,**opts)
        source.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'input'):
            check.verify(receipt,'A','paths','1')

    def test_local_settings_distinguish_object_and_modifier_with_same_id(self):
        a=orca.ET.fromstring('<object id="2">'+meta(wall_loops=4)+'</object>')
        b=orca.ET.fromstring('<object id="2"><part id="2" subtype="modifier_part">'+meta(wall_loops=4)+'</part></object>')
        self.assertNotEqual(orca.local_process(a),orca.local_process(b))

    def test_optional_numeric_settings_are_checked(self):
        folder=self.dir/'plan'
        plan=self.reviewed(folder)
        for key,value in [('outer_wall_speed','FAST'),('outer_wall_speed','nan'),('support_top_z_distance','-1')]:
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):
                orca.print_plan.validate_settings(plan['settings']|{key:value})
        orca.print_plan.validate_settings(plan['settings']|dict(support_top_z_distance='0',initial_layer_speed=['50%']))

    def test_selective_plan_requires_baseline_before_any_output(self):
        base=self.run_check(action='copy')
        plan=self.dir/'plan'
        self.reviewed(plan,base)
        out=self.dir/'unauthorized'
        with self.assertRaisesRegex(ValueError,'baseline'):
            check.run(SimpleNamespace(action='paths',plan=plan,out=out,baseline=None,
                                      project=project(self.dir/'edit.3mf'),approved=None,mcp=None,
                                      plate='1',revision='A',layers=[]))
        self.assertFalse(out.exists())

    def test_modifier_only_plan_rejects_same_id_object_override(self):
        folder=self.dir/'plan'
        plan=self.reviewed(folder)
        plan['plates']['1']['local_settings']={'2':[['part:modifier_part','2','wall_loops','5']]}
        self.review(folder,plan)
        with self.assertRaisesRegex(ValueError,'local settings'):
            self.run_check(plan=folder,overrides=meta(wall_loops=5))

    def test_selective_job_must_use_reviewed_baseline(self):
        first=self.run_check(action='copy')
        other=self.run_check(action='copy',embedded=())
        folder=self.dir/'plan'
        self.reviewed(folder,first)
        with self.assertRaisesRegex(ValueError,'baseline'):
            self.run_check(plan=folder,baseline=other)

    def test_whole_scope_checks_local_settings_on_every_plate(self):
        folder=self.dir/'plan'
        values=self.reviewed(folder,whole=True,plates=(1,2))
        values['plates']['2']['local_settings']={'2':[['object','2','wall_loops','5']]}
        self.review(folder,values)
        with self.assertRaisesRegex(ValueError,'local'):
            self.run_check(plan=folder,whole=True,plates=(1,2),embedded=(1,2))

    def test_preflight_rejects_malformed_plates_and_presets(self):
        folder=self.dir/'plan'
        values=self.reviewed(folder)
        for edit in [dict(plates={'1':dict(objects=['tetra'],local_settings={'2':'invalid'})}),
                     dict(settings=values['settings']|dict(printer_settings_id=['test'])),
                     dict(settings=values['settings']|dict(filament_type='PLA'))]:
            self.review(folder,values|edit)
            with self.subTest(edit=edit),self.assertRaises(ValueError):
                check.run(SimpleNamespace(action='print-plan',plan=folder))

    def test_inspect_only_cannot_replace_original(self):
        source=project(self.dir/'1.3mf')
        folder=self.dir/'plan'
        values=self.reviewed(folder)
        del values['origin']
        values.update(mode='inspect',settings={},inputs={str(source):check.digest(source)})
        self.review(folder,values)
        out=self.dir/'read'
        args=SimpleNamespace(project=source,action='paths',out=out,plate='1',revision='A',
                             baseline=None,approved=None,mcp=None,layers=[],plan=folder)
        check.run(args)
        self.assertIn('只读',(out/'delivery.md').read_text(encoding='utf8'))
        check.verify(out/'evidence.json','A','paths','1')
        args.out=self.dir/'new'
        args.project=project(self.dir/'other.3mf')
        with self.assertRaisesRegex(ValueError,'inspect'):
            check.run(args)

    @patch("orca.subprocess.run", side_effect=AssertionError("unexpected slicer launch"))
    def test_build_fails_before_reading_presets_without_review(self, launch):
        with self.assertRaisesRegex(ValueError,'plan'):
            orca.build(self.dir/'out',4,[self.dir/'missing.stl'],'PLA')
        launch.assert_not_called()

    @patch("orca.subprocess.run", side_effect=AssertionError("unexpected slicer launch"))
    def test_build_rejects_empty_model_list_with_review(self, launch):
        folder=self.dir/'plan'
        plan=self.reviewed(folder,settings=dict(printer_settings_id=orca.MACHINE,print_settings_id=orca.PROCESS,
                           filament_settings_id=[orca.PRESETS['PLA']],wall_loops='4',
                           layer_height='0.2',curr_bed_type=orca.BED))
        plan['plates']['1']['objects']=['tetra.stl']
        self.review(folder,plan)
        with self.assertRaisesRegex(ValueError,'inputs'):
            orca.build(self.dir/'out',4,[],'PLA',folder)
        launch.assert_not_called()
        self.assertFalse((self.dir/'out').exists())

    def test_mock_cli_reads_reviewed_copies_and_preserves_user_profiles(self):
        folder=self.dir/'plan'
        plan=self.reviewed(folder,settings=dict(printer_settings_id=orca.MACHINE,print_settings_id=orca.PROCESS,
                           filament_settings_id=[orca.PRESETS['PLA']],wall_loops='4',
                           layer_height='0.2',curr_bed_type=orca.BED))
        plan['plates']['1']['objects']=['tetra.stl']
        self.review(folder,plan)
        for kind,name in [('machine',orca.MACHINE),('process',orca.PROCESS)]:
            path=self.dir/'OrcaSlicer/user/test'/kind/(name+'.json')
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(dict(name=name,version='1',enable_support='1',print_extruder_variant=['0'])))
        before=path.read_bytes()
        def inspect_staged(cmd,**kwargs):
            process=Path(cmd[cmd.index('--load-settings')+1].split(';')[1])
            filament=cmd[cmd.index('--load-filaments')+1]
            self.assertEqual(json.loads(process.read_bytes())['enable_support'],'0')
            self.assertEqual(json.loads(filament.read_bytes())['nozzle_temperature'],['245'])
        with patch.object(orca,'ORCA',self.dir/'fake.exe'),patch.dict(orca.os.environ,APPDATA=str(self.dir)), \
             patch('orca.subprocess.run',side_effect=inspect_staged) as launch:
            orca.ORCA.touch()
            orca.build(self.dir/'job',4,[folder/'tetra.stl'],'PLA',folder)
            launch.assert_called_once()
        self.assertEqual(before,path.read_bytes())

    def test_cli_stages_reviewed_process_and_temperatures_before_launch(self):
        settings=self.reviewed(self.dir/'plan')['settings']
        process=self.dir/'process.json'
        filament=self.dir/'filament.json'
        process.write_text(json.dumps(dict(enable_support='1',inherits='parent')))
        filament.write_text(json.dumps(dict(nozzle_temperature=['200'])))
        orca.stage_settings(settings,process,filament)
        actual=json.loads(process.read_bytes())
        self.assertEqual(actual['inherits'],'parent')
        for key in (*orca.PROCESS_KEYS,'travel_speed'):
            self.assertEqual(actual[key],settings[key])
        self.assertEqual(json.loads(filament.read_bytes())['nozzle_temperature'],['245'])
        with self.assertRaisesRegex(ValueError,'unsupported'):
            orca.stage_settings(settings|dict(post_process='forbidden'),process,filament)

    def test_preserve_other_plate_during_selective_export(self):
        base=self.run_check(action='copy',plates=(1,2),embedded=(1,2))
        sliced=project(self.dir/'sliced.3mf')
        reply=self.dir/'reply.json'
        reply.write_text(json.dumps(dict(status='done',plates=[dict(index=0,outcome='ok',time_s=12,layers=2,filament_g=1)])))
        opts=dict(mcp=(sliced,reply),baseline=base,plates=(1,2))
        receipt=self.run_check(**opts,embedded=(2,))
        proof=json.loads(receipt.read_bytes())
        self.assertEqual(proof['scope'],'selective')
        self.assertTrue(proof['plates'][1]['preserved'])
        for edit in [dict(embedded=()),dict(embedded=(1,2)),dict(embedded=(2,),other=';changed\n')]:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                self.run_check(**opts,**edit)
        proof.pop('baseline')
        receipt.write_text(json.dumps(proof))
        with self.assertRaises(ValueError):
            check.verify(receipt,'A','paths','1')
        for k,v in [('identify_id',1),('object_id',2),('instance_id',0)]:
            bad=self.dir/(k+'.3mf')
            with ZipFile(sliced) as z, ZipFile(bad,'w') as invalid:
                for name in z.namelist():
                    content=z.read(name)
                    if name=='Metadata/model_settings.config':
                        content=content.replace(meta(**{k:v}).encode(),meta(**{k:999}).encode())
                    invalid.writestr(name,content)
            with self.subTest(key=k), self.assertRaisesRegex(ValueError,'instance'):
                self.run_check(**(opts|dict(mcp=(bad,reply))),embedded=(2,))
        with ZipFile(sliced,'a') as z:
            z.writestr('Metadata/plate_2.GCODE',GCODE)
        with self.assertRaisesRegex(ValueError,'Ambiguous G-code'):
            self.run_check(**opts,embedded=(2,))

    def test_original_footprint_must_support_a_toolpath_change(self):
        bad=self.run_check(action='copy',code=GCODE.replace('X0.5 E1','X0.4 E1'),
            footprint=dict(bbox_objects=[dict(name='tetra',bbox=[-.5,-.5,-.41,.5])]))
        options=dict(model=CHILD.replace('x="1"','x="1.35"'))
        plan=self.run_check(action='copy',embedded=(),**options)
        with self.assertRaisesRegex(ValueError,'invalid slice baseline: target XY'):
            self.run_check(baseline=bad,approved=plan,**options)

    def test_split_baseline_validates_only_target_when_it_moves(self):
        other='; wall_loops = 4\n'
        base=self.run_check(action='copy',plates=(1,2),embedded=(1,2),other=other)
        opts=dict(plates=(1,2),embedded=(2,),other=other,shift=.1)
        plan=self.run_check(action='copy',**opts)
        code=GCODE.replace('X-0.5','X-0.4').replace('X0.5','X0.6').replace('X0 F','X0.1 F')
        sliced=project(self.dir/'slice.3mf',code=code,shift=.1)
        reply=self.dir/'reply.json'
        reply.write_text(json.dumps(dict(status='done',plates=[dict(index=0,outcome='ok',time_s=12,layers=2,filament_g=1)])))
        self.run_check(baseline=base,approved=plan,mcp=(sliced,reply),**opts)
        with self.assertRaisesRegex(ValueError,'non-target'):
            self.run_check(baseline=base,approved=plan,mcp=(sliced,reply),**(opts|dict(other='')))

    def test_corrupt_baseline_cannot_establish_fresh_toolpaths(self):
        source=project(self.dir/'before.3mf')
        changed=dict(model=CHILD.replace('x="1"','x="1.35"'))
        plan=self.run_check(action='copy',embedded=(),**changed)
        for label,member,before,after in [
                ('checksum','plate_1.gcode',b'X0.5 E1 F600',b'X0.4 E1 F600'),
                ('summary','slice_info.config',b'key="weight" value="1"',b'key="weight" value="5"')]:
            broken=self.dir/(label+'.3mf')
            with ZipFile(source) as z, ZipFile(broken,'w') as out:
                for name in z.namelist():
                    data=z.read(name)
                    if name=='Metadata/'+member:
                        self.assertIn(before,data)
                        data=data.replace(before,after,1)
                    out.writestr(name,data)
            out=self.dir/label
            check.run(SimpleNamespace(project=broken,action='copy',out=out,plate='1',revision='A'))
            with self.subTest(label=label),self.assertRaisesRegex(ValueError,'invalid slice baseline'):
                code=GCODE if label=='checksum' else GCODE.replace('X0.5 E1','X0.55 E1')
                self.run_check(baseline=out/'evidence.json',approved=plan,code=code,**changed)

    def test_missing_gcode_mapping_cannot_erase_a_sliced_baseline(self):
        import paths
        source=project(self.dir/'source.3mf',plates=(1,2),embedded=(1,2))
        for number in (1,2):
            name=f'Metadata/plate_{number}.gcode'
            for replacement in ('',meta(gcode_file=''),meta(gcode_file='Metadata/plate_8.gcode')):
                with self.subTest(plate=number,replacement=replacement):
                    broken=self.dir/'broken.3mf'
                    with ZipFile(source) as z, ZipFile(broken,'w') as out:
                        for key in z.namelist():
                            data=z.read(key)
                            if key=='Metadata/model_settings.config':
                                data=data.replace(meta(gcode_file=name).encode(),replacement.encode())
                            out.writestr(key,data)
                    with self.assertRaisesRegex(ValueError,'G-code mapping'):
                        paths.snapshot(broken,'1')
        for member in ('plate_8.gcode','plate_1.GCODE','unassigned.gcode'):
            with self.subTest(member=member),self.assertRaisesRegex(ValueError,'G-code mapping'):
                self.run_check(action='copy',embedded=(),extras={member:GCODE})
        self.run_check(action='copy',embedded=())
        self.run_check(action='copy',plates=(1,2),embedded=(2,))

    def test_copy_requires_valid_layer_markers_for_a_sliced_target(self):
        self.run_check(action='copy')
        self.run_check(action='copy',embedded=())
        for bad in (GCODE.replace(';LAYER_CHANGE','; LAYER_CHANGE',1),
                    GCODE.replace(';LAYER_CHANGE','; LAYER_CHANGE'),
                    GCODE.replace(';LAYER_CHANGE',';LAYER_CHANGE\n;LAYER_CHANGE',1),
                    GCODE+'; total layers count = 3\n',
                    ';LAYER_CHANGE\n;LAYER_CHANGE\n'):
            with self.subTest(code=bad),self.assertRaisesRegex(ValueError,'layer'):
                self.run_check(action='copy',code=bad)

    def test_disabled_other_plate_and_empty_mapping(self):
        source=project(self.dir/'source.3mf',plates=(1,2))
        import paths
        with ZipFile(source) as z, ZipFile(self.dir/'revised.3mf','w') as out:
            for name in z.namelist():
                data=z.read(name)
                if name=='3D/3dmodel.model':
                    data=data.replace(b'12 0 0"/>', b'12 0 0" printable="0"/>')
                if name=='Metadata/model_settings.config':
                    data=data.replace(b'<metadata key="plater_id" value="2"/>',
                                      meta(plater_id=2,gcode_file='').encode())
                out.writestr(name,data)
        other=self.dir/'revised.3mf'
        self.assertNotEqual(paths.snapshot(other,'1')['protected'],paths.snapshot(source,'1')['protected'])
        paths.snapshot(other,'1',screen=True)
        with self.assertRaises(ValueError):
            paths.snapshot(other,'2')

    def test_split_rejects_stale_local_overrides(self):
        reply=self.dir/'reply.json'
        reply.write_text(json.dumps(dict(status='done',plates=[dict(index=0,outcome='ok',time_s=12,layers=2,filament_g=1)])))
        for prefix,suffix in (('',''),('<part id="1" subtype="normal_part">','</part>')):
            def settings(walls):
                return prefix+meta(wall_loops=walls)+suffix
            sliced=project(self.dir/'export.3mf',overrides=settings(4))
            self.run_check(mcp=(sliced,reply),embedded=(),overrides=settings(4),
                           local={'2':[['part:normal_part' if prefix else 'object','1' if prefix else '2','wall_loops','4']]})
            with self.subTest(prefix=prefix),self.assertRaisesRegex(ValueError,'object'):
                self.run_check(mcp=(sliced,reply),embedded=(),overrides=settings(6))

    def test_zero_infill_cannot_claim_sparse_infill_moves(self):
        with self.assertRaisesRegex(ValueError,'infill'):
            self.run_check(overrides=meta(sparse_infill_density='0%'),
                           code=GCODE.replace('G1 Y0 E1',';TYPE:Sparse infill\nG1 Y0 E1'))

    def test_single_filament_slots(self):
        part='<part id="1" subtype="normal_part">'+meta(extruder=0)+'</part>'
        def sequence(**kw):
            return {'filament_sequence.json':json.dumps({'plate_1':kw})}
        self.run_check(overrides=meta(extruder=1)+part,
                       footprint=dict(filament_ids=[0],first_extruder=0),
                       extras=sequence(sequence=[1],nozzle_sequence=[0],optimal_assignment=[0]))
        self.run_check(overrides=meta(extruder=0),extras=sequence(sequence=[0]))
        for bad in (meta(extruder=8), part.replace('value="0"','value="8"')):
            with self.subTest(bad=bad),self.assertRaisesRegex(ValueError,'slot'):
                self.run_check(overrides=bad)
        for key in ('sequence','nozzle_sequence','optimal_assignment'):
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,'slot'):
                self.run_check(extras=sequence(**{key:[8]}))
        for info in (dict(filament_ids=[8]),dict(first_extruder=8)):
            with self.subTest(info=info),self.assertRaisesRegex(ValueError,'slot'):
                self.run_check(footprint=info)

    def test_split_only_layer_commands_and_slot(self):
        reply=self.dir/'reply.json'
        reply.write_text(json.dumps(dict(status='done',plates=[dict(index=0,outcome='ok',time_s=12,layers=2,filament_g=1)])))
        key='custom_gcode_per_layer.xml'
        pause='<layer top_z="1" type="1" extruder="1" gcode="M600"/>'
        saved={key:f'<custom_gcodes_per_layer><plate id="1">{pause}</plate></custom_gcodes_per_layer>'}
        def export(**extras):
            return project(self.dir/'sliced.3mf',extras=extras),reply
        self.run_check(embedded=(),extras=saved,mcp=export())
        self.run_check(embedded=(),mcp=export(**{key:'<custom_gcodes_per_layer/>'}))
        flat={key:f'<custom_gcodes_per_layer>{pause}</custom_gcodes_per_layer>'}
        self.run_check(embedded=(),extras=saved,mcp=export(**flat))
        zero={key:saved[key].replace('id="1"','id="0"')}
        with self.subTest('zero index'),self.assertRaisesRegex(ValueError,'layer command'):
            self.run_check(embedded=(),mcp=export(**zero))
        with self.subTest('extra'),self.assertRaisesRegex(ValueError,'layer command'):
            self.run_check(embedded=(),mcp=export(**flat))
        with self.subTest('changed'),self.assertRaisesRegex(ValueError,'layer command'):
            self.run_check(embedded=(),extras=saved,mcp=export(**{key:flat[key].replace('M600','M601')}))
        with self.subTest('slot'),self.assertRaisesRegex(ValueError,'slot'):
            self.run_check(embedded=(),mcp=export(**{'filament_sequence.json':'{"plate_1":{"sequence":[8]}}'}))

    def test_single_plate_selective_preserves_shared_data(self):
        base=self.run_check(action='copy',embedded=())
        self.run_check(baseline=base,assembly='<assemble/>')
        for edit in (dict(extras={'custom_gcode_per_layer.xml':'<config><layer gcode="M600"/></config>'}),
                     dict(assembly='<assemble><assemble_item object_id="2" instance_id="0" offset="0 100 0"/></assemble>')):
            plan=self.run_check(action='copy',embedded=(),**edit)
            with self.subTest(edit=edit),self.assertRaisesRegex(ValueError,'shared'):
                self.run_check(baseline=base,approved=plan,**edit)

    def test_pause_cannot_move_between_plates(self):
        reply=self.dir/'both.json'
        reply.write_text(json.dumps(dict(status='done',plates=[
            dict(index=i,outcome='ok',time_s=12,layers=2,filament_g=1) for i in (0,1)])))
        def pause(n):
            return {'custom_gcode_per_layer.xml':f'<custom_gcodes_per_layer><plate><plate_info id="{n}"/>'
                    '<layer top_z="1" type="1" extruder="1" gcode="M600"/></plate></custom_gcodes_per_layer>'}
        def export(n):
            return project(self.dir/'both.3mf',plates=(1,2),embedded=(1,2),extras=pause(n)),reply
        opts=dict(plates=(1,2),embedded=(),whole=True,extras=pause(2))
        self.run_check(**opts,mcp=export(2))
        with self.assertRaisesRegex(ValueError,'layer command'):
            self.run_check(**opts,mcp=export(1))

    def test_split_height_records(self):
        reply=self.dir/'reply.json'
        reply.write_text(json.dumps(dict(status='done',plates=[
            dict(index=0,outcome='ok',time_s=12,layers=2,filament_g=1)])))
        for key,record in [('layer_config_ranges.xml','<objects><object id="2"><range min_z="0" max_z="1">'
                            '<option opt_key="wall_loops">2</option></range></object></objects>'),
                           ('layer_heights_profile.txt','object_id=2|0;0.2;1;0.2')]:
            def export(extras):
                return project(self.dir/'sliced.3mf',extras=extras),reply
            opts=dict(embedded=(),extras={key:record})
            self.run_check(**opts,mcp=export({}))
            self.run_check(**opts,mcp=export({key:record+'\r\n'}))
            stale=record.replace('>2<','>6<').replace('0.2','0.3')
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,key):
                self.run_check(**opts,mcp=export({key:stale}))

    def test_plate_fields_do_not_shadow_the_project(self):
        for key,setting,shadow in [('wall_loops','5','1'),('outer_wall_speed','50','240')]:
            footer=GCODE if key=='wall_loops' else GCODE+'; outer_wall_speed = 240\n'
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,key):
                self.run_check(settings={key:setting},plate_fields={key:shadow},code=footer)

    def test_optional_nozzle_diameters_in_slice_info(self):
        reply=self.dir/'reply.json'
        reply.write_text(json.dumps(dict(status='done',plates=[dict(
            index=0,outcome='ok',time_s=12,layers=2,filament_g=1)])))
        for split in (False,True):
            for i in (None,0,1,2):
                with self.subTest(split=split,field=i):
                    sizes=['0.4','0.40','0.4']
                    if i is not None:sizes[i]='0.8'
                    options=dict(slice_nozzles=sizes)
                    if split:
                        export=project(self.dir/'export.3mf',**options)
                        options=dict(embedded=(),mcp=(export,reply))
                    if i is None:self.run_check(**options)
                    else:
                        with self.assertRaisesRegex(ValueError,'nozzle'):
                            self.run_check(**options)

    def test_split_plate_metadata_and_repeated_settings(self):
        reply=self.dir/'reply.json'
        reply.write_text(json.dumps(dict(status='done',plates=[dict(
            index=0,outcome='ok',time_s=12,layers=2,filament_g=1)])))
        bed='High Temp Plate'
        for left,right in [(bed,'hot_plate'),('hot_plate',bed),(bed,'wrong'),('wrong',bed)]:
            export=project(self.dir/'split.3mf',bed=bed,footprint=dict(bed_type=right))
            with self.subTest(left=left,right=right):
                options=dict(embedded=(),mcp=(export,reply),bed=bed,footprint=dict(bed_type=left))
                if 'wrong' in (left,right):
                    with self.assertRaisesRegex(ValueError,'bed_type'):
                        self.run_check(**options)
                else:
                    self.run_check(**options)
        for key,same in [('brim_type','no_brim'),('curr_bed_type','test'),('printer_settings_id','test'),
                         ('print_settings_id','test'),('filament_type','PLA')]:
            with self.subTest(key=key):
                self.run_check(plate_fields={key:same})
                with self.assertRaisesRegex(ValueError,key):
                    self.run_check(plate_fields={key:same+'-other'})
        with self.subTest(consistent=True):
            self.run_check(plate_fields=dict(nozzle_temperature='245',bed_type='test'))
        for key,value in [('wall_loops','8'),('layer_height','0.9'),('nozzle_temperature','100'),('bed_type','wrong')]:
            export=project(self.dir/'export.3mf',plate_fields={key:value})
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,key):
                self.run_check(embedded=(),mcp=(export,reply))
        with self.subTest(footprint=True),self.assertRaisesRegex(ValueError,'bed_type'):
            self.run_check(footprint=dict(bed_type='wrong'))
        with self.subTest(bed=True),self.assertRaisesRegex(ValueError,'bed_type'):
            self.run_check(plate_fields=dict(bed_type='wrong'))
        with self.assertRaisesRegex(ValueError,'wall_loops'):
            self.run_check(code=GCODE+'; wall_loops = 9\n')

    def test_optional_process_footer(self):
        settings=dict(outer_wall_speed=['50'],support_top_z_distance='0.18')
        self.run_check(settings=settings)
        self.run_check(settings=settings,code=GCODE+'; outer_wall_speed = 50\n; support_top_z_distance = 0.180\n')
        for key,value in [('outer_wall_speed','200'),('support_top_z_distance','0.3')]:
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,key):
                self.run_check(settings=settings,code=GCODE+f'; {key} = {value}\n')

    def test_travel_feed_changes_without_new_extrusion_geometry(self):
        base=self.run_check(action='copy')
        for speed in (480,520):
            plan=self.run_check(action='copy',embedded=(),speed=speed)
            opts=dict(speed=speed,baseline=base,approved=plan)
            self.run_check(**opts,code=GCODE.replace('30000',str(60*speed)))
            for code in (GCODE, GCODE.replace('30000',str(60*speed),1),GCODE.replace('F600',f'F{60*speed}')):
                with self.subTest(speed=speed,code=code), self.assertRaises(ValueError):
                    self.run_check(**opts,code=code)

    def test_tuning_does_not_excuse_stale_geometry(self):
        base=self.run_check(action='copy')
        change=dict(speed=480,model=CHILD.replace('x="1"', 'x="1.05"'))
        plan=self.run_check(action='copy',embedded=(),**change)
        with self.assertRaisesRegex(ValueError,'stale G-code'):
            self.run_check(baseline=base,approved=plan,code=GCODE.replace('30000','28800'),**change)

    def test_signed_zero_is_not_a_new_extrusion_path(self):
        base=self.run_check(action='copy')
        change=dict(speed=480,model=CHILD.replace('x="1"', 'x="1.05"'))
        plan=self.run_check(action='copy',embedded=(),**change)
        code=GCODE.replace('30000','28800').replace('G1 Y0 E1','G1 Y-0.000 E1')
        self.assertIn('Y-0.000',code)
        with self.assertRaisesRegex(ValueError,'stale G-code'):
            self.run_check(baseline=base,approved=plan,code=code,**change)

    def test_collinear_splits_do_not_refresh_stale_extrusion(self):
        original=GCODE.replace('Y0.5 E1','Y0.4 E1')
        base=self.run_check(action='copy',code=original)
        change=dict(model=CHILD.replace('x="1"', 'x="1.05"'))
        plan=self.run_check(action='copy',embedded=(),**change)
        for line,split in [
                ('G1 X0.5 E1 F600','G1 X-0.25 E.25 F600\nG1 X-0.0 E.25\nG1 X0.5 E.5'),
                ('G1 X-0.5 Y0.4 E1','G1 X0.4 Y-0.41 E.1\nG1 X-0.5 Y0.4 E.9'),
                ('G1 Y0 E1 F600','G1 Y0.2 E.5 F600\nG1 Y0 E.5')]:
            self.assertIn(line,original)
            with self.subTest(line=line),self.assertRaisesRegex(ValueError,'stale G-code'):
                self.run_check(baseline=base,approved=plan,code=original.replace(line,split),**change)

    def test_layer_comment_move_cannot_certify_a_reslice(self):
        base=self.run_check(action='copy')
        change=dict(model=CHILD.replace('x="1"', 'x="1.05"'))
        plan=self.run_check(action='copy',embedded=(),**change)
        code=GCODE.replace(';LAYER_CHANGE\n','',1).replace('F600\n','F600\n;LAYER_CHANGE\n',1)
        self.assertEqual(code.replace(';LAYER_CHANGE\n',''),GCODE.replace(';LAYER_CHANGE\n',''))
        with self.assertRaisesRegex(ValueError,'before first layer'):
            self.run_check(baseline=base,approved=plan,code=code,**change)

    def test_path_keeps_turns_gaps_and_layer_boundaries(self):
        def movement(middle):
            code='M83\nG1 X0 Y0\n;LAYER_CHANGE\n'+middle+'G1 X2 Y0 E1\n'
            motion=sha256()
            draw(BytesIO(code.encode()),[],motion)
            return motion.digest()
        straight=movement('')
        for middle in ('G1 X3 E1\n','G1 X1 Y0.000000001 E1\n','G1 X1 E1\nG1 X1.5\n',
                       'G1 X1 E1\n;LAYER_CHANGE\n'):
            with self.subTest(middle=middle):
                self.assertNotEqual(movement(middle),straight)

    def test_split_travel_retains_feed_checks_and_raw_preview_segments(self):
        base=self.run_check(action='copy')
        plan=self.run_check(action='copy',embedded=(),speed=480)
        opts=dict(baseline=base,approved=plan,speed=480)
        code=GCODE.replace('30000','28800').replace('G1 X-0.5 Y-0.5','G1 X-0.25 Y-0.25\nG1 X-0.5 Y-0.5')
        receipt=self.run_check(code=code,speed=480)
        self.assertEqual(json.loads(receipt.read_bytes())['snapshot']['travel_moves'],
                         json.loads(base.read_bytes())['snapshot']['travel_moves'])
        split=code.replace('G1 X0.5 E1 F600','G1 X0 E.5 F600\nG1 X0.5 E.5')
        raw=json.loads(self.run_check(**opts,code=split).read_bytes())
        self.assertEqual(raw['segments'],{'1':3,'2':1})
        self.assertNotEqual(raw['gcode_sha256'],json.loads(receipt.read_bytes())['gcode_sha256'])
        with self.assertRaisesRegex(ValueError,'stale G-code'):
            self.run_check(**opts,code=code.replace('G1 X-0.5 Y-0.5','G1 X-0.5 Y-0.5 F1200'))

    def test_moving_the_header_cannot_hide_model_extrusions_at_the_old_temperature(self):
        base=self.run_check(action='copy')
        plan=self.run_check(action='copy',embedded=(),first=230)
        moved=GCODE.replace(';LAYER_CHANGE\n','',1).replace('F600\n','F600\n;LAYER_CHANGE\nM104 S230\n',1)
        for tag in ('',';TYPE:Inner wall',';BEFORE_LAYER_CHANGE',';AFTER_LAYER_CHANGE',';TYPE:Custom'):
            code=moved.replace('G1 F30000',tag+'\nG1 F30000')
            for opts in ({},dict(baseline=base,approved=plan)):
                with self.subTest(tag=tag,tuned=bool(opts)),self.assertRaisesRegex(ValueError,'before first layer'):
                    self.run_check(first=230,code=code,**opts)
        self.run_check(first=230,code=GCODE.replace('S250','S230'),baseline=base,approved=plan)

    def test_mislabeled_purge_and_changed_prime_cannot_prove_new_model_paths(self):
        purge='M83\n;TYPE:Custom\nM109 S250\nG1 X-4 Y4 Z0.5\nG1 X4 E1 F600\nG1 X-4 E1\n'
        header=';LAYER_CHANGE\n'
        model_code=GCODE.replace('G1 F30000',';TYPE:Inner wall\nG1 F30000')
        old=purge.replace('G1 X-4 E1',header+'G1 X-4 E1')+model_code.replace(header,'',1)
        damaged=self.run_check(action='copy',code=old)
        clean=self.run_check(action='copy',code=purge+model_code)
        change=dict(model=CHILD.replace('x="1"', 'x="1.05"'))
        plan=self.run_check(action='copy',embedded=(),**change)
        newer=purge.replace('X4 E1','X3 E1')+model_code
        with self.assertRaisesRegex(ValueError,'baseline'):
            self.run_check(baseline=damaged,approved=plan,code=newer,**change)
        with self.assertRaisesRegex(ValueError,'stale G-code'):
            self.run_check(baseline=clean,approved=plan,code=newer,**change)
        self.run_check(baseline=clean,approved=plan,code=newer.replace('X0.5 E1','X0.55 E1'),**change)

    def test_orca_footer_setting_is_not_a_layer_change_marker(self):
        for prefix in ('before','after'):
            tag=prefix.upper()+'_LAYER_CHANGE'
            footer=f'\n; {prefix}_layer_change_gcode = ;{tag}\\n;[layer_z]\n'
            self.run_check(code=GCODE+footer)
            with self.assertRaisesRegex(ValueError,'annotation after extrusion'):
                self.run_check(code=GCODE+f'\n; {tag}\n')

    def test_custom_line_in_a_layer_cannot_count_as_model(self):
        old=GCODE.replace('G1 F30000',';TYPE:Inner wall\nG1 F30000')
        header=';LAYER_CHANGE\n'
        start='M83\n;TYPE:Custom\nM109 S250\nG1 X-0.1 Y0 Z0.5\n'
        bad=start+header+'G1 X0.1 E1 F600\n'+old.replace(header,'',1)
        self.run_check(code=old)
        for code in (bad,bad.replace(';TYPE:Custom',';type:custom'),
                     old.replace('G1 X-0.5 Y0.5 E1',';TYPE:Custom\nG1 X-0.5 Y0.5 E1'),
                     old.replace('G1 X-0.5 Y0.5 E1',';AFTER_LAYER_CHANGE\nG1 X-0.5 Y0.5 E1')):
            with self.subTest(code=code),self.assertRaisesRegex(ValueError,'layer'):
                self.run_check(code=code)
        base=self.run_check(action='copy',code=bad)
        change=dict(model=CHILD.replace('x="1"', 'x="1.05"'))
        plan=self.run_check(action='copy',embedded=(),**change)
        updated=start.replace('Y0','Y-4')+'G1 X0.1 E1 F600\n'+old
        with self.assertRaisesRegex(ValueError,'baseline'):
            self.run_check(baseline=base,approved=plan,code=updated,**change)
        for tag in ('; TYPE:Custom','; TYPE: Custom',';TYPE :Custom',';\ttype : custom','; TYPE:Custom ;prime'):
            with self.subTest(tag=tag):
                code=bad.replace(';TYPE:Custom',tag)
                with self.assertRaises(ValueError):self.run_check(code=code)
                base=self.run_check(action='copy',code=code)
                with self.assertRaisesRegex(ValueError,'baseline'):
                    self.run_check(baseline=base,approved=plan,code=updated,**change)

        for tag in ('; TYPE: ;prime','; TYPE:','; TYPE : ;',';TYPE:   ','; TYPE: Unknown',';TYPE:Travel'):
            with self.subTest(tag=tag):
                code=bad.replace(header,header+tag+'\n',1)
                with self.assertRaises(ValueError):self.run_check(code=code)
                base=self.run_check(action='copy',code=code)
                with self.assertRaisesRegex(ValueError,'baseline'):
                    self.run_check(baseline=base,approved=plan,code=updated,**change)

    def test_startup_line_must_be_separate_from_model(self):
        start='M83\n;TYPE:Custom\nM109 S210\nG1 X-4 Y4 Z0.25\nG1 X4 E1\n'
        self.run_check(code=start+GCODE.replace('G1 F30000',';TYPE:Inner wall\nG1 F30000'))
        for tag in (';TYPE:Inner wall',';BEFORE_LAYER_CHANGE',';AFTER_LAYER_CHANGE'):
            code=start.replace('G1 X4',tag+'\nG1 X4')+GCODE
            with self.subTest(tag=tag),self.assertRaisesRegex(ValueError,'before first layer'):
                self.run_check(code=code)
        with self.assertRaisesRegex(ValueError,'before first layer'):
            self.run_check(code=start.replace('Y4','Y0')+GCODE)

    def test_temperature_without_baseline_or_with_unsliced_baseline(self):
        base=self.run_check(action='copy',embedded=())
        plan=self.run_check(action='copy',embedded=(),temp=230)
        for opts in ({},dict(baseline=base,approved=plan)):
            with self.assertRaisesRegex(ValueError,'temperature'):
                self.run_check(**opts,temp=230)
            self.run_check(**opts,temp=230,code=GCODE.replace('S245','S230'))
        for bad in ['M109 S240','M109 S250 S240','M109 S250 T1','M109 Snan','M109 S2_50','M109 S25e1','',
                    'M109 S250\nM104 S0','M109 R250 S240']:
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                self.run_check(code=GCODE.replace('M109 S250',bad))
        with self.assertRaises(ValueError):
            self.run_check(code=GCODE.replace('G1 X-0.5 Y0.5 E1','M104 S230\nG1 X-0.5 Y0.5 E1'))

    def test_no_extra_travel_changes_during_temperature_only_adjustment(self):
        base=self.run_check(action='copy')
        plan=self.run_check(action='copy',embedded=(),temp=230)
        code=GCODE.replace('S245','S230')
        for changed in (code.replace('G1 X0 F30000','G1 X0 F24000'),
                        code.replace('G1 X0 F30000','G1 X0 Y0.3 F30000\nG1 Y0.5')):
            with self.subTest(code=changed),self.assertRaisesRegex(ValueError,'stale G-code'):
                self.run_check(baseline=base,approved=plan,temp=230,code=changed)

    def test_temperature_only_on_sliced_baseline(self):
        base=self.run_check(action='copy')
        plan=self.run_check(action='copy',embedded=(),temp=230)
        self.run_check(baseline=base,approved=plan,temp=230,code=GCODE.replace('S245','S230'))

    def test_layer_settings_preserved_between_receipts(self):
        for member in ('layer_heights_profile.txt','layer_config_ranges.xml','custom_gcode_per_layer.xml',
                       'unrecognized_setting.config'):
            extra={member:'<config><plate id="2"/></config>'}
            base=self.run_check(action='copy',plates=(1,2),extras=extra)
            self.run_check(plates=(1,2),baseline=base,extras=extra)
            with self.subTest(member=member), self.assertRaisesRegex(ValueError,'non-target'):
                self.run_check(plates=(1,2),baseline=base)
            single=self.run_check(action='copy',embedded=(),extras=extra)
            with self.subTest(member=member), self.assertRaises(ValueError):
                self.run_check(baseline=single,approved=single)
        original=self.run_check(action='copy',plates=(1,2))
        with self.assertRaisesRegex(ValueError,'non-target'):
            self.run_check(plates=(1,2),baseline=original,
                           extras={'filament_sequence.json':'{"plate_2":{"sequence":[8]}}'})

    def test_z_of_each_layer_is_checked_at_extrusion(self):
        for code in (GCODE.replace('Z0.5','Z1').replace('G1 Z1\n','G1 Z0.5\n'),
                     GCODE.replace('G1 X0.5 E1','G1 Z1\nG1 X0.5 E1\nG1 Z0.5'),
                     GCODE.replace('G1 Y0 E1','G1 Y0 Z0.5 E1')):
            with self.subTest(code=code),self.assertRaisesRegex(ValueError,'layer|height'):
                self.run_check(code=code)

    def test_park_speed_is_independent_of_print_speed(self):
        park='G0 X2 Y2 F30000\n'
        base=self.run_check(action='copy',code=GCODE+park)
        plan=self.run_check(action='copy',embedded=(),speed=480)
        self.run_check(baseline=base,approved=plan,speed=480,code=GCODE.replace('30000','28800')+park)

    def test_single_plate_namespace_without_scope_flag(self):
        self.reviewed(self.dir/'plan')
        check.run(SimpleNamespace(project=project(self.dir/'in.3mf'),action='paths',out=self.dir/'out',
                                  plate='1',revision='A',baseline=None,approved=None,mcp=None,layers=[],plan=self.dir/'plan'))

    def test_mixed_travel_on_changed_or_unsliced_path(self):
        for speed in (480,520):
            plan=self.run_check(action='copy',embedded=(),speed=speed)
            for embedded in ((),(1,)):
                base=self.run_check(action='copy',embedded=embedded)
                partial=GCODE.replace('30000',str(60*speed),1).replace('G1 Y0 E1','G1 Y0.01 E1')
                with self.subTest(speed=speed,embedded=embedded),self.assertRaises(ValueError):
                    self.run_check(baseline=base,approved=plan,speed=speed,code=partial)
        with self.assertRaises(ValueError):
            self.run_check(speed=480)
        for speed in (480,520):
            base=self.run_check(action='copy',embedded=())
            plan=self.run_check(action='copy',embedded=(),speed=speed)
            partial=GCODE.replace('30000',str(60*speed),1).replace('X0 F30000','X0 E0 F30000')
            with self.assertRaises(ValueError):
                self.run_check(baseline=base,approved=plan,speed=speed,code=partial)

    def test_preview_recomputed_on_verify(self):
        receipt=self.run_check()
        proof=json.loads(receipt.read_bytes())
        proof['segments']['1']=1
        receipt.write_text(json.dumps(proof))
        with self.assertRaises(ValueError):
            check.verify(receipt,'A','paths','1')
        proof['segments']['1']=2
        svg=receipt.parent/'plate1-L1.svg'
        svg.write_text('<svg/>')
        proof['files'][str(svg)]=check.digest(svg)
        receipt.write_text(json.dumps(proof))
        with self.assertRaises(ValueError):
            check.verify(receipt,'A','paths','1')


if __name__ == '__main__':
    unittest.main()
