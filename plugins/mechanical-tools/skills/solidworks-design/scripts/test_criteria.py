"""Offline regressions for criteria frozen before CAD and replayed after a trial."""
import json
import math
import unittest
from pathlib import Path

import approval
import play
import service
from test_contract import Scenario


class Criteria(Scenario):
    def setUp(self):
        super().setUp()
        self.limits = dict(stress=30,deflection=0.4,travel=2,pinch=18,engagement=0.2,pullout=30)
        self.terms['na'] = dict.fromkeys(('fit','flex','friction'),'fixture')
        self.stroke = [2,'Lever','Base',6,30,0.2]
        self.motion = dict(mode='return',ground='Base',moving=['Lever'],inputs=['Lever'],
                           mm=0.05,deg=0.2,pitch_mm=30,pitch_deg=40,locks=[],no_lock='free',
                           stages=['start','peak','probe','home'],sample_ticks={},turns={},
                           clip_instances=[],strokes=[self.stroke])

    def test_checks_reject_inconsistent_parameters(self):
        self.terms.update(self.motion,cycle_ends=[4])
        for checks in [dict(unknown=True),dict(_returns_at={'Lever':[4]}),dict(returns_at={'Lever':[0]}),
                 dict(returns_at={'Lever':[True]}),dict(returns_at={'Lever':[3]}),dict(away_at={'Lever':[4]}),
                 dict(cycle_returns=['Base']),dict(turns_per_cycle={'Lever':360}),dict(ms_steps=[2]),dict(home_defines_cycle=True),
                 dict(step_moves=[[1,'Lever','Base',6,20,.1]]),dict(return_windows=[['Lever',3,2]]),
                 dict(cycle_moves=[[2,'Lever','Base',6,29,.2]]),dict(turns_at={'Lever':{'2':[450,.2]}}),
                 dict(travel_limits={'Lever':[['Base',6,False,False,'','maximum',30]]}),
                 dict(travel_limits={'Lever':[['Base',6,False,False,'','typo',32]]})]:
            with self.subTest(checks=checks),self.assertRaises(ValueError):
                self.review(checks=checks)
        ret=self.review(checks=dict(away_at={'Lever':[2]},returns_at={'Lever':[4]},
                        cycle_moves=[[2,'Lever','Base',6,30,.2]],
                        travel_limits={'Lever':[['Base',6,False,False,'','maximum',31]]}))
        self.assertIn('31',Path(ret['review']).read_text('utf8'))
        approval.run(self.folder,ret['sha256'],'OK','B')
        self.assertEqual(approval.approved(self.folder)['_away_at'],{'Lever':[2]})

    def test_cumulative_goals_bind_stations_direction_and_totals(self):
        self.terms.update(self.motion,mode='index',strokes=[],index={'Lever':[1,2,.05]},
                          index_basis={'Lever':dict(relative_to='Base',monotone=True)},cycle_ends=[2,4])
        valid=dict(index_totals={'Lever':[4,.03]},index_at={'Lever':{'2':[2,.04]}})
        self.review(checks=valid)
        for bad in [dict(index_totals={'Lever':[2,.04]}),dict(index_at={'Lever':{'2':[4,.04]}}),
                    dict(index_at={'Lever':{'1':[2,.04]}}),dict(index_at={'Lever':{'4':[4,.04]}})]:
            with self.subTest(bad=bad),self.assertRaises(ValueError):self.review(checks=bad)
        self.terms.pop('index')
        self.terms.pop('index_basis')
        self.terms.update(mode='return',turns={'Lever':[3,720]})
        self.review(checks=dict(turns_at={'Lever':{'3':[450,.2]}},turns_per_cycle={'Lever':360}))
        for bad in [dict(turns_per_cycle={'Lever':720}),dict(turns_at={'Lever':{'3':[-450,.2]}}),
                    dict(turns_at={'Lever':{'0':[90,.2]}}),dict(turns_at={'Lever':{'5':[90,.2]}})]:
            with self.subTest(bad=bad),self.assertRaises(ValueError):self.review(checks=bad)

    def test_all_six_clip_limits_per_applicable_case(self):
        for name,fields in [('part',{}),('Lever',self.motion | dict(clip_instances=['Lever']))]:
            self.terms.update(fields,cases=['tight','loose'])
            targets = {name:{'tight':self.limits}}
            self.terms['clip_targets'] = targets
            with self.subTest(name=name), self.assertRaisesRegex(ValueError,'loose'):
                self.review()
            excuse = {name:{'loose':'fixture without this clip'}}
            self.review(na=self.terms['na'] | dict(clip=excuse))
            for invalid in [dict(pinch=18),dict(self.limits,pinch=0),
                            dict(self.limits,pullout=dict(limit=30,min_cycles=True))]:
                targets[name]['loose'] = invalid
                with self.subTest(name=name,limits=invalid), self.assertRaises(ValueError):
                    self.review()
            targets[name]['loose'] = self.limits
            self.review()

    def test_load_channels_require_magnitudes_without_changing_signed_displacements(self):
        table=self.folder/'loads.csv'
        for kind in ('min','max'):
            for unit in ('N','Nmm','mm'):
                rule=dict(id='x',kind=kind,unit=unit,limit=8 if unit!='mm' else -12)
                spec=self.terms | dict(rules=[rule],cad_sha256='sha',sample_ticks={})
                header=f'revision,cad_sha256,case,step,stage,configuration,x_{unit}\nR2,sha,tight,1,load,Thick,'
                table.write_text(header+'-12')
                with self.subTest(kind=kind,unit=unit):
                    if unit=='mm':
                        self.assertEqual(service.evaluate(spec,table)['criteria']['x']['actual'],-12)
                        continue
                    with self.assertRaisesRegex(ValueError,'magnitude'):
                        service.evaluate(spec,table)
                    table.write_text(header+'8')
                    self.assertEqual(service.evaluate(spec,table)['criteria']['x']['margin'],0)
                    card=self.review(rules=[rule])
                    self.assertIn('非负幅值',Path(card['review']).read_text('utf8'))
                    with self.assertRaises(ValueError):
                        self.review(rules=[dict(rule,limit=-8)])

    def test_angular_index_uses_the_full_local_pose_across_cycles(self):
        def trial(yaw,world,axis,goal,angles,ends):
            spec=self.terms | self.motion | dict(mode='index',index={'Lever':[axis,goal,0.2]},
                 index_basis={'Lever':dict(relative_to='Base',monotone=True)},cycle_ends=ends,
                 stages=['drive']*len(angles)+['probe'],strokes=[],cad_sha256='sha',
                 instances=dict(Lever='lever',Base='base'),configurations=dict(Lever='L',Base='B'))
            plan={k:spec[k] for k in ('configuration','revision','mode','ground','inputs','moving','mm','deg')}
            def pose(angle):
                return [angle if j==world else 0 for j in range(1,7)]
            plan.update(stationary=[],steps=[dict(drive='Lever',at=dict(Lever=pose(v))) for v in angles]
                        +[dict(probe='Lever',target=pose(angles[-1]-1))])
            base=play.transform([0,0,0,0,0,yaw])
            raw=dict(initial=dict(Lever=play.ZERO,Base=base),samples=[])
            for _,row in play.prepare(plan,'R2'):
                raw['samples'].append(dict(solved=dict(row,Base=base),rebuilt=dict(row,Base=base)))
            return spec,plan,raw
        bad=trial(60,4,4,15,[10,20,30],[3])
        with self.assertRaisesRegex(ValueError,'plan'):
            service.station(*bad)
        spec,plan,raw=trial(90,5,4,30,[10,20,30],[3])
        service.intent(spec,plan,'R2','sha')
        self.assertAlmostEqual(service.station(spec,plan,raw)['Lever']['rebuilt'][0],30)
        for phase in ('solved','rebuilt'):
            frame=raw['samples'][2][phase]
            saved=frame['Lever']
            frame['Lever']=play.transform([0,0,0,1,30,0])
            with self.subTest(phase=phase), self.assertRaisesRegex(ValueError,phase):
                service.station(spec,plan,raw)
            frame['Lever']=saved
        spec,plan,raw=trial(0,6,6,60,[30,60,90,120,150,180,-150,-120,-90,-60,-30,0],[2,4,6,8,10,12])
        service.intent(spec,plan,'R2','sha')
        for readings in service.station(spec,plan,raw)['Lever'].values():
            self.assertEqual(len(readings),6)
            for value in readings:
                self.assertAlmostEqual(value,60)
        with self.assertRaises(ValueError):
            trial(0,6,6,60,[0,0,0,0],[2,4])
        with self.assertRaises(ValueError):
            service.station(*trial(0,6,6,60,[30,60,30,0],[2,4]))

    def test_prohibited_home_checks_approved_tolerance_in_every_phase(self):
        s=self.terms|self.motion|dict(cad_sha256='cad',instances=dict(Lever='lever',Base='base'),
                                     configurations=dict(Lever='L',Base='B'))
        p={k:s[k] for k in ('configuration','revision','mode','ground','inputs','moving','mm','deg')}
        p.update(stationary=[],steps=[],deg=.05)
        s['checks']={'away_at':{'Lever':[1]}}
        approval.apply_checks(s)
        def pose(v):return [0,0,0,0,0,v]
        p['steps']=[dict(drive='Lever',at=dict(Lever=pose(v))) for v in (15,30)]
        p['steps']+=[dict(probe='Lever',target=pose(29)),dict(drive='Lever',at=dict(Lever=pose(0)))]
        raw=dict(initial=dict(Lever=play.ZERO,Base=play.ZERO),
                 samples=[dict(solved=row.copy(),rebuilt=row.copy()) for _,row in play.prepare(p,'R2')])
        service.intent(s,p,'R2','cad')
        service.station(s,p,raw)
        for phase in ('solved','rebuilt'):
            sample=raw['samples'][0][phase]
            prior=sample['Lever']
            sample['Lever']=play.transform(pose(.15))
            with self.assertRaisesRegex(ValueError,phase):service.station(s,p,raw)
            sample['Lever']=prior
        p['steps'][0]['at']['Lever']=pose(.15)
        with self.assertRaisesRegex(ValueError,'plan'):service.intent(s,p,'R2','cad')
        with self.assertRaisesRegex(ValueError,'plan'):service.station(s,p,raw)

    def test_home_includes_exact_linear_tolerance_after_metre_conversion(self):
        for v in (.122,.123,.124):
            pose=play.transform([v,0,0,0,0,0])
            self.assertEqual(service.at_home(play.ZERO,pose,dict(mm=.123,deg=.1)),v<=.123)

    def test_extra_csv_revolution_cannot_replace_a_modeled_turn(self):
        def trial(direction,n,translated=False):
            angles=[((direction*45*i+180)%360)-180 for i in range(1,8*n+1)]
            spec=self.terms | self.motion | dict(turns={'Lever':[3,720*direction]},strokes=[],
                 stages=['drive']*len(angles)+['probe'],cad_sha256='sha',pitch_deg=50,
                 instances=dict(Lever='lever',Base='base'),configurations=dict(Lever='L',Base='B'))
            plan={k:spec[k] for k in ('configuration','revision','mode','ground','inputs','moving','mm','deg')}
            def drive(i,angle):
                return [min(i,len(angles)-i),0,0,0,0,0] if translated else [0,0,0,0,0,angle]
            plan.update(stationary=[],steps=[dict(drive='Lever',at=dict(Lever=drive(i,v))) for i,v in enumerate(angles,1)]
                        +[dict(probe='Lever',target=[1,0,0,0,0,0])])
            raw=dict(initial=dict(Lever=play.ZERO,Base=play.ZERO),samples=[])
            groups={'tight':{}}
            for i,(_,row) in enumerate(play.prepare(plan,'R2'),1):
                raw['samples'].append(dict(solved=row.copy(),rebuilt=row.copy()))
                readings=[0 if translated else 45*min(i,len(angles))]
                if translated and i>len(angles):
                    readings=range(90,721,90)
                elif not translated and n==1 and i==8:
                    readings=[405,495,585,675,720]
                elif not translated and i>len(angles):
                    readings=[720]
                groups['tight'][i]=[{'Lever_deg':str(direction*v)} for v in readings]
            return spec,plan,raw,groups
        for sign in (1,-1):
            spec,plan,raw,groups=trial(sign,2)
            service.intent(spec,plan,'R2','sha')
            self.assertEqual(service.rotation(spec,plan,raw,groups)['tight/Lever'],sign*720)
            for translated in (True,False):
                bad=trial(sign,1,translated)
                with self.subTest(sign=sign,translation=translated,phase='intent'), self.assertRaisesRegex(ValueError,'plan'):
                    service.intent(*bad[:2],'R2','sha')
                with self.subTest(sign=sign,translation=translated,phase='trial'), self.assertRaisesRegex(ValueError,'plan'):
                    service.rotation(*bad)

    def test_unwrap_rejects_reverse_and_ambiguous_pose_in_each_trace(self):
        spec=dict(turns=dict(Lever=[3,360]))
        for phase in ('plan','solved','rebuilt'):
            for bad in (89.95,-90):
                plan=dict(deg=0.2,moving=['Lever'],steps=[])
                raw=dict(initial={'Lever':play.ZERO},samples=[])
                groups={'tight':{}}
                for i,angle in enumerate((90,90,180,-90,0),1):
                    def vector(name):
                        return [0,0,0,0,0,bad if i==2 and phase==name else angle]
                    plan['steps'].append(dict(drive='Lever',at=dict(Lever=vector('plan'))))
                    raw['samples'].append({p:dict(Lever=play.transform(vector(p))) for p in ('solved','rebuilt')})
                    groups['tight'][i]=[{'Lever_deg':str(angle if angle>0 else angle+360)}]
                with self.subTest(phase=phase,bad=bad), self.assertRaises(ValueError):
                    service.rotation(spec,plan,raw,groups)

    def test_turn_uses_approved_angle_without_stacking_tolerances(self):
        spec=dict(turns=dict(Lever=[3,360]))
        plan=dict(deg=0.2,moving=['Lever'],steps=[])
        raw=dict(initial={'Lever':play.ZERO},samples=[])
        groups={'tight':{}}
        for i,(angle,reading) in enumerate(zip([90,180,-90,0],[90,180,270,359.83]),1):
            row=[0,0,0,0,0,angle]
            plan['steps'].append(dict(drive='Lever',at=dict(Lever=row)))
            groups['tight'][i]=[{'Lever_deg':str(reading)}]
            raw['samples'].append(dict(solved=dict(Lever=play.transform(row)),rebuilt=dict(Lever=play.transform(row))))
        service.rotation(spec,plan,raw,groups)
        for phase in ('plan','solved','rebuilt'):
            frame=plan['steps'][-1]['at'] if phase=='plan' else raw['samples'][-1][phase]
            saved=frame['Lever']
            bad=[0,0,0,0,0,-0.34]
            frame['Lever']=bad if phase=='plan' else play.transform(bad)
            with self.subTest(phase=phase), self.assertRaisesRegex(ValueError,phase):
                service.rotation(spec,plan,raw,groups)
            frame['Lever']=saved

    def test_torque_probe_is_a_signed_rotation_about_the_assembly_axis(self):
        spec=self.terms | self.motion | dict(cad_sha256='sha',instances=dict(Lever='lever',Base='base'),
                 configurations=dict(Lever='L',Base='B'),pitch_deg=90,
                 stages=['drive','lock','reverse','side','release','home'],
                 rules=[dict(kind='min',unit='Nmm',limit=5,id='load'),dict(kind='min',unit='N',limit=3,id='slide')])
        def trial(end,axis,target):
            spec['locks']=[dict(at=2,exclusive='fixture',reverse=[3,'Lever',axis,'load'],side=[4,'Lever',1,'slide'])]
            self.stroke[4]=end
            plan={k:spec[k] for k in ('configuration','revision','mode','ground','inputs','moving','mm','deg')}
            def drive(yaw):
                return dict(drive='Lever',at=dict(Lever=[0,0,0,0,0,yaw]))
            plan.update(stationary=[],steps=[drive(end/2),drive(end),dict(probe='Lever',target=[0,0,0,*target]),
                       dict(probe='Lever',target=[1,0,0,0,0,end]),drive(end/2),drive(0)])
            service.intent(spec,plan,'R2','sha')
        for end,axis,target in [(170,-6,[0,0,-170]),(90,-4,[-10,0,90])]:
            with self.subTest(end=end), self.assertRaisesRegex(ValueError,'reverse'):
                trial(end,axis,target)
        trial(170,6,[0,0,-170])
        c,s=math.cos(math.radians(5)),math.sin(math.radians(5))
        scale=math.degrees(2*math.acos(c/math.sqrt(2)))/math.sqrt(2-c*c)
        trial(90,-4,[-s*scale,s*scale,c*scale])

    def test_screen_rules_before_approval(self):
        base = dict(id='x',kind='hold',faces=1,limit=1)
        for rule in [dict(id='x',kind='min',limit=2),dict(id='x',kind='return',limit=0),
                     dict(base,faces=True),dict(base,faces=0),dict(base,preload_mm=0),dict(base,preload_mm=1,faces=2),
                     dict(base,strict='yes'),dict(base,typo=1),dict(base,included=['fit']),
                     dict(id='g',kind='gap',limit=0,offset_mm=1,axis_b=[0,0,1])]:
            with self.subTest(rule=rule), self.assertRaises(ValueError):
                self.review(rules=[rule])
        with self.assertRaisesRegex(ValueError,'fit'):
            self.review(na={})
        with self.assertRaisesRegex(ValueError,'gap'):
            self.review(**self.motion,rules=[dict(id='g',kind='gap',limit=0,offset_mm=1)])

    def test_friction_assumptions_are_visible(self):
        for kind,faces in [('hold',1),('start',2),('return',0)]:
            rule = dict(kind=kind,faces=faces,id='x',limit=1)
            if kind=='hold':
                rule['preload_mm'] = 0.3
            result = self.review(rules=[rule])
            card = Path(result['review']).read_text('utf8')
            self.assertIn(f'faces={faces}',card)
            if kind=='hold':
                self.assertIn('preload_mm=0.3 mm',card)

    def test_freeze_every_input_and_signed_position(self):
        self.terms.update(self.motion)
        for changes in [dict(strokes=[]),dict(moving=['Lever','Rod'],inputs=['Lever','Rod']),
                        dict(strokes=[self.stroke,self.stroke]),dict(strokes=[[2,'Lever','Base',6,30,29]])]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.review(**changes)
        (self.folder/'request.txt').write_text('第2步Lever相对Base沿局部6轴转角30±0.2°',encoding='utf8')
        result = self.review()
        self.assertIn('30±0.2°',Path(result['review']).read_text('utf8'))
        self.stroke[4]=4
        (self.folder/'criteria.json').write_text(json.dumps(self.terms))
        with self.assertRaisesRegex(ValueError,'stale'):
            approval.run(self.folder)

    def test_rotary_input_target_and_assembly_datum(self):
        self.terms.update(self.motion)
        self.proposal.update(names={'手柄':'Lever','旋钮':'Lever'})
        (self.folder/'proposal.json').write_text(json.dumps(self.proposal))
        request=self.folder/'request.txt'
        request.write_text('手柄连续旋转360°',encoding='utf8')
        self.review(strokes=[],turns={'Lever':[3,360]})
        with self.assertRaises(ValueError):
            self.review(strokes=[],turns={'Lever':[3,30]})
        request.write_text('材料为PETG',encoding='utf8')
        with self.assertRaisesRegex(ValueError,'lock'):
            self.review(no_lock='')
        del self.terms['no_lock']
        with self.assertRaisesRegex(ValueError,'holding'):
            self.review(locks=[dict(at=1,exclusive='latch',reverse=[2,'Lever',1,'x'],side=[3,'Lever',2,'x'])])

    def test_angle_is_about_reference_local_axis(self):
        self.stroke[3]=4
        spec=self.terms | self.motion
        plan={k:spec[k] for k in ('configuration','revision','mode','ground','inputs','moving','mm','deg')}
        plan.update(stationary=[],steps=[dict(drive='Lever',at=dict(Lever=[0,0,0,0,y,0])) for y in (15,30,0)])
        plan['steps'].insert(2,dict(probe='Lever',target=[0,0,0,0,29,0]))
        # A 90° yaw maps the datum's local X axis to assembly Y.
        base=play.transform([0,0,0,0,0,90])
        raw=dict(initial=dict(Lever=play.ZERO,Base=base),samples=[])
        for _,row in play.prepare(plan,'R2'):
            raw['samples'].append(dict(solved=dict(row,Base=base),rebuilt=dict(row,Base=base)))
        value=service.station(spec,plan,raw)['2/Lever/Base/4']['plan']
        self.assertAlmostEqual(value,30)
        self.stroke[3]=5
        with self.assertRaisesRegex(ValueError,'plan'):
            service.station(spec,plan,raw)

    def test_return_stroke_compares_plan_solver_and_rebuild(self):
        spec = self.terms | self.motion | dict(cad_sha256='cad',instances=dict(Lever='lever',Base='base'),
                                              configurations=dict(Lever='L',Base='B'))
        plan = {k:spec[k] for k in ('configuration','revision','mode','ground','inputs','moving','mm','deg')}
        plan.update(stationary=[],steps=[])
        for axis,goal,tolerance in [(6,30,0.2),(4,-30,0.2),(1,12,0.05)]:
            self.stroke[3:] = [axis,goal,tolerance]
            def pose(value):
                return [value if j==axis else 0 for j in range(1,7)]
            def trial(peak):
                plan['steps']=[dict(drive='Lever',at=dict(Lever=pose(peak/2))),
                               dict(drive='Lever',at=dict(Lever=pose(peak))),
                               dict(probe='Lever',target=pose(peak-1)),
                               dict(drive='Lever',at=dict(Lever=pose(0)))]
                return dict(initial=dict(Lever=play.ZERO,Base=play.ZERO),
                            samples=[dict(solved=row.copy(),rebuilt=row.copy()) for _,row in play.prepare(plan,'R2')])
            self.review(**self.motion)
            raw=trial(goal)
            service.intent(spec,plan,'R2','cad')
            readings=service.station(spec,plan,raw)[f'2/Lever/Base/{axis}']
            for phase in ('plan','solved','rebuilt'):
                self.assertAlmostEqual(readings[phase],goal)
            for phase in ('solved','rebuilt'):
                raw=trial(goal)
                raw['samples'][1][phase]['Lever']=play.transform(pose(4))
                with self.subTest(axis=axis,phase=phase), self.assertRaisesRegex(ValueError,phase):
                    service.station(spec,plan,raw)
            raw=trial(4)
            with self.assertRaisesRegex(ValueError,'stroke'):
                service.intent(spec,plan,'R2','cad')
            with self.assertRaisesRegex(ValueError,'plan'):
                service.station(spec,plan,raw)


if __name__=='__main__':
    unittest.main()
