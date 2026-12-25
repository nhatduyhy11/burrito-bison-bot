"""Lobby reward flows against a scripted lobby that reacts to clicks."""
from contextlib import ExitStack
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from hauntedroom import game_ui
from hauntedroom.core.runtime import FlowControl
from hauntedroom.flows import lobby_rewards
from hauntedroom.game_ui import NodeRef, NodeState, UISnapshot

MAIL = (1, 1)
AFK = (2, 2)
CLAIM_ALL = (3, 3)
MAIL_CLOSE = (4, 4)
AFK_CLAIM = (5, 5)
AD_CLOSE = (6, 6)
BOTTOM = (9, 9)


class FakeLobby:
    """Clicks change the state exactly like the real screens do."""

    def __init__(self, *, unread=True, popups=(), afk_unlocked=True):
        self.unread = unread
        self.popups = list(popups)
        self.afk_unlocked = afk_unlocked
        self.lobby = True
        self.activity = None
        self.claim_works = True
        self.reward_taps_needed = 2
        self.ignored_afk_clicks = 1
        self.ignored_mail_clicks = 0
        self.clicks = []

    async def wait_for_timeout(self, _ms):
        return None

    def positions(self):
        top = self.popups[-1] if self.popups else None
        nodes = {}
        if self.lobby:
            nodes[lobby_rewards.LOBBY_MAIL_BUTTON] = NodeState(True, True, False, *MAIL)
            nodes[lobby_rewards.LOBBY_AFK_BUTTON] = NodeState(
                True, self.afk_unlocked, False, *AFK
            )
        if "MailMainPanel" in self.popups:
            nodes[lobby_rewards.MAIL_CLAIM_ALL] = NodeState(
                True, True, not self.unread, *CLAIM_ALL
            )
            nodes[lobby_rewards.MAIL_CLOSE] = NodeState(True, True, False, *MAIL_CLOSE)
        if "HangupOfflineRewardView" in self.popups:
            nodes[lobby_rewards.AFK_CLAIM] = NodeState(True, True, False, *AFK_CLAIM)
        if top == "AdView":
            nodes[NodeRef("AdView", "btn_close")] = NodeState(True, True, False, *AD_CLOSE)
        return nodes

    async def read(self, _page, views=(), nodes=()):
        opened = set(self.popups) | ({"HangUpView"} if self.lobby else set())
        wanted = opened & ({*views} | {ref.view for ref in nodes})
        available = self.positions()
        return UISnapshot(
            ready=True,
            popups=tuple(self.popups),
            activity=self.activity,
            bottom=BOTTOM,
            open_views=frozenset(wanted),
            settled_views=frozenset(wanted),
            nodes={ref: available.get(ref, NodeState()) for ref in nodes},
        )

    async def click(self, _page, position):
        self.clicks.append(position)
        top = self.popups[-1] if self.popups else None
        if top is None and position == MAIL:
            if self.ignored_mail_clicks:
                self.ignored_mail_clicks -= 1
            else:
                self.popups.append("MailMainPanel")
        elif top is None and position == AFK:
            self.popups.append("HangupOfflineRewardView")
        elif top == "MailMainPanel" and position == CLAIM_ALL:
            if self.claim_works:
                self.unread = False
                self.popups.append("CommonRewardView")
        elif top == "MailMainPanel" and position == MAIL_CLOSE:
            self.popups.pop()
        elif top == "HangupOfflineRewardView" and position == AFK_CLAIM:
            if self.ignored_afk_clicks:
                self.ignored_afk_clicks -= 1
            else:
                self.popups[-1] = "CommonRewardView"
        elif top == "CommonRewardView" and position == BOTTOM:
            self.reward_taps_needed -= 1
            if self.reward_taps_needed <= 0:
                self.popups.pop()
                self.reward_taps_needed = 2
        elif top == "AdView" and position == AD_CLOSE:
            self.popups.pop()
        else:
            raise AssertionError(f"Unexpected click {position} on {top}")


