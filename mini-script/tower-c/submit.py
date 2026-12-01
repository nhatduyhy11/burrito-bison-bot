"""TowerGame branch C (bbb-6k5.2): does the server validate the floor count?

THROWAWAY PROFILE ONLY (approved: .tmp/p535). Never run on pdd/pmain or a real account.

Per score N: click btn_start (client sends {id:1}, server returns the salt `value`), hold
N * --sec-per-floor seconds without tapping, set TowerGame successCount = N in client memory,
then tap with a real mouse click when the hanging block is far enough from the tower top to
miss. The game's own addFailedCount -> encodeScore() then sends {id:2, score:[...]} as usual;
no packet is built or sent by this script. Activity data is snapshotted before/after.

You open the event and enter the TowerGame screen (btn_start visible); the script does the rest.

uv run python mini-script/tower-c/submit.py --profile .tmp/p535 --scores 50 100 150
"""
import argparse
import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
VN_TZ = timezone(timedelta(hours=7))
CODE = 1311332

# Helpers in page. Read-only except setScore (one client variable).
HELPERS_JS = r"""
(() => {
  if (window.__tc) return;
  const R = n => __require(n);
  const C = () => R('TowerGameConst').TowerGameConst;
  const T = () => R('TowerGameModule').TowerGame.Ins;
  const find = (pred) => {
    const out = [];
    const walk = n => { if (!n.activeInHierarchy) return; if (pred(n)) out.push(n); n.children.forEach(walk); };
    walk(cc.director.getScene());
    return out;
  };
  // Node centre -> CSS px in the page.
  const screen = (node) => {
    const w = node.convertToWorldSpaceAR(cc.v2(0, 0));
    const rect = document.querySelector('canvas').getBoundingClientRect();
    const vp = cc.view.getViewportRect(), dpr = cc.view.getDevicePixelRatio();
    return { x: rect.left + (w.x * cc.view.getScaleX() + vp.x) / dpr,
             y: rect.top + rect.height - (w.y * cc.view.getScaleY() + vp.y) / dpr };
  };
  window.__tc = {
    startBtn: () => { const b = find(n => n.name === 'btn_start'); return b.length ? screen(b[0]) : null; },
    evn: () => window._xcc && window._xcc.node && window._xcc.node.activeInHierarchy ? screen(window._xcc.node) : null,
    act: () => { try { return JSON.parse(JSON.stringify(R('ActivityModule').ActivityModule.Ins.getData(%CODE%))); } catch (e) { return String(e); } },
    state: () => {
      const t = T(), c = C();
      const blk = t.getInstance('block_' + t.getVariable(c.blockCount));
      const bc = blk && blk.getComponent(R('BlockComp').BlockComp);
      return { started: !!t.getVariable(c.gameStartNow), success: t.getVariable(c.successCount),
               failed: t.getVariable(c.failedCount), hook: t.getHookStatus(), normal: c.hookNormal,
               w: t.getVariable(c.blockWidth), bx: blk ? blk.x : null, lx: t.lineNode ? t.lineNode.x : null,
               swing: !!bc && bc.blockStatus === c.SWING };
    },
    setScore: (n) => { T().setVariable(C().successCount, n); return T().getVariable(C().successCount); },
    closeBtn: () => {
      const V = R('ActivitySimpleResultView').ActivitySimpleResultView;
      const v = find(n => (n._components || []).some(c => c instanceof V));
      if (!v.length) return null;
      const comp = v[0]._components.find(c => c instanceof V);
      const node = comp._close && (comp._close.node || comp._close);
      return node && node.activeInHierarchy ? screen(node) : null;
    },
  };
})();
""".replace('%CODE%', str(CODE))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', required=True, type=Path)
    parser.add_argument('--scores', type=int, nargs='+', required=True)
    parser.add_argument('--sec-per-floor', type=float, default=2.5,
                        help='hold before the miss = N * this (real play ~2.3 s/floor)')
    parser.add_argument('--url', default='https://hauntedroomvnh5.joynetgame.com/')
    args = parser.parse_args()
    if args.profile.name in ('pdd', 'pmain'):
        parser.error('branch C runs only on a throwaway profile')

    stamp = datetime.now(VN_TZ).strftime('%Y%m%d-%H%M%S')
    out = ROOT / '.tmp/minigame' / f'{args.profile.name}-tc-{stamp}'
    out.mkdir(parents=True)
    hook = (ROOT / 'mini-script/capture/battle-hook.js').read_text()
    t0 = time.time()
    replies = []  # DoCommonOperationR payloads, in order

    def log(*parts):
        print(f'[{time.time() - t0:7.1f}]', *parts, flush=True)

    def private_open(path, flags):
        return os.open(path, flags, 0o600)

    with open(out / 'events.jsonl', 'x', buffering=1, encoding='utf-8', opener=private_open) as output, \
            sync_playwright() as pw:
        def write(kind, data):
            output.write(json.dumps({'kind': kind, 't': int(time.time() * 1000), 'data': data}, ensure_ascii=False) + '\n')

        def record(source, payload):
            if not source['frame'].url.startswith(args.url):
                return
            event = json.loads(payload)
            event.setdefault('t', int(time.time() * 1000))
            output.write(json.dumps(event, ensure_ascii=False) + '\n')
            msg = event['data'].get('msg') or ''
            if event['kind'] == 'sock' and 'CommonOperation' in msg:
                obj = event['data'].get('obj')
                log('SOCK', msg[:40].strip(), json.dumps(obj, ensure_ascii=False)[:300])
                if 'DoCommonOperationR' in msg:
                    replies.append(obj)

        context = pw.chromium.launch_persistent_context(
            str(args.profile.resolve()), channel='chrome', headless=False,
            no_viewport=True, ignore_default_args=['--enable-automation'],
        )
        context.expose_binding('__recordBattle', record)
        context.add_init_script('setInterval(() => { try { ' + hook + ' } catch {} }, 150)')
        context.add_init_script('setInterval(() => { try { ' + HELPERS_JS + ' } catch {} }, 500)')
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(args.url, wait_until='domcontentloaded')
        page.bring_to_front()
        log('READY', out, '- open the event and enter the TowerGame screen')

        def ev(expr):
            # Game engine (cc/__require) may still be loading: treat errors as "not yet".
            return page.evaluate(f'(() => {{ try {{ return window.__tc && ({expr}); }} catch (e) {{ return null; }} }})()')

        def wait(pred, what, timeout=None):
            end = time.time() + timeout if timeout else None
            while True:
                value = pred()
                if value:
                    return value
                if end and time.time() > end:
                    raise TimeoutError(what)
                page.wait_for_timeout(100)

        def tap_when(cond, what, timeout=20):
            """Real mouse tap on the game area once the swinging block satisfies cond(state, dx)."""
            deadline = time.time() + timeout
            best = 0
            while True:
                st = ev('__tc.state()') or {}
                if st.get('bx') is not None and st.get('lx') is not None and st.get('w'):
                    dx = abs(st['bx'] - st['lx'])
                    best = max(best, dx / st['w'])
                    if st['swing'] and st['hook'] == st['normal'] and cond(st, dx):
                        break
                if time.time() > deadline:
                    raise RuntimeError(f'{what}: condition never met (max dx {best:.2f}w); not tapping')
                page.wait_for_timeout(16)
            evn = ev('__tc.evn()')
            page.mouse.click(evn['x'], evn['y'])
            log(f'{what} tap: bx={st["bx"]:.0f} lx={st["lx"]:.0f} dx={dx / st["w"]:.2f}w at', evn)

        for n in args.scores:
            log(f'--- score {n}: waiting for btn_start')
            pos = wait(lambda: ev('__tc.startBtn()'), 'btn_start')
            page.wait_for_timeout(1500)
            pos = ev('__tc.startBtn()') or pos
            before = ev('__tc.act()')
            write('tc', {'step': 'before', 'n': n, 'act': before})
            log('before', json.dumps(before, ensure_ascii=False)[:300])
            nrep = len(replies)
            page.mouse.click(pos['x'], pos['y'])
            log('clicked btn_start at', pos)
            wait(lambda: len(replies) > nrep, '{id:1} reply', timeout=15)
            wait(lambda: (ev('__tc.state()') or {}).get('started'), 'game started', timeout=10)
            # The swing (~0.43w) cannot miss the empty base at x=0, so land block 1 at a swing
            # extreme first; block 2 then misses from the opposite extreme (dx ~0.85w).
            # Stay clear of the 0.5w land edge: a 0.46w landing once ended the game right after.
            tap_when(lambda st, dx: 0.33 * st['w'] < abs(st['bx']) < 0.42 * st['w'], 'first block extreme')
            wait(lambda: (ev('__tc.state()') or {}).get('success') == 1, 'first block landed', timeout=10)
            log('first block landed at line x =', ev('__tc.state()')['lx'])
            hold = n * args.sec_per_floor
            log(f'holding {hold:.0f}s without tapping')
            # Hold, but abort if this game ends early (stray click etc.): never set the score on
            # a different game than the one this loop started.
            nrep = len(replies)
            end = time.time() + hold
            while time.time() < end:
                st = ev('__tc.state()') or {}
                if len(replies) > nrep or not st.get('started') or st.get('failed'):
                    raise RuntimeError(f'game ended during hold ({st}); score not set')
                page.wait_for_timeout(500)

            st = ev('__tc.state()')
            log('state before set', st)
            got = ev(f'__tc.setScore({n})')
            log('successCount set to', got)
            # Tap once the block is clearly outside the land window (> 0.5w; aim > 0.7w).
            nrep = len(replies)
            tap_when(lambda st, dx: dx > 0.7 * st['w'], 'miss')
            wait(lambda: len(replies) > nrep, '{id:2} reply', timeout=20)
            page.wait_for_timeout(1000)
            after = ev('__tc.act()')
            write('tc', {'step': 'after', 'n': n, 'act': after, 'reply': replies[-1]})
            log('after', json.dumps(after, ensure_ascii=False)[:300])

            try:
                close = wait(lambda: ev('__tc.closeBtn()'), 'result popup', timeout=8)
                page.wait_for_timeout(1500)
                page.mouse.click(close['x'], close['y'])
                log('closed result popup')
            except TimeoutError:
                # Popup close button not located; the next loop waits for btn_start, so the
                # user closing the popup by hand is enough.
                log('result popup not located - close it by hand to continue')

        log('DONE ->', out)
        page.wait_for_timeout(5000)
        context.close()


if __name__ == '__main__':
    main()
