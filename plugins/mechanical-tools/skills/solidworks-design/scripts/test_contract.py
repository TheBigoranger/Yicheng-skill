"""Offline review contracts."""
from argparse import Namespace
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import approval
import check
import play
import service


class Scenario(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        (self.folder/'request.txt').write_text('材料为PETG', encoding='utf8')
        self.proposal = dict(option='B',material='PETG',names={},drawings=['front.svg','side.svg'])
        (self.folder/'proposal.json').write_text(json.dumps(self.proposal))
        for name in self.proposal['drawings']:
            (self.folder/name).write_text(f'<svg><title>{name}</title></svg>')
        self.terms = dict(revision='R2', mode='part', configuration='Thick', stages=['load'], cases=['tight'],
                          sample_ticks={'1':[0,1]}, clip_targets={}, na=dict.fromkeys(('fit','flex','friction'),'synthetic fixture'),
                          rules=[dict(id='x',kind='max',unit='N',limit=8)])

    def semantic(self):
        import semantic_gate
        lines=(self.folder/'request.txt').read_text(encoding='utf8').splitlines()
        coverage={str(i):dict(fields=['/proposal/material','/criteria/rules/0/limit'],note='synthetic mapping')
                  for i,s in enumerate(lines,1) if s.strip()}
        record=dict(candidate_sha256=semantic_gate.fingerprint(self.folder,'design'), author='fixture-author',
                    reviewer='fixture-reviewer',status='pass',findings=[],coverage=coverage)
        (self.folder/'semantic.json').write_text(json.dumps(record))
        return record

    def review(self, **changes):
        (self.folder/'criteria.json').write_text(json.dumps(self.terms | changes))
        self.semantic()
        return approval.run(self.folder)

    def invoke(self, script, *args):
        return subprocess.run([sys.executable,'-B','-X','utf8',script,*args],
                              cwd=self.folder,capture_output=True,encoding='utf8')


class Review(Scenario):
    def test_text_only_history_is_read_only(self):
        del self.proposal['drawings']
        (self.folder/'proposal.json').write_text(json.dumps(self.proposal))
        (self.folder/'criteria.json').write_text(json.dumps(self.terms))
        self.semantic()
        card,token,option,_ = approval.review(self.folder)
        with self.subTest('no new approval'), self.assertRaisesRegex(ValueError,'drawing'):
            approval.run(self.folder)
        (self.folder/'review.md').write_bytes(card)
        old = approval.receipt(option,token,'确认方案 B 和判据','B')
        (self.folder/'approval.json').write_text(json.dumps(old))
        with self.subTest('no silent upgrade'), self.assertRaisesRegex(ValueError,'drawing'):
            approval.approved(self.folder)

    def test_drawing_must_be_unique_nonempty_and_local(self):
        (self.folder/'empty.svg').touch()
        (self.folder/'FRONT.svg').write_text('<svg></svg>')  # a separate file on case-sensitive filesystems
        for names in ([], ['front.svg','FRONT.svg'], ['empty.svg'], ['../front.svg'], ['request.txt']):
            (self.folder/'proposal.json').write_text(json.dumps(self.proposal | dict(drawings=names)))
            with self.subTest(names=names), self.assertRaisesRegex(ValueError,'drawing'):
                self.review()

    def test_handoff_rejects_replaced_drawing_and_old_digest(self):
        (self.folder/'criteria.json').write_text(json.dumps(self.terms))
        def present():
            self.semantic()
            result = self.invoke(approval.__file__,'.')
            self.assertEqual(result.returncode,0,result.stderr)
            return json.loads(result.stdout)['sha256']
        def confirm(seen):
            return self.invoke(approval.__file__,'.','--seen',seen,'--approve-option','B','--reply','确认方案 B 和判据')
        first = present()
        drawing = self.folder/'side.svg'
        card = (self.folder/'review.md').read_text('utf8')
        self.assertIn(drawing.name,card)
        self.assertIn(hashlib.sha256(drawing.read_bytes()).hexdigest(),card)
        drawing.write_text('<svg><title>changed</title></svg>')
        self.assertNotEqual(confirm(first).returncode,0)
        second = present()
        self.assertNotEqual(first,second)
        self.assertNotEqual(confirm(first).returncode,0)
        self.assertEqual(confirm(second).returncode,0)
        drawing.write_text('<svg/>')
        with self.assertRaises(ValueError):
            approval.approved(self.folder)

    def test_bad_contract_never_reaches_confirmation(self):
        for change in (dict(stages=[]), dict(cases=['tight','tight']), dict(rules=[]),
                       dict(sample_ticks={'2':[0,1]}), dict(sample_ticks={'1':[1,1]}),
                       dict(rules=self.terms['rules']*2),
                       dict(rules=[dict(self.terms['rules'][0],steps=[0])]),
                       dict(clip_targets={'wrong':{'tight':{'pinch':10}}})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.review(**change)
        self.assertFalse((self.folder/'review.md').exists())

    def test_force_pair_requires_resultant(self):
        x = self.terms['rules'][0]
        pair = [x, dict(x,id='y')]
        with self.assertRaisesRegex(ValueError,'resultant'):
            self.review(rules=pair)
        pair.append(dict(id='joint', kind='resultant', components=['x','y'], unit='N',
                         mode='simultaneous', angle_deg=90, limit=10))
        self.assertTrue(self.review(rules=pair)['sha256'])

    def test_card_shows_nominal_clearance_before_losses(self):
        for offset in (0.2, 0.3):
            with self.subTest(offset=offset):
                card = self.review(rules=[dict(id='slot',kind='gap',offset_mm=offset,limit=0.15)])
                self.assertIn(f'offset_mm={offset} mm', Path(card['review']).read_text('utf8'))

    def test_edit_invalidates_confirmation(self):
        token = self.review()['sha256']
        with self.assertRaises(ValueError):
            approval.run(self.folder,token,'看起来不错')
        approval.run(self.folder,token,'确认方案 B 和判据','B')
        self.assertEqual(approval.approved(self.folder)['revision'],'R2')
        (self.folder/'request.txt').write_text('材料为PETG。尺寸改了。', encoding='utf8')
        with self.assertRaises(ValueError):
            approval.approved(self.folder)

    def test_part_configuration_is_confirmed_and_mapped_independently(self):
        for name in ('', ' ', None):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError,'configuration'):
                self.review(configuration=name)
        del self.terms['configuration']
        with self.assertRaisesRegex(ValueError,'configuration'):
            self.review()
        self.terms['configuration']='Thick'
        (self.folder/'criteria.json').write_text(json.dumps(self.terms))
        self.semantic()
        result = self.invoke(approval.__file__,'.')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('Thick',(self.folder/'review.md').read_text('utf8'))
        approval.run(self.folder,json.loads(result.stdout)['sha256'],'确认方案 B 和判据','B')
        design = self.folder/'design.json'
        for fields in ({},dict(configuration='Thin'),dict(configuration='Thick',configurations={'part':'Thin'})):
            design.write_text(json.dumps(fields))
            with self.subTest(fields=fields), self.assertRaisesRegex(ValueError,'configuration'):
                check.design(design)

    def test_requested_ms_need_a_synchronized_millisecond_clock(self):
        spec=self.terms | dict(cad_sha256='sha',rules=[dict(id='lag',kind='max',unit='ms',limit=8)])
        spec['checks']={'ms_steps':[1]}
        approval.apply_checks(spec)
        data=self.folder/'lag.csv'
        header='revision,cad_sha256,case,step,stage,configuration,tick,lag_ms,sensor_ms\n'
        samples='R2,sha,tight,1,load,Thick,0,6,0\nR2,sha,tight,1,load,Thick,1,7,1'
        data.write_text(header.replace('sensor_ms','sensor_tick')+samples)
        with self.assertRaisesRegex(ValueError,'millisecond clock'):
            service.evaluate(spec,data)
        data.write_text(header+samples)
        self.assertEqual(service.evaluate(spec,data)['criteria']['lag']['actual'],7)
        data.write_text(header+samples+'0')
        with self.assertRaisesRegex(ValueError,'unsynchronized'):
            service.evaluate(spec,data)

    def test_millisecond_measurement_is_not_a_sample_clock(self):
        spec=self.terms | dict(cad_sha256='sha',rules=[dict(id='lag',kind='max',unit='ms',limit=8)])
        data=self.folder/'lag.csv'
        header='revision,cad_sha256,case,step,stage,configuration,tick,lag_ms,sensor_ms\n'
        samples='R2,sha,tight,1,load,Thick,0,6,0\nR2,sha,tight,1,load,Thick,1,7,'
        data.write_text(header+samples+'1')
        self.assertEqual(service.evaluate(spec,data)['criteria']['lag']['actual'],7)
        data.write_text(header+samples+'2')
        with self.assertRaisesRegex(ValueError,'unsynchronized'):
            service.evaluate(spec,data)

    def test_configuration_mismatch_on_same_cad(self):
        table = self.folder/'samples.csv'
        table.write_text('revision,cad_sha256,case,step,stage,configuration,tick,x_N\n'
                         'R2,same,tight,1,load,Thick,0,5\nR2,same,tight,1,load,Thin,1,6\n')
        spec = self.terms | dict(cad_sha256='same',na=dict.fromkeys(('fit','flex','friction'),'fixture'))
        with self.assertRaisesRegex(ValueError,'configuration'):
            service.evaluate(spec,table)
        table.write_text(table.read_text().replace('Thin','Thick'))
        spec['configurations']={'part':'Thin'}
        with self.assertRaisesRegex(ValueError,'configuration'):
            service.evaluate(spec,table)

    def test_handoff_between_fresh_processes(self):
        folder = self.folder
        terms = {**self.terms, 'na':dict.fromkeys(('fit','flex','friction'),'synthetic fixture')}
        (folder/'criteria.json').write_text(json.dumps(terms))
        cad = folder/'fixture.SLDPRT'
        cad.write_bytes(b'synthetic fixture for receipt binding')
        sha = hashlib.sha256(cad.read_bytes()).hexdigest()
        (folder/'design.json').write_text(json.dumps(dict(cad_sha256=sha,source='samples.csv',configuration='Thick',clip=None)))
        samples = folder/'samples.csv'
        valid = ('revision,cad_sha256,case,step,stage,configuration,tick,x_N\n'
                 f'R2,{sha},tight,1,load,Thick,0,5\nR2,{sha},tight,1,load,Thick,1,6\n')
        samples.write_text(valid)

        invoke = self.invoke

        self.semantic()
        display = invoke(approval.__file__,'.')
        self.assertEqual(display.returncode,0,display.stderr)
        seen = json.loads(display.stdout)['sha256']
        def part(destination):
            return invoke(check.__file__,'part','R2',cad.name,destination,'--spec','design.json')

        self.assertIn('await option',part('out').stderr)
        self.assertFalse((folder/'out/evidence.json').exists())
        reply = ('--approve-option','B','--reply','确认方案 B 和判据')
        self.assertNotEqual(invoke(approval.__file__,'.','--seen','0'*64,*reply).returncode,0)
        self.assertEqual(invoke(approval.__file__,'.','--seen',seen,*reply).returncode,0)
        missing = valid.replace('configuration,','').replace('Thick,','')
        mixed = valid.replace('Thick,1','Thin,1')
        for name,table in [('missing',missing),('mixed',mixed)]:
            samples.write_text(table)
            self.assertIn('configuration',part(name).stderr)
            self.assertFalse((folder/name/'evidence.json').exists())
        samples.write_text(valid)
        proof = part('accepted')
        self.assertEqual(proof.returncode,0,proof.stderr)
        verify = (check.__file__,'verify','R2','accepted/evidence.json','part')
        self.assertEqual(json.loads(invoke(*verify).stdout),json.loads(proof.stdout))
        data = json.loads(proof.stdout)
        self.assertEqual(data['configuration'],'Thick')
        receipt=folder/'accepted/evidence.json'
        receipt.write_text(json.dumps(dict(data,plate='1')))
        with self.assertRaisesRegex(ValueError,'plate'):
            check.verify(receipt,'R2','part','1')
        receipt.write_text(proof.stdout,encoding='utf8')
        with self.assertRaisesRegex(ValueError,'plate'):
            check.run(Namespace(action='verify',kind='part',receipt=receipt,revision='R2',plate='1'))
        samples.write_text(mixed)
        data['files'][str(samples.resolve())] = hashlib.sha256(samples.read_bytes()).hexdigest()
        (folder/'accepted/evidence.json').write_text(json.dumps(data))
        self.assertIn('configuration',invoke(*verify).stderr)
        (folder/'accepted/evidence.json').write_text(proof.stdout,encoding='utf8')
        samples.write_text(valid)
        drawing = folder/'front.svg'
        original = drawing.read_bytes()
        drawing.write_text('<svg/>')
        self.assertNotEqual(invoke(*verify).returncode,0)
        drawing.write_bytes(original)
        self.assertEqual(list(json.loads(invoke(check.__file__,'status','R2','.').stdout).values()),['keep'])
        self.assertIn('wrong revision',invoke(check.__file__,'status','R3','.').stdout)
        samples.write_text(samples.read_text().replace(',6\n',',9\n'))
        self.assertIn('changed file',invoke(*verify).stderr)
        self.assertIn('rerun: changed file',invoke(check.__file__,'status','R2','.').stdout)


class Assembly(Scenario):
    def setUp(self):
        super().setUp()
        common = dict(revision='R2',mode='rigid',configuration='Default',ground='Base',
                      moving=[],inputs=[],mm=0.05,deg=0.2)
        self.plan = dict(common,stationary=['Foot1','Foot2'],steps=[
            dict(probe='Foot1',target=[-1,0,0,0,0,0]),dict(probe='Foot1',target=[0,1,0,0,0,0]),
            dict(probe='Foot1',target=[-1,1,0,0,0,0]),dict(probe='Foot2',target=[0,1,0,0,0,0])])
        self.lock = dict(at=1,reverse=[1,'Foot1',-1,'back'],side=[2,'Foot1',2,'side'],
                         joint='total',components=dict(reverse='u',side='v'))
        self.terms = dict(common,cases=['tight'],stages=['back','side','both','other'],pitch_mm=1,
                          pitch_deg=1,locks=[self.lock],turns={},strokes=[],sample_ticks={},
                          clip_targets={},clip_instances=[],na=dict.fromkeys(('fit','flex','friction'),'fixture'),
                          rules=[dict(id='back',kind='min',unit='N',limit=5,steps=[1]),
                                 dict(id='side',kind='min',unit='N',limit=4,steps=[2]),
                                 dict(id='u',kind='max',unit='N',limit=6,steps=[3]),
                                 dict(id='v',kind='max',unit='N',limit=6,steps=[3]),
                                 dict(id='total',kind='resultant',unit='N',limit=8,steps=[3],
                                      mode='simultaneous',angle_deg=90,components=['v','u'])])
        self.asm,self.base,self.foot = [self.folder/name for name in ('test.SLDASM','base.SLDPRT','foot.SLDPRT')]
        for f in (self.asm,self.base,self.foot):
            f.write_bytes(f.name.encode())
        self.sha = hashlib.sha256(self.asm.read_bytes()).hexdigest()
        instances = dict(Base=self.base.name,Foot1=self.foot.name,Foot2=self.foot.name)
        configurations = dict(Base='Default',Foot1='Left',Foot2='Right')
        self.design = dict(cad_sha256=self.sha,instances=instances,configurations=configurations,source='samples.csv',clip={})
        self.spec,self.use,self.table = [self.folder/name for name in ('design.json','use.json','samples.csv')]
        self.spec.write_text(json.dumps(self.design))
        self.use.write_text(json.dumps(self.plan))
        self.raw = dict(files=instances,configurations=configurations,configuration='Default',fixed=['Base'],
                        initial=dict.fromkeys(instances,play.ZERO),status=dict.fromkeys(instances,3),
                        samples=[dict(command=cmd,ok=True,solved=poses,rebuilt=poses)
                                 for cmd,poses in play.prepare(self.plan,'R2')])

    def sample(self,u,v,stamp='example'):
        rows=['revision,cad_sha256,case,step,stage,setup_sha256,tick,back_N,side_N,u_N,v_N']
        for i,stage in enumerate(self.terms['stages'],1):
            rows.append(f'R2,{self.sha},tight,{i},{stage},{stamp},{i},6,5,{u},{v}')
        self.table.write_text('\n'.join(rows))

    def test_joint_load_uses_direction_not_column_order(self):
        spec = self.terms | self.design | dict(_stamp='example')
        service.intent(spec,self.plan,'R2',self.sha)
        for axes in (['v','u'],['u','v']):
            self.terms['rules'][-1]['components']=axes
            for u,v,valid in [(4,5,False),(5,4,True),(5,3,False)]:
                self.sample(u,v)
                with self.subTest(axes=axes,u=u,v=v):
                    if valid:
                        self.assertIn('total',service.evaluate(spec,self.table,self.plan,self.raw)['criteria'])
                    else:
                        with self.assertRaisesRegex(ValueError,'simultaneous'):
                            service.evaluate(spec,self.table,self.plan,self.raw)
        self.terms['rules'][0]['strict']=True
        self.sample(5,4)
        with self.assertRaisesRegex(ValueError,'simultaneous'):
            service.evaluate(spec,self.table,self.plan,self.raw)

    def test_joint_requires_explicit_bijection_before_approval_and_trial(self):
        for mapping in (None,dict(reverse='u'),dict(reverse='u',side='u'),dict(reverse='u',side='missing')):
            if mapping is None:
                del self.lock['components']
            else:
                self.lock['components']=mapping
            with self.subTest(mapping=mapping,phase='review'), self.assertRaisesRegex(ValueError,'component'):
                self.review()
            with self.subTest(mapping=mapping,phase='trial'), self.assertRaisesRegex(ValueError,'component'):
                service.intent(self.terms | self.design,self.plan,'R2',self.sha)

    def test_parallel_probes_on_different_parts_are_not_orthogonal(self):
        self.lock['side']=[2,'Foot2',1,'side']
        self.plan['steps'][1]=dict(probe='Foot2',target=[1,0,0,0,0,0])
        with self.assertRaisesRegex(ValueError,'orthogonal'):
            service.intent(self.terms | self.design,self.plan,'R2',self.sha)

    def motion_fixture(self):
        seen = self.review()['sha256']
        approval.run(self.folder,seen,'确认方案 B 和判据','B')
        def stamp(*refs):
            return self.invoke(check.__file__,'stamp',self.spec,self.use,*refs)
        unique = json.loads(stamp(self.base,self.foot).stdout)['setup_sha256']
        native = stamp(self.foot,self.base,self.foot)
        self.assertEqual(native.returncode,0,native.stderr)
        self.assertEqual(json.loads(native.stdout)['setup_sha256'],unique)
        self.sample(5,5,unique)
        video,marks,out = [self.folder/n for n in ('test.mp4','marks.json','motion')]
        points=[[[40,40],[140,40],[40,140],[x,150]] for x in (180,200,220)]
        frames=bytearray()
        for group in points:
            frame=bytearray(480*270)
            for x,y in group:
                for row in range(y,y+8):
                    frame[480*row+x:480*row+x+8]=b'\xff'*8
            frames.extend(frame)
        subprocess.run(['ffmpeg','-v','error','-f','rawvideo','-pix_fmt','gray','-r','1','-s','480x270',
                        '-i','-','-c:v','mpeg4',str(video)],input=frames,check=True)
        marks.write_text(json.dumps(dict(revision='R2',assembly_sha256=self.sha,base='Base',moving='Foot1',
                                         video_sha256=hashlib.sha256(video.read_bytes()).hexdigest(),
                                         times_s=[0,1,2],native_s=[0,1,2],points=points)))
        args = Namespace(action='motion',assembly=self.asm,study='fixture',video=video,marks=marks,
                         start=0,contact=1,end=2,plan=self.use,spec=self.spec,out=out,revision='R2')
        refs = [str(p.resolve()) for p in (self.base,self.foot,self.foot)]
        study = dict(references=refs,seconds=2,poses=[play.transform([i,0,0,0,0,0]) for i in (0,1,2)],
                     assembly=str(self.asm.resolve()),study='fixture',base='Base',moving='Foot1',native_s=[0,1,2],
                     configuration='Default',instances=dict(zip(('Base','Foot1','Foot2'),refs)),
                     configurations=self.design['configurations'])
        return args,study

    def run_motion(self,args,study):
        run = subprocess.run
        def external(cmd,**kwargs):
            if cmd[0]!='powershell.exe':
                return run(cmd,**kwargs)
            result = {'study.ps1':study,'play.ps1':self.raw}[cmd[4].name]
            return subprocess.CompletedProcess(cmd,0,json.dumps(result).encode(),b'')
        with patch.object(subprocess,'run',side_effect=external):
            return check.run(args)

    def test_an_alias_cannot_redirect_a_stationary_datum_at_plan_or_cad_handoff(self):
        self.terms.update(mode='return',moving=['Foot1'],inputs=['Foot1'],locks=[],no_lock='free',
                          strokes=[[2,'Foot1','Base',1,4,0.05]],rules=[dict(id='back',kind='min',unit='N',limit=5)])
        plan=self.plan | dict(moving=['Foot1'],inputs=['Foot1'],stationary=['Foot2'])
        request=self.folder/'request.txt'
        proposal=self.folder/'proposal.json'
        for indexed in (True,False):
            if indexed:
                self.terms.update(mode='index',strokes=[],index={'Foot1':[1,2,0.05]},cycle_ends=[2,4],
                                  index_basis={'Foot1':dict(relative_to='Base',monotone=True)})
                request.write_text('第4步Foot1相对Foot2沿局部X轴累计进位+4±0.05mm',encoding='utf8')
            else:
                self.terms.update(mode='return',strokes=[[2,'Foot1','Base',1,4,0.05]])
                for k in ('index','index_basis','cycle_ends'):del self.terms[k]
                request.write_text('第2步Foot1相对Foot2沿局部X轴行程+4±0.05mm',encoding='utf8')
            plan['mode']=self.terms['mode']
            for spelling in ('Foot2','Foot 2','Ｆｏｏｔ２'):
                proposal.write_text(json.dumps(self.proposal | dict(names={spelling:'Base'})))
                self.review()
                with self.subTest(indexed=indexed,spelling=spelling),self.assertRaisesRegex(ValueError,'shadows'):
                    approval.review(self.folder,plan)
            proposal.write_text(json.dumps(self.proposal | dict(names={'Foot2':'Foot2','右脚':'Foot2'})))
            if indexed:self.terms['index_basis']['Foot1']['relative_to']='Foot2'
            else:self.terms['strokes'][0][2]='Foot2'
            self.review()
            approval.review(self.folder,plan)

        # An approval may predate the assembly map and the working plan.
        self.terms['strokes'][0][2]='Base'
        proposal.write_text(json.dumps(self.proposal | dict(names={'Foot2':'Base'})))
        token=self.review()['sha256']
        approval.run(self.folder,token,'确认方案 B 和判据','B')
        for supplied in (None,plan):
            with self.subTest(plan=bool(supplied)),self.assertRaisesRegex(ValueError,'shadows'):
                check.design(self.spec,supplied)
        self.use.write_text(json.dumps(plan))
        with self.assertRaisesRegex(ValueError,'shadows'):
            check.stamp(self.spec,self.use,[self.base,self.foot])

    def test_native_study_cannot_lose_or_swap_instances(self):
        args,study = self.motion_fixture()
        files=study['instances']
        swapped=dict(files,Base=files['Foot1'],Foot1=files['Base'])
        for i,changes in enumerate([
                dict(references=study['references'][:-1],instances=dict(Base=files['Base'],Foot1=files['Foot1']),
                     configurations=dict(Base='Default',Foot1='Left')),
                dict(instances=swapped,references=list(swapped.values())),
                dict(instances=dict(Base=files['Base'],Foot1=files['Foot1'],Foot3=files['Foot2']),
                     configurations=dict(Base='Default',Foot1='Left',Foot3='Right')),
                dict(configuration='Other'), dict(configurations=dict(study['configurations'],Foot2='Left')),
                dict(seconds=1)]):
            args.out = self.folder/f'bad{i}'
            with self.subTest(change=i):
                with self.assertRaises(ValueError):
                    self.run_motion(args,study | changes)
                self.assertFalse((args.out/'evidence.json').is_file())

    def test_reused_file_remains_two_instances_through_motion_replay(self):
        args,study = self.motion_fixture()
        self.run_motion(args,study)
        receipt=args.out/'evidence.json'
        proof = check.verify(receipt,'R2','motion')
        self.assertEqual(set(proof['operation']['max_error_mm_deg']),{'Base','Foot1','Foot2'})
        self.assertAlmostEqual(proof['displacement_px'],40)
        for k,v in dict(references=study['references'][:-1],native_poses=[[],[],[]],study_seconds=5,
                        configuration='Other',native_s=[0,1,1.5],displacement_px=99,frames=4).items():
            receipt.write_text(json.dumps(proof | {k:v}))
            with self.subTest(field=k), self.assertRaises(ValueError):
                check.verify(receipt,'R2','motion')
        receipt.write_text(json.dumps(proof))
        self.foot.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'changed file'):
            check.verify(receipt,'R2','motion')

    def test_verify_rereads_video_even_with_updated_hashes(self):
        args,study=self.motion_fixture()
        proof=self.run_motion(args,study)
        args.video.write_bytes(b'invalid MP4')
        marks=json.loads(args.marks.read_bytes())
        marks['video_sha256']=hashlib.sha256(args.video.read_bytes()).hexdigest()
        args.marks.write_text(json.dumps(marks))
        for f in (args.video,args.marks):
            proof['files'][str(f.resolve())]=hashlib.sha256(f.read_bytes()).hexdigest()
        receipt=args.out/'evidence.json'
        receipt.write_text(json.dumps(proof))
        with self.assertRaisesRegex(ValueError,'MP4'):
            check.verify(receipt,'R2','motion')

    def test_verify_revalidates_native_snapshot_and_instance_configurations(self):
        args,study=self.motion_fixture()
        proof=self.run_motion(args,study)
        self.assertIn('study_snapshot',proof)
        snapshot=Path(proof['study_snapshot'])
        receipt=args.out/'evidence.json'
        for field,key,value in [('poses','native_poses',[play.ZERO]*3),
                                ('poses','native_poses',[play.ZERO,[0]*16,study['poses'][2]]),
                                ('configurations','native_configurations',dict(study['configurations'],Foot2='Left')),
                                ('configuration','configuration','Other')]:
            snapshot.write_text(json.dumps(study | {field:value}))
            proof['files'][str(snapshot)]=hashlib.sha256(snapshot.read_bytes()).hexdigest()
            receipt.write_text(json.dumps(proof | {key:value}))
            with self.subTest(field=field), self.assertRaises(ValueError):
                check.verify(receipt,'R2','motion')

    def test_distinct_paths_with_same_basename_are_not_reused_parts(self):
        approval.run(self.folder,self.review()['sha256'],'确认方案 B 和判据','B')
        other = self.folder/'other'
        other.mkdir()
        for name in ('foot.SLDPRT','FOOT.SLDPRT'):
            collision = other/name
            collision.write_bytes(self.foot.read_bytes())
            with self.subTest(name=name), self.assertRaises(ValueError):
                check.stamp(self.spec,self.use,[self.base,self.foot,collision])
        for refs in ([self.base],[self.base,self.base,self.foot]):
            with self.subTest(refs=refs), self.assertRaises(ValueError):
                check.stamp(self.spec,self.use,refs)
        with self.assertRaisesRegex(ValueError,'wrong design references'):
            play.references([self.base,self.foot],self.design['instances'])


