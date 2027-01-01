"""iPhone and iPad over Bluetooth, the way a watch does it: notifications (Apple's ANCS) and music (AMS). iOS keeps this link by itself, no app has to stay open.
Nothing of it is written to disk. Loaded by phone.py."""
import collections, struct, sys
from gi.repository import Gio, GLib
from __main__ import cfg, save_cfg

BZ, PR, OM = 'org.bluez', 'org.freedesktop.DBus.Properties', 'org.freedesktop.DBus.ObjectManager'; DEV, CH, ADA = BZ + '.Device1', BZ + '.GattCharacteristic1', BZ + '.Adapter1'
ANCS = '7905f431-b5ce-4e99-a40f-4b1e122d00d0'
NEWS, ASK, DATA = '9fbf120d-6301-42d9-8c58-25e699a21dbd', '69d1d8f3-45e1-49a8-9821-9bbdfdaad9d9', '22eac6e9-24d6-4bb5-be44-b36ace7c7bfb'     # notification source, control point, data source
PLAY, SONG = '9b3c81d8-57b1-4a8a-b8df-0e56f7ca51c2', '2f7cabce-808d-411f-9a0c-bb92ba96c102'     # remote command, entity update
CMD = dict(Play=0, Pause=1, PlayPause=2, Next=3, Previous=4, VolumeUp=5, VolumeDown=6)
WANT = ((0, 0), (1, 120), (2, 120), (3, 600), (6, 0), (7, 0))     # app, title, subtitle, message, names of the two buttons
ADS = f'''<interface name="{BZ}.LEAdvertisement1"><method name="Release"/><property name="Type" type="s" access="read"/><property name="SolicitUUIDs" type="as" access="read"/>%s</interface>'''
XML = '<node>' + ADS % '' + ADS % '<property name="LocalName" type="s" access="read"/><property name="Discoverable" type="b" access="read"/>' + f'''
<interface name="{BZ}.Agent1"><method name="Release"/><method name="Cancel"/><method name="RequestPinCode"><arg type="o" direction="in"/><arg type="s" direction="out"/></method><method name="DisplayPinCode"><arg type="o" direction="in"/><arg type="s" direction="in"/></method><method name="RequestPasskey"><arg type="o" direction="in"/><arg type="u" direction="out"/></method>
<method name="DisplayPasskey"><arg type="o" direction="in"/><arg type="u" direction="in"/><arg type="q" direction="in"/></method><method name="RequestConfirmation"><arg type="o" direction="in"/><arg type="u" direction="in"/></method><method name="RequestAuthorization"><arg type="o" direction="in"/></method><method name="AuthorizeService"><arg type="o" direction="in"/><arg type="s" direction="in"/></method></interface></node>'''
AD, AGENT = ('/org/glassbar/known', '/org/glassbar/open'), '/org/glassbar/agent'     # the second one carries the PC's name, only while linking
def attrs(b):
    """(id, length, text) one after the other. None when the end has not come yet."""
    out = {}
    while b:
        if len(b) < 3: return None
        i, n = b[0], struct.unpack_from('<H', b, 1)[0]
        if len(b) < 3 + n: return None
        out[i] = b[3:3 + n].decode('utf-8', 'replace'); b = b[3 + n:]
    return out

