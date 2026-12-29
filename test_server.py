import unittest
from server import connect, change, state
from retrieval import suggest

class SupportTests(unittest.TestCase):
    def setUp(self):
        self.db = connect(':memory:')
        self.addCleanup(self.db.close)

    def act(self, action, version=0, **fields):
        change(self.db, dict(action=action, id=1, version=version, **fields))

    def first(self):
        return state(self.db)['tickets'][-1]

    def test_grounding(self):
        ticket = self.first()
        self.assertIn(ticket['sources'][0]['body'],ticket['draft'])
        self.assertIn('duplicate',ticket['sources'][0]['hits'])

    def test_conflicting_sources(self):
        article = dict(title='duplicate charge', body='check payments')
        self.assertFalse(suggest(self.first(),[article,article])['draft'])

    def test_abstain(self):
        self.assertFalse(state(self.db)['tickets'][2]['draft'])

    def test_stale_update(self):
        self.act('Assign',owner='Sales')
        with self.assertRaises(ValueError):
            self.act('Resolve',note='Approved')
        self.assertEqual(len(self.first()['events']),1)

    def test_resolution(self):
        self.act('Resolve',note='Approved')
        with self.assertRaises(ValueError):
            self.act('Note',1,note='closed')
        self.act('Reopen',1)
        self.assertEqual(self.first()['status'],'Open')

    def test_escalation(self):
        self.act('Escalate',note='Check statement')
        self.assertEqual(self.first()['owner'],'Specialist')

    def test_empty_reply(self):
        with self.assertRaises(ValueError):
            self.act('Resolve',note=' ')
        self.assertEqual(self.first()['version'],0)
