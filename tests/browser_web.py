"""Opt-in Chromium acceptance checks. Launches its own temporary demo server.

    .venv-web/bin/pip install playwright
    .venv-web/bin/python -m playwright install chromium
    .venv-web/bin/python tests/browser_web.py

No real hardware settings are read or written. Screenshots go to test-results/.
"""
import asyncio
from pathlib import Path
import socket
import sys
import tempfile

from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


async def main():
    with tempfile.TemporaryDirectory() as folder:
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        command = [sys.executable, str(ROOT / 'tools/web_server.py'), '--demo', '--port', str(port),
                   '--demo-state', str(Path(folder) / 'demo.json')]
        server = await asyncio.create_subprocess_exec(*command, stdout=asyncio.subprocess.DEVNULL)
        results = ROOT / 'test-results'
        results.mkdir(exist_ok=True)
        errors = []
        try:
            async with async_playwright() as p:
                # The temporary server and all scripts are local, including Three.js.
                browser = await p.chromium.launch(args=['--enable-unsafe-swiftshader'])
                context = await browser.new_context(viewport={'width': 1440, 'height': 1080})
                first, second = await context.new_page(), await context.new_page()
                for page in (first, second):
                    page.on('pageerror', lambda error: errors.append(str(error)))
                url = f'http://127.0.0.1:{port}'
                for attempt in range(50):
                    try:
                        await first.goto(url)
                        break
                    except Exception:
                        if attempt == 49:
                            raise
                        await asyncio.sleep(.1)
                # Exercise the automatic no-WebGL path in a second window.
                await second.add_init_script("""const original = HTMLCanvasElement.prototype.getContext;
                    HTMLCanvasElement.prototype.getContext = function (kind, ...args) {
                      return kind === 'webgl2' ? null : original.call(this, kind, ...args);
                    };""")
                await second.goto(url)
                await expect(first.locator('#brightness')).to_be_enabled()
                await expect(second.locator('#viewers')).to_have_text('2 views in sync')
                scene = first.locator('#workshop')
                await expect(scene).to_be_visible()
                await expect(first.locator('#camera-mode, #garage-photo, #room-canvas')).to_have_count(0)
                await expect(second.locator('#garage-notice')).to_contain_text('WebGL 2')
                await expect(second.locator('#expand-garage')).to_be_hidden()
                await expect(second.locator('#mini-strip > span')).to_have_count(100)
                before = (await (await first.request.get(url + '/api/state')).json())['settings']
                await first.screenshot(path=results / 'studio-desktop.png', full_page=True)
                await first.locator('#expand-garage').click()
                await first.wait_for_function("() => document.fullscreenElement?.id === 'garage'")
                await first.mouse.move(725, 473)
                await first.mouse.down()
                await first.mouse.move(987, 538, steps=3)
                await first.mouse.up()
                await expect(first.locator('#orbit-hint')).to_be_hidden()
                await expect(first.locator('#exit-camera')).to_be_visible()
                # A slow GPU should skip old poses and draw the latest one when it catches up.
                stalled, resumed = await scene.evaluate("""async el => {
                    const gl = el.getContext('webgl2');
                    const draw = gl.drawElements;
                    const frame = () => new Promise(requestAnimationFrame);
                    let renders = 0;
                    gl.drawElements = function(...args) {
                      if (args[1] > 3000) renders++;
                      return draw.apply(this, args);
                    };
                    gl.clientWaitSync = () => gl.TIMEOUT_EXPIRED;
                    try {
                      for (let i = 0; i < 7; i++) {
                        el.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowLeft' }));
                        await frame();
                      }
                      const stalled = renders;
                      delete gl.clientWaitSync;
                      for (let i = 0; i < 40 && stalled === renders; i++) await frame();
                      return [stalled, renders];
                    } finally {
                      delete gl.clientWaitSync;
                      delete gl.drawElements;
                    }
                }""")
                assert stalled <= 2 and resumed > stalled, (stalled, resumed)
                camera = first.get_by_role('combobox', name='3D camera position')
                await camera.select_option('bench')
                await expect(camera).to_have_value('bench')
                for key, name in [('3', 'bikes'), ('4', 'doorway'), ('1', 'aisle')]:
                    await scene.press(key)
                    await expect(camera).to_have_value(name)
                    await scene.press('Home')
                    await expect(camera).to_have_value(name)
                    assert await scene.evaluate("el => el.getContext('webgl2').getError() === 0")
                await first.locator('#zoom-in').click()
                await first.locator('#zoom-out').click()
                await scene.press('ArrowLeft')
                await scene.press('q')
                await first.screenshot(path=results / 'studio-orbit.png')
                await scene.press('Home')
                await first.locator('#reset-camera').click()
                await first.locator('#exit-camera').click()
                await first.wait_for_function("() => !document.fullscreenElement")
                assert (await (await first.request.get(url + '/api/state')).json())['settings'] == before
                # A preference saved by an older studio must not hide the 3D view.
                await first.evaluate("localStorage.setItem('studio.camera', 'photo')")
                # Preview orientation is local and never changes the controller.
                direction = first.locator('#direction')
                before = (await (await first.request.get(url + '/api/state')).json())['settings']
                await expect(first.locator('#mini-strip')).to_have_attribute('dir', 'rtl')
                await direction.click()
                await expect(first.locator('#mini-strip')).to_have_attribute('dir', 'ltr')
                await first.reload()
                await expect(direction).to_have_text('Window → Bench')
                await expect(scene).to_be_visible()
                await expect(first.locator('#mini-strip > span')).to_have_count(100)
                assert (await (await first.request.get(url + '/api/state')).json())['settings'] == before
                await direction.click()
                await first.locator('[data-brightness="50"]').click()
                await expect(second.locator('#brightness-value')).to_have_text('50')
                await second.locator('#brightness').focus()
                await second.keyboard.press('ArrowRight')
                await expect(first.locator('#brightness-value')).to_have_text('51')
                await first.locator('[data-mode="sound"]').click()
                await expect(second.locator('#sound-controls')).to_be_visible()
                for control in ('flow_motion', 'flow_pulse'):
                    await expect(first.locator(f'#{control}-value')).to_have_text('50%')
                await first.locator('#flow_motion').fill('93')
                await first.locator('#flow_motion').dispatch_event('change')
                await expect(second.locator('#flow_motion-value')).to_have_text('93%')
                await expect(second.locator('#flow_pulse-value')).to_have_text('50%')
                await second.locator('#flow_pulse').press('Home')
                await expect(first.locator('#flow_pulse-value')).to_have_text('0%')
                await expect(second.locator('#brightness-value')).to_have_text('51')
                await first.locator('[data-effect="sections"]').click()
                await expect(second.locator('#flow-control')).to_be_hidden()
                await expect(second.locator('#sections-control')).to_be_visible()
                await first.locator('#sections_hz').fill('42')
                await first.locator('#sections_hz').dispatch_event('change')
                await expect(second.locator('#sections_hz-value')).to_have_text('42 Hz')
                await first.screenshot(path=results / 'studio-sound.png', full_page=True)
                # A display preference stays local, including after a reload.
                surface = first.locator('[data-display="surface"]')
                stereo = first.locator('[data-display="stereo"]')
                before = (await (await first.request.get(url + '/api/state')).json())['settings']
                await expect(surface).to_have_attribute('aria-pressed', 'true')
                await stereo.click()
                await expect(first.locator('#surface-state')).to_have_text('Peak hold')
                await expect(first.locator('#surface')).to_have_attribute('aria-label',
                    'Six segmented frequency meters with amber peak markers, bass to highs.')
                await expect(second.locator('#surface-state')).to_have_text('4 s history')
                await first.screenshot(path=results / 'studio-stereo.png', full_page=True)
                await first.reload()
                await expect(stereo).to_have_attribute('aria-pressed', 'true')
                await expect(first.locator('#surface-state')).to_have_text('Peak hold')
                await first.emulate_media(reduced_motion='reduce')
                await expect(first.locator('#surface-state')).to_have_text('Current levels')
                await first.emulate_media(reduced_motion='no-preference')
                await surface.click()
                await expect(stereo).to_have_attribute('aria-pressed', 'false')
                await expect(first.locator('#surface-state')).to_have_text('4 s history')
                await expect(scene).to_be_visible()
                assert (await (await first.request.get(url + '/api/state')).json())['settings'] == before
                # Meter motion must not rebuild the static workshop between camera moves.
                plots, rebuilds = await first.evaluate("""async () => {
                    const plot = document.getElementById('surface').getContext('2d');
                    const gl = document.getElementById('workshop').getContext('webgl2');
                    const draw = gl.drawElements, clear = plot.clearRect;
                    const frame = () => new Promise(requestAnimationFrame);
                    await frame();
                    let updates = 0, meshes = 0;
                    gl.drawElements = function(...args) {
                      if (args[1] > 3000) meshes++;
                      return draw.apply(this, args);
                    };
                    plot.clearRect = function(...args) {
                      updates++;
                      return clear.apply(this, args);
                    };
                    try {
                      for (let i=0; i<10; i++) await frame();
                      return [updates, meshes];
                    } finally {
                      delete plot.clearRect;
                      delete gl.drawElements;
                    }
                }""")
                assert plots > 1 and rebuilds == 0, (plots, rebuilds)
                # Tall monitors should show the live scene and the entire deck together.
                await first.locator('[data-effect="flow"]').click()
                await expect(first.locator('#flow-control')).to_be_visible()
                await expect(first.locator('#flow_motion-value')).to_have_text('93%')
                await expect(first.locator('#flow_pulse-value')).to_have_text('0%')
                await first.get_by_role('button', name='Restore Balanced Flow').click()
                for page in (first, second):
                    await expect(page.locator('#flow_motion-value')).to_have_text('50%')
                    await expect(page.locator('#flow_pulse-value')).to_have_text('50%')
                    await expect(page.locator('#brightness-value')).to_have_text('51')
                for width, height in [(768, 1366), (900, 1600), (1080, 1800), (1080, 1920)]:
                    await first.set_viewport_size({'width': width, 'height': height})
                    await expect(first.locator('#studio-bands')).to_be_in_viewport(ratio=1)
                    for control in ('flow_motion', 'flow_pulse', 'flow-balanced'):
                        await expect(first.locator('#' + control)).to_be_in_viewport(ratio=1)
                    rect = await scene.bounding_box()
                    assert rect['width'] > width * .93 and rect['height'] >= height * .28
                    assert rect == await first.locator('#garage').bounding_box()
                    assert not await first.evaluate('document.documentElement.scrollWidth > innerWidth')
                    if width == 1080:
                        assert await first.evaluate('document.documentElement.scrollHeight <= innerHeight')
                await first.screenshot(path=results / 'studio-portrait.png', full_page=True)
                await first.locator('#expand-garage').click()
                await first.wait_for_function("() => document.fullscreenElement?.id === 'garage'")
                await expect(scene).to_have_css('height', '1920px')
                await first.locator('#exit-camera').click()
                await first.wait_for_function("() => !document.fullscreenElement")
                await expect(first.locator('#surface-state')).to_have_text('4 s history')
                await first.emulate_media(reduced_motion='reduce')
                await expect(first.locator('#surface-state')).to_have_text('Current levels')
                await first.emulate_media(reduced_motion='no-preference')
                await first.locator('.nav-link[data-view="signal"]').click()
                await expect(first.locator('#render-age')).to_have_text('37.4 ms')
                await expect(first.locator('#playback-ms')).to_have_text('—')
                # Compare two independent windows of engine readings, without a save.
                pin = first.locator('#pin-timing')
                waits = first.locator('#compare-rows tr').first.locator('td')
                recent, baseline = waits.first, waits.last
                await expect(pin).to_be_enabled(timeout=14000)
                await expect(recent).to_have_text('37.4 ms')
                before = (await (await first.request.get(url + '/api/state')).json())['settings']
                await pin.click()
                await expect(baseline).to_have_text('37.4 ms')
                await expect(recent).to_have_text('—')
                await expect(first.locator('#compare-note')).to_contain_text('Pinned at')
                await expect(recent).to_have_text('37.4 ms', timeout=14000)
                await first.screenshot(path=results / 'studio-compare.png', full_page=True)
                await pin.click()
                await expect(baseline).to_have_text('—')
                assert (await (await first.request.get(url + '/api/state')).json())['settings'] == before
                await first.locator('.nav-link[data-view="studio"]').click()
                await first.locator('[data-mode="idle"]').click()
                await expect(first.locator('#studio-palettes button')).to_have_count(8)
                await first.locator('#pattern-list button').first.click()
                await expect(second.locator('#selected-combo')).to_be_visible()
                await first.set_viewport_size({'width': 1440, 'height': 1080})
                await first.locator('.nav-link[data-view="signal"]').click()
                await expect(first.locator('#view-signal')).to_be_visible()
                await expect(first.locator('#rms-value')).not_to_have_text('—')
                await first.screenshot(path=results / 'studio-signal.png', full_page=True)

                await first.locator('.nav-link[data-view="library"]').click()
                await first.locator('#library-palettes [data-palette="workshop"]').click()
                await expect(first.locator('#white-controls')).to_be_visible()
                await first.locator('#white').fill('18')
                await first.locator('#white').dispatch_event('change')
                await expect(second.locator('#white-value')).to_have_text('18')
                await first.locator('.nav-link[data-view="library"]').click()
                await first.locator('#library-palettes [data-palette="custom"]').click()
                await expect(first.locator('#custom-controls')).to_be_visible()
                await first.locator('#custom-hex').fill('#bc34ef')
                await first.locator('#custom-form button').click()
                await expect(second.locator('#custom-hex')).to_have_value('#bc34ef')

                await first.locator('.nav-link[data-view="library"]').click()
                await first.screenshot(path=results / 'studio-library.png', full_page=True)
                await first.locator('#new-combo').click()
                await first.locator('#combo-name').fill('Midnight <glow>')
                await first.locator('[data-run-blocks]').first.fill('3')
                await first.locator('[data-run-hex]').nth(1).fill('#000000')
                await first.locator('#add-color').click()
                await expect(first.locator('#color-runs .color-run')).to_have_count(3)
                await first.locator('[aria-label="Move color 3 up"]').click()
                await first.locator('[aria-label="Remove color 2"]').click()
                await expect(first.locator('#color-runs .color-run')).to_have_count(2)
                await expect(first.locator('#draft-strip > span')).to_have_count(100)
                await first.screenshot(path=results / 'studio-combo.png', full_page=True)
                await first.locator('#save-combo').click()
                await expect(first.locator('#combo-dialog')).not_to_be_visible()
                await expect(second.locator('#room-name')).to_have_text('Midnight <glow>')
                await expect(first.locator('#combo-grid h3').last).to_have_text('Midnight <glow>')

                # Cancel leaves both persisted settings and output untouched.
                await first.locator('[data-edit-combo="3"]').click()
                await first.locator('#combo-name').fill('Discard me')
                await first.keyboard.press('Escape')
                await expect(first.locator('#combo-dialog')).not_to_be_visible()
                await expect(second.locator('#room-name')).to_have_text('Midnight <glow>')

                # A stale editor must not silently overwrite a different window.
                await first.locator('[data-edit-combo="3"]').click()
                await second.locator('.nav-link[data-view="library"]').click()
                await second.locator('[data-edit-combo="3"]').click()
                await second.locator('#combo-name').fill('Updated elsewhere')
                await second.locator('#save-combo').click()
                await expect(second.locator('#combo-dialog')).not_to_be_visible()
                await first.locator('#combo-name').fill('Stale draft')
                await first.locator('#save-combo').click()
                await expect(first.locator('#combo-error')).to_contain_text('library changed')
                await first.keyboard.press('Escape')

                # Exact screenshot colors become a reusable marching preset.
                await first.locator('[data-apply-preset="neon-ants"]').click()
                await expect(second.locator('#room-name')).to_have_text('Neon ants')
                await expect(first.locator('#sequence_speed-value')).to_have_text('3 groups/s')
                saved = await (await first.request.get(url + '/api/state')).json()
                library_size = len(saved['settings']['combos'])
                assert saved['settings']['combos'][-1]['colors'] == [
                    {'color': '#540d6e', 'leds': 1}, {'color': '#3bceac', 'leds': 1},
                    {'color': '#ee4266', 'leds': 1}]
                await first.locator('#sequence_speed').fill('1.25')
                await first.locator('#sequence_speed').dispatch_event('change')
                await expect(second.locator('#sequence_speed-value')).to_have_text('1.25 groups/s')
                first_color = await first.locator('#mini-strip > span').first.get_attribute('style')
                await first.wait_for_function("previous => document.querySelector('#mini-strip > span').getAttribute('style') !== previous", arg=first_color)
                await first.locator('[data-sequence-speed="0"]').click()
                await expect(second.locator('#sequence_speed-value')).to_have_text('Still')

                # Editor motion stays a draft; cancellation leaves the strip paused.
                await first.locator('#edit-selected').click()
                await first.locator('#combo-speed').fill('4.5')
                await expect(first.locator('#combo-speed-value')).to_have_text('4.5 groups/s')
                draft_color = await first.locator('#draft-strip > span').first.get_attribute('title')
                await first.wait_for_function("previous => document.querySelector('#draft-strip > span').title !== previous", arg=draft_color)
                saved = await (await first.request.get(url + '/api/state')).json()
                assert saved['settings']['sequence_speed'] == 0
                await first.set_viewport_size({'width':390,'height':844})
                assert not await first.locator('#combo-dialog').evaluate('el => el.scrollWidth > el.clientWidth')
                await first.screenshot(path=results / 'studio-marching-editor.png')
                await first.keyboard.press('Escape')
                await expect(second.locator('#sequence_speed-value')).to_have_text('Still')
                await first.locator('#edit-selected').click()
                await first.locator('#combo-speed').fill('2.5')
                await first.locator('#save-combo').click()
                await expect(first.locator('#combo-dialog')).not_to_be_visible()
                await expect(second.locator('#sequence_speed-value')).to_have_text('2.5 groups/s')
                await first.locator('.nav-link[data-view="library"]').click()
                await first.locator('[data-apply-preset="neon-ants"]').click()
                await expect(second.locator('#sequence_speed-value')).to_have_text('3 groups/s')
                saved = await (await first.request.get(url + '/api/state')).json()
                assert len(saved['settings']['combos']) == library_size

                for width in (390, 768, 1024):
                    await first.set_viewport_size({'width': width, 'height': 844})
                    for view in ('studio', 'library', 'signal'):
                        await first.locator(f'.nav-link[data-view="{view}"]').click()
                        assert not await first.evaluate('document.documentElement.scrollWidth > innerWidth'), (width, view)
                        if width == 390:
                            await first.screenshot(path=results / f'studio-mobile-{view}.png', full_page=True)
                await first.set_viewport_size({'width': 1440, 'height': 1080})
                await first.locator('.nav-link[data-view="studio"]').click()
                await first.locator('[data-brightness="0"]').click()
                await expect(second.locator('#brightness-value')).to_have_text('0')
                await expect(scene).to_be_visible()
                # A lost context leaves strip control, inspection and blackout usable.
                await scene.evaluate("""el => {
                    window.testContext = el.getContext('webgl2').getExtension('WEBGL_lose_context');
                    window.testContext.loseContext();
                }""")
                await expect(first.locator('#garage-notice')).to_contain_text('3D paused')
                await expect(scene).to_be_hidden()
                await expect(first.locator('#expand-garage')).to_be_hidden()
                await first.locator('#inspect-strip').click()
                await expect(first.locator('#full-strip > span.off')).to_have_count(100)
                await first.keyboard.press('Escape')
                await first.evaluate('window.testContext.restoreContext()')
                await expect(scene).to_be_visible(timeout=10000)
                await expect(first.locator('#garage-notice')).to_be_hidden()
                await scene.press('2')
                await expect(camera).to_have_value('bench')
                await first.screenshot(path=results / 'studio-restored.png')
                assert await scene.evaluate("el => el.getContext('webgl2').getError() === 0")

                # Closing every tab leaves persisted state and the service alive.
                await first.close()
                await second.close()
                reopened = await context.new_page()
                reopened.on('pageerror', lambda error: errors.append(str(error)))
                await reopened.goto(url)
                await expect(reopened.locator('#brightness-value')).to_have_text('0')
                await expect(reopened.locator('#room-name')).to_have_text('Neon ants')
                await expect(reopened.locator('#sequence_speed-value')).to_have_text('3 groups/s')
                server.terminate()
                await asyncio.wait_for(server.wait(), 12)
                await expect(reopened.locator('#brightness')).to_be_disabled(timeout=10000)
                await expect(reopened.locator('#connection-banner')).to_contain_text('Connecting to your studio')
                server = await asyncio.create_subprocess_exec(*command, stdout=asyncio.subprocess.DEVNULL)
                await expect(reopened.locator('#brightness')).to_be_enabled(timeout=10000)
                await expect(reopened.locator('#brightness-value')).to_have_text('0')
                assert not errors, errors
                await browser.close()
            print('PASS: two timing windows, four camera positions, GPU backpressure, spectrum styles, cached scene, 3D orbit, zoom, reset, fullscreen, 3D only, WebGL loss and recovery, Flow motion, pulse and reset, two-view sync, sliders, effects, colors, patterns, marching preset/speed/pause/drafts, cancel/conflicts, responsive layouts, blackout, persistence, disconnect/reconnect; no browser errors.')
        finally:
            if server.returncode is None:
                server.terminate()
                await asyncio.wait_for(server.wait(), 12)


if __name__ == '__main__':
    asyncio.run(main())