class IPhone:
    def __init__(self):
        self.bus = None; self.subs = []; self.objs = {}; self.path = None; self.name = ''; self.on = self.ready = False; self.pc = None; self.notes = collections.OrderedDict(); self.apps = {}; self.song = {}; self.can = set(); self.hear = []
        self.linking = False; self.code = None; self.asker = None; self.word = ''; self.jobs = collections.deque(); self.job = None; self.buf = b''; self.clock = 0; self.pops = {}; self.ad = self.adding = False; self.adtry = 0; self.tries = 0; self.was = None; self.end = 0; self.scan = 0
        if cfg.get('iphone'): GLib.timeout_add_seconds(3, lambda: self.start() and False)
    def told(self): [f() for f in self.hear]
    # ---- Bluetooth
    def call(self, path, iface, meth, args=None, done=None, bad=None, wait=8000):
        def got(b, r):
            try: v = b.call_finish(r).unpack()
            except GLib.Error as e: return bad(e) if bad else print('iphone:', meth, e.message, file=sys.stderr)
            if done: done(*v)
        self.bus.call(BZ, path, iface, meth, args, None, Gio.DBusCallFlags.NO_AUTO_START, wait, None, got)
    def set(self, path, iface, k, v, done=None): self.call(path, PR, 'Set', GLib.Variant('(ssv)', (iface, k, v)), done)
    def sets(self, a, kv, then):
        """Adapter settings one after the other: BlueZ can lose an answer when they come together."""
        if not kv: return then()
        go = lambda *_: self.bus and self.sets(a, kv[1:], then); self.call(a, PR, 'Set', GLib.Variant('(ssv)', (ADA, kv[0][0], GLib.Variant('b', kv[0][1]))), go, lambda e: (print('iphone:', kv[0][0], e.message, file=sys.stderr), go()))
    def start(self):
        if self.bus: return
        try: self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        except GLib.Error as e: self.word = 'This PC has no Bluetooth'; print('iphone:', e.message, file=sys.stderr); return
        n = Gio.DBusNodeInfo.new_for_xml(XML).interfaces; self.regs = [*(self.bus.register_object(AD[i], n[i], lambda *a: a[-1].return_value(None), self.ad_prop, None) for i in (0, 1)), self.bus.register_object(AGENT, n[2], self.agent, None, None)]
        sub = lambda i, m, f, a0=None: self.subs.append(self.bus.signal_subscribe(BZ, i, m, None, a0, 0, f))
        sub(PR, 'PropertiesChanged', self.changed, DEV); sub(PR, 'PropertiesChanged', self.changed, CH); sub(PR, 'PropertiesChanged', self.changed, BZ + '.Battery1'); sub(OM, 'InterfacesAdded', self.added); sub(OM, 'InterfacesRemoved', self.removed)
        self.subs.append(self.bus.signal_subscribe('org.freedesktop.DBus', 'org.freedesktop.DBus', 'NameOwnerChanged', '/org/freedesktop/DBus', BZ, 0, lambda *a: self.restart(a[5].unpack()[2]))); self.read()
    def restart(self, owner):
        self.lost(); self.objs = {}; self.path = None; self.ad = self.adding = False; self.told()
        if owner: GLib.timeout_add_seconds(3, lambda: self.bus and self.read() and False)
    def stop(self):
        """Turned off by hand."""
        if not self.bus: return
        self.link_end(); self.ada() and self.quiet(self.ada())
        [self.bus.signal_unsubscribe(s) for s in self.subs]; [self.bus.unregister_object(r) for r in self.regs]; self.subs = []; self.lost(); self.objs = {}; self.path = None; self.bus = None; self.adding = False
    def forget(self):
        """Take the link away on this side."""
        p, a = self.path, self.ada(); b = self.bus; cfg['iphone'] = None; save_cfg(); self.stop(); self.word = 'Also press Forget in the iPhone’s Bluetooth settings'
        if b and p and a: b.call(BZ, a, ADA, 'RemoveDevice', GLib.Variant('(o)', (p,)), None, 0, 5000, None, None)
        self.told()
    def ada(self): return next((p for p, o in self.objs.items() if ADA in o), None)
    def read(self):
        def got(o): self.objs = o; self.advertise(); self.look()
        self.call('/', OM, 'GetManagedObjects', None, got, wait=5000); return False
    def added(self, *a):
        p, o = a[5].unpack(); self.objs.setdefault(p, {}).update(o)
        if DEV in o or CH in o: self.soon()
    def removed(self, *a):
        p, l = a[5].unpack(); o = self.objs.get(p, {}); [o.pop(i, None) for i in l]
        if not o: self.objs.pop(p, None)
        if p == self.path: self.lost(); self.path = None; self.told()
    def soon(self):
        if not self.scan: self.scan = GLib.timeout_add(400, lambda: (setattr(self, 'scan', 0), self.look()) and False)
    def changed(self, c, s, p, i, m, v):
        i, new, _ = v.unpack()
        if i == CH:
            if 'Value' in new and self.path and p.startswith(self.path + '/'): self.heard(self.objs.get(p, {}).get(CH, {}).get('UUID', '').lower(), bytes(new['Value']))
            return
        if p in self.objs: self.objs[p].setdefault(i, {}).update(new)
        if i.endswith('Battery1') and p == self.path: self.pc = new.get('Percentage', self.pc); return self.told()
        if {'Connected', 'Paired', 'ServicesResolved', 'UUIDs', 'Alias'} & set(new): self.soon()
        if new.get('Connected') is False and p == self.path: self.lost(); self.advertise(True); self.told()
    def chars(self, p): return {o[CH]['UUID'].lower(): q for q, o in self.objs.items() if CH in o and q.startswith(p + '/')}
    def look(self):
        """Is there an iPhone among the known devices, and is it here?"""
        if not self.bus: return False
        best = None
        for p, o in self.objs.items():
            d = o.get(DEV)
            if not d or not d.get('Paired'): continue
            apple = ANCS in (u.lower() for u in d.get('UUIDs', ())) or NEWS in self.chars(p) or d.get('Address') == cfg.get('iphone')
            if apple and (not best or d.get('Connected')): best = p
        if best and (cfg.get('iphone') or self.linking and self.objs[best][DEV].get('Connected')):     # an old pairing alone is no link
            d = self.objs[best][DEV]; self.path = best; self.name = d.get('Alias') or 'iPhone'; self.on = bool(d.get('Connected')); self.pc = self.objs[best].get(BZ + '.Battery1', {}).get('Percentage', self.pc if self.on else None)
            if cfg.get('iphone') != d.get('Address'): cfg['iphone'] = d.get('Address'); save_cfg()
            if self.linking and self.on: self.link_end(); self.word = ''
            if self.on and not self.ready and d.get('ServicesResolved'): self.attach()
        self.told(); return False
    def lost(self): self.on = self.ready = False; self.jobs.clear(); self.job = None; self.buf = b''; self.song = {}; self.can = set(); self.notes.clear(); self.pc = None; self.tries = 0; [self.unpop(u) for u in list(self.pops)]
    def attach(self):
        c = self.chars(self.path)
        if not {NEWS, ASK, DATA} <= set(c):
            self.word = 'On the iPhone: Settings, Bluetooth, the (i) next to this PC, then turn on Share System Notifications'; return
        self.ready = True; self.word = ''; here = self.path
        def bad(e):
            self.ready = False; self.tries += 1
            if self.tries < 20 and self.path == here and self.on: GLib.timeout_add_seconds(3, lambda: self.look() and False)
            else: print('iphone:', e.message, file=sys.stderr)
        note = lambda u, done=None, bad=bad: self.call(c[u], CH, 'StartNotify', None, done, bad, 30000)
        note(DATA, lambda: note(NEWS, music))
        def music():
            self.tries = 0; self.told()
            if SONG in c: note(SONG, lambda: [self.write(SONG, bytes(b)) for b in ((0, 1), (2, 0, 1, 2, 3))], print)
            if PLAY in c: note(PLAY, None, print)
    def write(self, u, b, bad=None, left=30):
        """Bluetooth takes one write at a time for each part. While it is busy, ours waits its turn."""
        q = self.chars(self.path or '-').get(u)
        def no(e):
            if 'InProgress' in e.message and left and self.ready: GLib.timeout_add(120, lambda: self.write(u, b, bad, left - 1) and False)
            elif bad: bad(e)
            else: print('iphone:', e.message, file=sys.stderr)
        if q: self.call(q, CH, 'WriteValue', GLib.Variant('(aya{sv})', (b, {'type': GLib.Variant('s', 'request')})), None, no)
    # ---- what the phone says
    def heard(self, u, b):
        if u == NEWS and len(b) >= 8:
            ev, fl, cat, _, uid = struct.unpack('<BBBBI', b[:8])
            if ev == 2:
                self.notes.pop(uid, None); self.unpop(uid); self.jobs = collections.deque(j for j in self.jobs if j[1] != uid); return self.told()
            n = self.notes.setdefault(uid, dict(id=uid, app='', title='', text='')); n.update(silent=bool(fl & 1), old=bool(fl & 4), yes=bool(fl & 8), no=bool(fl & 16), call=cat == 1); self.notes.move_to_end(uid)
            while len(self.notes) > 60: self.notes.popitem(False)
            self.jobs = collections.deque(j for j in self.jobs if j[1] != uid)
            (self.jobs.appendleft if n['call'] else self.jobs.append)(('note', uid)); self.next()
        elif u == DATA: self.buf += b; self.parse()
        elif u == PLAY: self.can = set(b); self.told()
        elif u == SONG and len(b) >= 3:
            k = {(0, 1): 'state', (2, 0): 'by', (2, 1): 'album', (2, 2): 'title', (2, 3): 'long'}.get((b[0], b[1]))
            if k: self.song[k] = b[3:].decode('utf-8', 'replace') if k != 'state' else b[3:].decode('utf-8', 'replace').split(',')[0] == '1'; self.told()
    def next(self):
        """The phone answers one question at a time."""
        if self.job or not self.jobs or not self.ready: return
        self.job = k, x = self.jobs.popleft(); self.buf = b''
        if k == 'note':
            n = self.notes.get(x)
            if not n: self.job = None; return self.next()
            q = struct.pack('<BI', 0, x)
            for i, m in WANT:
                if i == 6 and not n['yes'] or i == 7 and not n['no']: continue
                q += bytes((i,)) + (struct.pack('<H', m) if m else b'')
        else: q = b'\x01' + x.encode() + b'\0\0'
        self.write(ASK, q, lambda e: self.done()); job = self.job; self.clock = GLib.timeout_add_seconds(6, lambda: (setattr(self, 'clock', 0), self.job is job and self.done()) and False)
    def done(self):
        if self.clock: GLib.source_remove(self.clock); self.clock = 0
        self.job = None; self.buf = b''; self.next()
    def parse(self):
        if not self.job: self.buf = b''; return
        k, x = self.job; b = self.buf
        if k == 'note':
            if len(b) < 5: return
            if b[0] != 0 or struct.unpack_from('<I', b, 1)[0] != x: return self.done()
            a = attrs(b[5:]); n = self.notes.get(x); want = {i for i, _ in WANT} if not n else {i for i, _ in WANT if not (i == 6 and not n['yes'] or i == 7 and not n['no'])}
            if a is None or set(a) != want: return
            if n:
                fresh = not n['title'] and not n['text']; n.update(key=a[0], title=a[1], text='\n'.join(t for t in (a[2], a[3]) if t), yesname=a.get(6, ''), noname=a.get(7, '')); n['app'] = self.apps.get(a[0], '')
                if not n['app'] and ('app', a[0]) not in self.jobs: self.jobs.appendleft(('app', a[0]))
                n['show'] = fresh and not n['old'] and not n['silent']
                if n['app']: self.pop(n)
        else:
            z = b.find(b'\0', 1); a = attrs(b[z + 1:]) if z > 0 else None
            if not a: return
            self.apps[x] = a.get(0) or x.rsplit('.', 1)[-1].capitalize()
            for n in self.notes.values():
                if n.get('key') == x: n['app'] = self.apps[x]; self.pop(n)
        self.told(); self.done()
    # ---- what we tell the phone
    def act(self, uid, yes): uid in self.notes and self.write(ASK, struct.pack('<BIB', 2, uid, 0 if yes else 1))
    def play(self, what): self.write(PLAY, bytes((CMD[what],)))
    # ---- pop-ups on the PC
    def pop(self, n):
        if not n.pop('show', False) or not cfg.get('iphone_pop', True): return
        a = [x for k, t in (('yes', n['yes'] and (n.get('yesname') or 'Yes')), ('no', n['no'] and (n.get('noname') or 'Clear'))) if t for x in (k, t)]; b = self.ses = Gio.bus_get_sync(Gio.BusType.SESSION)
        if not self.pops and not hasattr(self, 'sig'):
            N = 'org.freedesktop.Notifications'; back = lambda i: next((u for u, k in self.pops.items() if k == i), None)
            def acted(*v): i, k = v[5].unpack(); u = back(i); u is not None and k in ('yes', 'no') and self.act(u, k == 'yes')
            self.sig = [b.signal_subscribe(N, N, 'ActionInvoked', None, None, 0, acted), b.signal_subscribe(N, N, 'NotificationClosed', None, None, 0, lambda *v: self.pops.pop(back(v[5].unpack()[0]), None))]
        def got(c, r):
            try: self.pops[n['id']] = c.call_finish(r).unpack()[0]
            except GLib.Error as e: print('iphone:', e.message, file=sys.stderr)
            if n['id'] not in self.notes: self.unpop(n['id'])     # gone again already
        text = GLib.markup_escape_text(n['text']); b.call('org.freedesktop.Notifications', '/org/freedesktop/Notifications', 'org.freedesktop.Notifications', 'Notify', GLib.Variant('(susssasa{sv}i)', (n['app'] or self.name, 0, 'call-start' if n['call'] else 'phone', n['title'] or n['app'], text, a, {'urgency': GLib.Variant('y', 2 if n['call'] else 1)}, 0 if n['call'] else -1)), None, 0, 5000, None, got)
    def unpop(self, uid):
        i = self.pops.pop(uid, None)
        if i: self.ses.call('org.freedesktop.Notifications', '/org/freedesktop/Notifications', 'org.freedesktop.Notifications', 'CloseNotification', GLib.Variant('(u)', (i,)), None, 0, 3000, None, None)
    # ---- being found
    def ad_prop(self, c, s, p, i, k):
        a = self.objs.get(self.ada(), {}).get(ADA, {}); return dict(Type=GLib.Variant('s', 'peripheral'), SolicitUUIDs=GLib.Variant('as', [ANCS]), LocalName=GLib.Variant('s', (a.get('Alias') or 'PC')[:20]), Discoverable=GLib.Variant('b', True)).get(k)
    def advertise(self, again=False):
        """An iPhone that knows this PC comes back by itself when it hears it. One request at a time: a busy Bluetooth (looking for headphones, say) can take half a minute to answer."""
        a, b = self.ada(), self.bus; M = BZ + '.LEAdvertisingManager1'
        if not a or not b or self.adding: return
        p = AD[self.linking] if self.linking or cfg.get('iphone') else False
        def off(q, then): b.call(BZ, a, M, 'UnregisterAdvertisement', GLib.Variant('(o)', (q,)), None, 0, 30000, None, lambda c, r: then())
        if self.ad and (again or self.ad != p): was, self.ad = self.ad, False; self.adding = True; return off(was, lambda: b is self.bus and (setattr(self, 'adding', False), self.advertise()))
        if self.ad or not p: return
        self.adding = True
        def got(c, r):
            try: c.call_finish(r)
            except GLib.Error as e:
                if 'AlreadyExists' not in e.message:     # that one means it is on already
                    print('iphone: advert', e.message, file=sys.stderr)
                    if b is not self.bus: return
                    self.adtry += 1
                    if self.adtry < 4: return off(p, lambda: GLib.timeout_add(1500, lambda: b is self.bus and (setattr(self, 'adding', False), self.advertise()) and False))
                    self.adding = False; self.adtry = 0
                    if self.linking: self.word = 'The Bluetooth of this PC is busy. Turn it off and on, then try again'; self.link_end()
                    return
            if b is not self.bus: return off(p, lambda: None)     # turned off in the meantime
            self.adding = False; self.adtry = 0; self.ad = p; self.advertise(); self.told()     # asks again if something else is wanted by now
        b.call(BZ, a, M, 'RegisterAdvertisement', GLib.Variant('(oa{sv})', (p, {})), None, 0, 12000, None, got)
    def link(self):
        """Three minutes in which a phone can find this PC."""
        self.word = ''; self.start()
        if not self.bus: return self.told()
        def go(o):
            self.objs = o; a = self.ada()
            if not a: self.word = 'This PC has no Bluetooth'; return self.told()
            self.linking = True; p = o[a][ADA]; self.was = (False, p.get('Pairable', True)); AM = BZ + '.AgentManager1'
            self.sets(a, [(k, True) for k in ('Powered', 'Pairable', 'Discoverable')], self.advertise)
            self.call('/org/bluez', AM, 'RegisterAgent', GLib.Variant('(os)', (AGENT, 'DisplayYesNo')), lambda: self.call('/org/bluez', AM, 'RequestDefaultAgent', GLib.Variant('(o)', (AGENT,)))); self.end = GLib.timeout_add_seconds(180, lambda: (setattr(self, 'end', 0), setattr(self, 'word', 'The iPhone did not connect. Is its Bluetooth on, and is it near?' if cfg.get('iphone') else 'No phone was linked'), self.link_end()) and False); self.told()
        self.call('/', OM, 'GetManagedObjects', None, go, lambda e: (setattr(self, 'word', 'Bluetooth does not answer'), self.told()))
    def link_end(self):
        if not self.linking: return
        self.linking = False; self.answer(False); a = self.ada()
        if self.end: GLib.source_remove(self.end); self.end = 0
        self.call('/org/bluez', BZ + '.AgentManager1', 'UnregisterAgent', GLib.Variant('(o)', (AGENT,)), bad=lambda e: None)
        if a: d, p = self.was; self.sets(a, [('Discoverable', d), ('Pairable', p)], self.advertise)
        self.told()
    def quiet(self, a):
        if self.ad: self.call(a, BZ + '.LEAdvertisingManager1', 'UnregisterAdvertisement', GLib.Variant('(o)', (self.ad,)), bad=lambda e: None)
        self.ad = False
    def agent(self, c, s, path, iface, meth, args, inv):
        no = lambda: inv.return_dbus_error(BZ + '.Error.Rejected', 'no')
        if meth in ('Release', 'Cancel'): self.code = self.asker = None; inv.return_value(None); return self.told()
        if meth != 'RequestConfirmation' or not self.linking: return no()     # sound and the rest stay on the phone
        self.answer(False); self.code = f'{args.unpack()[1]:06d}'; self.asker = inv; self.told()
    def answer(self, yes):
        i, self.asker, self.code = self.asker, None, None
        if i: i.return_value(None) if yes else i.return_dbus_error(BZ + '.Error.Rejected', 'no'); self.told()
