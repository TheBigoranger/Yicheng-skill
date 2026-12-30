"""Test structural review evidence without claiming Python verified language."""
import json
import unittest

import approval
from test_contract import Scenario


class SemanticReview(Scenario):
    def setUp(self):
        super().setUp()
        self.request=self.folder/'request.txt'
        self.criteria=self.folder/'criteria.json'
        self.record=self.folder/'semantic.json'
        self.criteria.write_text(json.dumps(self.terms))

    def test_handoff_checks_host_values_before_and_after_approval(self):
        import semantic_gate, hashlib
        record=self.semantic()
        def sha(file):return hashlib.sha256(file.read_bytes()).hexdigest()
        expected=[record['candidate_sha256'],sha(self.record),record['author'],record['reviewer']]
        def confirm(*refs, signed=None):
            semantic_gate.handoff(self.folder,'design',*refs,signed=signed)
        confirm(*expected)
        for i in range(len(expected)):
            bad=expected.copy()
            bad[i]='changed'
            with self.assertRaises(ValueError):confirm(*bad)
        result=approval.run(self.folder,approval.run(self.folder)['sha256'],'yes','B')
        with self.assertRaises(ValueError):confirm(*expected)
        confirm(*expected,signed=result['approval_sha256'])
        path=self.folder/'approval.json'
        path.write_bytes(path.read_bytes()+b' ')
        with self.assertRaises(ValueError):confirm(*expected,signed=result['approval_sha256'])

    def test_review_and_model_approval_never_grant_export(self):
        self.semantic()
        card=approval.run(self.folder)
        self.assertEqual(card['scope'],'review_only')
        with self.assertRaises(ValueError):approval.approved(self.folder)
        with self.assertRaises(ValueError):approval.run(self.folder,card['sha256'],'looks good')
        result=approval.run(self.folder,card['sha256'],'confirm B and terms','B')
        self.assertEqual(result['scope'],'model_only')
        self.assertEqual(approval.approved(self.folder)['revision'],'R2')

    def test_missing_reviewer_blocks_card(self):
        with self.assertRaisesRegex(ValueError,'semantic.json'):
            approval.run(self.folder)
        self.assertFalse((self.folder/'review.md').exists())

    def test_authorship_and_coverage(self):
        self.request.write_text('材料为PETG\n最大载荷为8 N',encoding='utf8')
        valid=self.semantic()
        incomplete={'1':valid['coverage']['1']}
        for change in [dict(status='blocked'),dict(findings=['wrong unit']),dict(reviewer=valid['author']),
                       dict(author=' '),dict(coverage=incomplete),dict(coverage={}),
                       dict(coverage={**incomplete,'2':dict(fields=['/criteria/rules/1/limit'],note='bad path')}),
                       dict(coverage={**incomplete,'2':dict(fields=['/criteria/rules/-1'],note='bad index')}),
                       dict(coverage={**incomplete,'2':dict(fields=[],note='')}),
                       dict(candidate_sha256='0'*64)]:
            self.record.write_text(json.dumps(valid|change))
            with self.subTest(change=change),self.assertRaises(ValueError):
                approval.run(self.folder)

    def test_same_parameters_any_language_fresh_review_required(self):
        self.semantic()
        first=approval.run(self.folder)['sha256']
        self.request.write_text('材料はPETG。負荷の上限は8 N。',encoding='utf8')
        with self.assertRaises(ValueError):approval.run(self.folder)
        record=self.semantic()
        token=approval.run(self.folder)['sha256']
        self.assertNotEqual(first,token)
        card=(self.folder/'review.md').read_text('utf8')
        self.assertIn('負荷の上限',card)
        self.assertIn(record['reviewer'],card)
        self.assertNotIn('原文自动核对',card)
        with self.assertRaises(ValueError):approval.run(self.folder,token,'yes','A')
        with self.assertRaises(ValueError):approval.run(self.folder,token,'yes')
        approval.run(self.folder,token,'I approve option B and all criteria.','B')
        self.assertEqual(approval.approved(self.folder)['revision'],'R2')
        self.record.write_text(json.dumps(record|dict(reviewer='other')))
        with self.assertRaises(ValueError):approval.approved(self.folder)

    def test_altered_user_reply_invalidates_receipt_before_first_model(self):
        self.semantic()
        token=approval.run(self.folder)['sha256']
        approval.run(self.folder,token,'yes','B')
        receipt=self.folder/'approval.json'
        receipt.write_text(json.dumps(json.loads(receipt.read_bytes())|dict(reply='different')))
        with self.assertRaises(ValueError):approval.approved(self.folder)

    def test_stale_inputs_and_changed_verdict(self):
        valid=self.semantic()
        for f in [self.criteria,self.folder/'proposal.json',self.folder/'front.svg',self.request]:
            blob=f.read_bytes()
            f.write_bytes(blob+b' ')
            with self.subTest(f=f),self.assertRaises(ValueError):approval.run(self.folder)
            f.write_bytes(blob)
        seen=approval.run(self.folder)['sha256']
        self.record.write_text(json.dumps(valid|dict(status='blocked')))
        with self.assertRaises(ValueError):approval.run(self.folder,seen,'yes','B')

    def test_card_limits_claims_to_sampled_points(self):
        result=self.review(sample_ticks={})
        card=(self.folder/'review.md').read_text('utf8')
        self.assertIn('各步采样点 ≤ 8 N',card)
        self.assertNotIn('请确认所选方案',card)
        self.assertNotIn('approval',result)

    def test_duplicate_keys_are_not_accepted(self):
        self.semantic()
        for f in (self.criteria,self.record):
            text=f.read_text()
            f.write_text('{"status":"pass","status":"blocked",'+text[1:])
            with self.assertRaises(ValueError):approval.run(self.folder)
            f.write_text(text)

    def test_only_explicit_structured_obligations(self):
        self.request.write_text('第1步1ms必采',encoding='utf8')
        self.semantic()
        self.assertNotIn('_ms_steps',approval.review(self.folder)[3])
        seen=self.review(checks={'ms_steps':[1]})['sha256']
        self.assertEqual(approval.review(self.folder)[3]['_ms_steps'],[1])
        self.assertNotIn('原文自动核对',(self.folder/'review.md').read_text('utf8'))
        approval.run(self.folder,seen,'确认方案及判据','B')
        self.assertIn('semantic.json',approval.files(self.folder))

if __name__=='__main__':
    unittest.main()
