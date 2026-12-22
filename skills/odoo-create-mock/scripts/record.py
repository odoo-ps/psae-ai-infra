#!/usr/bin/env python3
"""Play every step of the live copy in headless Chrome, report problems, and write the copies to share: record.py mocks/<slug>

Both hold recorded screens and styles, none of Odoo's JavaScript. The customer copy is one file (a folder when it is too big);
the developer copy is a folder whose small index.html holds the whole agreement as text.
Screenshots land in <folder>/_work/shots. Chrome is driven over a pipe, so nothing has to be installed.
"""
import base64
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

import build

CHROMES = ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser')


class Chrome:
    def __init__(self):
        binary = next((p for p in map(shutil.which, CHROMES) if p), None)
        if not binary:
            sys.exit('Chrome is not installed here: the copies to share cannot be recorded. The live copy still works.')
        self.profile = tempfile.mkdtemp(prefix='mock-chrome-')
        to_read, self.to = os.pipe()
        self.back, to_write = os.pipe()

        def wire():
            a, b = os.dup(to_read), os.dup(to_write)
            os.dup2(a, 3)
            os.dup2(b, 4)
        self.process = subprocess.Popen(
            [binary, '--headless=new', '--remote-debugging-pipe', '--no-first-run', '--disable-gpu', '--no-sandbox', '--hide-scrollbars',
             '--disable-dev-shm-usage', '--window-size=1440,900', '--user-data-dir=' + self.profile, 'about:blank'],
            preexec_fn=wire, close_fds=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(to_read)
        os.close(to_write)
        os.set_blocking(self.back, False)
        self.buffer, self.count, self.session = b'', 0, None
        target = self.send('Target.createTarget', url='about:blank')['targetId']
        self.session = self.send('Target.attachToTarget', targetId=target, flatten=True)['sessionId']
        self.send('Page.enable')
        self.send('Network.enable')
        self.send('Network.emulateNetworkConditions', offline=True, latency=0, downloadThroughput=0, uploadThroughput=0)
        self.send('Emulation.setDeviceMetricsOverride', width=1440, height=900, deviceScaleFactor=1, mobile=False)

    def send(self, method, wait=60, **params):
        self.count += 1
        message = {'id': self.count, 'method': method, 'params': params, **({'sessionId': self.session} if self.session else {})}
        payload = json.dumps(message).encode() + b'\0'
        while payload:
            payload = payload[os.write(self.to, payload):]
        end = time.time() + wait
        while time.time() < end:
            while b'\0' in self.buffer:
                raw, self.buffer = self.buffer.split(b'\0', 1)
                answer = json.loads(raw)
                if answer.get('id') == self.count:
                    if 'error' in answer:
                        raise RuntimeError('%s: %s' % (method, answer['error']['message']))
                    return answer['result']
            try:
                chunk = os.read(self.back, 1 << 20)
                if not chunk:
                    raise RuntimeError('Chrome stopped')
                self.buffer += chunk
            except BlockingIOError:
                time.sleep(0.01)
        raise RuntimeError('%s took more than %s s' % (method, wait))

    def run(self, code):
        result = self.send('Runtime.evaluate', expression='(async () => { %s })()' % code, awaitPromise=True, returnByValue=True)
        if 'exceptionDetails' in result:
            details = result['exceptionDetails']
            raise RuntimeError(details.get('exception', {}).get('description') or details['text'])
        return result['result'].get('value')

    def open(self, path):
        self.send('Page.navigate', url='file://' + os.path.abspath(path).replace('%', '%25').replace(' ', '%20').replace('#', '%23'))
        for _ in range(300):
            if self.run('return document.readyState === "complete" && !!window.MOCK_SHELL'):
                return
            time.sleep(0.1)
        raise RuntimeError('the page did not load')

    def shot(self, path):
        image = self.send('Page.captureScreenshot', format='jpeg', quality=70)['data']
        with open(path, 'wb') as handle:
            handle.write(base64.b64decode(image))

    def close(self):
        self.process.terminate()
        self.process.wait(10)
        shutil.rmtree(self.profile, ignore_errors=True)


def main(folder):
    mock = json.loads(build.read(folder, 'mock.json'))
    live, customer, developer = build.names(folder)
    shots = os.path.join(folder, '_work', 'shots')
    os.makedirs(shots, exist_ok=True)
    for old in glob.glob(os.path.join(shots, '*.jpg')):
        os.remove(old)
    problems, frames, chrome = [], [], Chrome()
    try:
        chrome.open(live)
        if not chrome.run('''let ok = false; MOCK_CLIENT.ready.then(() => { ok = true; });
                for (let i = 0; i < 150 && !ok; i++) { await new Promise(r => setTimeout(r, 100)); if (i > 20 && MOCK_CLIENT.log.some(l => l.startsWith("ERROR"))) { break; } }
                return ok;'''):
            sys.exit('Odoo did not start in the page:\n- ' + '\n- '.join(chrome.run('return MOCK_CLIENT.log')))
        chrome.shot(os.path.join(shots, '00-first-page.jpg'))
        for index, step in enumerate(mock['steps']):
            chrome.run('await MOCK_SHELL.go(%d); await new Promise(r => setTimeout(r, 250));' % index)
            missing, taken = set(chrome.run('return MOCK_SHELL.missing()')), []
            for sub in range(len(step.get('do', [])) + 1):
                if sub:
                    chrome.run('await MOCK_SHELL.next(); await new Promise(r => setTimeout(r, 250));')
                    missing &= set(chrome.run('return MOCK_SHELL.missing()'))
                taken.append(chrome.run('return MOCK_SHELL.capture()'))
                chrome.shot(os.path.join(shots, '%02d-%d.jpg' % (index + 1, sub)))
            problems += ['step %s: nothing on the screen for the note at %s' % (index + 1, m) for m in sorted(missing)]
            frames.append(taken)
        problems += chrome.run('return MOCK_CLIENT.log')
        css, page, full = build.read(folder, '_work', 'app.css'), build.page_data(mock, False), build.page_data(mock, True)
        found = build.leaks([page, full, frames], json.loads(build.read(folder, '_work', 'private.json')))
        if found:
            sys.exit('STOPPED: real names from this database are on the screens: ' + ', '.join(found[:10]))
        single = customer + '.html'
        shutil.rmtree(customer, ignore_errors=True)
        build.write(single, build.html(mock['title'], css, [
            build.script('window.MOCK_PAGE=%s;window.MOCK_FRAMES=%s;' % (build.as_js(page), build.as_js(frames))),
            build.script(build.read(build.HERE, 'shell.js')), build.script(build.read(build.HERE, 'review.js'))], build.RECORDED_CSP, recorded=True))
        if os.path.getsize(single) > build.TOO_BIG:
            os.remove(single)
            build.write_folder(customer, mock, page, frames, css, False)
            shutil.make_archive(customer, 'zip', os.path.dirname(customer), os.path.basename(customer))
            single = os.path.join(customer, 'index.html')
        first = build.write_folder(developer, mock, full, frames, css, True)
        shutil.make_archive(developer, 'zip', os.path.dirname(developer), os.path.basename(developer))
        for name, path in (('customer', single), ('developer', os.path.join(developer, 'index.html'))):   # play both to their end
            chrome.open(path)
            for index, step in enumerate(mock['steps']):
                for sub in range(len(step.get('do', [])) + 1):
                    chrome.run('await MOCK_SHELL.%s' % ('next()' if sub else 'go(%d)' % index))
            chrome.run('await new Promise(r => setTimeout(r, 200))')
            chrome.shot(os.path.join(shots, '99-%s-last.jpg' % name))
            state = chrome.run('return {...MOCK_SHELL.state(), empty: document.body.innerText.trim().length < 50, styles: document.styleSheets.length}')
            if state['at'] != len(mock['steps']) - 1 or state['sub'] != state['acts'] or state['empty']:
                problems.append('the %s copy stops at step %s' % (name, state['at'] + 1))
            chrome.run('await MOCK_SHELL.go(-1)')
            chrome.shot(os.path.join(shots, '98-%s-first.jpg' % name))
    finally:
        chrome.close()
    print('customer:  %s\ndeveloper: %s (first page %d KB) and %s.zip\n%s screens, screenshots in %s' % (
        single, os.path.join(developer, 'index.html'), first / 1000, developer, sum(map(len, frames)), shots))
    print('PROBLEMS\n- ' + '\n- '.join(problems) if problems else 'OK: no problems')
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