class LobbyRewardsTest(IsolatedAsyncioTestCase):
    async def run_flow(self, lobby, flow, stop_event=None):
        clock = iter(range(10**6))
        with ExitStack() as stack:
            for module in (game_ui, lobby_rewards):
                stack.enter_context(patch.object(module, "read_ui", lobby.read))
                stack.enter_context(patch.object(module, "bot_click", lobby.click))
            # Every poll costs one fake second, so timeouts end at once.
            stack.enter_context(
                patch.object(game_ui, "flow_time", lambda _event: next(clock))
            )
            self.screenshot = stack.enter_context(
                patch.object(lobby_rewards, "save_timeout_screenshot", AsyncMock())
            )
            return await flow(lobby, stop_event)

    async def test_claims_mail_then_afk_and_returns_to_a_clear_lobby(self):
        lobby = FakeLobby()
        self.assertTrue(
            await self.run_flow(lobby, lobby_rewards.run_lobby_rewards_flow)
        )
        self.assertEqual(lobby.popups, [])
        self.assertFalse(lobby.unread)
        self.assertEqual(
            lobby.clicks,
            [MAIL, CLAIM_ALL, BOTTOM, BOTTOM, MAIL_CLOSE, AFK, AFK_CLAIM, AFK_CLAIM, BOTTOM, BOTTOM],
        )

    async def test_empty_mailbox_is_closed_without_claiming(self):
        lobby = FakeLobby(unread=False)
        self.assertTrue(await self.run_flow(lobby, lobby_rewards.run_claim_mail_flow))
        self.assertEqual(lobby.clicks, [MAIL, MAIL_CLOSE])

    async def test_retries_a_tap_the_game_dropped(self):
        lobby = FakeLobby(unread=False)
        lobby.ignored_mail_clicks = 2
        self.assertTrue(await self.run_flow(lobby, lobby_rewards.run_claim_mail_flow))
        self.assertEqual(lobby.clicks, [MAIL, MAIL, MAIL, MAIL_CLOSE])

    async def test_closes_popups_that_cover_the_lobby(self):
        lobby = FakeLobby(popups=["AdView", "AdView"], unread=False)
        self.assertTrue(await self.run_flow(lobby, lobby_rewards.run_claim_mail_flow))
        self.assertEqual(lobby.clicks[:2], [AD_CLOSE, AD_CLOSE])

    async def test_unknown_popup_fails_without_clicking(self):
        lobby = FakeLobby(popups=["StrangeView"])
        with self.assertRaisesRegex(TimeoutError, "StrangeView"):
            await self.run_flow(lobby, lobby_rewards.run_claim_mail_flow)
        self.assertEqual(lobby.clicks, [])
        self.screenshot.assert_awaited_once()

    async def test_never_touches_a_running_battle(self):
        lobby = FakeLobby()
        lobby.activity = "BattleView"
        with self.assertRaisesRegex(TimeoutError, "lobby is not open"):
            await self.run_flow(lobby, lobby_rewards.run_lobby_rewards_flow)
        self.assertEqual(lobby.clicks, [])

    async def test_lobby_is_ready_only_for_an_existing_idle_player(self):
        for popups, activity, ready in (
            ([], None, True),
            (["AdView"], None, True),
            (["CreatePlayerView"], None, False),
            ([], "BattleView", False),
        ):
            lobby = FakeLobby(popups=popups)
            lobby.activity = activity
            with self.subTest(popups=popups, activity=activity):
                self.assertEqual(
                    await self.run_flow(lobby, lambda page, _: lobby_rewards.is_lobby_ready(page)),
                    ready,
                )

    async def test_unclaimed_mail_is_an_error(self):
        lobby = FakeLobby()
        lobby.claim_works = False
        with self.assertRaisesRegex(TimeoutError, "still unread"):
            await self.run_flow(lobby, lobby_rewards.run_claim_mail_flow)

    async def test_locked_afk_reward_is_skipped(self):
        lobby = FakeLobby(afk_unlocked=False)
        self.assertTrue(await self.run_flow(lobby, lobby_rewards.run_claim_afk_flow))
        self.assertEqual(lobby.clicks, [])

    async def test_stop_ends_the_flow_quietly(self):
        lobby = FakeLobby()
        control = FlowControl()
        control.set()
        self.assertFalse(
            await self.run_flow(lobby, lobby_rewards.run_lobby_rewards_flow, control)
        )
        self.assertEqual(lobby.clicks, [])
