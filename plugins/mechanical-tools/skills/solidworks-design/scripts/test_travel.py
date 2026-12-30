"""Travel limits apply between approved endpoints and at every requested cycle."""
import unittest

import approval
import play
import service


def pose(deg, x=0):
    return [x,0,0,0,0,(deg+180)%360-180]


def trial(rows, *, linear=False, indexed=False):
    spec = dict(revision='A', configuration='Work', ground='Base', inputs=['Lever'], moving=['Lever'],
                mode='index' if indexed else 'return', mm=.05, deg=.2, pitch_mm=10, pitch_deg=110,
                stages=['move']*len(rows)+['hold'], locks=[], turns={}, strokes=[],
                instances=dict(Lever='lever',Base='base'), configurations=dict(Lever='L',Base='B'),cad_sha256='sha')
    if indexed:
        spec.update(index={'Slide':[1,2,.05]},index_basis={'Slide':dict(relative_to='Base',monotone=True)},
                    moving=['Lever','Slide'],cycle_ends=[4,8])
        spec['instances']['Slide']='slide'
        spec['configurations']['Slide']='S'
    if linear:
        spec['strokes']=[[2,'Lever','Base',1,4,.05]]
    else:
        spec['strokes']=[[2,'Lever','Base',6,30,.2]]
    plan={k:spec[k] for k in ('configuration','revision','mode','ground','inputs','moving','mm','deg')}
    plan.update(stationary=[],steps=[])
    for i,value in enumerate(rows,1):
        positions={'Lever':pose(0,value) if linear else pose(value)}
        if indexed:
            positions['Slide']=pose(0,i/2)
        plan['steps'].append(dict(drive='Lever',at=positions))
    plan['steps'].append(dict(probe='Lever',target=pose(1)))
    raw=dict(initial=dict.fromkeys(spec['instances'],play.ZERO),samples=[])
    for _,row in play.prepare(plan,'A'):
        raw['samples'].append(dict(solved=row.copy(),rebuilt=row.copy()))
    return spec,plan,raw


def checked(spec,plan,**checks):
    return approval.apply_checks(spec | dict(checks=checks),plan)


