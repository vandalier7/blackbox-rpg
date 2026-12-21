import unittest

import story
import quests
import tui


class QuestRewardTests(unittest.TestCase):
    def test_completion_without_reward(self):
        q = quests.Quest("q", "Test", tui.Conversation([]))
        self.assertEqual(q.completion_message(), "Quest done: Test")

    def test_completion_with_money_and_items(self):
        step = quests.Step("Finish", lambda g: True, reward_copper=10300,
                           reward_items={"Wood": 2})
        q = quests.Quest("q", "Test", tui.Conversation([]), steps=[step])
        self.assertEqual(q.completion_message(), "Quest done: Test\n+1 gold 3 silver\n+2 Wood")
        self.assertEqual(q.completion_message(skipped=True), q.completion_message())

    def test_main_quest_payments(self):
        log = quests.QuestLog(story.QUESTS)
        self.assertIn("+3 silver", log["honest_living"].completion_message())
        self.assertIn("+50 copper", log["looming"].completion_message())
        self.assertIn("+60 copper", log["strangers"].completion_message())
        self.assertNotIn("+", log["silver_debt"].completion_message())
