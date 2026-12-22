#!/usr/bin/env python3
"""Play every step of the live copy in headless Chrome, report problems, and write the copies to share: record.py mocks/<slug> [--all]

Each finished step is kept in <folder>/_work/recorded.json. A step that did not change is not played again, and a run that was stopped goes on where
it was. `--all` plays every step again.
Both hold recorded screens and only the styles those screens use, none of Odoo's JavaScript. The customer copy is one file (a folder when it is too big);
the developer copy is a folder whose small index.html holds the whole agreement as text.
Screenshots land in <folder>/_work/shots. Chrome is driven over a pipe, so nothing has to be installed.
"""
import base64
import datetime
import fcntl
import glob
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

import build

CHROMES = ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser')


# Odoo.sh allows few threads: Chrome then runs out of them ("pthread_create: Resource temporarily unavailable") and its page never answers.
# LEAN starts the fewest, PLAIN is what a second try uses. The pictures are the same.
PLAIN = ['--disable-software-rasterizer', '--disable-3d-apis', '--disable-background-networking', '--disable-component-update', '--disable-extensions', '--disable-sync']
LEAN = PLAIN + ['--no-zygote', '--in-process-gpu', '--disable-site-isolation-trials', '--renderer-process-limit=1']


class Stuck(RuntimeError):
    """Chrome gives no answer or is gone: worth another try with a new one, unlike an error in the page."""