class Travel(unittest.TestCase):
    def test_sampled_angle_at_the_ceiling_respects_strictness_after_conversion(self):
        for first in (46,60):
            s,p,r=trial([15,30,15,0]*2,indexed=True)
            s['index']['Slide']=[6,30,.2]
            s['index_basis']['Slide']['monotone']=False
            for cmd,v in zip(p['steps'],[first,30,30,30,45,60,60,60]):
                cmd['at']['Slide']=pose(v)
            r['samples']=[dict(solved=row.copy(),rebuilt=row.copy()) for _,row in play.prepare(p,'A')]
            for op in ('maximum','less'):
                limits={'Slide':[['Base',6,True,False,'',op,first]]}
                spec=checked(s,p,travel_limits=limits)
                with self.subTest(first=first,op=op):
                    if op=='maximum':service.station(spec,p,r)
                    else:
                        with self.assertRaisesRegex(ValueError,'travel limit'):service.station(spec,p,r)

    def test_index_direction_requires_a_monotone_trace_even_when_the_net_gain_matches(self):
        for angle,goal in ((True,30),(False,2)):
            s,p,r=trial([15,30,15,0]*2,indexed=True)
            if angle:s['index']['Slide']=[6,goal,.2]
            for first in (goal/8,goal*2,-goal):
                for i,cmd in enumerate(p['steps'][:-1],1):
                    v=first if i==1 else i*goal/4
                    cmd['at']['Slide']=pose(v) if angle else pose(0,v)
                r['samples']=[dict(solved=row.copy(),rebuilt=row.copy()) for _,row in play.prepare(p,'A')]
                with self.subTest(angle=angle,first=first):
                    s['index_basis']['Slide']['monotone']=False
                    service.station(s,p,r)
                    s['index_basis']['Slide']['monotone']=True
                    if first==goal/8:service.station(s,p,r)
                    else:
                        with self.assertRaisesRegex(ValueError,'reverse index'):service.station(s,p,r)

    def test_follower_ceiling_applies_to_unlisted_frames_and_moving_references(self):
        for ref in ('Base','Lever'):
            s,p,r=trial([2,4,2,0],linear=True)
            s['moving'].append('Slide')
            s['instances']['Slide']='slide'
            s['configurations']['Slide']='S'
            s['strokes'].append([2,'Slide',ref,1,4,.05])
            for cmd,v in zip(p['steps'],[2,4,2,0]):
                cmd['at']['Slide']=pose(0,v+(v if ref=='Lever' else 0))
            r['initial']['Slide']=play.ZERO
            r['samples']=[dict(solved=row.copy(),rebuilt=row.copy()) for _,row in play.prepare(p,'A')]
            s=checked(s,p,travel_limits={'Slide':[[ref,1,False,False,'','maximum',5]]})
            service.station(s,p,r)
            for phase in ('plan','solved','rebuilt'):
                row=p['steps'][2]['at'] if phase=='plan' else r['samples'][2][phase]
                old=row['Slide']
                row['Slide']=pose(0,8) if phase=='plan' else play.transform(pose(0,8))
                with self.subTest(ref=ref,phase=phase),self.assertRaisesRegex(ValueError,phase):
                    service.station(s,p,r)
                row['Slide']=old

    def test_index_ceiling_also_checks_intermediate_samples_in_each_trace(self):
        for each,bound in ((True,3),(False,5)):
            s,p,r=trial([15,30,15,0]*2,indexed=True)
            s['index_basis']['Slide']['monotone']=False
            limits={'Slide':[['Base',1,each,False,'','maximum',bound]]}
            s=checked(s,p,travel_limits=limits)
            service.station(s,p,r)
            for phase in ('plan','solved','rebuilt'):
                row=p['steps'][4]['at'] if phase=='plan' else r['samples'][4][phase]
                prior=row['Slide']
                row['Slide']=pose(0,6) if phase=='plan' else play.transform(pose(0,6))
                with self.subTest(phase=phase,each=each),self.assertRaisesRegex(ValueError,phase):
                    service.station(s,p,r)
                row['Slide']=prior

    def test_directional_cycles_enforce_outbound_excursion_at_approved_strokes(self):
        for linear,target,axis,tol in ((False,30,6,.2),(True,4,1,.05)):
            s,p,r=trial([-target/2,-target,-target/2,0]*2,linear=linear,indexed=True)
            peaks=[[i,'Lever','Base',axis,-target,tol] for i in (2,6)]
            s['strokes']=peaks
            spec=checked(s,p,cycle_moves=peaks)
            result=service.station(spec,p,r)
            for peak in (2,6):
                for actual in result[f'cycle/{peak}/Lever/Base/{axis}'].values():self.assertAlmostEqual(actual,-target)
            for i in (1,3,5,7):
                beyond=peaks+[[i,'Lever','Base',axis,-2*target,tol]]
                with self.subTest(linear=linear,i=i),self.assertRaises(ValueError):
                    checked(s|dict(strokes=beyond),p,cycle_moves=peaks)

    def test_endpoint_strokes_do_not_implicitly_require_directional_cycles(self):
        s,p,r=trial([-60,-30,-15,0]*2)
        s.update(cycle_ends=[4,8],strokes=[
            [i,'Lever','Base',6,-60 if i%2 else -30,.2] for i in (1,2,5,6)])
        service.station(checked(s,p),p,r)
        with self.assertRaises(ValueError):
            checked(s,p,cycle_moves=[s['strokes'][1],s['strokes'][3]])

    def test_directional_cycles_use_each_measured_origin_and_all_three_records(self):
        for linear in (True,False):
            peak=4 if linear else 30
            s,p,r=trial([peak/2,peak,peak/2,0]*2,linear=linear,indexed=True)
            s['strokes'].append([6,*s['strokes'][0][1:]])
            s=checked(s,p,cycle_moves=s['strokes'])
            service.station(s,p,r)
            for phase in ('plan','solved','rebuilt'):
                row=p['steps'][3]['at'] if phase=='plan' else r['samples'][3][phase]
                old=row['Lever']
                v=pose(0,1) if linear else pose(10)
                row['Lever']=v if phase=='plan' else play.transform(v)
                with self.subTest(linear=linear,phase=phase),self.assertRaisesRegex(ValueError,phase):
                    service.station(s,p,r)
                row['Lever']=old

    def test_separate_returns_must_include_a_common_intermediate_home_frame(self):
        for phase in ('plan','solved','rebuilt'):
            s,p,r=trial([15,30,20,0,20,30,15,0])
            s['strokes'].append([6,*s['strokes'][0][1:]])
            s=checked(s,p,return_windows=[['Lever',2,6]],final_returns=['Lever'])
            service.station(s,p,r)
            # The changed phase misses the return at 4, but reaches home by itself at 5.
            for i,v in ((4,10),(5,0)):
                row=p['steps'][i-1]['at'] if phase=='plan' else r['samples'][i-1][phase]
                row['Lever']=pose(v) if phase=='plan' else play.transform(pose(v))
            with self.subTest(phase=phase),self.assertRaisesRegex(ValueError,'return'):
                service.station(s,p,r)

    def test_repeated_strokes_must_make_both_round_trips(self):
        for linear in (True,False):
            s,plan,raw=trial(([2,4,3,0] if linear else [15,30,15,0])*2,linear=linear,indexed=True)
            s['strokes'].append([6,*s['strokes'][0][1:]])
            s=checked(s,plan,cycle_returns=['Lever'])
            service.station(s,plan,raw)
            for i in (4,8):
                for phase in ('plan','solved','rebuilt'):
                    row=plan['steps'][i-1]['at'] if phase=='plan' else raw['samples'][i-1][phase]
                    old=row['Lever']
                    v=pose(0,1) if linear else pose(5)
                    row['Lever']=v if phase=='plan' else play.transform(v)
                    with self.subTest(linear=linear,i=i,phase=phase),self.assertRaisesRegex(
                            ValueError,f'{phase} missing cycle return at step {i}'):
                        service.station(s,plan,raw)
                    row['Lever']=old

    def test_recipient_slide_can_follow_a_drive_and_must_travel_and_return_in_each_cycle(self):
        s,p,r=trial([15,30,15,0]*2)
        s['cycle_ends']=[4,8]
        s['moving'].append('Slide')
        s['instances']['Slide']='slide'
        s['configurations']['Slide']='S'
        peaks=[[i,'Slide','Base',1,4,.05] for i in (2,6)]
        s['strokes']+=peaks
        r['initial']['Slide']=play.ZERO
        for cmd,v in zip(p['steps'],[2,4,2,0]*2):
            cmd['at']['Slide']=pose(0,v)
        r['samples']=[dict(solved=row.copy(),rebuilt=row.copy()) for _,row in play.prepare(p,'A')]
        for bad in (s['strokes'][:-1],s['strokes'][:2]+[[6,'Lever','Base',1,4,.05]]):
            with self.subTest(strokes=bad),self.assertRaises(ValueError):
                checked(s|dict(strokes=bad),p,cycle_moves=peaks,cycle_returns=['Slide'])
        s=checked(s,p,cycle_moves=peaks,cycle_returns=['Slide'])
        service.station(s,p,r)
        for i in (2,4,6,8):
            row=r['samples'][i-1]['solved']
            old=row['Slide']
            row['Slide']=play.transform(pose(0,1))
            with self.assertRaisesRegex(ValueError,'solved'):
                service.station(s,p,r)
            row['Slide']=old

    def test_named_index_return_is_checked_only_for_the_requested_input_and_cycle(self):
        s,p,r=trial([15,30,15,0,15,30,15,10],indexed=True)
        for returns in ({'Lever':[2]},{'Slide':[4]},{'Base':[4]},{'Lever':[2,4]}):
            with self.subTest(returns=returns),self.assertRaises(ValueError):
                checked(s,p,returns_at=returns)
        spec=checked(s,p,returns_at={'Lever':[4]})
        service.station(spec,p,r)
        for phase in ('plan','solved','rebuilt'):
            frame=p['steps'][3]['at'] if phase=='plan' else r['samples'][3][phase]
            old=frame['Lever']
            for residue in (pose(5),pose(0,.1)):
                frame['Lever']=residue if phase=='plan' else play.transform(residue)
                with self.subTest(phase=phase,residue=residue),self.assertRaisesRegex(ValueError,phase):
                    service.station(spec,p,r)
            frame['Lever']=old
        spec=checked(s,p,returns_at={'Lever':[8]})
        with self.assertRaisesRegex(ValueError,'plan.*step 8'):
            service.station(spec,p,r)

    def test_a_zero_angle_requires_the_named_axis_and_a_real_home(self):
        s,p,r=trial([15,30,15,0])
        s['cycle_ends']=[4]
        s['strokes'].append([3,'Lever','Base',6,15,.2])
        change=[[4,'Lever','Base',6,-15,.2]]
        for ref,axis,goal in (('Base',4,0),('Frame',6,0),('Base',6,1)):
            with self.subTest(ref=ref,axis=axis,goal=goal),self.assertRaises(ValueError):
                checked(s,p,step_turns=change,zero_angles=[[4,'Lever',ref,axis,goal,.05]])
        s=checked(s,p,step_turns=change,zero_angles=[[4,'Lever','Base',6,0,.05]])
        service.station(s,p,r)
        for phase in ('solved','rebuilt'):
            frame=r['samples'][3][phase]
            old=frame['Lever']
            for residue in (pose(.1),pose(0,.1)):
                frame['Lever']=play.transform(residue)
                with self.subTest(phase=phase,residue=residue),self.assertRaisesRegex(ValueError,phase):
                    service.station(s,p,r)
            frame['Lever']=old

    def test_home_tolerance_does_not_expand_other_strokes(self):
        s,p,r=trial([15,30,15,0])
        s['cycle_ends']=[4]
        s['strokes'].append([3,'Lever','Base',6,15,.2])
        s=checked(s,p,step_turns=[[4,'Lever','Base',6,-15,.2]],zero_angles=[[4,'Lever','Base',6,0,10]])
        service.station(s,p,r)
        for phase in ('plan','solved','rebuilt'):
            at=p['steps'][0]['at'] if phase=='plan' else r['samples'][0][phase]
            old=at['Lever']
            at['Lever']=pose(-8) if phase=='plan' else play.transform(pose(-8))
            with self.subTest(phase=phase),self.assertRaisesRegex(ValueError,phase+' step 1 exceeds'):
                service.station(s,p,r)
            at['Lever']=old

    def test_relative_step_must_resolve_both_world_rotations_even_in_the_first_step(self):
        for sign in (1,-1):
            for step,first,good,wrapped,amount in ((1,0,-65,115,130),(2,-15,-80,100,130),(2,-30,-45,135,30)):
                s,p,r=trial([first*sign,good*sign,10,0] if step==2 else [good*sign,-40*sign,10,0])
                s.update(clip_targets={},cases=['tight'],sample_ticks={},pitch_deg=175,rules=[],no_lock='free')
                s['moving'].append('Wheel')
                s['instances']['Wheel']='wheel'
                s['configurations']['Wheel']='W'
                s['strokes']=[[3,'Lever','Base',1,2,.05],[step,'Lever','Wheel',6,2*good*sign,.2]]
                if step==2:s['strokes'].append([1,'Lever','Wheel',6,2*first*sign,.2])
                p['steps'][2]['at']['Lever'][0]=2
                for cmd in p['steps'][:-1]:
                    cmd['at']['Wheel']=pose(-cmd['at']['Lever'][-1])
                r['initial']['Wheel']=play.ZERO
                r['samples']=[dict(solved=row.copy(),rebuilt=row.copy()) for _,row in play.prepare(p,'A')]
                s=checked(s,p,step_turns=[[step,'Lever','Wheel',6,-amount*sign,.2]])
                service.intent(s,p,'A','sha')
                service.station(s,p,r)
                for phase in ('plan','solved','rebuilt'):
                    row=p['steps'][step-1]['at'] if phase=='plan' else r['samples'][step-1][phase]
                    old=row.copy()
                    for k,z in [('Lever',wrapped*sign),('Wheel',-wrapped*sign)]:
                        row[k]=pose(z) if phase=='plan' else play.transform(pose(z))
                    with self.subTest(phase=phase,step=step,z=wrapped*sign),self.assertRaisesRegex(
                            ValueError,f'ambiguous relative turn at {phase} step {step}'):
                        service.station(s,p,r)
                    if phase=='plan':
                        with self.assertRaisesRegex(ValueError,f'ambiguous relative turn at plan step {step}'):
                            service.intent(s,p,'A','sha')
                    row.update(old)

    def test_step_turn_can_finish_at_the_return_cycle_zero(self):
        s,p,r=trial([15,30,15,0])
        s['cycle_ends']=[4]
        s['strokes'].append([3,'Lever','Base',6,15,.2])
        spec=checked(s,p,step_turns=[[4,'Lever','Base',6,-15,.2]])
        result=service.station(spec,p,r)
        for actual in result['delta/4/Lever/Base/6'].values():self.assertAlmostEqual(actual,-15)
        for delta in (15,-30,-14):
            with self.subTest(delta=delta),self.assertRaises(ValueError):
                checked(s,p,step_turns=[[4,'Lever','Base',6,delta,.2]])
        with self.assertRaises(ValueError):
            checked(s,p,returns_at={'Lever':[3]})

    def test_directional_step_uses_the_actual_previous_frame_in_each_record(self):
        for phase in ('plan','solved','rebuilt'):
            with self.subTest(phase=phase):
                s,p,r=trial([60,30,15,0])
                s['strokes']=[[1,'Lever','Base',6,60,.2],[2,'Lever','Base',6,30,.2]]
                s=checked(s,p,step_turns=[[2,'Lever','Base',6,-30,.2]])
                service.station(s,p,r)
                # Both individual orientations are in tolerance. Their difference misses by 0.3 degrees.
                for i,angle in enumerate((60.15,29.85)):
                    if phase=='plan':
                        p['steps'][i]['at']['Lever']=pose(angle)
                    else:
                        r['samples'][i][phase]['Lever']=play.transform(pose(angle))
                with self.assertRaisesRegex(ValueError,phase):
                    service.station(s,p,r)

    def test_directional_translation_is_not_a_signed_position(self):
        s,p,r=trial([-2,-4,-2,0],linear=True)
        s['strokes']=[[2,'Lever','Base',1,-4,.05],[3,'Lever','Base',1,-2,.05]]
        move=[[3,'Lever','Base',1,2,.03]]
        result=service.station(checked(s,p,step_moves=move),p,r)
        self.assertEqual(set(result['3/Lever/Base/1'].values()),{-2})
        self.assertEqual(set(result['delta/3/Lever/Base/1'].values()),{2})
        with self.assertRaises(ValueError):
            checked(s,p,step_moves=[[3,'Lever','Base',1,-2,.03]])
        for previous in ([],[[1,'Lever','Base',1,-4,.05]],[[2,'Lever','Base',2,-4,.05]],
                         [[2,'Lever','Other',1,-4,.05]]):
            with self.subTest(previous=previous),self.assertRaises(ValueError):
                checked(s|dict(strokes=previous+s['strokes'][1:]),p,step_moves=move)

    def test_directional_translation_can_start_and_end_at_home(self):
        s,p,r=trial([-2,-4,-2,0],linear=True)
        s.update(cycle_ends=[4],
                 strokes=[[1,'Lever','Base',1,-2,.05],[2,'Lever','Base',1,-4,.05],[3,'Lever','Base',1,-2,.05]])
        moves=[[1,'Lever','Base',1,-2,.05],[4,'Lever','Base',1,2,.05]]
        result=service.station(checked(s,p,step_moves=moves),p,r)
        for step,delta in ((1,-2),(4,2)):
            self.assertEqual(set(result[f'delta/{step}/Lever/Base/1'].values()),{delta})
        s=checked(s,p,step_moves=moves,zero_moves=[[4,'Lever','Base',1,0,.02]])
        service.station(s,p,r)
        r['samples'][3]['rebuilt']['Lever']=play.transform(pose(0,.04))
        with self.assertRaisesRegex(ValueError,'4/Lever/Base/1: rebuilt stroke'):
            service.station(s,p,r)

    def test_directional_translation_checks_each_real_pair_of_poses(self):
        for phase in ('plan','solved','rebuilt'):
            with self.subTest(phase=phase):
                s,p,r=trial([-2,-4,-6,0],linear=True)
                s['strokes']=[[2,'Lever','Base',1,-4,.05],[3,'Lever','Base',1,-6,.05]]
                s=checked(s,p,step_moves=[[3,'Lever','Base',1,-2,.05]])
                readings=service.station(s,p,r)['delta/3/Lever/Base/1']
                self.assertEqual(readings,dict(plan=-2,solved=-2,rebuilt=-2))
                # Both positions meet ±0.05 mm. Their actual difference misses by 0.08 mm.
                for i,x in enumerate((-3.96,-6.04),1):
                    if phase=='plan':
                        p['steps'][i]['at']['Lever']=pose(0,x)
                    else:
                        r['samples'][i][phase]['Lever']=play.transform(pose(0,x))
                with self.assertRaisesRegex(ValueError,'delta/3/.*'+phase):
                    service.station(s,p,r)

    def test_relative_step_at_shared_home(self):
        s,p,r=trial([2,4,3,0],linear=True)
        s['cycle_ends']=[4]
        s['moving'].append('Slide')
        s['instances']['Slide']='slide'
        s['configurations']['Slide']='S'
        r['initial']['Slide']=play.ZERO
        for cmd in p['steps'][:-1]:
            cmd['at']['Slide']=pose(0,1 if any(cmd['at']['Lever']) else 0)
        r['samples']=[dict(solved=row.copy(),rebuilt=row.copy()) for _,row in play.prepare(p,'A')]
        s['strokes'].append([3,'Lever','Slide',1,2,.05])
        spec=checked(s,p,step_moves=[[4,'Lever','Slide',1,-2,.05]])
        self.assertEqual(set(service.station(spec,p,r)['delta/4/Lever/Slide/1'].values()),{-2})
        with self.assertRaises(ValueError):
            checked(s,p,zero_moves=[[4,'Lever','Slide',1,0,.05]])

    def test_index_limit_uses_intersection_of_the_two_approved_bands(self):
        s,p,r=trial([15,30,15,0]*2,indexed=True)
        limits={'Slide':[['Base',1,False,False,'','maximum',4.04]]}
        service.station(checked(s,p,index_totals={'Slide':[4,.03]},travel_limits=limits),p,r)
        for tol in (.05,.11):
            with self.assertRaisesRegex(ValueError,'travel limit'):
                checked(s,p,index_totals={'Slide':[4,tol]},travel_limits=limits)

    def test_only_the_ground_may_be_fixed(self):
        s,p,raw=trial([15,30,15,0])
        raw.update(configuration='Work',files=s['instances'],status=dict(Lever=2,Base=3),fixed=['Base'])
        for i,sample in enumerate(raw['samples']):
            command=play.prepare(p,'A')[i][0]
            sample.update(ok=True,command=command)
        play.assess(p,raw,'A')
        with self.assertRaisesRegex(ValueError,'Fix'):
            play.assess(p,raw|dict(fixed=['Base','Lever']),'A')

    def test_final_home_excludes_forbidden_home_in_last_probe(self):
        s,p,r=trial([15,30,15,0]*2,indexed=True)
        with self.assertRaisesRegex(ValueError,'conflicting'):
            checked(s,p,final_returns=['Lever'],away_at={'Lever':[9]})

    def test_translation_is_measured_in_the_named_moving_frame(self):
        s,p,r=trial([-1,-3,-4.5,0]*2,linear=True,indexed=True)
        s['strokes']=[
            [3,'Lever','Base',1,-4.5,.05],[2,'Lever','Slide',1,-4,.05],[3,'Lever','Slide',1,-6,.05]]
        s=checked(s,p,step_moves=[[3,'Lever','Slide',1,-2,.05]])
        result=service.station(s,p,r)
        self.assertEqual(set(result['delta/3/Lever/Slide/1'].values()),{-2})

    def test_approved_stroke_is_not_permission_for_a_larger_excursion(self):
        for linear,peak,extra in [(False,30,45),(True,4,8)]:
            for phase in ('plan','solved','rebuilt'):
                with self.subTest(linear=linear,phase=phase):
                    s,p,r=trial([peak/2,peak,peak/2,0],linear=linear)
                    service.station(s,p,r)
                    if phase=='plan':
                        s,p,r=trial([peak/2,peak,extra,0],linear=linear)
                    else:
                        r['samples'][2][phase]['Lever']=play.transform(pose(0,extra) if linear else pose(extra))
                    with self.assertRaisesRegex(ValueError,phase):
                        service.station(s,p,r)
            s,p,r=trial([peak/2,peak,-peak/2,0],linear=linear)
            with self.assertRaisesRegex(ValueError,'plan'):
                service.station(s,p,r)
            s['strokes'].append([3,'Lever','Base',1 if linear else 6,-peak/2,.05])
            service.station(s,p,r)

    def test_only_supported_load_units_are_accepted(self):
        from test_contract import Scenario
        case=Scenario()
        case.setUp()
        self.addCleanup(case.doCleanups)
        for unit in ('Nm','kN','N*m','N·m','lbf','kgf','newton'):
            with self.subTest(unit=unit),self.assertRaisesRegex(ValueError,'unit'):
                case.review(rules=[dict(id='x',kind='max',unit=unit,limit=8)])

    def test_single_return_is_required_after_the_last_drive_and_during_probes(self):
        for linear in (False,True):
            peak=4 if linear else 30
            s,p,r=trial([peak/2,peak,peak/2,peak/3,peak/2,peak,peak/2,0],linear=linear,indexed=True)
            s=checked(s,p,final_returns=['Lever'])
            service.station(s,p,r)
            for phase,i in (('plan',8),('solved',8),('rebuilt',8),('solved',9),('rebuilt',9)):
                frame=p['steps'][i-1]['at'] if phase=='plan' else r['samples'][i-1][phase]
                home=frame['Lever']
                residue=pose(0,1) if linear else pose(10)
                frame['Lever']=residue if phase=='plan' else play.transform(residue)
                with self.subTest(linear=linear,phase=phase,step=i),self.assertRaisesRegex(ValueError,f'{phase} missing final return at step {i}'):
                    service.station(s,p,r)
                frame['Lever']=home

    def test_total_index_tolerance_applies_in_addition_to_each_cycle(self):
        for angular,step,tol in [(False,2,.05),(True,30,.2)]:
            for phase in ('plan','solved','rebuilt'):
                s,p,r=trial([15,30,15,0]*2,indexed=True)
                s['index']['Slide']=[6 if angular else 1,step,tol]
                for i,row in enumerate(p['steps'][:-1],1):
                    def at(which):
                        v=(step+(.8*tol if phase==which else 0))*i/4
                        return pose(v) if angular else pose(0,v)
                    row['at']['Slide']=at('plan')
                    for name in ('solved','rebuilt'):
                        r['samples'][i-1][name]['Slide']=play.transform(at(name))
                        if i==8:
                            r['samples'][i][name]['Slide']=play.transform(at(name))
                service.station(checked(s,p,index_totals={'Slide':[step*2,tol*2]}),p,r)
                s=checked(s,p,index_totals={'Slide':[step*2,tol]})
                with self.subTest(angular=angular,phase=phase),self.assertRaisesRegex(ValueError,phase):
                    service.station(s,p,r)

    def test_intermediate_index_bound_is_checked_at_its_own_step(self):
        for angular,step,tol in [(False,2,.05),(True,30,.2)]:
            for phase in ('plan','solved','rebuilt'):
                s,p,r=trial([15,30,15,0]*2,indexed=True)
                s['index']['Slide']=[6 if angular else 1,step,tol]
                totals={'Slide':[step*2,tol]}
                for i,row in enumerate(p['steps'][:-1],1):
                    def position(source):
                        v=step*i/4+(.8*tol if i==4 and source==phase else 0)
                        return pose(v) if angular else pose(0,v)
                    row['at']['Slide']=position('plan')
                    for name in ('solved','rebuilt'):
                        r['samples'][i-1][name]['Slide']=play.transform(position(name))
                        if i==8:
                            r['samples'][i][name]['Slide']=play.transform(position(name))
                spec=checked(s,p,index_totals=totals,index_at={'Slide':{'4':[step,tol]}})
                service.station(spec,p,r)
                s=checked(s,p,index_totals=totals,index_at={'Slide':{'4':[step,tol/2]}})
                with self.subTest(angular=angular,phase=phase),self.assertRaisesRegex(ValueError,phase+'.*step 4'):
                    service.station(s,p,r)

    def test_post_cycle_probe_does_not_move_the_next_index_origin(self):
        for angular in (False,True):
            s,p,r=trial([15,30,15,0]*2,indexed=True)
            goal,tol=(30,.2) if angular else (2,.05)
            s['index']['Slide']=[6 if angular else 1,goal,tol]
            def value(v):
                return pose(v) if angular else pose(0,v)
            p['steps'].insert(4,dict(probe='Lever',target=pose(-1)))
            s.update(stages=['step']*10,cycle_ends=[4,9])
            for i,step in enumerate(p['steps']):
                if 'drive' in step:
                    step['at']['Slide']=value((i+1-int(i>4))*goal/4)
            r['samples']=[dict(solved=row.copy(),rebuilt=row.copy()) for _,row in play.prepare(p,'A')]
            service.station(s,p,r)
            for phase in ('solved','rebuilt'):
                bias=.8*tol
                for i,actual in [(3,goal-bias),(4,goal+bias),(8,2*goal+bias),(9,2*goal+bias)]:
                    r['samples'][i][phase]['Slide']=play.transform(value(actual))
                with self.subTest(angular=angular,phase=phase),self.assertRaisesRegex(ValueError,phase):
                    service.station(s,p,r)
                for i,(_,row) in enumerate(play.prepare(p,'A')):
                    r['samples'][i][phase]=row

    def test_return_can_declare_and_enforce_multiple_cycle_ends(self):
        s,p,r=trial([15,30,15,0]*2)
        s.update(cycle_ends=[4,8],cases=['tight'],sample_ticks={},rules=[],no_lock='free')
        s['strokes'].append([6,'Lever','Base',6,30,.2])
        service.intent(s,p,'A','sha')
        service.station(s,p,r)
        for ends in ([4],[8,4],[4,4,8],[4,9],[True,8],[3,8]):
            with self.subTest(ends=ends),self.assertRaisesRegex(ValueError,'cycle'):
                service.intent(s|dict(cycle_ends=ends),p,'A','sha')
        r['samples'][3]['rebuilt']['Lever']=play.transform(pose(10))
        with self.assertRaisesRegex(ValueError,'cycle'):
            service.station(s,p,r)

    def test_intermediate_turn_uses_unwrapped_angle_in_all_four_traces(self):
        for sign in (1,-1):
            rows=[sign*i*90 for i in range(1,9)]
            for phase in ('plan','solved','rebuilt','csv'):
                s,p,r=trial(rows)
                s.update(strokes=[],turns={'Lever':[3,sign*720]})
                spec=checked(s,p,turns_at={'Lever':{'5':[sign*450,.05]}})
                table={'a':{i:[dict(Lever_deg=str(v))] for i,v in enumerate([*rows,rows[-1]],1)}}
                service.rotation(spec,p,r,table)
                wrapped=checked(s,p,turns_at={'Lever':{'5':[sign*90,.05]}})
                with self.subTest(sign=sign),self.assertRaisesRegex(ValueError,'plan.*step 5'):
                    service.rotation(wrapped,p,r,table)
                biased=rows[4]+.1
                if phase=='plan':
                    p['steps'][4]['at']['Lever']=pose(biased)
                elif phase=='csv':
                    table['a'][5][0]['Lever_deg']=str(biased)
                else:
                    r['samples'][4][phase]['Lever']=play.transform(pose(biased))
                with self.subTest(phase=phase,sign=sign),self.assertRaisesRegex(ValueError,phase+'.*step 5'):
                    service.rotation(spec,p,r,table)

    def test_two_return_revolutions_need_two_resolved_cycles(self):
        for sign in (1,-1):
            for per_cycle in (360,180):
                rows=[sign*i*per_cycle/4 for i in range(1,9)]
                s,p,r=trial(rows)
                s.update(cases=['tight'],sample_ticks={},rules=[],no_lock='free',
                         cycle_ends=[4,8],turns={'Lever':[3,sign*720]},strokes=[])
                s=checked(s,p,turns_per_cycle={'Lever':sign*360})
                if per_cycle==180:
                    with self.assertRaisesRegex(ValueError,'angle|cycle'):
                        service.intent(s,p,'A','sha')
                else:
                    service.intent(s,p,'A','sha')
                    service.station(s,p,r)
                    trace={'tight':{i:[dict(Lever_deg=str(v))] for i,v in enumerate([*rows,rows[-1]],1)}}
                    self.assertEqual(service.rotation(s,p,r,trace)['tight/Lever'],sign*720)

    def test_relative_turn_must_resolve_motion_of_both_bodies(self):
        s,p,r=trial([-135,-180,-315,-360],indexed=True)
        s.update(strokes=[],turns={'Lever':[3,-360]},cycle_ends=[2,4],
                 index={'Slide':[6,-90,.2]},index_basis={'Slide':dict(relative_to='Lever',monotone=True)})
        for i,angle in enumerate([135,90,225,180]):
            p['steps'][i]['at']['Slide']=pose(angle)
        for sample,(_,row) in zip(r['samples'],play.prepare(p,'A')):
            sample.update(solved=row,rebuilt=row)
        with self.assertRaisesRegex(ValueError,'relative'):
            service.station(s,p,r)

    def test_each_turn_cycle_is_checked_separately_in_each_trace(self):
        for sign in (1,-1):
            rows=[sign*i*90 for i in range(1,9)]
            for phase in ('plan','solved','rebuilt','csv'):
                s,p,r=trial(rows,indexed=True)
                s.update(strokes=[],turns={'Lever':[3,sign*720]})
                spec=checked(s,p,turns_per_cycle={'Lever':sign*360})
                table={'a':{i:[dict(Lever_deg=str(v))] for i,v in enumerate([*rows,rows[-1]],1)}}
                service.rotation(spec,p,r,table)
                # Each cumulative reading is within 0.2 deg, the second cycle misses by 0.3.
                for i in (4,8,9):
                    biased=rows[min(i,8)-1]+(.15 if i==4 else -.15)
                    if phase=='plan':
                        if i<9:
                            p['steps'][i-1]['at']['Lever']=pose(biased)
                    elif phase=='csv':
                        table['a'][i][0]['Lever_deg']=str(biased)
                    else:
                        r['samples'][i-1][phase]['Lever']=play.transform(pose(biased))
                with self.subTest(phase=phase,sign=sign),self.assertRaisesRegex(ValueError,'cycle'):
                    service.rotation(spec,p,r,table)
                service.rotation(s,p,r,table)


if __name__=='__main__':
    unittest.main()
