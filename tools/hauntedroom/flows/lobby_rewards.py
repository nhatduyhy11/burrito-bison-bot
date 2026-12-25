"""Claim free lobby rewards: the mailbox and the AFK chest.

Only free claims live here. The AFK popup also has a quick-sweep button which
spends stamina; it is never clicked.
"""
from __future__ import annotations

from hauntedroom.core.mouse import bot_click
from hauntedroom.core.runtime import (
    flow_checkpoint,
    save_timeout_screenshot,
    wait_for_flow_timeout,
)
from hauntedroom.game_ui import (
    NodeRef,
    UISnapshot,
    click_node,
    read_ui,
    wait_for_ui,
)

LOBBY_VIEW = "HangUpView"
MAIL_VIEW = "MailMainPanel"
AFK_VIEW = "HangupOfflineRewardView"
REWARD_VIEW = "CommonRewardView"

LOBBY_MAIL_BUTTON = NodeRef(LOBBY_VIEW, "btn_tr4")
LOBBY_AFK_BUTTON = NodeRef(LOBBY_VIEW, "hangup_reward_comp>btn_hangup")
MAIL_CLAIM_ALL = NodeRef(MAIL_VIEW, "btn_getAll")
MAIL_CLOSE = NodeRef(MAIL_VIEW, "back_btn")
AFK_CLAIM = NodeRef(AFK_VIEW, "blueButton")

# Every game panel closes itself through one of these node names.
CLOSE_NODE_NAMES = ("btn_close", "back_btn")

LOBBY_TIMEOUT_MS = 20_000
VIEW_TIMEOUT_MS = 10_000
# The AFK popup plays an entrance animation and ignores taps until it ends.
AFK_ANIMATION_TIMEOUT_MS = 15_000
AFK_CLAIM_ATTEMPTS = 5
AFK_CLAIM_RETRY_MS = 2_500
MAIL_LIST_SETTLE_MS = 1_000
CLICK_SETTLE_MS = 800
MAX_POPUPS = 10
REWARD_APPEAR_MS = 3_000
MAX_REWARD_TAPS = 8


class FlowStopped(Exception):
    """The user stopped the flow; unwind without reporting an error."""


def _log(message: str) -> None:
    print(f"[lobby] {message}", flush=True)


async def _pause(page, ms: int, stop_event) -> None:
    if not await wait_for_flow_timeout(page, ms, stop_event):
        raise FlowStopped


async def _fail(page, label: str, message: str) -> None:
    await save_timeout_screenshot(page, label)
    raise TimeoutError(message)


async def _require(page, snapshot: UISnapshot | None, stop_event, message: str) -> UISnapshot:
    if snapshot is not None:
        return snapshot
    if not await flow_checkpoint(stop_event):
        raise FlowStopped
    await _fail(page, "lobby-rewards", message)
    raise AssertionError("unreachable")


async def is_lobby_ready(page) -> bool:
    """Whether the lobby is loaded and no battle or story runs on top of it."""
    snapshot = await read_ui(page, (LOBBY_VIEW,))
    return LOBBY_VIEW in snapshot.open_views and snapshot.activity is None


async def open_lobby(page, stop_event) -> UISnapshot:
    """Wait for the lobby and close whatever popups cover it."""
    nodes = (LOBBY_MAIL_BUTTON, LOBBY_AFK_BUTTON)
    for _ in range(MAX_POPUPS):
        snapshot = await _require(
            page,
            await wait_for_ui(
                page,
                lambda ui: LOBBY_VIEW in ui.open_views and ui.activity is None,
                views=(LOBBY_VIEW,),
                nodes=nodes,
                timeout_ms=LOBBY_TIMEOUT_MS,
                stop_event=stop_event,
            ),
            stop_event,
            "The lobby is not open. Log in and return to the lobby first.",
        )
        if not snapshot.popups:
            return snapshot
        popup = snapshot.popups[-1]
        if popup == REWARD_VIEW:
            await dismiss_reward(page, stop_event, appear_ms=0)
            continue
        refs = tuple(NodeRef(popup, name) for name in CLOSE_NODE_NAMES)
        closers = await read_ui(page, (popup,), refs)
        close = next(
            (closers.node(ref) for ref in refs if closers.node(ref).clickable), None
        )
        if close is None and popup in closers.open_views:
            await _fail(
                page,
                "lobby-popup",
                f"Popup {popup!r} covers the lobby and has no close button.",
            )
        if close is not None:
            _log(f"Closing popup {popup}.")
            await click_node(page, close)
        await _pause(page, CLICK_SETTLE_MS, stop_event)
    await _fail(page, "lobby-popup", "Popups keep covering the lobby.")
    raise AssertionError("unreachable")