class Chrome:
    patience = 180   # seconds for one answer

    def __init__(self, flags=LEAN):
        """In its own sandbox where the machine allows that; Odoo.sh never does. A start that fails or gets stuck is tried again. On a busy
        server Chrome gets so little of the CPU that a good start can take a minute, so each try waits longer; together they fit in one Bash timeout."""
        self.flags = flags
        no_box = ['--no-sandbox']
        tries = [(no_box + self.flags, 60), (no_box + (PLAIN if self.flags is LEAN else LEAN), 90), (no_box + LEAN, 150)]
        if not os.path.isdir('/home/odoo/src/user'):
            tries.insert(0, (PLAIN, 30))   # LEAN has no sandbox
        for number, (extra, patience) in enumerate(tries, 1):
            begin = time.time()
            try:
                return self.start(extra, patience)
            except (RuntimeError, OSError) as error:
                said = self.said()
                self.close()
                print('Chrome did not start (%s) after %.0f s: %s. %s' % (
                    'in its sandbox' if '--no-sandbox' not in extra else 'try %s of %s' % (number, len(tries)), time.time() - begin, build.one_line(error), said), flush=True)
                time.sleep(2 * number)
        sys.exit('CHROME DOES NOT START on this machine now. The finished steps are kept: wait a few minutes and run this again. Do not look for the cause '
                 'yourself. If it fails again, give the consultant the live copy and the lines above.')

    def said(self):
        """The end of what Chrome itself wrote, and how it ended."""
        try:
            with open(os.path.join(self.profile, 'said.txt'), errors='replace') as handle:
                lines = [line for line in handle.read().splitlines() if line.strip()]
        except OSError:
            lines = []
        code = self.process.poll()
        return '%s. Chrome wrote: %s' % ('still running' if code is None else 'ended with code %s' % code, build.one_line(' / '.join(lines[-4:])) or 'nothing')

    def start(self, extra, patience):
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
        self.buffer, self.count, self.session = b'', 0, None
        says = open(os.path.join(self.profile, 'said.txt'), 'w')
        self.process = subprocess.Popen(
            [binary, '--headless=new', '--remote-debugging-pipe', '--no-first-run', '--disable-gpu', '--hide-scrollbars', '--host-resolver-rules=MAP * ~NOTFOUND',
             '--disable-dev-shm-usage', '--window-size=1440,900', '--user-data-dir=' + self.profile, *extra, 'about:blank'],
            preexec_fn=wire, start_new_session=True, close_fds=False, stdout=subprocess.DEVNULL, stderr=says)
        says.close()
        os.close(to_read)
        os.close(to_write)
        os.set_blocking(self.back, False)
        target = self.send('Target.createTarget', wait=patience, url='about:blank')['targetId']
        self.session = self.send('Target.attachToTarget', wait=patience, targetId=target, flatten=True)['sessionId']
        self.send('Page.enable', wait=patience)
        self.send('Runtime.evaluate', wait=patience, expression='1')   # the page itself answers, not only the browser
        self.send('Network.enable')
        self.send('Network.emulateNetworkConditions', offline=True, latency=0, downloadThroughput=0, uploadThroughput=0)
        self.send('Emulation.setDeviceMetricsOverride', width=1440, height=900, deviceScaleFactor=1, mobile=False)

    def send(self, method, wait=None, **params):
        self.count += 1
        message = {'id': self.count, 'method': method, 'params': params, **({'sessionId': self.session} if self.session else {})}
        payload = json.dumps(message).encode() + b'\0'
        while payload:
            payload = payload[os.write(self.to, payload):]
        wait = wait or self.patience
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
                    raise Stuck('Chrome stopped')
                self.buffer += chunk
            except BlockingIOError:
                if self.process.poll() is not None:   # a helper process can keep the pipe open after Chrome itself is gone
                    raise Stuck('Chrome stopped')
                time.sleep(0.01)
        raise Stuck('%s took more than %s s' % (method, wait))

    def run(self, code):
        result = self.send('Runtime.evaluate', expression='(async () => { %s })()' % code, awaitPromise=True, returnByValue=True)
        if 'exceptionDetails' in result:
            details = result['exceptionDetails']
            raise RuntimeError(details.get('exception', {}).get('description') or details['text'])
        return result['result'].get('value')

    def open(self, path):
        self.send('Page.navigate', url='file://' + os.path.abspath(path).replace('%', '%25').replace(' ', '%20').replace('#', '%23'))
        end = time.time() + self.patience
        while time.time() < end:
            if self.run('return document.readyState === "complete" && !!window.MOCK_SHELL'):
                return
            time.sleep(0.1)
        raise Stuck('the page did not load in %s s' % self.patience)

    def used(self):
        """CPU seconds of Chrome and its helpers so far: little means that the server gave it none, or that it waits for something."""
        total = 0
        for path in glob.glob('/proc/[0-9]*/stat'):
            try:
                with open(path) as handle:
                    fields = handle.read().rsplit(')', 1)[1].split()
            except (OSError, IndexError):
                continue
            total += int(fields[11]) + int(fields[12]) if fields[2] == str(self.process.pid) else 0
        return total / os.sysconf('SC_CLK_TCK')

    def shot(self, path):
        image = self.send('Page.captureScreenshot', format='jpeg', quality=70)['data']
        with open(path, 'wb') as handle:
            handle.write(base64.b64decode(image))

    def close(self):
        for stop in (signal.SIGTERM, signal.SIGKILL):   # with its helpers, which have the same group
            try:
                os.killpg(self.process.pid, stop)
                self.process.wait(10)
                break
            except ProcessLookupError:
                break
            except subprocess.TimeoutExpired:
                continue
        try:
            os.killpg(self.process.pid, signal.SIGKILL)   # a helper that was stuck outlives Chrome itself
        except ProcessLookupError:
            pass
        for pipe in (self.to, self.back):
            os.close(pipe)
        for _ in range(20):   # its helper processes write for a moment longer
            shutil.rmtree(self.profile, ignore_errors=True)
            if not os.path.exists(self.profile):
                break
            time.sleep(0.1)