class TestPiece(Scenario):
    """The short process for a piece that copies the interfaces of a signed revision."""
    def setUp(self):
        super().setUp()
        self.terms['sample_ticks']={}
        self.terms['rules']=[dict(id='wall',kind='min',unit='mm',limit=1.2),dict(id='size',kind='max',unit='mm',limit=215)]
        self.signed=approval.run(self.folder,self.review()['sha256'],'确认方案 B 和判据','B')['approval_sha256']
        self.piece=self.folder/'piece'
        self.piece.mkdir()
        (self.piece/'T1.SLDPRT').write_bytes(b'cad')
        (self.piece/'T1.stl').write_bytes(b'mesh')
        self.write([['tight','1','load',1.3]],'wall_mm')
        self.plan=dict(parent='..',cad='T1.SLDPRT',stl='T1.stl',material='PETG',scope='scope.json',configuration='Default',
                       source='service.csv',na=dict(size='shorter than the parent'),reply='可以，先打试件')

    def write(self,rows,*channels,revision='R2-T1',configuration='Default',cad=b'cad'):
        head=['revision','cad_sha256','configuration','case','step','stage',*channels]
        sha=hashlib.sha256(cad).hexdigest()
        (self.piece/'service.csv').write_text('\n'.join(','.join(map(str,r)) for r in [head,*([revision,sha,configuration,*r] for r in rows)]))

    def sign(self,cases,rules,**terms):
        self.terms.update(cases=cases,rules=rules,**terms)
        for name in ('approval.json','semantic.json'):
            (self.folder/name).unlink()
        self.signed=approval.run(self.folder,self.review()['sha256'],'确认方案 B 和判据','B')['approval_sha256']

    def trial(self,signed=None,out='out',revision='R2-T1',seen=None,same=(('cell width',13.0,13.0,'front.svg'),),named='R2-T1',parent=None,**changes):
        scope=self.piece/'scope.json'
        scope.write_text(json.dumps(dict(revision=named,parent_sha256=parent or self.signed,same=same,different=['outer wall'])))
        (self.piece/'trial.json').write_text(json.dumps(self.plan|changes))
        return self.invoke(check.__file__,'trial',revision,'piece/trial.json','piece/'+out,'--signed',signed or self.signed,'--seen',seen or check.digest(scope))

    def test_receipt_verifies_until_an_input_changes(self):
        r=self.trial()
        self.assertEqual(r.returncode,0,r.stderr)
        receipt=self.piece/'out/evidence.json'
        proof=check.verify(receipt,'R2-T1','trial')
        self.assertAlmostEqual(proof['function']['criteria']['wall']['margin'],0.1)
        for name in ('semantic.json','approval.json'):      # what the print plan looks for
            self.assertIn(str(Path(proof['spec']).with_name(name)),proof['files'])
        with self.assertRaises(ValueError):
            check.verify(receipt,'R2-T1','part')
        (self.piece/'T1.SLDPRT').write_bytes(b'other')
        with self.assertRaisesRegex(ValueError,'changed file'):
            check.verify(receipt,'R2-T1','trial')

    def test_refusals(self):
        for i,(changes,message) in enumerate([
                (dict(same=[['cell width',13.0,13.4,'front.svg']]),'full process'),(dict(same=[]),'interface'),(dict(material='PLA'),'full process'),
                (dict(revision=' ',named=' '),'own revision'),(dict(named='R2-T2'),'another test piece'),(dict(parent='1'*64),'another test piece'),(dict(revision='R2-T1 ',named='R2-T1 '),'own revision'),
                (dict(same=[['a',1,1,'x']]*2),'each once'),(dict(same=[['cell width',13.0,13.01,'front.svg']]),'full process'),(dict(na={}),'size_mm'),(dict(na=dict(size=' ')),'reason'),(dict(na=dict(sise='x')),'na'),
                (dict(na=dict(size='x',wall='x')),'at least one'),(dict(configuration='Thick'),'configuration'),(dict(reply=''),'confirmation'),(dict(signed='0'*64,parent='0'*64),'host'),(dict(seen='0'*64),'another scope'),(dict(same=[['cell width',13.0,13.0,'']]),'where the parent'),(dict(stl='T1.SLDPRT'),'STL'),(dict(revision='R2',named='R2'),'own revision')]):
            r=self.trial(out=f'out{i}',**changes)
            with self.subTest(changes=changes):
                self.assertNotEqual(r.returncode,0)
                self.assertIn(message,r.stderr)
                self.assertFalse((self.piece/f'out{i}/evidence.json').exists())

    def test_same_table_and_evaluator_as_a_finished_part(self):
        load=lambda k:dict(id=k,kind='min',unit='mm',limit=13)
        self.sign(['hot','cold'],[load('front'),load('rear')])
        table=lambda *rear:[['hot','1','load',13.4,rear[0]],['cold','1','load',13.2,rear[1]]]
        for i,(rows,extra,message) in enumerate((
                (table(13.2,13.1),{},''),(table(12.6,13.1),{},"rear: failed min"),(table(13.2,13.1)[:1],{},'missing worst case'),
                ([table(13.2,13.1)[0]]*2,{},'tick'),(table('','13.1'),{},'decimal'),
                (table(13.2,13.1),dict(revision='R2'),'stale'),(table(13.2,13.1),dict(cad=b'older'),'stale'),(table(13.2,13.1),dict(configuration='Thin'),'configuration'))):
            self.write(rows,'front_mm','rear_mm',**extra)
            r=self.trial(out=f'o{i}',na={})
            with self.subTest(i=i):
                self.assertIn(message,r.stderr)
                self.assertEqual(r.returncode==0,not message,r.stderr)

    def test_loads_and_mechanisms_of_the_parent(self):
        axis=lambda k:dict(id=k,kind='max',unit='N',limit=10)
        self.sign(['hot'],[axis('clip'),axis('side'),dict(id='both',kind='resultant',unit='N',limit=10,angle_deg=90,mode='simultaneous',components=['clip','side'])])
        self.write([['hot','1','load',0,8,8]],'tick','clip_N','side_N')
        self.assertIn('failed resultant',self.trial(na={}).stderr)
        for i,na in enumerate((['both'],['clip'],['clip','side'])):
            self.assertIn('with all its components',self.trial(out=f'n{i}',na=dict.fromkeys(na,'x')).stderr)
        self.write([['hot','1','load',0,6,6]],'tick','clip_N','side_N')
        r=self.trial(out='o2',na={})
        self.assertEqual(r.returncode,0,r.stderr)

    def test_an_exclusion_does_not_change_the_meaning_of_what_is_left(self):
        # Clock: a duration column is no sensor clock, also when its limit does not apply
        self.sign(['hot'],[dict(id='wall',kind='min',unit='mm',limit=1.2),dict(id='lag',kind='max',unit='ms',limit=20)],
                  sample_ticks={'1':[0,10]},checks=dict(ms_steps=[1]))
        lag=dict(lag='x')
        self.write([['hot','1','load',0,0,1.3],['hot','1','load',10,10,1.3]],'tick','lag_ms','wall_mm')
        self.assertIn('millisecond clock',self.trial(na=lag).stderr)
        self.write([['hot','1','load',0,1.3],['hot','1','load',10,1.3]],'tick','wall_mm')
        self.assertIn('millisecond clock',self.trial(out='o1',na=lag).stderr)
        self.write([['hot','1','load',0,0,1.3],['hot','1','load',10,10,1.3]],'tick','sensor_ms','wall_mm')
        r=self.trial(out='o2',na=lag)
        self.assertEqual(r.returncode,0,r.stderr)

    def test_excluded_id_may_look_like_a_table_field(self):
        self.sign(['hot'],[dict(id='wall',kind='min',unit='mm',limit=1.2),dict(id='cad',kind='min',unit='mm',limit=100)])
        self.write([['hot','1','load',1.3]],'wall_mm')
        r=self.trial(na=dict(cad='shorter'))
        self.assertEqual(r.returncode,0,r.stderr)

    def test_directional_minima_of_a_joint_load_stay(self):
        spec=dict(mode='assembly',cases=['hot'],stages=['load'],sample_ticks={},configuration='D',revision='T',cad_sha256='c',na=dict.fromkeys(('fit','flex','friction'),'x'),
                  rules=[dict(id=k,kind='max',unit='N',limit=6) for k in 'uv']+[dict(id='both',kind='resultant',unit='N',limit=8,angle_deg=90,mode='simultaneous',components=['u','v'])])
        for u,v,ok in ((4,5,False),(5,4,True)):
            self.write([['hot','1','load',0,u,v]],'tick','u_N','v_N',revision='T',configuration='D')
            text=(self.piece/'service.csv').read_text().replace(hashlib.sha256(b'cad').hexdigest(),'c')
            (self.piece/'service.csv').write_text(text)
            with patch.object(service,'joint_limits',return_value={'both':{'u':(5,False),'v':(4,False)}}):
                if ok:
                    service.evaluate(spec,self.piece/'service.csv')
                else:
                    with self.assertRaisesRegex(ValueError,'simultaneous'):
                        service.evaluate(spec,self.piece/'service.csv')

    def test_unsigned_parent(self):
        (self.folder/'approval.json').unlink()
        self.assertIn('await option',self.trial().stderr)


if __name__ == '__main__':
    unittest.main()