async def dismiss_reward(page, stop_event, *, appear_ms: int = REWARD_APPEAR_MS) -> bool:
    """Close the reward list if it shows up. The first tap only ends its animation."""
    shown = await wait_for_ui(
        page,
        lambda ui: REWARD_VIEW in ui.open_views,
        views=(REWARD_VIEW,),
        timeout_ms=appear_ms,
        stop_event=stop_event,
    )
    if shown is None:
        if not await flow_checkpoint(stop_event):
            raise FlowStopped
        return False
    for _ in range(MAX_REWARD_TAPS):
        snapshot = await read_ui(page, (REWARD_VIEW,))
        if snapshot.ready and REWARD_VIEW not in snapshot.open_views:
            return True
        if snapshot.popups and snapshot.popups[-1] != REWARD_VIEW:
            # E.g. a new-hero showcase on top; let open_lobby deal with it.
            return True
        if snapshot.ready:
            await bot_click(page, snapshot.bottom)
        await _pause(page, CLICK_SETTLE_MS, stop_event)
    await _fail(page, "lobby-reward", "The reward list did not close.")
    return False


async def _claim_mail(page, stop_event) -> None:
    lobby = await open_lobby(page, stop_event)
    button = lobby.node(LOBBY_MAIL_BUTTON)
    if not button.clickable:
        _log("Mailbox is not available on this account yet.")
        return
    await click_node(page, button)
    await _require(
        page,
        await wait_for_ui(
            page,
            lambda ui: MAIL_VIEW in ui.settled_views,
            views=(MAIL_VIEW,),
            timeout_ms=VIEW_TIMEOUT_MS,
            stop_event=stop_event,
        ),
        stop_event,
        "The mailbox did not open.",
    )
    await _pause(page, MAIL_LIST_SETTLE_MS, stop_event)

    claim = (await read_ui(page, (MAIL_VIEW,), (MAIL_CLAIM_ALL,))).node(MAIL_CLAIM_ALL)
    if claim.clickable:
        await click_node(page, claim)
        await dismiss_reward(page, stop_event)
        # The game greys the button out once no unread mail is left.
        await _require(
            page,
            await wait_for_ui(
                page,
                lambda ui: ui.node(MAIL_CLAIM_ALL).grey,
                nodes=(MAIL_CLAIM_ALL,),
                timeout_ms=VIEW_TIMEOUT_MS,
                stop_event=stop_event,
            ),
            stop_event,
            "Mail is still unread after claiming; the bag may be full.",
        )
        _log("Mail claimed.")
    elif claim.grey:
        _log("No new mail.")
    else:
        await _fail(page, "lobby-mail", "The claim button is missing from the mailbox.")

    close = (await read_ui(page, (MAIL_VIEW,), (MAIL_CLOSE,))).node(MAIL_CLOSE)
    if close.clickable:
        await click_node(page, close)
        await _pause(page, CLICK_SETTLE_MS, stop_event)


async def _claim_afk(page, stop_event) -> None:
    lobby = await open_lobby(page, stop_event)
    button = lobby.node(LOBBY_AFK_BUTTON)
    if not button.clickable:
        _log("AFK reward is not unlocked on this account yet.")
        return
    await click_node(page, button)
    await _require(
        page,
        await wait_for_ui(
            page,
            lambda ui: ui.node(AFK_CLAIM).clickable,
            nodes=(AFK_CLAIM,),
            timeout_ms=AFK_ANIMATION_TIMEOUT_MS,
            stop_event=stop_event,
        ),
        stop_event,
        "The AFK reward popup did not open.",
    )
    for _ in range(AFK_CLAIM_ATTEMPTS):
        snapshot = await read_ui(page, (AFK_VIEW,), (AFK_CLAIM,))
        if snapshot.node(AFK_CLAIM).clickable:
            await click_node(page, snapshot.node(AFK_CLAIM))
        closed = await wait_for_ui(
            page,
            lambda ui: AFK_VIEW not in ui.open_views,
            views=(AFK_VIEW,),
            timeout_ms=AFK_CLAIM_RETRY_MS,
            stop_event=stop_event,
        )
        if closed is not None:
            await dismiss_reward(page, stop_event)
            _log("AFK reward claimed.")
            return
        if not await flow_checkpoint(stop_event):
            raise FlowStopped
    await _fail(page, "lobby-afk", "The AFK popup ignored the claim button.")


async def _run(page, stop_event, *steps) -> bool:
    try:
        for step in steps:
            await step(page, stop_event)
    except FlowStopped:
        _log("Stopped.")
        return False
    return True


async def run_claim_mail_flow(page, stop_event=None) -> bool:
    return await _run(page, stop_event, _claim_mail)


async def run_claim_afk_flow(page, stop_event=None) -> bool:
    return await _run(page, stop_event, _claim_afk)


async def run_lobby_rewards_flow(page, stop_event=None) -> bool:
    return await _run(page, stop_event, _claim_mail, _claim_afk)