def sheets(shots, names):
    """The new screenshots four to an image, so that they are read in a few looks. Without Pillow: the screenshots themselves."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return names
    made = []
    for at in range(0, len(names), 4):
        some = names[at:at + 4]
        sheet = Image.new('RGB', (2000, 1300 if len(some) > 2 else 650), '#333')
        for place, name in enumerate(some):
            x, y = place % 2 * 1000, place // 2 * 650
            with Image.open(os.path.join(shots, name)) as shot:
                sheet.paste(shot.resize((996, 622), Image.LANCZOS), (x + 2, y + 26))
            ImageDraw.Draw(sheet).text((x + 8, y + 7), name, fill='white')
        made.append('sheet-%d.jpg' % (at // 4 + 1))
        sheet.save(os.path.join(shots, made[-1]), quality=85)
    return made


PIECES = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|url\([^)"\']*\)|/\*.*?\*/|[{};]', re.S)


def rules(css):
    """The top-level rules of a stylesheet: (what comes before the braces, what is inside or None)."""
    depth = start = inside = 0
    for piece in PIECES.finditer(css):
        mark = piece.group()
        if mark == '{':
            if not depth:
                before, inside = css[start:piece.start()].strip(), piece.end()
            depth += 1
        elif mark == '}' and depth:
            depth -= 1
            if not depth:
                yield before, css[inside:piece.start()]
                start = piece.end()
        elif mark == ';' and not depth:
            yield css[start:piece.end()].strip(), None
            start = piece.end()


def selectors(before):
    return [s.strip() for s in re.split(r',(?![^(\[]*[)\]])', before) if s.strip()]


def every_selector(css):
    for before, inside in rules(css):
        if inside is not None and before.startswith(('@media', '@supports', '@layer', '@container')):
            yield from every_selector(inside)
        elif inside is not None and not before.startswith('@'):
            yield from selectors(before)


def only_used(css, unused):
    out = []
    for before, inside in rules(css):
        if inside is None:
            out.append(before)
        elif before.startswith(('@media', '@supports', '@layer', '@container')):
            inner = only_used(inside, unused)
            out += ['%s{%s}' % (before, inner)] if inner else []
        elif before.startswith('@'):
            out.append('%s{%s}' % (before, inside))
        else:
            keep = [s for s in selectors(before) if s not in unused]
            out += ['%s{%s}' % (','.join(keep), inside)] if keep else []
    return '\n'.join(out)


# States such as :hover are left out of the test, and what Chrome cannot test is kept
UNUSED = '''const docs = FRAMES.flat().map((f) => { const d = new DOMParser().parseFromString(f.html, "text/html"); d.documentElement.className = f.root + " mock-pink"; d.body.className = f.body; return d; });
    return SELECTORS.filter((s) => { let t = s, old; do { old = t; t = t.replace(/::?[\\w-]+(\\([^()]*\\))?/g, "\\u0001"); } while (t !== old);
        t = t.replace(/(^|[\\s>+~,])\\u0001+/g, "$1*").replace(/\\u0001/g, ""); try { return !docs.some((d) => d.querySelector(t)); } catch { return false; } });'''


def styles_used(chrome, css, frames):
    css = PIECES.sub(lambda m: '' if m.group().startswith('/*') else m.group(), css)
    unused = chrome.run(UNUSED.replace('FRAMES', build.as_js(frames), 1).replace('SELECTORS', build.as_js(sorted(set(every_selector(css)))), 1))
    return only_used(css, set(unused))


# What the first page says, not what the screens show: a change here plays no step again
NOT_ON_SCREENS = {'title', 'summary', 'solution', 'type', 'kind', 'approved', 'revision', 'revisions', 'criteria', 'not_applicable', 'out_of_scope', 'decisions',
                  'technical', 'links', 'steps', 'design_review'}
# Let animations end instead of guessing how long they take; one that never ends, such as a spinner, is not waited for
SETTLE = '''await new Promise(r => setTimeout(r, 50));
    await Promise.race([new Promise(r => setTimeout(r, 2000)), Promise.allSettled(document.getAnimations().filter(a => a.effect?.getComputedTiming().endTime !== Infinity).map(a => a.finished))]);
    await new Promise(r => setTimeout(r, 50));'''


def fingerprint(*parts):
    return hashlib.sha256('\0'.join(p if isinstance(p, str) else json.dumps(p, sort_keys=True) for p in parts).encode()).hexdigest()


def surroundings(mock, data, work):
    """Everything besides the step itself that its screens depend on. Odoo gives the proposed actions, views and menus a new number in every export: left out."""
    data = {**data, 'views': {k: {n: v for n, v in view.items() if n != 'id'} for k, view in data['views'].items()},
            'actions': {k: {**{n: v for n, v in a.items() if n not in ('id', 'app_id')}, 'views': [v[1] for v in a['views']]} for k, a in data['actions'].items()},
            'menus': [{n: v for n, v in m.items() if n in ('name', 'xmlid')} for m in data['menus'].values()]}
    scripts = [build.read(build.HERE, n) for n in ('expression.js', 'client.js', 'client_service.js', 'shell.js', 'shell.css', 'build.py', 'record.py')]
    return fingerprint({k: v for k, v in mock.items() if k not in NOT_ON_SCREENS}, data, build.read(work, 'app.js'), build.read(work, 'app.css'),
                       datetime.date.today().isoformat(), *scripts)   # the date: Odoo colours what is late


def play(chrome, live, steps, todo, shots, keep, problems):
    """Play the steps in `todo` in the live copy and hand each to `keep`. Adds to `problems`."""
    chrome.open(live)
    end = time.time() + chrome.patience
    while not chrome.run('return Promise.race([MOCK_CLIENT.ready.then(() => true), new Promise(r => setTimeout(r, 1000, false))])'):
        log = chrome.run('return MOCK_CLIENT.log')
        if any(line.startswith('ERROR') for line in log):
            sys.exit('Odoo did not start in the page:\n- ' + '\n- '.join(map(build.one_line, log)))
        if time.time() > end:
            raise Stuck('Odoo did not start in the page in %s s' % chrome.patience)
    at_start = chrome.run('return MOCK_CLIENT.log.splice(0)')
    problems += at_start
    for count, index in enumerate(todo, 1):
        start, step = time.time(), steps[index]
        chrome.run('await MOCK_SHELL.go(%d); %s' % (index, SETTLE))
        missing, taken = set(chrome.run('return MOCK_SHELL.missing()')), []
        for sub in range(len(step.get('do', [])) + 1):
            if sub:
                chrome.run('await MOCK_SHELL.next(); ' + SETTLE)
                missing &= set(chrome.run('return MOCK_SHELL.missing()'))
            taken.append(chrome.run('return MOCK_SHELL.capture()'))
            chrome.shot(os.path.join(shots, '%02d-%d.jpg' % (index + 1, sub)))
        found = ['step %s: nothing on the screen for the note at %s' % (index + 1, m) for m in sorted(missing)] + chrome.run('return MOCK_CLIENT.log.splice(0)')
        problems += found
        keep(index, taken, not found and not at_start)
        print('step %s recorded in %.0f s (%s of %s)' % (index + 1, time.time() - start, count, len(todo)), flush=True)


def main(folder, everything=False):
    work = os.path.join(folder, '_work')
    lock = open(os.path.join(work, 'record.lock'), 'w')   # held until this run ends, however it ends
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit('ALREADY RECORDING this mock: wait for that run, a second one only makes both slower')
    for old in build.outputs(folder)[1:]:   # the older copies to share: never left behind when this run stops
        shutil.rmtree(old) if os.path.isdir(old) else os.remove(old)
    mock = json.loads(build.read(folder, 'mock.json'))
    live, customer, developer = build.names(folder)
    shots, memory = os.path.join(work, 'shots'), os.path.join(work, 'recorded.json')
    os.makedirs(shots, exist_ok=True)
    private, data = json.loads(build.read(work, 'private.json')), json.loads(build.read(work, 'data.json'))
    steps, around = mock['steps'], surroundings(mock, data, work)
    keys = [fingerprint(around, str(i), step) for i, step in enumerate(steps)]
    pictures = [['%02d-%d.jpg' % (i + 1, sub) for sub in range(len(step.get('do', [])) + 1)] for i, step in enumerate(steps)]
    try:
        kept = {} if everything else json.loads(build.read(memory))
    except (OSError, ValueError):
        kept = {}
    known = kept.get('steps', {})
    frames = [known.get(key) if all(os.path.exists(os.path.join(shots, p)) for p in names) else None for key, names in zip(keys, pictures)]
    todo = [i for i, taken in enumerate(frames) if not taken]
    for old in glob.glob(os.path.join(shots, '*.jpg')):
        if os.path.basename(old) not in {p for i, names in enumerate(pictures) if i not in todo for p in names}:
            os.remove(old)
    kept = {'steps': {k: f for k, f in zip(keys, frames) if f}, 'css': kept.get('css'),
            'unseen': [p for p in kept.get('unseen', []) if os.path.exists(os.path.join(shots, p))]}

    def save():
        build.write(memory + '.new', json.dumps(kept))
        os.replace(memory + '.new', memory)   # never half a file when this run is stopped

    def keep(index, taken, clean):
        frames[index] = taken
        kept['unseen'] = sorted({*kept['unseen'], *pictures[index]})
        if clean:   # a step with a problem is played again next time
            kept['steps'][keys[index]] = taken
        save()

    save()
    print('%s of %s steps to play%s' % (len(todo), len(steps), ', the others did not change' if len(todo) < len(steps) else ''), flush=True)
    problems = []

    def work_with(chrome):
        left = [i for i in todo if not frames[i]]
        if left:
            play(chrome, live, steps, left, shots, keep, problems)
        page, full = build.page_data(mock, False), build.page_data(mock, True)
        same = fingerprint(around, frames)
        if (kept['css'] or [None])[0] != same:
            kept['css'] = [same, styles_used(chrome, build.read(work, 'app.css'), frames)]
            save()
        css = kept['css'][1]
        found = build.leaks([page, full, frames, css], private) + build.leaks(build.visible(frames), private, written=True)
        if found:
            sys.exit('STOPPED: real names from this database are on the screens: ' + ', '.join(sorted(set(found))[:10]))
        single = customer + '.html'
        build.write(single, build.html(mock['title'], css, [
            build.script('window.MOCK_PAGE=%s;window.MOCK_FRAMES=%s;' % (build.as_js(page), build.as_js(frames))),
            build.script(build.read(build.HERE, 'shell.js')), build.script(build.read(build.HERE, 'review.js')),
            build.script(build.read(build.HERE, 'sticky.js'))], build.RECORDED_CSP, recorded=True))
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
        return single, first

    for patience, flags in ((90, LEAN), (240, PLAIN)):   # both fit in one Bash timeout
        chrome, begin = Chrome(flags), time.time()
        chrome.patience = patience
        try:
            single, first = work_with(chrome)
            break
        except Stuck as error:
            print('Chrome got stuck: %s. It used %.1f s of CPU in %.0f s. %s' % (build.one_line(error), chrome.used(), time.time() - begin, chrome.said()), flush=True)
        finally:
            chrome.close()
    else:
        sys.exit('CHROME GETS STUCK on this machine now. The finished steps are kept: wait a few minutes and run this again. Do not look for the cause '
                 'yourself. If it fails again, give the consultant the live copy and the lines above.')
    problems = list(dict.fromkeys(problems))
    if kept['unseen']:   # also those of a run that was stopped
        print('LOOK AT the new screens: %s' % ' '.join(sheets(shots, kept['unseen'])))
        kept['unseen'] = []
        save()
    print('customer:  %s\ndeveloper: %s (first page %d KB) and %s.zip\n%s screens, screenshots in %s' % (
        single, os.path.join(developer, 'index.html'), first / 1000, developer, sum(map(len, frames)), shots))
    on_screen = {n for taken in frames for f in taken for n in re.findall(r'\b(?:data-)?name="(\w+)"', f['html'])}
    text = build.plain(build.visible(frames))
    custom = [build.one_line('%s (%s)' % (label, name.split(':')[0])) for name, label in sorted(data.get('custom', {}).items())
              if name in on_screen or name.startswith('menu:') and label in text]
    if custom:
        print('CUSTOM PARTS of this database are on the screens, ask if the customer may see them: %s' % ', '.join(custom))
    print('PROBLEMS\n- ' + '\n- '.join(map(build.one_line, problems)) if problems else 'OK: no problems')
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != '--all']
    if len(args) != 1:
        sys.exit(__doc__)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit('STOPPED: run it again, it goes on where it was'))   # closes Chrome and removes its profile
    main(args[0], '--all' in sys.argv)
