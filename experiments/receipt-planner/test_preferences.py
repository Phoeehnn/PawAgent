import json
import unittest
from preferences import classify,choose
from reward import deliver

class PreferenceTests(unittest.TestCase):
    def setUp(self):
        self.rows=[dict(row=1,label='A',value=9),dict(row=2,label='B',value=11)]

    def kind(self, gold, response):
        return classify(response,self.rows,deliver(gold,self.rows)['result'],gold)

    def test_business_and_syntax_failures(self):
        gold={'op':'filter','cmp':'eq','limit':9}
        for response,kind in [
            ('{','invalid_json'),('{"op":"filter"}','invalid_plan'),
            ('{"op":"filter","cmp":"eq","limit":8}','wrong_value'),
            ('{"op":"filter","cmp":"gt","limit":9}','wrong_value'),
            ('{"op":"lookup","key":"missing"}','invalid_plan'),
            ('{"op":"abstain","mode":"clarify"}','unnecessary_abstention'),
            ('{"op":"filter","cmp":"le","limit":9}','same_value_other_plan'),
            (json.dumps(gold),'exact')]:
            with self.subTest(kind=kind):
                self.assertEqual(self.kind(gold,response),kind)

    def test_negative_modes_and_pair_gate(self):
        gold={'op':'abstain','mode':'return'}
        self.assertEqual(self.kind(gold,'{"op":"sum"}'),'wrong_execution')
        self.assertEqual(self.kind(gold,'{"op":"abstain","mode":"clarify"}'),'wrong_mode')
        self.assertIsNone(choose([{'kind':'same_value_other_plan'},{'kind':'wrong_value'}]))
        self.assertEqual(choose([{'kind':'invalid_json'},{'kind':'exact'},{'kind':'wrong_value'}])[1]['kind'],'wrong_value')

if __name__=='__main__':unittest.main()
