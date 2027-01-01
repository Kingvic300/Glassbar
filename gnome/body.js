// Puts GNOME's own top bar and level display away while glassbar is there. The bar comes back with a right-click on the first button of glassbar's strip, and when this extension goes.
const IFACE = '<node><interface name="org.glassbar.Panel"><method name="Show"><arg type="b" direction="in" name="on"/></method></interface></node>';

class Away {
    enable() {
        if (Meta.is_wayland_compositor()) return;   // glassbar cannot run there
        const box = this._box = Main.layoutManager.panelBox;
        Main.layoutManager.removeChrome(box); Main.layoutManager.addChrome(box, {affectsStruts: false}); box.hide();
        const osd = Main.osdWindowManager;
        for (const n of ['show', 'showOne', 'showAll']) if (typeof osd[n] === 'function') osd[n] = () => {};
        if (Main.layoutManager._startingUp && Main.sessionMode.hasOverview) {   // log in to the desktop, not to the overview
            Main.sessionMode.hasOverview = false;
            this._start = Main.layoutManager.connect('startup-complete', () => this._started());
        }
        this._bus = Gio.DBusExportedObject.wrapJSObject(IFACE, this); this._bus.export(Gio.DBus.session, '/org/glassbar/Panel');
    }
    _started() {
        if (!this._start) return;
        Main.layoutManager.disconnect(this._start); this._start = 0; Main.sessionMode.hasOverview = true;
    }
    Show(on) { this._box.visible = on; }
    disable() {
        if (!this._box) return;
        this._started(); this._bus.unexport(); this._bus = null;
        for (const n of ['show', 'showOne', 'showAll']) delete Main.osdWindowManager[n];
        Main.layoutManager.removeChrome(this._box); Main.layoutManager.addChrome(this._box, {affectsStruts: true, trackFullscreen: true}); this._box.show(); this._box = null;
    }
}
